
def test_validation():
    # Valid JPGs usually follow FF D8 FF with:
    # E0 (APP0/JFIF), E1 (APP1/Exif), DB (DQT), C0 (SOF), etc.
    # Common: FF D8 FF E0 ... or FF D8 FF E1 ...
    
    valid_jpg_jfiff = b"\xFF\xD8\xFF\xE0\x00\x10JFIF"
    valid_jpg_exif  = b"\xFF\xD8\xFF\xE1\x05\x00Exif"
    valid_jpg_other = b"\xFF\xD8\xFF\xDB\x00\x43" # DQT
    
    false_positive_jpg = b"\xFF\xD8\xFF\x00\x12\x34" # Random bytes
    false_positive_jpg2 = b"\xFF\xD8\xFF\xFF\xFF\xFF" # Padding?

    # Valid PDFs usually have %PDF-1.x
    valid_pdf = b"%PDF-1.4\n"
    valid_pdf_2 = b"%PDF-1.7\r\n"
    
    false_positive_pdf = b"%PDF_RandomText" # Matches header but invalid format
    
    def validate_jpg(data):
        # We assume data starts with FF D8 FF (checked by caller)
        # Check the 4th byte.
        if len(data) < 4: return False
        
        # JPEG markers are FF XX where XX is type.
        # After SOI (FF D8), we usually expect another marker starting with FF.
        # But wait, worker uses b"\xFF\xD8\xFF". 
        # So we already checked byte 0,1,2.
        # The next byte (byte 3) is the Marker Code.
        marker = data[3]
        
        # Valid markers after SOI: 
        # E0-EF (Application), DB (Quantization), C0-CF (SOF), C4 (DHT), DD (DRI)
        # Invalid/Unlikely: 00, FF (padding?), D9 (EOI - empty file?)
        
        # Simple check: Is it a valid marker byte?
        # Standard JPEG structure: SOI -> Marker
        # Marker is FF XX.
        # We already matched FF D8 FF. So data[2] is FF. data[3] is XX.
        
        # Allow E0-EF, DB, C0-CF, C4, DD
        # Allow FE (Comment)
        valid_markers = list(range(0xE0, 0xF0)) + [0xDB, 0xC4, 0xDD, 0xFE] + list(range(0xC0, 0xD0))
        
        if marker in valid_markers:
            return True
            
        return False

    def validate_pdf(data):
        # Starts with %PDF (checked by caller)
        # Expect -1.x
        if len(data) < 8: return False
        # Check standard signature format
        prefix = data[:8] # %PDF-1.x
        if prefix.startswith(b"%PDF-1."):
            return True
        return False

    print("--- JPG Validation ---")
    print(f"Valid JFIF: {validate_jpg(valid_jpg_jfiff)}")
    print(f"Valid Exif: {validate_jpg(valid_jpg_exif)}")
    print(f"Valid DQT:  {validate_jpg(valid_jpg_other)}")
    print(f"False Pos:  {validate_jpg(false_positive_jpg)}")
    print(f"False Pos2: {validate_jpg(false_positive_jpg2)}")
    
    print("\n--- PDF Validation ---")
    print(f"Valid PDF: {validate_pdf(valid_pdf)}")
    print(f"Valid PDF2: {validate_pdf(valid_pdf_2)}")
    print(f"False PDF: {validate_pdf(false_positive_pdf)}")

if __name__ == "__main__":
    test_validation()
