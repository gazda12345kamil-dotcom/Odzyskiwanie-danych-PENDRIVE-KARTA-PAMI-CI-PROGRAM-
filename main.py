"""
Phoenix DataRescue – Entry Point
Run: python main.py
Requires Administrator privileges to read physical drives.
"""

import sys

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

from gui_modern import ModernWindow


def main():
    # High-DPI scaling (default in Qt6, but let's be explicit)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")  # Consistent cross-platform look

    window = ModernWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
