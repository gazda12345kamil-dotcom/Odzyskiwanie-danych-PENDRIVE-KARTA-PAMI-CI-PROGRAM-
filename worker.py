"""
worker.py – File Carving Engine (QThread Worker)
Runs in a background thread; communicates with GUI via Qt Signals.
Auto-detects system resources for optimal scan speed.
"""

import os
import time
import psutil

from PyQt6.QtCore import QThread, pyqtSignal

# Try importing Pillow for smart naming and validation
try:
    from PIL import Image, ExifTags
    HAS_PILLOW = True
except ImportError:
    HAS_PILLOW = False


# ── File Signatures ──────────────────────────────────────────────────────────

SIGNATURES = {
    "jpg": {
        "header": b"\xFF\xD8\xFF",
        "footer": b"\xFF\xD9",
        "ext": ".jpg",
        "max_size": 20 * 1024 * 1024,   # 20 MB
        "min_size": 4096,               # 4 KB – skip noise / false positives
    },
    "pdf": {
        "header": b"%PDF",
        "footer": b"%%EOF",
        "ext": ".pdf",
        "max_size": 100 * 1024 * 1024,  # 100 MB
        "min_size": 512,
    },
    "png": {
        "header": b"\x89PNG\r\n\x1a\n",
        "footer": b"IEND\xae\x42\x60\x82", 
        "ext": ".png",
        "max_size": 20 * 1024 * 1024,
        "min_size": 128,
    },
    "webp": {
        "header": b"RIFF",
        "footer": None,     # RIFF uses size in header
        "ext": ".webp",
        "max_size": 20 * 1024 * 1024,
        "min_size": 12,     # RIFF + size + WEBP
    },
    "zip": {
        # Covers DOCX, XLSX, PPTX, JAR, ODT, etc.
        "header": b"\x50\x4B\x03\x04",
        "footer": b"\x50\x4B\x05\x06", # End of Central Directory
        "ext": ".zip",
        "max_size": 1024 * 1024 * 1024, # 1 GB
        "min_size": 22,
    },
}


OVERLAP = 1024       # Overlap between chunks to catch split signatures


def _auto_chunk_size() -> tuple[int, str]:
    """
    Detect available system RAM and return an optimal (chunk_size, label).
    Uses psutil for cross-platform support.
    """
    try:
        mem = psutil.virtual_memory()
        avail_mb = mem.available / (1024 * 1024)

        if avail_mb >= 512:
            return 16 * 1024 * 1024, f"Turbo (16 MB bufor, dostępne RAM: {avail_mb:.0f} MB)"
        elif avail_mb >= 128:
            return 4 * 1024 * 1024, f"Standardowy (4 MB bufor, dostępne RAM: {avail_mb:.0f} MB)"
        else:
            return 65536, f"Oszczędny (64 KB bufor, dostępne RAM: {avail_mb:.0f} MB)"
    except Exception:
        # Fallback: conservative chunk size
        return 65536, "Oszczędny (64 KB bufor, brak detekcji RAM)"


def _clean_filename(name: str) -> str:
    """Sanitize filename to be safe for filesystem."""
    safe_chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
    cleaned = "".join(c for c in name if c in safe_chars)
    return cleaned[:50]  # Limit length



