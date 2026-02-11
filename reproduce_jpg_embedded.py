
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
output_dir = "reproduce_jpg_output"
if os.path.exists(output_dir):
    shutil.rmtree(output_dir)
os.makedirs(output_dir)

test_worker = worker.ScanWorker("dummy.bin", output_dir, 1024)
test_worker.log_message = MagicMock()
# Handle unicode in logs
test_worker.log_message.emit = lambda x: print(f"[WORKER] {x.encode('ascii', 'replace').decode()}")
test_worker.file_found = MagicMock()

# 4. Create Test Data

# Structure: [JPG Main Start] ... [Thumb Start] ... [Thumb End] ... [Main SOS] ... [Main End]
# The current logic might see [Thumb Start] as "Next File" and abort reading Main.
# Then it might read [Thumb Start]...[Main End] as a corrupt file.

# A valid JPG Header (Standard)
jpg_header = b"\xFF\xD8\xFF\xE0" 

# Embedded Thumbnail (Valid JPG too)
thumb_header = b"\xFF\xD8\xFF\xE0" 
thumb_footer = b"\xFF\xD9"
thumb_data = thumb_header + b"ThumbnailData" * 10 + thumb_footer

# Main File Content
main_sos = b"\xFF\xDA"  # Start of Scan (Must exist!)
main_footer = b"\xFF\xD9"

# Construct the file
# Note: No FF D9 (Footer) between jpg_header and thumb_header!
main_jpg = (
    jpg_header + 
    b"Metadata" * 10 + 
    thumb_data + 
    b"MoreMetadata" * 10 + 
    main_sos + 
    b"HighResImageData" * 500 + 
    main_footer
)

buffer_data = main_jpg
fh = BytesIO(buffer_data)

print(f"Main JPG Size: {len(main_jpg)}")

# 5. Run Scan
print("--- Running Scan on Embedded JPG ---")
test_worker._scan_data(buffer_data, fh, 0)

# 6. Check Results
files = sorted(os.listdir(output_dir))
print(f"Files found: {files}")

found_full_jpg = False
found_broken_jpg = False

for f in files:
    path = os.path.join(output_dir, f)
    size = os.path.getsize(path)
    print(f" - {f}: {size} bytes")
    
    if size == len(main_jpg):
        found_full_jpg = True
    elif size > len(main_jpg):
        # Merged?
        pass
    else:
        # Broken/Partial
        found_broken_jpg = True

if found_full_jpg:
    print("PASS: Main JPG recovered completely.")
else:
    print("FAIL: Main JPG NOT recovered completely. Likely cut off at thumbnail.")

if found_broken_jpg:
    print("WARN: Found partial files (thumbnails?).")
