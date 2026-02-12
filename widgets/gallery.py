import os
from PyQt6.QtCore import Qt, QSize, pyqtSignal, QThread
from PyQt6.QtGui import QIcon, QPixmap, QAction
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QListWidget, QListWidgetItem, 
    QLabel, QMenu
)
# from qfluentwidgets import ImageLabel, Flyout, FlyoutAnimationType
# standard fallback

class Gallery(QWidget):
    """
    Displays recovered images in a grid.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.list_widget = QListWidget()
        self.list_widget.setViewMode(QListWidget.ViewMode.IconMode)
        self.list_widget.setIconSize(QSize(120, 120))
        self.list_widget.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.list_widget.setSpacing(10)
        self.list_widget.setStyleSheet("""
            QListWidget {
                background-color: transparent;
                border: none;
                outline: none;
            }
            QListWidget::item {
                background-color: rgba(255, 255, 255, 0.05);
                border-radius: 8px;
                padding: 5px;
                color: #ddd;
            }
            QListWidget::item:selected {
                background-color: rgba(0, 120, 215, 0.3);
                border: 1px solid rgba(0, 120, 215, 0.5);
            }
            QListWidget::item:hover {
                background-color: rgba(255, 255, 255, 0.1);
            }
        """)
        
        layout.addWidget(self.list_widget)
        
        # Double click to open
        self.list_widget.itemDoubleClicked.connect(self._open_item)

    def add_image(self, path: str):
        """Add an image to the gallery."""
        if not os.path.exists(path):
            return
            
        # Check extension
        ext = os.path.splitext(path)[1].lower()
        if ext not in [".jpg", ".jpeg", ".png", ".webp", ".bmp"]:
            return

        # Create item
        item = QListWidgetItem()
        name = os.path.basename(path)
        item.setText(name)
        item.setData(Qt.ItemDataRole.UserRole, path)
        
        # Load icon (async ideally, but for now specific size)
        # Using a default icon first to be fast?
        # Or just load qicon directly.
        icon = QIcon(path) 
        item.setIcon(icon)
        
        self.list_widget.insertItem(0, item) # Add to top

    def _open_item(self, item):
        path = item.data(Qt.ItemDataRole.UserRole)
        if path and os.path.exists(path):
            os.startfile(path)
