
import os
import shutil
from worker import ScanWorker, SIGNATURES
from PyQt6.QtCore import QObject

# Mock signals
class MockWorker(ScanWorker):
    def __init__(self, drive_path, output_dir, drive_size):
        # Bypass QThread init for simple testing if possible, or just init it
        super().__init__(drive_path, output_dir, drive_size)
    
    # Override emit to just print
    def log(self, msg):
        print(f"[LOG] {msg}")

# Create dummy JPGs
jpg1 = b"\xFF\xD8\xFF" + b"A" * 5000 + b"\xFF\xD9"
jpg2 = b"\xFF\xD8\xFF" + b"B" * 5000 + b"\xFF\xD9"

# Create dummy PDFs
pdf1 = b"%PDF-1.4" + b"C" * 1000 + b"%%EOF"
pdf2 = b"%PDF-1.4" + b"D" * 1000 + b"%%EOF"

# Create a dummy disk
# Layout: [Junk] [JPG1] [JPG2] [Junk] [PDF1] [PDF2] [Junk]
dummy_disk = (
    b"JUNK" * 100 +
    jpg1 +
    jpg2 +
    b"JUNK" * 100 +
    pdf1 +
    pdf2 +
    b"JUNK" * 100
)

# Write dummy disk
with open("dummy_disk.bin", "wb") as f:
    f.write(dummy_disk)

output_dir = "test_output"
if os.path.exists(output_dir):
    shutil.rmtree(output_dir)
os.makedirs(output_dir)

print(f"JPG1 length: {len(jpg1)}")
print(f"JPG2 length: {len(jpg2)}")
print(f"PDF1 length: {len(pdf1)}")
print(f"PDF2 length: {len(pdf2)}")
print(f"Total disk size: {len(dummy_disk)}")

# Run worker logic
# We can't easily run the full thread loop without an event loop, 
# so we will manually invoke the scanning methods if possible, 
# or just instantiate and run run() but we need to mock qt signals.

# Actually, let's just use the _scan_data method logic directly to test the extraction.
# The class requires QThread, which needs QApplication. 
# Let's extract the _carve_file logic or subclass to mock signals.

class TestWorker(ScanWorker):
    def __init__(self, drive_path, output_dir):
        # We don't call super().__init__ to avoid QThread stuff requiring QApp
        self.drive_path = drive_path
        self.output_dir = output_dir
        self.drive_size = os.path.getsize(drive_path)
        self._files_found = 0
        self.chunk_size = 65536 # Small chunk
    
    # Mock signals
    class SignalMock:
        def emit(self, *args):
            pass # print(f"Signal: {args}")

    log_message = SignalMock()
    file_found = SignalMock()
    scan_error = SignalMock()
    progress = SignalMock()
    stats_update = SignalMock()
    scan_finished = SignalMock()

worker = TestWorker("dummy_disk.bin", output_dir)

# Manually run the loop logic (simplified)
with open("dummy_disk.bin", "rb") as fh:
    data = fh.read() # Read all for this small test
    # worker._scan_data(data, fh, 0) 
    # Wait, _scan_data calls _carve_file which reads from fh.
    # So we need to call _scan_data with a buffer, but _carve_file will seek fh.
    
    worker._scan_data(data, fh, 0)

# Check results
 recovered_files = sorted(os.listdir(output_dir))
 print("Recovered files:", recovered_files)

for fname in recovered_files:
    path = os.path.join(output_dir, fname)
    with open(path, "rb") as f:
        content = f.read()
    print(f"File {fname} size: {len(content)}")
    if content == jpg1:
        print(f"  -> Matches JPG1")
    elif content == jpg2:
        print(f"  -> Matches JPG2")
    elif content == jpg1 + jpg2:
        print(f"  -> Merged JPG1+JPG2 (BUG)")
    elif content == pdf1:
        print(f"  -> Matches PDF1")
    elif content == pdf2:
         print(f"  -> Matches PDF2")
    elif content == pdf1 + pdf2:
        print(f"  -> Merged PDF1+PDF2 (BUG)")
    else:
        print(f"  -> Unknown content (size {len(content)})")
        # Check start/end
        if content.startswith(b"\xFF\xD8\xFF"):
            print("     Starts with JPG header")
        if content.endswith(b"\xFF\xD9"):
            print("     Ends with JPG footer")
