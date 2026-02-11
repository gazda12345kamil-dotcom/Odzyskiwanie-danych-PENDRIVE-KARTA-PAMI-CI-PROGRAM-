
def test_carve_logic():
    # Mock signature definitions
    SIGNATURES = {
        "jpg": {
            "header": b"\xFF\xD8\xFF",
            "footer": b"\xFF\xD9",
            "ext": ".jpeg",
        },
        "pdf": {
            "header": b"%PDF",
            "footer": b"%%EOF",
            "ext": ".pdf",
        },
    }

    # Simulate the logic from worker.py _carve_file (simplified)
    # The crucial part is: footer_pos = raw.rfind(sig["footer"])

    def carve(data, sig):
        # We assume data starts at header (previous logic ensures this roughly, 
        # though real code does manual seek, but 'raw' is the buffer)
        # Real code: raw = raw_aligned[trim:] where trim aligns to header.
        
        # Logic from worker.py:
        footer_pos = data.rfind(sig["footer"])
        if footer_pos == -1:
            return None
        
        file_data = data[: footer_pos + len(sig["footer"])]
        return file_data

    # Test Case 1: Two JPGs concatenated
    jpg1 = b"\xFF\xD8\xFF" + b"A" * 10 + b"\xFF\xD9"
    jpg2 = b"\xFF\xD8\xFF" + b"B" * 10 + b"\xFF\xD9"
    
    # In real world, the buffer might contain both if they are close
    buffer_data = jpg1 + jpg2
    
    print(f"Buffer length: {len(buffer_data)}")
    print(f"JPG1 length: {len(jpg1)}")
    
    result = carve(buffer_data, SIGNATURES["jpg"])
    
    if result == jpg1:
        print("PASS: Extracted JPG1 correctly")
    elif result == jpg1 + jpg2:
        print("FAIL: Merged JPG1 and JPG2 (Old behavior confirmed)")
        print(f"Extracted length: {len(result)}")
    else:
        print(f"FAIL: Unexpected result length {len(result)}")
        
    # Test Case 2: PDF
    pdf1 = b"%PDF-1.4" + b"CONTENT1" + b"%%EOF"
    pdf2 = b"%PDF-1.4" + b"CONTENT2" + b"%%EOF"
    buffer_pdf = pdf1 + pdf2
    
    result_pdf = carve(buffer_pdf, SIGNATURES["pdf"])
    
    if result_pdf == pdf1:
        print("PASS: Extracted PDF1 correctly")
    elif result_pdf == pdf1 + pdf2:
        print("FAIL: Merged PDF1 and PDF2 (Old behavior confirmed)")
    else:
        print(f"FAIL: Unexpected PDF result length {len(result_pdf)}")

if __name__ == "__main__":
    test_carve_logic()
