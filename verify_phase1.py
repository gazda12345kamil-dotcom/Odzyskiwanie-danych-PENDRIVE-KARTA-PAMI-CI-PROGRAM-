import os
import shutil
import struct
import sys
# Ensure current dir is in path
sys.path.append(os.getcwd())

# from PyQt6.QtCore import QCoreApplication
# app = QCoreApplication(sys.argv)

from worker import ScanWorker

def create_dummy_data():
    print("Creating dummy data...")
    try:
        data = b"JUNK" * 100
        
        # 2. WebP File
        # RIFF (4) + Size (4) + WEBP (4) + VP8 (4) + ...
        webp_content = b"VP8 " + b"\x00"*10 
        riff_size = 4 + len(webp_content)
        webp_file = b"RIFF" + struct.pack("<I", riff_size) + b"WEBP" + webp_content
        
        data += webp_file
        data += b"JUNK" * 50
        
        # 3. ZIP File
        zip_header = b"\x50\x4B\x03\x04"
        zip_content = b"word/document.xml" + b"\x00"*20
        zip_footer = b"\x50\x4B\x05\x06" + b"\x00"*16 + b"\x00\x00" 
        zip_file = zip_header + zip_content + zip_footer
        
        data += zip_file
        data += b"JUNK" * 100
        
        with open("test_phase1.img", "wb") as f:
            f.write(data)
            
        print(f"Dummy data created. Size: {len(data)} bytes.")
        return len(webp_file), len(zip_file)
    except Exception as e:
        print(f"Error creating dummy data: {e}")
        return 0, 0

def test_recovery():
    print("Starting test_recovery...")
    webp_len, zip_len = create_dummy_data()
    if webp_len == 0:
        return

    output_dir = "verify_phase1_output"
    if os.path.exists(output_dir):
        try:
            shutil.rmtree(output_dir)
        except Exception as e:
            print(f"Warning: Could not clear output dir: {e}")
            
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    print("Instantiating ScanWorker...")
    try:
        worker = ScanWorker("test_phase1.img", output_dir, 0)
    except Exception as e:
        print(f"Error instantiating worker: {e}")
        return
    
    found_files = []
    
    # Connect signals
    worker.file_found.connect(lambda p: found_files.append(p))
    worker.log_message.connect(lambda m: print(f"WORKER: {m}"))
    worker.scan_error.connect(lambda e: print(f"ERROR: {e}"))
    worker.scan_finished.connect(lambda: print("FINISHED"))
    
    print("Running worker.run()...")
    try:
        worker.run()
    except Exception as e:
        print(f"Exception during worker.run(): {e}")
        import traceback
        traceback.print_exc()
    
    print(f"Found files: {found_files}")
    
    # Verification
    success = True
    
    # WebP check
    webp_files = [f for f in found_files if f.endswith(".webp")]
    if not webp_files:
        print("❌ No WebP files found!")
        success = False
    else:
        for f in webp_files:
            if os.path.getsize(f) == webp_len:
                print(f"✅ WebP matched size {webp_len}")
            else:
                print(f"❌ WebP size mismatch: {os.path.getsize(f)} != {webp_len}")
                success = False

    # ZIP check (DOCX/XLSX detection)
    docx_files = [f for f in found_files if f.endswith(".docx") or f.endswith(".zip")]
    if not docx_files:
        print("❌ No DOCX/ZIP files found!")
        success = False
    else:
        for f in docx_files:
            sz = os.path.getsize(f)
            if sz == zip_len:
                print(f"✅ DOCX/ZIP matched size {zip_len} (Ext: {os.path.splitext(f)[1]})")
            else:
                print(f"❌ DOCX/ZIP size mismatch: {sz} != {zip_len}")
                success = False
                
    if success:
        print("TEST PASSED")
    else:
        print("TEST FAILED")

if __name__ == "__main__":
    try:
        test_recovery()
    except Exception as e:
        print(f"Top level error: {e}")
