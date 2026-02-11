"""
disk_utils.py – Windows Physical Disk Detection
Uses WMI to enumerate physical drives safely.
"""

import subprocess
import re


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


def get_physical_drives() -> list[dict]:
    """
    Detect physical drives on a Windows system.

    Returns a list of dicts with keys:
        - device_id:    e.g. '\\\\.\\PhysicalDrive1'
        - model:        e.g. 'Kingston DataTraveler 3.0'
        - size:         size in bytes (int)
        - display_name: human-readable label for GUI combo box

    Falls back to WMIC parsing if WMI COM fails.
    """
    drives = []

    # --- Attempt 1: WMI via COM ---
    try:
        import wmi  # type: ignore
        c = wmi.WMI()
        for disk in c.Win32_DiskDrive():
            size = int(disk.Size) if disk.Size else 0
            model = disk.Model or "Unknown"
            device_id = disk.DeviceID  # e.g. \\.\PHYSICALDRIVE1
            display_name = f"{device_id}  —  {model}  ({_format_size(size)})"
            drives.append({
                "device_id": device_id,
                "model": model,
                "size": size,
                "display_name": display_name,
            })
        if drives:
            return drives
    except Exception:
        pass  # Fall through to WMIC fallback

    # --- Attempt 2: WMIC command-line fallback ---
    try:
        result = subprocess.run(
            ["wmic", "diskdrive", "get", "DeviceID,Model,Size", "/format:csv"],
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=subprocess.CREATE_NO_WINDOW,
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
