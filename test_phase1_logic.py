import os
import shutil
import struct
import sys

# Mock Signals
class MockSignal:
    def __init__(self):
        self._callbacks = []
    def connect(self, cb):
        self._callbacks.append(cb)
    def emit(self, *args):
        for cb in self._callbacks:
            try:
                cb(*args)
            except:
                pass

# Copy of SIGNATURES from worker.py
SIGNATURES = {
    "jpg": {
        "header": b"\xFF\xD8\xFF",
        "footer": b"\xFF\xD9",
        "ext": ".jpg",
        "max_size": 20 * 1024 * 1024,
        "min_size": 4096,
    },
    "pdf": {
        "header": b"%PDF",
        "footer": b"%%EOF",
        "ext": ".pdf",
        "max_size": 100 * 1024 * 1024,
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
        "footer": None,
        "ext": ".webp",
        "max_size": 20 * 1024 * 1024,
        "min_size": 12,
    },
    "zip": {
        "header": b"\x50\x4B\x03\x04",
        "footer": b"\x50\x4B\x05\x06",
        "ext": ".zip",
        "max_size": 1024 * 1024 * 1024,
        "min_size": 22,
    },
}

try:
    from PIL import Image
    HAS_PILLOW = True
except ImportError:
    HAS_PILLOW = False

class TestWorker:
    def __init__(self, output_dir):
        self.output_dir = output_dir
        self.log_message = MockSignal()
        self.file_found = MockSignal()
        self._files_found = 0
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

    def _validate_header(self, data, relative_offset, sig_name):
        if sig_name == "png": return True
        if sig_name == "zip": return True
        if sig_name == "webp":
            if relative_offset + 12 > len(data): return False
            if data[relative_offset + 8 : relative_offset + 12] != b"WEBP": return False
            return True
        if sig_name == "jpg":
            # Simplified valid markers check
            if relative_offset + 3 >= len(data): return False 
            marker = data[relative_offset + 3]
            if (0xE0 <= marker <= 0xEF) or (marker == 0xDB) or \
               (marker == 0xC4) or (marker == 0xDD) or \
               (marker == 0xFE) or (0xC0 <= marker <= 0xCF):
                return True
            return False
        return True

    def _carve_file(self, fh, start_offset, sig):
        # Simplification: Read entire content from file for logic test
        # In real worker we read small chunks, but logic is same
        # logic: read max_size, find next header, check footer
        
        # We need to simulate reading from file handle
        fh.seek(start_offset)
        raw = fh.read(sig["max_size"])
        
        limit = len(raw)
        search_start_idx = len(sig["header"])
        candidate_indices = []
        for s_key, s_val in SIGNATURES.items():
            if sig["ext"] == ".pdf" and s_key == "jpg": continue
            curr_pos = search_start_idx
            while True:
                found_at = raw.find(s_val["header"], curr_pos)
                if found_at == -1: break
                if self._validate_header(raw, found_at, s_key):
                    candidate_indices.append(found_at)
                curr_pos = found_at + 1
        candidate_indices.sort()
        
        found_limit = -1
        for cand_pos in candidate_indices:
            segment = raw[:cand_pos]
            f_pos = segment.rfind(sig["footer"]) if sig["footer"] else -1
            # Special case for WebP which has no footer? Logic in worker was:
            if sig["footer"] is None:
                 # Logic for finding limit via Candidates for footer-less files?
                 # My worker logic for WebP: uses Size first.
                 pass
            elif f_pos != -1:
                limit = cand_pos
                found_limit = cand_pos
                break

        # Footer Search / Size Logic
        file_len = 0
        if sig["ext"] == ".webp":
            if len(raw) < 8: return 0
            try:
                riff_size = int.from_bytes(raw[4:8], byteorder='little')
                file_len = riff_size + 8
                if file_len > sig["max_size"] or file_len < sig["min_size"]: return 0
                if len(raw) < file_len: return 0 # mocked: assume we have data
            except: return 0
        else:
            valid_area = raw[:limit]
            footer_pos = valid_area.rfind(sig["footer"])
            if footer_pos == -1: return 0
            
            extra_bytes = len(sig["footer"])
            if sig["ext"] == ".zip":
                eocd_start = footer_pos
                if eocd_start + 22 <= len(valid_area):
                    try:
                        comment_len = int.from_bytes(valid_area[eocd_start+20:eocd_start+22], byteorder='little')
                        extra_bytes = 22 + comment_len
                    except: extra_bytes = 22
                else: extra_bytes = 22
            file_len = footer_pos + extra_bytes

        file_data = raw[:file_len]
        if len(file_data) < sig.get("min_size", 100): return 0
        
        final_ext = sig["ext"]
        if sig["ext"] == ".zip":
            if b"word/" in file_data[:2000] or b"word/document.xml" in file_data:
                final_ext = ".docx"
                
        self._files_found += 1
        filename = f"recovered_{self._files_found:04d}{final_ext}"
        filepath = os.path.join(self.output_dir, filename)
        with open(filepath, "wb") as out:
            out.write(file_data)
        self.file_found.emit(filepath)
        return len(file_data)
        
    def scan(self, filepath):
        with open(filepath, "rb") as fh:
            data = fh.read()
            # brute scan logic simplified
            base_offset = 0
            for sig_name, sig in SIGNATURES.items():
                offset = 0
                while True:
                    pos = data.find(sig["header"], offset)
                    if pos == -1: break
                    if not self._validate_header(data, pos, sig_name):
                        offset = pos + 1
                        continue
                    
                    # Carve
                    # we need to pass a file handle positioned correctly
                    # but _carve_file seeks absolute.
                    # our fh is open.
                    
                    # We need a separate handle or seekable
                    # just pass fh
                    
                    # Absolute offset in file
                    abs_offset = pos # since we read whole file in memory 'data', but fh is file
                    # Wait, _carve_file takes 'fh' and 'start_offset'.
                    # It seeks.
                    
                    # 'pos' is relative to 'data' which is file content.
                    # so abs_offset = pos.
                    
                    carved = self._carve_file(fh, pos, sig)
                     
                    if carved > 0:
                        offset = pos + carved
                    else:
                        offset = pos + len(sig["header"])

