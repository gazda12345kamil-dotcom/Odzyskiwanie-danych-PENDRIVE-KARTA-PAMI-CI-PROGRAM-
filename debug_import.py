import sys
print("1. Start")
try:
    from PyQt6.QtWidgets import QApplication
    print("2. PyQt6 imported")
    app = QApplication(sys.argv)
    print("3. QApplication created")
    
    print("4. Importing worker...")
    import worker
    print("5. Worker imported")
    
    print("6. Importing disk_utils...")
    import disk_utils
    print("7. disk_utils imported")
    
    print("8. Importing widgets.sector_map...")
    from widgets.sector_map import SectorMap
    print("9. SectorMap imported")
    
    print("10. Importing widgets.gallery...")
    from widgets.gallery import Gallery
    print("11. Gallery imported")
    
    print("12. Importing qfluentwidgets...")
    import qfluentwidgets
    print("13. qfluentwidgets imported")
    
    print("14. Importing gui_modern...")
    import gui_modern
    print("15. gui_modern imported")
    
    print("16. Instantiating ModernWindow...")
    w = gui_modern.ModernWindow()
    print("17. ModernWindow instantiated")

except Exception as e:
    print(f"CRASH: {e}")
    import traceback
    traceback.print_exc()
