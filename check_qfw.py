import sys
import os

print(f"Executable: {sys.executable}")
try:
    import qfluentwidgets
    print(f"qfluentwidgets imported: {qfluentwidgets.__file__}")
    from qfluentwidgets import FluentWindow
    print("FluentWindow imported.")
except ImportError as e:
    print(f"ImportError: {e}")
except Exception as e:
    print(f"Exception: {e}")