def create_dummy_data():
    data = b"JUNK" * 100
    
    # WebP
    webp_content = b"VP8 " + b"\x00"*10 
    riff_size = 4 + len(webp_content)
    webp_file = b"RIFF" + struct.pack("<I", riff_size) + b"WEBP" + webp_content
    data += webp_file
    data += b"JUNK" * 50
    
    # ZIP
    zip_header = b"\x50\x4B\x03\x04"
    zip_content = b"word/document.xml" + b"\x00"*20
    zip_footer = b"\x50\x4B\x05\x06" + b"\x00"*16 + b"\x00\x00" 
    zip_file = zip_header + zip_content + zip_footer
    data += zip_file
    
    with open("test_logic.img", "wb") as f:
        f.write(data)
    return len(webp_file), len(zip_file)

def run_test():
    print("Running Logic Test")
    w_len, z_len = create_dummy_data()
    
    worker = TestWorker("test_logic_output")
    if os.path.exists("test_logic_output"):
        shutil.rmtree("test_logic_output")
    os.makedirs("test_logic_output")
    
    worker.scan("test_logic.img")
    
    files = os.listdir("test_logic_output")
    print(f"Files found: {files}")
    
    webp_ok = False
    docx_ok = False
    
    for f in files:
        path = os.path.join("test_logic_output", f)
        if f.endswith(".webp") and os.path.getsize(path) == w_len:
            webp_ok = True
        if f.endswith(".docx") and os.path.getsize(path) == z_len:
            docx_ok = True
            
    if webp_ok and docx_ok:
        print("SUCCESS")
    else:
        print("FAILURE")

if __name__ == "__main__":
    run_test()
