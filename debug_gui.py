import sys
import traceback

try:
    print("Attempting to import gui_modern...")
    import gui_modern
    print("Import successful.")
    
    from PyQt6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    
    print("Creating ModernWindow...")
    window = gui_modern.ModernWindow()
    print("ModernWindow created successfully.")
    
    print("Checking for log_view...")
    if hasattr(window, 'log_view'):
        print("Log view exists.")
    else:
        print("FAIL: Log view missing.")

    # window.show()
    # sys.exit(app.exec())
    print("Test successful (without event loop).")

except Exception:
    traceback.print_exc()
except SystemExit:
    pass
