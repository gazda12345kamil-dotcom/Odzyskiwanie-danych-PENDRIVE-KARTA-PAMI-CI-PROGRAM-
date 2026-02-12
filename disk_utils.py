"""
disk_utils.py – Cross-Platform Physical Disk Detection
Supports Windows (WMI/WMIC), Linux (lsblk), and macOS (diskutil).
"""

import sys
import platform
import subprocess
import json

def _format_size(size_bytes: int) -> str:
    """Convert bytes to human-readable size string."""
    if size_bytes <= 0:
        return "Unknown"
    units = ["B", "KB", "MB", "GB", "TB"]
    idx = 0
    size = float(size_bytes)
    while size >= 1024 and idx < len(units) - 1:
        size /= 1024
        idx += 1
    return f"{size:.1f} {units[idx]}"

def _get_drives_windows() -> list[dict]:
    """Detect physical drives on Windows using WMI or WMIC."""
    drives = []
    
    # Attempt 1: WMI via COM (Requires pywin32/wmi)
    try:
        import wmi # type: ignore
        c = wmi.WMI()
        for disk in c.Win32_DiskDrive():
            size = int(disk.Size) if disk.Size else 0
            model = disk.Model or "Unknown"
            device_id = disk.DeviceID
            display_name = f"{device_id}  —  {model}  ({_format_size(size)})"
            drives.append({
                "device_id": device_id,
                "model": model,
                "size": size,
                "display_name": display_name,
            })
        if drives:
            return drives
    except ImportError:
        pass # WMI module not installed
    except Exception:
        pass # WMI failed

    # Attempt 2: WMIC
    try:
        result = subprocess.run(
            ["wmic", "diskdrive", "get", "DeviceID,Model,Size", "/format:csv"],
            capture_output=True, text=True, timeout=10,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
        )
        for line in result.stdout.strip().splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 4 and parts[1].startswith("\\\\.\\"):
                device_id = parts[1]
                model = parts[2] or "Unknown"
                try:
                    size = int(parts[3])
                except (ValueError, IndexError):
                    size = 0
                display_name = f"{device_id}  —  {model}  ({_format_size(size)})"
                drives.append({
                    "device_id": device_id,
                    "model": model,
                    "size": size,
                    "display_name": display_name,
                })
    except Exception:
        pass
        
    return drives

def _get_drives_linux() -> list[dict]:
    """Detect physical drives on Linux using lsblk."""
    drives = []
    try:
        # lsblk -d -o NAME,MODEL,SIZE,TYPE -b -J
        result = subprocess.run(
            ["lsblk", "-d", "-o", "NAME,MODEL,SIZE,TYPE", "-b", "-J"],
            capture_output=True, text=True
        )
        data = json.loads(result.stdout)
        for device in data.get("blockdevices", []):
            if device.get("type") == "disk":
                name = device.get("name")
                path = f"/dev/{name}"
                model = device.get("model", "Unknown")
                try:
                    size = int(device.get("size", 0))
                except:
                    size = 0
                
                display_name = f"{path}  —  {model}  ({_format_size(size)})"
                drives.append({
                    "device_id": path,
                    "model": model,
                    "size": size,
                    "display_name": display_name,
                })
    except Exception:
        pass
    return drives

def _get_drives_macos() -> list[dict]:
    """Detect physical drives on macOS using diskutil."""
    drives = []
    try:
        result = subprocess.run(
            ["diskutil", "list", "-plist"],
            capture_output=True, text=True
        )
        # Parsing plist is complex without generic lib, 
        # but Python has plistlib.
        import plistlib
        if isinstance(result.stdout, str):
            plist_data = result.stdout.encode('utf-8')
        else:
            plist_data = result.stdout
            
        data = plistlib.loads(plist_data)
        
        for disk in data.get("AllDisksAndPartitions", []):
            # Identifying physical disks usually involves checking Content or Partitions
            # Simple approach: list /dev/diskX
            path = f"/dev/{disk.get('DeviceIdentifier')}"
            size = disk.get("Size", 0)
            # Model info is harder to get via diskutil list
            # diskutil info /dev/diskX gives more detail
            
            # For header simplicity, we might just list them
            display_name = f"{path} ({_format_size(size)})"
            
            drives.append({
                "device_id": path,
                "model": "Unknown (macOS)", 
                "size": size,
                "display_name": display_name,
            })
    except Exception:
        pass
    return drives

def get_physical_drives() -> list[dict]:
    """
    Detect physical drives independently of the OS.
    """
    system = platform.system()
    
    if system == "Windows":
        return _get_drives_windows()
    elif system == "Linux":
        return _get_drives_linux()
    elif system == "Darwin":
        return _get_drives_macos()
    else:
        return []
