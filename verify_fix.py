
import sys
import os
import shutil
from unittest.mock import MagicMock

# 1. Mock PyQt6 modules BEFORE importing worker
sys.modules["PyQt6"] = MagicMock()
sys.modules["PyQt6.QtCore"] = MagicMock()

# Mock QThread and pyqtSignal specifically to avoid MRO issues if worker inherits
class MockQThread:
    def __init__(self, parent=None):
        pass

sys.modules["PyQt6.QtCore"].QThread = MockQThread
sys.modules["PyQt6.QtCore"].pyqtSignal = lambda *args: MagicMock()

# 2. Now import worker
try:
    import worker
except ImportError as e:
    print(f"ImportError: {e}")
    sys.exit(1)

# 3. Setup Test
output_dir = "verify_output"
if os.path.exists(output_dir):
    shutil.rmtree(output_dir)
os.makedirs(output_dir)

# Create dummy worker instance
# Valid drive path needed for init? It checks size.
# We can mock os.path.getsize? 
# Or just pass a dummy string and bypass run()
test_worker = worker.ScanWorker("dummy.bin", output_dir, 1024)

# Mock the signals on the instance (since we mocked the class definition, 
# but the instance attributes are created in __init__ via the mocked pyqtSignal)
# Actually, our mock pyqtSignal returns a MagicMock, so .emit() works fine.
test_worker.log_message = MagicMock()
test_worker.file_found = MagicMock()

# 4. Create Dummy Data
# [JPG1] [JPG2] [PDF1] [PDF2]
# Pad with enough data to pass min_size check (JPG: 4KB, PDF: 512B)
jpg1 = b"\xFF\xD8\xFF" + b"A" * 5000 + b"JPG1_CONTENT" + b"\xFF\xD9"
jpg2 = b"\xFF\xD8\xFF" + b"B" * 5000 + b"JPG2_CONTENT" + b"\xFF\xD9"
pdf1 = b"%PDF-1.4" + b"C" * 1000 + b"PDF1_CONTENT" + b"%%EOF"
pdf2 = b"%PDF-1.4" + b"D" * 1000 + b"PDF2_CONTENT" + b"%%EOF"

# Create a mock file handle
from io import BytesIO
buffer_data = jpg1 + jpg2 + pdf1 + pdf2
fh = BytesIO(buffer_data)

# 5. Run _carve_file tests

print("--- Testing JPG1 Carving ---")
# Offset 0 is where JPG1 starts
# It should carve ONLY JPG1 (len=15)
# worker.py: raw = raw_aligned[trim:] ...
# We need to simulate the file handle behavior if we call _carve_file directly.
# _carve_file does seek/read.
# usage: _carve_file(fh, start_offset, sig)

test_worker._carve_file(fh, 0, worker.SIGNATURES["jpg"])

# Check files
files = sorted(os.listdir(output_dir))
print(f"Files in output: {files}")

if not files:
    print("FAIL: No files extracted")
else:
    with open(os.path.join(output_dir, files[0]), "rb") as f:
        content = f.read()
    
    print(f"Extracted size: {len(content)}")
    if content == jpg1:
        print("PASS: JPG1 extracted correctly (not merged)")
    elif content == jpg1 + jpg2:
        print("FAIL: JPG1 merged with JPG2")
    else:
        print("FAIL: Unexpected content")

# Clean up for next test
for f in files:
    os.remove(os.path.join(output_dir, f))
test_worker._files_found = 0

print("\n--- Testing PDF1 Carving ---")
# PDF1 starts at len(jpg1) + len(jpg2) = 15 + 15 = 30
offset_pdf = len(jpg1) + len(jpg2)
test_worker._carve_file(fh, offset_pdf, worker.SIGNATURES["pdf"])

files = sorted(os.listdir(output_dir))
print(f"Files in output: {files}")

if not files:
    print("FAIL: No files extracted")
else:
    with open(os.path.join(output_dir, files[0]), "rb") as f:
        content = f.read()
    
    print(f"Extracted size: {len(content)}")
    if content == pdf1:
        print("PASS: PDF1 extracted correctly (not merged)")
    elif content == pdf1 + pdf2:
         print("FAIL: PDF1 merged with PDF2")
    else:
        print("FAIL: Unexpected content")

print("\n--- Testing Embedded Prevention (Mixed) ---")
# [JPG] [PDF]
# Should carve JPG and stop before PDF
mixed_data = jpg1 + pdf1
fh_mixed = BytesIO(mixed_data)
# Clear output
for f in files:
     if os.path.exists(os.path.join(output_dir, f)):
        os.remove(os.path.join(output_dir, f))
test_worker._files_found = 0

test_worker._carve_file(fh_mixed, 0, worker.SIGNATURES["jpg"])
files = sorted(os.listdir(output_dir))
if files:
    with open(os.path.join(output_dir, files[0]), "rb") as f:
            content = f.read()
    if content == jpg1:
        print("PASS: JPG extracted correctly before PDF")
    else:
        print(f"FAIL: Extracted {len(content)} bytes, expected {len(jpg1)}")
else:
    print("FAIL: No file extracted")

