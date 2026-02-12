from PyQt6.QtCore import Qt, QTimer, QSize, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QBrush, QPen
from PyQt6.QtWidgets import QWidget

class SectorMap(QWidget):
    """
    Visualizes disk sectors as a grid of blocks.
    - Gray: Unscanned
    - Blue: Scanning / Scanned
    - Green: File Found
    - Red: Error (optional)
    """

    def __init__(self, parent=None, total_blocks=500):
        super().__init__(parent)
        self.total_blocks = total_blocks
        self.blocks = [0] * total_blocks  # 0=Unscanned, 1=Scanned, 2=Found
        self.setMinimumHeight(120)
        self.setSizePolicy(
            self.sizePolicy().Policy.Expanding,
            self.sizePolicy().Policy.Fixed
        )
        
        # Colors
        self.color_unscanned = QColor(30, 30, 40, 100)
        self.color_scanned = QColor(0, 120, 215, 150)
        self.color_found = QColor(0, 200, 100, 200)
        self.color_border = QColor(255, 255, 255, 10)

    def reset_map(self):
        self.blocks = [0] * self.total_blocks
        self.update()

    def update_progress(self, ratio: float):
        """Mark blocks up to ratio (0.0 - 1.0) as scanned."""
        limit = int(ratio * self.total_blocks)
        changed = False
        for i in range(limit):
            if self.blocks[i] == 0:
                self.blocks[i] = 1
                changed = True
        if changed:
            self.update()

    def mark_found(self, percent_offset: float):
        """Mark a specific block as 'File Found' based on relative offset (0.0 - 1.0)."""
        idx = int(percent_offset * self.total_blocks)
        if 0 <= idx < self.total_blocks:
            self.blocks[idx] = 2
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False) # crisp blocks
        
        w = self.width()
        h = self.height()
        
        # Calculate block size
        # We want a grid. Let's aim for square-ish blocks.
        # columns = sqrt(total * aspect_ratio)
        cols = 50 
        rows = (self.total_blocks + cols - 1) // cols
        
        block_w = w / cols
        block_h = h / rows
        
        # Draw background
        # painter.fillRect(0, 0, w, h, QColor(10, 10, 15))
        
        for i in range(self.total_blocks):
            r = i // cols
            c = i % cols
            
            x = c * block_w
            y = r * block_h
            
            status = self.blocks[i]
            if status == 2:
                color = self.color_found
            elif status == 1:
                color = self.color_scanned
            else:
                color = self.color_unscanned
                
            painter.fillRect(int(x), int(y), int(block_w)-1, int(block_h)-1, color)
            
            # Optional: highlight current scanning block
            # if status == 1 and (i == limit-1): ...