class ScanWorker(QThread):
    """
    Background thread that performs raw-disk file carving.

    Signals
    -------
    progress(int)      : percentage of disk scanned (0-100)
    log_message(str)   : human-readable status/log line
    file_found(str)    : full path of a successfully recovered file
    scan_finished()    : emitted when the scan ends (normally or via stop)
    scan_error(str)    : emitted on fatal / unrecoverable error
    stats_update(int, float, int) : (files_found, elapsed_seconds, bytes_scanned)
    """

    progress      = pyqtSignal(int)
    log_message   = pyqtSignal(str)
    file_found    = pyqtSignal(str)
    found_offset  = pyqtSignal(int)  # New: for Sector Map
    scan_finished = pyqtSignal()
    scan_error    = pyqtSignal(str)
    stats_update  = pyqtSignal(int, float, int)

    def __init__(self, drive_path: str, output_dir: str, drive_size: int, parent=None):
        super().__init__(parent)
        self.drive_path = drive_path
        self.output_dir = output_dir
        self.drive_size = max(drive_size, 0)
        self._stop_flag = False
        self._files_found = 0

        # Auto-detect optimal chunk size
        self.chunk_size, self._speed_label = _auto_chunk_size()

    # ── public stop API ──────────────────────────────────────────────────
    def request_stop(self):
        """Thread-safe stop request."""
        self._stop_flag = True

    # ── main run loop ────────────────────────────────────────────────────
    def run(self):  # noqa: C901
        start_time = time.time()
        self.log_message.emit("▶  Rozpoczynanie skanowania...")
        self.log_message.emit(f"   Dysk: {self.drive_path}")
        self.log_message.emit(f"   Folder zapisu: {self.output_dir}")
        self.log_message.emit(f"   ⚡ Tryb: {self._speed_label}")

        if self.drive_size > 0:
            size_gb = self.drive_size / (1024 ** 3)
            self.log_message.emit(f"   Rozmiar dysku: {size_gb:.2f} GB")
        else:
            self.log_message.emit("   Rozmiar dysku: nieznany (tryb ciągłego skanowania)")

        # ── Attempt to determine drive size if unknown ───────────────────
        actual_drive_size = self.drive_size

        try:
            fh = open(self.drive_path, "rb")
        except PermissionError:
            self.scan_error.emit(
                "Brak uprawnień – uruchom program jako Administrator."
            )
            return
        except FileNotFoundError:
            self.scan_error.emit(
                f"Nie znaleziono dysku: {self.drive_path}\n"
                "Upewnij się, że dysk jest podłączony."
            )
            return
        except OSError as exc:
            self.scan_error.emit(f"Błąd otwarcia dysku: {exc}")
            return

        # Try to determine size by seeking to end if WMI didn't provide it
        if actual_drive_size <= 0:
            try:
                fh.seek(0, 2)  # Seek to end
                actual_drive_size = fh.tell()
                fh.seek(0)     # Seek back to start
                if actual_drive_size > 0:
                    size_gb = actual_drive_size / (1024 ** 3)
                    self.log_message.emit(f"   Wykryto rozmiar dysku: {size_gb:.2f} GB")
            except OSError:
                fh.seek(0)

        bytes_read = 0
        prev_percent = -1
        leftover = b""
        last_stats_time = start_time

        try:
            while not self._stop_flag:
                chunk = fh.read(self.chunk_size)
                if not chunk:
                    break

                data = leftover + chunk
                bytes_read += len(chunk)

                # — Search for signatures in current data window —
                self._scan_data(data, fh, bytes_read - len(data))

                # Keep tail as overlap so we don't miss split headers
                leftover = data[-OVERLAP:] if len(data) > OVERLAP else data

                # — Progress reporting —
                if actual_drive_size > 0:
                    percent = min(int(bytes_read * 100 / actual_drive_size), 100)
                    if percent != prev_percent:
                        self.progress.emit(percent)
                        prev_percent = percent

                # Stats update every 0.25 seconds (smooth updates)
                now = time.time()
                if now - last_stats_time >= 0.25:
                    elapsed = now - start_time
                    self.stats_update.emit(self._files_found, elapsed, bytes_read)
                    last_stats_time = now

        except OSError as exc:
            self.scan_error.emit(
                f"Błąd odczytu dysku (odłączony?): {exc}"
            )
        finally:
            fh.close()

        elapsed = time.time() - start_time
        self.stats_update.emit(self._files_found, elapsed, bytes_read)

        if self._stop_flag:
            self.log_message.emit("⏹  Skanowanie zatrzymane przez użytkownika.")
        else:
            self.progress.emit(100)
            self.log_message.emit("✅  Skanowanie zakończone.")

        self.log_message.emit(
            f"   Znaleziono plików: {self._files_found} | "
            f"Czas: {elapsed:.1f}s | "
            f"Przeskanowano: {bytes_read / (1024*1024):.1f} MB"
        )
        self.scan_finished.emit()

    # ── Header Validation ────────────────────────────────────────────────
    def _validate_header(self, data: bytes, relative_offset: int, sig_name: str) -> bool:
        """
        Check if the data following the header looks valid for the file type.
        This prevents carving "junk" files from random byte sequences that 
        happen to match the short header signature.
        """
        # We need enough bytes to check.
        # JPG: Header (3) + Marker (1) = 4 bytes total
        # PDF: Header (4) + Version (4) = 8 bytes total
        
        if sig_name == "png":
            # Header \x89PNG\r\n\x1a\n is 8 bytes.
            return True

        if sig_name == "jpg":
            # Header is FF D8 FF. Next byte should be a valid marker (E0, E1, DB, C0, etc.)
            if relative_offset + 3 >= len(data):
                return False 
            
            marker = data[relative_offset + 3]
            
            if (0xE0 <= marker <= 0xEF) or \
               (marker == 0xDB) or \
               (marker == 0xC4) or \
               (marker == 0xDD) or \
               (marker == 0xFE) or \
               (0xC0 <= marker <= 0xCF):
                return True
            
            return False

        elif sig_name == "pdf":
            # Header is %PDF. Next chars should be "-1." usually.
            if relative_offset + 8 > len(data):
                return False
                
            start_seq = data[relative_offset : relative_offset + 7]
            if start_seq == b"%PDF-1.":
                return True
                
            return False
            
        elif sig_name == "zip":
            # Header is PK\x03\x04.
            # ZIPs are messy. We assume it's valid if header matches.
            return True
            
        elif sig_name == "webp":
            # Header is RIFF (4 bytes) + Size (4 bytes) + WEBP (4 bytes)
            # Check for 'WEBP' at offset 8
            if relative_offset + 12 > len(data):
                return False
            
            # Check 'WEBP' signature
            if data[relative_offset + 8 : relative_offset + 12] != b"WEBP":
                return False
                
            return True

        return True # Default to True for unknown types if any

    # ── signature detection inside a data window ─────────────────────────
    def _scan_data(self, data: bytes, fh, base_offset: int):
        """Search *data* for known file headers and attempt carving."""
        for sig_name, sig in SIGNATURES.items():
            offset = 0
            while True:
                pos = data.find(sig["header"], offset)
                if pos == -1:
                    break
                
                # Check stop flag in inner loop
                if self._stop_flag:
                    return

                # VALIDATE HEADER BEFORE CARVING
                if not self._validate_header(data, pos, sig_name):
                    # False positive! Skip this header.
                    offset = pos + 1
                    continue

                absolute_offset = base_offset + pos
                self.log_message.emit(
                    f"🔍  Znaleziono nagłówek {sig_name.upper()} "
                    f"@ offset {absolute_offset:#012x}"
                )
                
                # Attempt to carve
                carved_size = self._carve_file(fh, absolute_offset, sig)
                
                if carved_size and carved_size > 0:
                    # Success! Advance offset past this file to avoid re-scanning it
                    # (and to avoid finding internal thumbnails as separate files)
                    offset = pos + carved_size
                else:
                    # Failed to carve (no footer?), just move past this header
                    offset = pos + len(sig["header"])

    # ── sector-aligned I/O helpers ───────────────────────────────────────
    SECTOR = 512  # Windows requires aligned reads on raw drives

    @staticmethod
    def _align_down(value: int, alignment: int = 512) -> int:
        """Round *value* down to nearest *alignment* boundary."""
        return (value // alignment) * alignment

    @staticmethod
    def _align_up(value: int, alignment: int = 512) -> int:
        """Round *value* up to nearest *alignment* boundary."""
        return ((value + alignment - 1) // alignment) * alignment

    # ── carve a single file from the drive ───────────────────────────────
    def _carve_file(self, fh, start_offset: int, sig: dict):
        """
        Read from *start_offset* up to *sig['max_size']* bytes,
        looking for the footer. Write carved data to output_dir.

        Refined Logic (Type-Aware & Nested-Safe):
        1. Reads data.
        2. Scans for potential next headers.
        3. CHECKS if a valid footer exists *before* the next header.
           - If YES: next header is a real file. Limit search to it.
           - If NO: next header is likely embedded. Ignore it and continue.
        4. Finds the LAST footer within the safe limit.
        5. Validates internal structure (e.g. SOS for JPG).
        """
        original_pos = fh.tell()

        # Align seek position DOWN and read size UP to sector boundaries
        aligned_offset = self._align_down(start_offset)
        trim = start_offset - aligned_offset  # bytes to skip in buffer
        read_size = self._align_up(sig["max_size"] + trim)

        try:
            fh.seek(aligned_offset)
            raw_aligned = fh.read(read_size)
        except OSError as exc:
            self.log_message.emit(f"⚠  Błąd odczytu przy offset {start_offset}: {exc}")
            return 0
        finally:
            # Restore original read position so the main loop continues
            try:
                fh.seek(original_pos)
            except OSError:
                pass

        # Trim the aligned buffer to start exactly at the header
        raw = raw_aligned[trim:]

        if not raw:
            return 0

        # ─── NEW LOGIC: Type-Aware Smart Separation ──────────────────────
        # We need to find the "True" end of this file.
        # Potential next files are headers found after us.
        
        limit = len(raw)
        search_start_idx = len(sig["header"])
        
        # Collect all potential next headers of ANY type
        candidate_indices = []
        for s_key, s_val in SIGNATURES.items():
            # If carving PDF, ignore JPGs completely (as before)
            if sig["ext"] == ".pdf" and s_key == "jpg":
                continue
                
            # Scan for all occurrences
            curr_pos = search_start_idx
            while True:
                found_at = raw.find(s_val["header"], curr_pos)
                if found_at == -1:
                    break
                
                # Check if it's a valid header (same validation as main loop)
                # This avoids stopping at random junk bytes
                if self._validate_header(raw, found_at, s_key):
                    candidate_indices.append(found_at)
                    
                curr_pos = found_at + 1
                
                if self._stop_flag: return 0
        
        # Sort candidates by position
        candidate_indices.sort()
        
        # Iterate candidates to find the first "Real" next file
        # A "Real" next file implies the current file ended before it.
        # So we check if there is a valid footer between [0] and [candidate].
        
        found_limit = -1
        
        for cand_pos in candidate_indices:
            # Check the segment BEFORE this candidate
            segment = raw[:cand_pos]
            # Does it have a footer?
            f_pos = segment.rfind(sig["footer"])
            
            if f_pos != -1:
                # Yes! We found a footer before this header.
                # This means 'cand_pos' is likely the Start of File #2.
                # So we should limit our search to this point.
                limit = cand_pos
                found_limit = cand_pos
                break
            else:
                # No footer found before this header.
                # This implies 'cand_pos' is INSIDE our current file (embedded).
                # IGNORE IT and keep looking for a later candidate.
                pass
        
        # ─── Footer Search ──────────────────────────────────────────────
        file_len = 0
        
        # Special handling for formats without fixed footer (Size-based)
        if sig["ext"] == ".webp":
            # RIFF size is at offset 4 (4 bytes, little-endian)
            # Size indicates "file size - 8 bytes".
            # So file_len = read_size + 8
            if len(raw) < 8:
                return 0
            try:
                riff_size = int.from_bytes(raw[4:8], byteorder='little')
                file_len = riff_size + 8
                
                # Sanity check
                if file_len > sig["max_size"] or file_len < sig["min_size"]:
                    return 0
                    
                # Check if we have enough data
                if len(raw) < file_len:
                    # We might need to read more if the chunk wasn't big enough,
                    # but for now we assume max_size was read sufficient.
                    # Or we just take what we have if it's close? No, must be exact.
                     self.log_message.emit(
                        f"   ↳ ucięty plik WEBP (oczekiwano {file_len} b, mam {len(raw)} b) – pominięto."
                    )
                     return 0
            except Exception:
                return 0

        else:
            # Standard Footer Search
            valid_area = raw[:limit]
            footer_pos = valid_area.rfind(sig["footer"])
            
            if footer_pos == -1:
                # For PDF, rfind might fail if it's huge, but we read max_size.
                self.log_message.emit(
                    f"   ↳ brak stopki {sig['ext'].upper()} (w analizowanym bloku) – pominięto."
                )
                return 0
            
            # Calculate file length based on footer
            extra_bytes = len(sig["footer"])
            
            # ZIP Special Case: Footer is EOCD signature (22 bytes min)
            if sig["ext"] == ".zip":
                # EOCD structure: Sig (4) + ... + Comment Len (2) at offset 20
                eocd_start = footer_pos
                if eocd_start + 22 <= len(valid_area):
                    # Parse comment length
                    try:
                        comment_len = int.from_bytes(valid_area[eocd_start+20:eocd_start+22], byteorder='little')
                        extra_bytes = 22 + comment_len
                    except Exception:
                        extra_bytes = 22 # Fallback
                else:
                    extra_bytes = 22 # Fallback
            
            file_len = footer_pos + extra_bytes

        # Extract actual file data
        file_data = raw[:file_len]

        # Skip tiny files (likely false positives)
        min_size = sig.get("min_size", 100)
        if len(file_data) < min_size:
            return 0
            
        # ─── EXTRA VALIDATION (JPG SOS / ZIP Integrity / Smart Naming) ───
        
        final_ext = sig["ext"]
        smart_name = None
        
        if sig["ext"] == ".jpg":
            if b"\xFF\xDA" not in file_data:
                 self.log_message.emit(f"   ↳ fałszywy JPG (brak SOS) – pominięto.")
                 return 0
            
            # Smart Naming for JPG
            if HAS_PILLOW:
                try:
                    import io
                    # Validate by opening
                    with Image.open(io.BytesIO(file_data)) as img:
                        img.verify() # fast validation
                        
                        # Re-open for exif (verify closes)
                        with Image.open(io.BytesIO(file_data)) as img:
                             exif = img.getexif()
                             if exif:
                                 # 306 = DateTime, 271 = Make, 272 = Model
                                 date_str = exif.get(306) # "YYYY:MM:DD HH:MM:SS"
                                 model = exif.get(272)
                                 
                                 name_parts = []
                                 if date_str:
                                     # Convert to YYYY-MM-DD
                                     safe_date = date_str[:10].replace(":", "-")
                                     name_parts.append(safe_date)
                                 if model:
                                     name_parts.append(_clean_filename(str(model)))
                                     
                                 if name_parts:
                                     smart_name = "_".join(name_parts)
                except Exception:
                    # Invalid image or PIL error?
                    # If verify failed, it might be corrupt.
                    pass

        elif sig["ext"] == ".zip":
            # Check for DOCX/XLSX by looking for [Content_Types].xml or 'word/' 'xl/' internal folders
            # Crude check in binary
            if b"word/" in file_data[:2000] or b"word/document.xml" in file_data:
                final_ext = ".docx"
            elif b"xl/" in file_data[:2000] or b"xl/workbook.xml" in file_data:
                final_ext = ".xlsx"
            elif b"ppt/" in file_data[:2000]:
                final_ext = ".pptx"

        # Build output filename
        self._files_found += 1
        
        if smart_name:
            # Check for duplicates
            base_name = smart_name
            counter = 0
            while True:
                suffix = f"_{counter}" if counter > 0 else ""
                filename = f"{base_name}{suffix}{final_ext}"
                if not os.path.exists(os.path.join(self.output_dir, filename)):
                    break
                counter += 1
        else:
            filename = f"recovered_{self._files_found:04d}{final_ext}"
            
        filepath = os.path.join(self.output_dir, filename)

        try:
            with open(filepath, "wb") as out:
                out.write(file_data)
            size_kb = len(file_data) / 1024
            if size_kb > 1024:
                size_str = f"{size_kb/1024:.1f} MB"
            else:
                size_str = f"{size_kb:.1f} KB"
            
            log_extras = ""
            if final_ext != sig["ext"]:
                log_extras = f" (wykryto {final_ext})"
            
            self.log_message.emit(
                f"💾  Zapisano: {filename}  ({size_str}){log_extras}"
            )
            self.file_found.emit(filepath)
            self.found_offset.emit(start_offset) # Emit absolute offset of the file
            
            return len(file_data)
            
        except OSError as exc:
            self.log_message.emit(f"⚠  Błąd zapisu {filename}: {exc}")
            return 0
