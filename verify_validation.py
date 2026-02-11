
import sys
import os
import shutil
from unittest.mock import MagicMock
from io import BytesIO

# 1. Mock PyQt6 modules BEFORE importing worker
sys.modules["PyQt6"] = MagicMock()
sys.modules["PyQt6.QtCore"] = MagicMock()

# Mock QThread and pyqtSignal specifically
class MockQThread:
    def __init__(self, parent=None): pass

sys.modules["PyQt6.QtCore"].QThread = MockQThread
sys.modules["PyQt6.QtCore"].pyqtSignal = lambda *args: MagicMock()

# 2. Now import worker
try:
    import worker
except ImportError as e:
    print(f"ImportError: {e}")
    sys.exit(1)

# 3. Setup Test
output_dir = "verify_val_output"
if os.path.exists(output_dir):
    shutil.rmtree(output_dir)
os.makedirs(output_dir)

test_worker = worker.ScanWorker("dummy.bin", output_dir, 1024)
test_worker.log_message = MagicMock()
test_worker.file_found = MagicMock()

# 4. Create Dummy Data with False Positives

# True JPG: FF D8 FF E0 ...
valid_jpg = b"\xFF\xD8\xFF\xE0" + b"A"*4096 + b"\xFF\xD9"
# False JPG: FF D8 FF 00 ... (Valid header bytes, invalid marker)
false_jpg = b"\xFF\xD8\xFF\x00" + b"B"*4096 + b"\xFF\xD9"

# True PDF: %PDF-1.4 ...
valid_pdf = b"%PDF-1.4" + b"C"*1000 + b"%%EOF"
# False PDF: %PDF-X.Y ... (Valid header bytes, invalid version)
false_pdf = b"%PDF-X.Y" + b"D"*1000 + b"%%EOF"

buffer_data = valid_jpg + false_jpg + valid_pdf + false_pdf
fh = BytesIO(buffer_data)

print(f"Total buffer size: {len(buffer_data)}")

# 5. Run _scan_data
# We need to call _scan_data. It calls _carve_file.
# Note: _carve_file reads from 'fh'.
# _scan_data receives 'data' chunk and 'fh'.
# In a real run, 'data' is read from 'fh' before calling _scan_data.
# So 'fh' position should be at end of 'data'.
# But _carve_file seeks 'fh' to absolute offsets.

# Since we are using BytesIO, absolute offsets are just indices in buffer_data.
# base_offset = 0

print("--- Running Scan with Validation ---")
test_worker._scan_data(buffer_data, fh, 0)

# Check results in output_dir
files = sorted(os.listdir(output_dir))
print(f"Files found: {files}")

# Expected: Only valid_jpg and valid_pdf should be recovered.
# recovered_0001.jpeg (valid_jpg)
# recovered_0002.pdf (valid_pdf)
# false_jpg and false_pdf should be skipped.

if len(files) == 2:
    print("PASS: Exact number of files found (2)")
    # Check contents
    with open(os.path.join(output_dir, files[0]), "rb") as f:
        c1 = f.read()
        if c1 == valid_jpg: print("PASS: File 1 is Valid JPG")
        elif c1 == false_jpg: print("FAIL: File 1 is False JPG")
        else: print("FAIL: File 1 content mismatch")
        
    with open(os.path.join(output_dir, files[1]), "rb") as f:
        c2 = f.read()
        if c2 == valid_pdf: print("PASS: File 2 is Valid PDF")
        elif c2 == false_pdf: print("FAIL: File 2 is False PDF")
        else: print("FAIL: File 2 content mismatch")
else:
    print(f"FAIL: Expected 2 files, found {len(files)}")
    for f in files:
         print(f" - {f}")

# Test direct validation calls for sanity
print("\n--- Direct Method Tests ---")
print(f"Valid JPG Check: {test_worker._validate_header(valid_jpg, 0, 'jpg')}")
print(f"False JPG Check: {test_worker._validate_header(false_jpg, 0, 'jpg')}")
print(f"Valid PDF Check: {test_worker._validate_header(valid_pdf, 0, 'pdf')}")
print(f"False PDF Check: {test_worker._validate_header(false_pdf, 0, 'pdf')}")
