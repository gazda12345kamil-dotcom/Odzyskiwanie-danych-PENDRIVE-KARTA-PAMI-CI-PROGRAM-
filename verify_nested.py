
import sys
import os
import shutil
from unittest.mock import MagicMock
from io import BytesIO

# 1. Mock PyQt6 modules BEFORE importing worker
sys.modules["PyQt6"] = MagicMock()
sys.modules["PyQt6.QtCore"] = MagicMock()
class MockQThread:
    def __init__(self, parent=None): pass
sys.modules["PyQt6.QtCore"].QThread = MockQThread
sys.modules["PyQt6.QtCore"].pyqtSignal = lambda *args: MagicMock()

# 2. Import worker
try:
    import worker
except ImportError as e:
    print(f"ImportError: {e}")
    sys.exit(1)

# 3. Setup Test
output_dir = "verify_nested_output"
if os.path.exists(output_dir):
    shutil.rmtree(output_dir)
os.makedirs(output_dir)

test_worker = worker.ScanWorker("dummy.bin", output_dir, 1024)
test_worker.log_message = MagicMock()
test_worker.log_message.emit = lambda x: print(f"[WORKER] {x.encode('ascii', 'replace').decode()}")
test_worker.file_found = MagicMock()

# 4. Create Test Data

# CASE A: PDF containing a JPG (embedded)
# Expected: Should recover the FULL PDF, ignoring the internal JPG header.
# Structure: [PDF Header] ... [JPG Header] ... [JPG Footer] ... [PDF Footer]
pdf_header = b"%PDF-1.4"
pdf_content_pre = b"ContentPre" * 100
jpg_embedded_header = b"\xFF\xD8\xFF\xE0" # Valid JPG header
jpg_embedded_content = b"EmbeddedImage" * 100
jpg_embedded_footer = b"\xFF\xD9"
pdf_content_post = b"ContentPost" * 100
pdf_footer = b"%%EOF"

# Pad data to hit min sizes
pdf_full = (
    pdf_header + 
    pdf_content_pre + 
    jpg_embedded_header + 
    jpg_embedded_content + 
    jpg_embedded_footer + 
    pdf_content_post + 
    pdf_footer
)

# CASE B: Valid JPG (Has SOS)
# Structure: [Header] [Marker] ... [DQT] ... [SOS] ... [Footer]
# Must be > 4096 bytes
valid_jpg = b"\xFF\xD8\xFF\xE0" + b"Header" + b"\xFF\xDA" + b"ScanData"*600 + b"\xFF\xD9"

# CASE C: Invalid JPG (No SOS - effectively junk/thumbnails or just header fragments)
invalid_jpg = b"\xFF\xD8\xFF\xE0" + b"HeaderOnly" * 500 + b"\xFF\xD9" # Missing FF DA

buffer_data = pdf_full + b"JUNK" + valid_jpg + b"JUNK" + invalid_jpg
fh = BytesIO(buffer_data)

print(f"Total buffer size: {len(buffer_data)}")
print(f"PDF Size: {len(pdf_full)}")
print(f"Valid JPG Size: {len(valid_jpg)}")
print(f"Invalid JPG Size: {len(invalid_jpg)}")

# 5. Run Scan
print("--- Running Nested & Strict Scan ---")
test_worker._scan_data(buffer_data, fh, 0)

# 6. Check Results
files = sorted(os.listdir(output_dir))
print(f"Files found: {files}")

# Map found files to sizes for identification
found_sizes = []
for f in files:
    path = os.path.join(output_dir, f)
    size = os.path.getsize(path)
    found_sizes.append(size)
    print(f" - {f}: {size} bytes")

# EXPECTATIONS:
# 1. One PDF (size = len(pdf_full))
# 2. One JPG (size = len(valid_jpg))
# 3. The Invalid JPG should be missing.

pass_pdf = False
pass_jpg = False
pass_invalid_rejection = True

if len(pdf_full) in found_sizes:
    print("PASS: Full PDF recovered (Embedded JPG check worked)")
    pass_pdf = True
else:
    print("FAIL: Full PDF not found. Likely cut off at embedded JPG.")

if len(valid_jpg) in found_sizes:
    print("PASS: Valid JPG recovered (SOS check worked)")
    pass_jpg = True
else:
    print("FAIL: Valid JPG not found.")

if len(invalid_jpg) in found_sizes:
    print("FAIL: Invalid JPG (No SOS) was recovered but should have been skipped.")
    pass_invalid_rejection = False
else:
    print("PASS: Invalid JPG rejected correctly.")

if pass_pdf and pass_jpg and pass_invalid_rejection:
    print("ALL TESTS PASSED")
else:
    print("TESTS FAILED")
