
import os
import sys
from PyQt6.QtCore import Qt, QSize, QTimer
from PyQt6.QtGui import QIcon, QColor, QAction, QFont
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
    QPushButton, QLabel, QStackedWidget, QListWidget, QListWidgetItem,
    QPushButton, QLabel, QStackedWidget, QListWidget, QListWidgetItem,
    QFrame, QLineEdit, QComboBox, QProgressBar, QMessageBox, QTextEdit
)

# Local imports
from worker import ScanWorker
from disk_utils import get_physical_drives
from widgets.sector_map import SectorMap
from widgets.gallery import Gallery

# -----------------------------------------------------------------------------
# Styles & Custom Widgets
# -----------------------------------------------------------------------------

STYLESHEET_MODERN = """
QMainWindow {
    background-color: #202020;
    color: #ffffff;
}
QWidget {
    font-family: 'Segoe UI', sans-serif;
    font-size: 14px;
    color: #eeeeee;
}
QListWidget#navBar {
    background-color: #2b2b2b;
    border: none;
    outline: none;
    min-width: 200px;
}
QListWidget#navBar::item {
    padding: 12px 16px;
    margin: 4px 8px;
    border-radius: 6px;
    color: #cccccc;
}
QListWidget#navBar::item:hover {
    background-color: #3a3a3a;
    color: white;
}
QListWidget#navBar::item:selected {
    background-color: #0078d4;
    color: white;
}

/* Cards */
QFrame#card {
    background-color: #2b2b2b;
    border: 1px solid #3a3a3a;
    border-radius: 8px;
}

/* Buttons */
QPushButton {
    background-color: #3a3a3a;
    border: 1px solid #4a4a4a;
    border-radius: 6px;
    padding: 6px 16px;
    min-height: 24px;
}
QPushButton:hover {
    background-color: #4a4a4a;
    border-color: #5a5a5a;
}
QPushButton:pressed {
    background-color: #2a2a2a;
}
QPushButton#primaryBtn {
    background-color: #0078d4;
    border: 1px solid #0078d4;
    color: white;
    font-weight: bold;
}
QPushButton#primaryBtn:hover {
    background-color: #1084e0;
}
QPushButton#primaryBtn:pressed {
    background-color: #006cc1;
}

/* Inputs */
QLineEdit, QComboBox {
    background-color: #202020;
    border: 1px solid #4a4a4a;
    border-radius: 6px;
    padding: 6px;
    color: white;
}
QLineEdit:focus, QComboBox:focus {
    border-color: #0078d4;
}
"""

class ModernWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Phoenix DataRescue v2")
        self.resize(1000, 700)
        self.setStyleSheet(STYLESHEET_MODERN)
        
        # Main Layout: Sidebar + Content
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Sidebar
        self.nav_list = QListWidget()
        self.nav_list.setObjectName("navBar")
        self.nav_list.addItem("  Dashboard")
        self.nav_list.addItem("  Galeria")
        self.nav_list.addItem("  Logi")
        self.nav_list.currentRowChanged.connect(self._on_nav_changed)
        
        # Content Area
        self.stack = QStackedWidget()
        
        # 1. Dashboard Page
        self.page_dashboard = self._create_dashboard()
        self.stack.addWidget(self.page_dashboard)
        
        # 2. Gallery Page
        self.gallery = Gallery()
        self.stack.addWidget(self.gallery)
        
        # 3. Log Page
        self.page_log = self._create_log_page()
        self.stack.addWidget(self.page_log)
        
        main_layout.addWidget(self.nav_list)
        main_layout.addWidget(self.stack, 1) # stretch
        
        self.nav_list.setCurrentRow(0)
        
        self.worker = None
        self._drives = []
        self._scan_start_time = 0.0
        self._files_found_count = 0  # Store explicitly
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._update_time)
        
        self._refresh_drives()

    def _create_log_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setStyleSheet("background-color: #1e1e1e; color: #d4d4d4; font-family: Consolas, monospace; border: none;")
        layout.addWidget(self.log_view)
        return page

    def _create_dashboard(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(20)
        
        # Header
        title = QLabel("Skaner Dysku")
        title.setStyleSheet("font-size: 24px; font-weight: bold; color: #ffffff;")
        layout.addWidget(title)
        
        # Config Card
        card = QFrame()
        card.setObjectName("card")
        c_layout = QVBoxLayout(card)
        c_layout.setSpacing(16)
        
        # Row 1: Drive Select
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Dysk fizyczny:"))
        self.drive_combo = QComboBox()
        self.drive_combo.setSizePolicy(self.drive_combo.sizePolicy().Policy.Expanding, self.drive_combo.sizePolicy().Policy.Fixed)
        row1.addWidget(self.drive_combo)
        
        btn_refresh = QPushButton("Odśwież")
        btn_refresh.clicked.connect(self._refresh_drives)
        row1.addWidget(btn_refresh)
        c_layout.addLayout(row1)
        
        # Row 2: Output
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("Folder zapisu:"))
        self.output_edit = QLineEdit()
        self.output_edit.setPlaceholderText("Wybierz folder...")
        self.output_edit.setReadOnly(True)
        row2.addWidget(self.output_edit)
        
        btn_browse = QPushButton("Wybierz")
        btn_browse.clicked.connect(self._browse_output)
        row2.addWidget(btn_browse)
        c_layout.addLayout(row2)
        
        # Row 3: Start Button
        self.start_btn = QPushButton("Rozpocznij Skanowanie")
        self.start_btn.setObjectName("primaryBtn")
        self.start_btn.setMinimumHeight(40)
        self.start_btn.clicked.connect(self._toggle_scan)
        c_layout.addWidget(self.start_btn)
        
        layout.addWidget(card)
        
        # Sector Map
        layout.addWidget(QLabel("Mapa Sektorów:"))
        self.sector_map = SectorMap(self, total_blocks=1000)
        layout.addWidget(self.sector_map)
        
        # Progress
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setStyleSheet("QProgressBar { min-height: 8px; border-radius: 4px; background: #2b2b2b; } QProgressBar::chunk { background: #0078d4; border-radius: 4px; }")
        layout.addWidget(self.progress_bar)
        
        self.stats_label = QLabel("Gotowy.")
        layout.addWidget(self.stats_label)
        
        layout.addStretch(1)
        return page

    def _on_nav_changed(self, index):
        self.stack.setCurrentIndex(index)

    def _refresh_drives(self):
        self.drive_combo.clear()
        self._drives = get_physical_drives()
        for d in self._drives:
            self.drive_combo.addItem(d["display_name"])
            
    def _browse_output(self):
        from PyQt6.QtWidgets import QFileDialog
        folder = QFileDialog.getExistingDirectory(self, "Wybierz folder")
        if folder:
            self.output_edit.setText(folder)

    def _toggle_scan(self):
        if self.worker and self.worker.isRunning():
            self.worker.request_stop()
            self.start_btn.setText("Zatrzymywanie...")
            self.start_btn.setEnabled(False)
        else:
            self._start_scan()

    def _start_scan(self):
        idx = self.drive_combo.currentIndex()
        if idx < 0: return # TODO: Alert
        
        output = self.output_edit.text()
        if not output: return # TODO: Alert
        
        drive = self._drives[idx]
        
        self.sector_map.reset_map()
        self.start_btn.setText("Zatrzymaj Skanowanie")
        self.drive_combo.setEnabled(False)
        
        self.worker = ScanWorker(drive["device_id"], output, drive["size"])
        self.worker.progress.connect(self._on_progress)
        self.worker.file_found.connect(self._on_file_found)
        self.worker.found_offset.connect(self._on_found_offset)
        self.worker.stats_update.connect(self._on_stats)
        self.worker.log_message.connect(self._on_log)
        self.worker.scan_error.connect(self._on_error)
        self.worker.scan_finished.connect(self._on_finished)
        self.worker.start()
        
        self._scan_start_time = 0 
        self._files_found_count = 0
        import time
        self._scan_start_time = time.time()
        self._timer.start()

    def _update_time(self):
        if self.worker and self.worker.isRunning():
            import time
            elapsed = int(time.time() - self._scan_start_time)
            # Use stored count
            self.stats_label.setText(f"Znaleziono: {self._files_found_count} | Czas: {elapsed}s")

    def _on_progress(self, val):
        self.progress_bar.setValue(val)
        # Sector map is now updated via _on_stats for better resolution

    def _on_found_offset(self, offset):
        if self.worker.drive_size > 0:
            ratio = offset / self.worker.drive_size
            self.sector_map.mark_found(ratio)

    def _on_file_found(self, path):
        self.gallery.add_image(path)

    def _on_stats(self, files, elapsed, bytes_read):
        self._files_found_count = files
        import time
        gui_elapsed = int(time.time() - self._scan_start_time)
        self.stats_label.setText(f"Znaleziono: {files} | Czas: {gui_elapsed}s")
        
        # Smooth sector map update
        if self.worker and self.worker.drive_size > 0:
            ratio = bytes_read / self.worker.drive_size
            self.sector_map.update_progress(ratio)

    def _on_log(self, msg):
        self.log_view.append(msg)
        
    def _on_error(self, msg):
        self._timer.stop()
        QMessageBox.critical(self, "Błąd", msg)
        self._on_finished()

    def _on_finished(self):
        self.start_btn.setText("Rozpocznij Skanowanie")
        self.start_btn.setEnabled(True)
        self.drive_combo.setEnabled(True)
        QMessageBox.information(self, "Koniec", "Skanowanie zakończone.")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = ModernWindow()
    w.show()
    sys.exit(app.exec())
