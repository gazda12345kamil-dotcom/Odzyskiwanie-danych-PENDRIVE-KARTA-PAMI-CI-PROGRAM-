import sys
print("1. Start")
try:
    print("2. Importing qfluentwidgets (before App)...")
    import qfluentwidgets
    from qfluentwidgets import FluentWindow
    print("3. qfluentwidgets imported")

    from PyQt6.QtWidgets import QApplication
    print("4. PyQt6 imported")
    app = QApplication(sys.argv)
    print("5. QApplication created")
    
    print("6. Importing gui_modern...")
    import gui_modern
    print("7. gui_modern imported")
    
    print("8. Instantiating ModernWindow...")
    w = gui_modern.ModernWindow()
    print("9. ModernWindow instantiated")

except Exception as e:
    print(f"CRASH: {e}")
    import traceback
    traceback.print_exc()
