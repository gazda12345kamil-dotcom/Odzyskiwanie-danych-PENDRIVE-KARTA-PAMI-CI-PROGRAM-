"""
worker.py – File Carving Engine (QThread Worker)
Runs in a background thread; communicates with GUI via Qt Signals.
Auto-detects system resources for optimal scan speed.
"""

import os
import time
import ctypes

from PyQt6.QtCore import QThread, pyqtSignal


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
}


OVERLAP = 1024       # Overlap between chunks to catch split signatures


def _auto_chunk_size() -> tuple[int, str]:
    """
    Detect available system RAM and return an optimal (chunk_size, label).
    Uses Windows API via ctypes for accurate free RAM detection.
    Falls back to conservative defaults.
    """
    try:
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(stat)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
        avail_mb = stat.ullAvailPhys / (1024 * 1024)

        if avail_mb >= 512:
            return 16 * 1024 * 1024, f"Turbo (16 MB bufor, dostępne RAM: {avail_mb:.0f} MB)"
        elif avail_mb >= 128:
            return 4 * 1024 * 1024, f"Standardowy (4 MB bufor, dostępne RAM: {avail_mb:.0f} MB)"
        else:
            return 65536, f"Oszczędny (64 KB bufor, dostępne RAM: {avail_mb:.0f} MB)"
    except Exception:
        # Fallback: conservative chunk size
        return 65536, "Oszczędny (64 KB bufor, brak detekcji RAM)"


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
        valid_area = raw[:limit]
        footer_pos = valid_area.rfind(sig["footer"])
        
        if footer_pos == -1:
            # For PDF, rfind might fail if it's huge, but we read max_size.
            self.log_message.emit(
                f"   ↳ brak stopki {sig['ext'].upper()} (w analizowanym bloku) – pominięto."
            )
            return 0

        # Extract data up to the end of the footer
        file_len = footer_pos + len(sig["footer"])
        file_data = raw[:file_len]

        # Skip tiny files (likely false positives)
        min_size = sig.get("min_size", 100)
        if len(file_data) < min_size:
            return 0
            
        # ─── EXTRA VALIDATION (JPG SOS) ────────────────────────────────
        if sig["ext"] == ".jpg":
            # Scan for Start Of Scan (SOS) marker: FF DA
            # Valid JPGs must have image data starting with SOS.
            # If not found, it's likely just a header+metadata chunk or random noise.
            if b"\xFF\xDA" not in file_data:
                 self.log_message.emit(
                    f"   ↳ fałszywy JPG (brak znacznika SOS) – pominięto."
                )
                 return 0

        # Build output filename
        self._files_found += 1
        filename = f"recovered_{self._files_found:04d}{sig['ext']}"
        filepath = os.path.join(self.output_dir, filename)

        try:
            with open(filepath, "wb") as out:
                out.write(file_data)
            size_kb = len(file_data) / 1024
            if size_kb > 1024:
                size_str = f"{size_kb/1024:.1f} MB"
            else:
                size_str = f"{size_kb:.1f} KB"
            self.log_message.emit(
                f"💾  Zapisano: {filename}  ({size_str})"
            )
            self.file_found.emit(filepath)
            
            return len(file_data)
            
        except OSError as exc:
            self.log_message.emit(f"⚠  Błąd zapisu {filename}: {exc}")
            return 0
