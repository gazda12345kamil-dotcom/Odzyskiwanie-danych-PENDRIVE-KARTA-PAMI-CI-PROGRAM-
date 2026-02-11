
import os
import sys
import struct

def analyze_jpg(filepath):
    print(f"\n--- Analyzing: {os.path.basename(filepath)} ---")
    size = os.path.getsize(filepath)
    print(f"Size: {size} bytes ({size/1024/1024:.2f} MB)")
    
    with open(filepath, "rb") as f:
        data = f.read()
        
    # 1. Check Header
    if data.startswith(b"\xFF\xD8"):
        print("PASS: Valid Start of Image (SOI)")
    else:
        print("FAIL: Invalid SOI")
        
    # 2. Check Footer
    if data.endswith(b"\xFF\xD9"):
        print("PASS: Valid End of Image (EOI)")
    else:
        print(f"FAIL: Invalid EOI (Ends with: {data[-2:].hex()})")

    # 3. Scan for Markers
    offset = 0
    markers = []
    
    # Simple limit to avoid spamming console
    while offset < len(data) - 1:
        if data[offset] == 0xFF:
            byte = data[offset+1]
            if byte == 0x00: # Stuffed FF, skip
                offset += 2
                continue
            elif byte == 0xFF: # Padding, skip
                offset += 1
                continue
            
            # Found a marker
            marker_name = f"FF {byte:02X}"
            
            # Identify common markers
            if byte == 0xD8: marker_name += " (SOI)"
            elif byte == 0xD9: marker_name += " (EOI)"
            elif 0xE0 <= byte <= 0xEF: marker_name += f" (APP{byte-0xE0})"
            elif byte == 0xDA: marker_name += " (SOS - Start of Scan)"
            elif byte == 0xDB: marker_name += " (DQT)"
            elif byte == 0xC4: marker_name += " (DHT)"
            elif 0xC0 <= byte <= 0xCF: marker_name += " (SOF)"
            
            markers.append((offset, marker_name))
            
            # If SOS, usually the entropy stream follows, so parsing markers stops until next FF
            if byte == 0xDA:
                print(f"[{offset:08X}] found SOS. Image stream follows...")
                # In a pure scan, we can't easily skip entropy data without parsing length.
                # But headers usually have length fields.
                # Let's just track if we see MULTIPLE SOIs or EOIs.
            
            offset += 2
        else:
            offset += 1
            
    # Report findings
    soi_count = sum(1 for m in markers if "SOI" in m[1])
    eoi_count = sum(1 for m in markers if "EOI" in m[1])
    
    print(f"Total Markers found: {len(markers)}")
    print(f"SOI Count: {soi_count} (Expected 1, maybe >1 if thumbnail)")
    print(f"EOI Count: {eoi_count} (Expected 1 at end)")
    
    # Print first 100 markers to debug structure
    print("First 20 Markers:")
    for m in markers[:20]:
        print(f"  @{m[0]:08X}: {m[1]}")
        
    print("Last 20 Markers:")
    for m in markers[-20:]:
        print(f"  @{m[0]:08X}: {m[1]}")
        
    # Heuristic:
    if soi_count > 1:
        print("WARN: Multiple Start-of-Images found. Embedded thumbnails or merged files?")
    if eoi_count > 1:
        print("WARN: Multiple End-of-Images found. Merged files?")
        
    # Check simple entropy (ratio of 0x00 bytes)
    # Compressed JPG data has low number of 0x00 (except stuck bits). 
    # Empty drive space or text has high structure.
    zero_count = data.count(b'\x00')
    zero_ratio = zero_count / len(data)
    print(f"Zero Byte Ratio: {zero_ratio:.2%}")
    if zero_ratio > 0.10:
        print("WARN: High zero-byte ratio. File might contain large blank gaps (fragmentation/junk).")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: py analyze_recovered.py <folder_path>")
        sys.exit(1)
        
    folder = sys.argv[1]
    files = [f for f in os.listdir(folder) if f.lower().endswith('.jpg') or f.lower().endswith('.jpeg')]
    
    # Analyze the persistent problematic ones recovered_0035 etc if they exist.
    # Or just analyze the largest 3 files.
    
    files_full = [os.path.join(folder, f) for f in files]
    files_full.sort(key=os.path.getsize, reverse=True)
    
    print(f"Found {len(files_full)} JPG files.")
    
    for f in files_full[:3]: # Analyze top 3 largest
        analyze_jpg(f)
