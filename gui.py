"""
gui.py – Phoenix DataRescue – Modern GUI
Premium dark-themed PyQt6 interface with glassmorphism, animations, and real-time scanning.
"""

import os
import datetime

from PyQt6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, QSize
from PyQt6.QtGui import (
    QFont, QColor, QIcon, QLinearGradient, QPainter, QPaintEvent,
    QPalette, QBrush, QPen,
)
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QComboBox, QPushButton, QLineEdit, QTextEdit,
    QProgressBar, QFileDialog, QMessageBox, QFrame,
    QSizePolicy, QGraphicsDropShadowEffect, QApplication,
    QScrollArea,
)

from disk_utils import get_physical_drives
from worker import ScanWorker


# ═══════════════════════════════════════════════════════════════════════════════
#  Glassmorphism Card Widget
# ═══════════════════════════════════════════════════════════════════════════════

class GlassCard(QFrame):
    """A semi-transparent card with soft glow effect."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("glassCard")
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(24)
        shadow.setColor(QColor(0, 180, 255, 40))
        shadow.setOffset(0, 4)
        self.setGraphicsEffect(shadow)


# ═══════════════════════════════════════════════════════════════════════════════
#  Animated Glow Button
# ═══════════════════════════════════════════════════════════════════════════════

class GlowButton(QPushButton):
    """A button with a glowing shadow that animates on hover."""
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self._shadow = QGraphicsDropShadowEffect(self)
        self._shadow.setBlurRadius(20)
        self._shadow.setColor(QColor(0, 212, 170, 120))
        self._shadow.setOffset(0, 0)
        self.setGraphicsEffect(self._shadow)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_glow_color(self, color: QColor):
        self._shadow.setColor(color)

    def enterEvent(self, event):
        self._shadow.setBlurRadius(30)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._shadow.setBlurRadius(20)
        super().leaveEvent(event)


# ═══════════════════════════════════════════════════════════════════════════════
#  Stylesheet
# ═══════════════════════════════════════════════════════════════════════════════

STYLESHEET = """
/* ── Window ──────────────────────────────────────────────────── */
QMainWindow {
    background: qlineargradient(
        x1:0, y1:0, x2:0.5, y2:1,
        stop:0 #0a0a1a,
        stop:0.4 #0d1326,
        stop:1 #0f1b35
    );
}
QWidget {
    color: #d4dce8;
    font-family: 'Segoe UI Variable', 'Segoe UI', 'Inter', sans-serif;
    font-size: 13px;
}

/* ── Glass Cards ─────────────────────────────────────────────── */
#glassCard {
    background-color: rgba(15, 25, 50, 180);
    border: 1px solid rgba(60, 120, 200, 0.15);
    border-radius: 14px;
    padding: 14px 18px;
}

/* ── Section Headers ─────────────────────────────────────────── */
QLabel#sectionHeader {
    color: rgba(100, 180, 255, 0.65);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 2px;
    text-transform: uppercase;
    padding-bottom: 4px;
}

/* ── Combo Box ───────────────────────────────────────────────── */
QComboBox {
    background-color: rgba(10, 15, 35, 200);
    color: #c8d6e5;
    border: 1px solid rgba(60, 130, 220, 0.25);
    border-radius: 8px;
    padding: 7px 12px;
    min-height: 16px;
    font-size: 13px;
}
QComboBox:hover {
    border-color: rgba(0, 180, 255, 0.5);
}
QComboBox:focus {
    border-color: #00b4ff;
}
QComboBox::drop-down {
    border: none;
    padding-right: 10px;
}
QComboBox::down-arrow {
    image: none;
    border: none;
}
QComboBox QAbstractItemView {
    background-color: #0d1326;
    color: #c8d6e5;
    border: 1px solid rgba(60, 130, 220, 0.3);
    border-radius: 8px;
    selection-background-color: rgba(0, 120, 200, 0.3);
    padding: 4px;
}

/* ── Line Edit ───────────────────────────────────────────────── */
QLineEdit {
    background-color: rgba(10, 15, 35, 200);
    color: #c8d6e5;
    border: 1px solid rgba(60, 130, 220, 0.25);
    border-radius: 8px;
    padding: 7px 12px;
    font-size: 13px;
}
QLineEdit:hover {
    border-color: rgba(0, 180, 255, 0.5);
}

/* ── Regular Buttons ─────────────────────────────────────────── */
QPushButton {
    background-color: rgba(20, 40, 80, 200);
    color: #b0c4de;
    border: 1px solid rgba(60, 130, 220, 0.2);
    border-radius: 8px;
    padding: 7px 14px;
    font-weight: 600;
    font-size: 12px;
}
QPushButton:hover {
    background-color: rgba(30, 60, 120, 220);
    border-color: rgba(0, 180, 255, 0.5);
    color: #e0ecff;
}
QPushButton:pressed {
    background-color: rgba(0, 120, 200, 180);
    color: #ffffff;
}
QPushButton:disabled {
    background-color: rgba(15, 20, 40, 150);
    color: rgba(150, 160, 180, 0.4);
    border-color: rgba(40, 60, 100, 0.15);
}

/* ── Start / Stop Button ─────────────────────────────────────── */
QPushButton#startBtn {
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:0,
        stop:0 #00b894, stop:1 #00d4aa
    );
    color: #ffffff;
    font-size: 16px;
    font-weight: 700;
    min-height: 44px;
    border: none;
    border-radius: 14px;
    letter-spacing: 0.5px;
}
QPushButton#startBtn:hover {
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:0,
        stop:0 #00d4aa, stop:1 #00e6c0
    );
}
QPushButton#startBtn:pressed {
    background: #00a882;
}
QPushButton#startBtn[running="true"] {
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:0,
        stop:0 #e74c3c, stop:1 #ff6b6b
    );
}
QPushButton#startBtn[running="true"]:hover {
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:0,
        stop:0 #ff6b6b, stop:1 #ff8a8a
    );
}
QPushButton#startBtn:disabled {
    background: rgba(40, 50, 70, 200);
    color: rgba(150, 160, 180, 0.5);
}

/* ── Progress Bar ────────────────────────────────────────────── */
QProgressBar {
    background-color: rgba(10, 15, 35, 200);
    border: 1px solid rgba(60, 130, 220, 0.2);
    border-radius: 10px;
    text-align: center;
    color: rgba(200, 220, 255, 0.9);
    font-weight: 700;
    font-size: 12px;
    min-height: 26px;
}
QProgressBar::chunk {
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:0,
        stop:0 #0078c8, stop:0.5 #00b4ff, stop:1 #00d4aa
    );
    border-radius: 9px;
}

/* ── Log Pane ────────────────────────────────────────────────── */
QTextEdit#logPane {
    background-color: rgba(5, 8, 18, 220);
    color: #8fa8c8;
    border: 1px solid rgba(40, 80, 150, 0.2);
    border-radius: 6px;
    font-family: 'Cascadia Code', 'JetBrains Mono', 'Fira Code', 'Consolas', monospace;
    font-size: 11.5px;
    padding: 8px;
}

/* ── Status Bar ──────────────────────────────────────────────── */
QStatusBar {
    background-color: rgba(10, 15, 30, 230);
    color: rgba(130, 150, 180, 0.7);
    border-top: 1px solid rgba(40, 80, 150, 0.15);
    font-size: 11px;
    padding: 4px 12px;
}

/* ── Title Labels ────────────────────────────────────────────── */
QLabel#titleLabel {
    color: transparent;
    font-size: 22px;
    font-weight: 800;
    letter-spacing: 1px;
}
QLabel#subtitleLabel {
    color: rgba(130, 160, 200, 0.7);
    font-size: 12px;
    font-weight: 400;
    letter-spacing: 0.3px;
}

/* ── Stats Labels ────────────────────────────────────────────── */
QLabel#statsLabel {
    color: rgba(100, 200, 255, 0.8);
    font-size: 12px;
    font-weight: 600;
    font-family: 'Cascadia Code', 'Consolas', monospace;
}
QLabel#percentLabel {
    color: #00b4ff;
    font-size: 26px;
    font-weight: 800;
    font-family: 'Segoe UI Variable', 'Segoe UI', sans-serif;
}

/* ── Separator ───────────────────────────────────────────────── */
QFrame#separator {
    background-color: rgba(60, 130, 220, 0.1);
    max-height: 1px;
    border: none;
}
"""


# ═══════════════════════════════════════════════════════════════════════════════
#  Main Window
# ═══════════════════════════════════════════════════════════════════════════════

class MainWindow(QMainWindow):
    """Phoenix DataRescue – Professional Data Recovery GUI."""

    APP_NAME = "Phoenix DataRescue"
    APP_VERSION = "1.0"

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{self.APP_NAME}  ·  Advanced File Recovery")
        self.setMinimumSize(580, 520)
        self.resize(720, 680)
        self.setStyleSheet(STYLESHEET)

        self.worker: ScanWorker | None = None
        self._drives: list[dict] = []
        self._scan_start_time = 0.0

        self._build_ui()
        self._setup_timer()
        self._refresh_drives()

    # ══════════════════════════════════════════════════════════════════════
    #  UI Construction
    # ══════════════════════════════════════════════════════════════════════

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(12, 10, 12, 8)
        outer.setSpacing(8)

        # ── Scroll Area for top section ──────────────────────────────────
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent;")
        root = QVBoxLayout(scroll_content)
        root.setContentsMargins(4, 4, 4, 4)
        root.setSpacing(8)

        # ── Header ───────────────────────────────────────────────────────
        title = QLabel()
        title.setObjectName("titleLabel")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setText(
            '<span style="font-size:22px; font-weight:800; '
            'background: qlineargradient(x1:0,y1:0,x2:1,y2:0,'
            'stop:0 #ff6b35, stop:0.5 #ff9f43, stop:1 #ffc048); '
            '-webkit-background-clip:text; color:#ff9f43;">'
            '🔥  Phoenix DataRescue</span>'
        )
        root.addWidget(title)

        subtitle = QLabel("Zaawansowane odzyskiwanie plików z dysków fizycznych")
        subtitle.setObjectName("subtitleLabel")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(subtitle)

        # ── Separator ────────────────────────────────────────────────────
        sep = QFrame()
        sep.setObjectName("separator")
        sep.setFrameShape(QFrame.Shape.HLine)
        root.addWidget(sep)

        # ── Configuration Card ───────────────────────────────────────────
        config_card = GlassCard()
        cc_layout = QVBoxLayout(config_card)
        cc_layout.setSpacing(14)

        config_header = QLabel("KONFIGURACJA")
        config_header.setObjectName("sectionHeader")
        cc_layout.addWidget(config_header)

        # Drive Selection
        drive_label = QLabel("DYSK ŹRÓDŁOWY")
        drive_label.setStyleSheet(
            "color: rgba(255,255,255,0.5); font-size: 11px; "
            "font-weight: 700; letter-spacing: 0.5px;"
        )
        cc_layout.addWidget(drive_label)

        drive_row = QHBoxLayout()
        drive_row.setSpacing(8)
        self.drive_combo = QComboBox()
        self.drive_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.drive_combo.setPlaceholderText("  Wybierz dysk fizyczny...")
        drive_row.addWidget(self.drive_combo, stretch=1)
        self.refresh_btn = QPushButton("⟳ Odśwież")
        self.refresh_btn.setToolTip("Odśwież listę dysków")
        self.refresh_btn.clicked.connect(self._refresh_drives)
        drive_row.addWidget(self.refresh_btn)
        cc_layout.addLayout(drive_row)

        # Output Folder
        out_label = QLabel("FOLDER ZAPISU")
        out_label.setStyleSheet(
            "color: rgba(255,255,255,0.5); font-size: 11px; "
            "font-weight: 700; letter-spacing: 0.5px; margin-top: 6px;"
        )
        cc_layout.addWidget(out_label)

        out_row = QHBoxLayout()
        out_row.setSpacing(8)
        self.output_edit = QLineEdit()
        self.output_edit.setReadOnly(True)
        self.output_edit.setPlaceholderText("  Nie wybrano folderu docelowego...")
        out_row.addWidget(self.output_edit, stretch=1)
        self.browse_btn = QPushButton("📁 Wybierz folder")
        self.browse_btn.setToolTip("Wybierz folder zapisu")
        self.browse_btn.clicked.connect(self._browse_output)
        out_row.addWidget(self.browse_btn)
        cc_layout.addLayout(out_row)

        root.addWidget(config_card)

        # ── Start Button ─────────────────────────────────────────────────
        self.start_btn = GlowButton("▶   Rozpocznij Odzyskiwanie")
        self.start_btn.setObjectName("startBtn")
        self.start_btn.setProperty("running", False)
        self.start_btn.clicked.connect(self._toggle_scan)
        root.addWidget(self.start_btn)

        # ── Progress Card ────────────────────────────────────────────────
        prog_card = GlassCard()
        pc_layout = QVBoxLayout(prog_card)
        pc_layout.setSpacing(8)

        prog_header = QLabel("POSTĘP SKANOWANIA")
        prog_header.setObjectName("sectionHeader")
        pc_layout.addWidget(prog_header)

        prog_row = QHBoxLayout()
        prog_row.setSpacing(12)
        self.progress_bar = QProgressBar()
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("")
        prog_row.addWidget(self.progress_bar, stretch=1)

        self.percent_label = QLabel("0%")
        self.percent_label.setObjectName("percentLabel")
        self.percent_label.setFixedWidth(60)
        self.percent_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        prog_row.addWidget(self.percent_label)
        pc_layout.addLayout(prog_row)

        self.stats_label = QLabel(
            "Pliki: 0   ·   Czas: 00:00   ·   Przeskanowano: 0 MB"
        )
        self.stats_label.setObjectName("statsLabel")
        pc_layout.addWidget(self.stats_label)

        root.addWidget(prog_card)

        # ── Finalize scroll area ─────────────────────────────────────────
        scroll_content.setLayout(root)
        scroll.setWidget(scroll_content)
        outer.addWidget(scroll, stretch=0)

        # ── Log Card (outside scroll — fills remaining space) ────────────
        log_card = GlassCard()
        lc_layout = QVBoxLayout(log_card)
        lc_layout.setSpacing(6)

        log_header = QLabel("DZIENNIK ZDARZEŃ")
        log_header.setObjectName("sectionHeader")
        lc_layout.addWidget(log_header)

        self.log_pane = QTextEdit()
        self.log_pane.setObjectName("logPane")
        self.log_pane.setReadOnly(True)
        self.log_pane.setMinimumHeight(80)
        self.log_pane.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.log_pane.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.log_pane.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        lc_layout.addWidget(self.log_pane, stretch=1)

        outer.addWidget(log_card, stretch=1)

        # ── Status Bar ───────────────────────────────────────────────────
        self.statusBar().showMessage(
            f"{self.APP_NAME} v{self.APP_VERSION}  ·  Wybierz dysk i folder, aby rozpocząć"
        )


    # ══════════════════════════════════════════════════════════════════════
    #  Timer for live elapsed time
    # ══════════════════════════════════════════════════════════════════════

    def _setup_timer(self):
        self._elapsed_timer = QTimer(self)
        self._elapsed_timer.setInterval(500)
        self._elapsed_timer.timeout.connect(self._tick_elapsed)

    def _tick_elapsed(self):
        """Update elapsed time display while scanning."""
        if self.worker and self.worker.isRunning():
            import time
            elapsed = time.time() - self._scan_start_time
            mins = int(elapsed) // 60
            secs = int(elapsed) % 60
            current_text = self.stats_label.text()
            # Update only the time portion
            parts = current_text.split("·")
            if len(parts) >= 2:
                parts[1] = f"   Czas: {mins:02d}:{secs:02d}   "
                self.stats_label.setText("·".join(parts))

    # ══════════════════════════════════════════════════════════════════════
    #  Drive Detection
    # ══════════════════════════════════════════════════════════════════════

    def _refresh_drives(self):
        self.drive_combo.clear()
        self._drives = get_physical_drives()
        if not self._drives:
            self.drive_combo.addItem("(Brak wykrytych dysków)")
            self._log("⚠  Nie wykryto dysków fizycznych. Sprawdź uprawnienia administratora.")
        else:
            for d in self._drives:
                self.drive_combo.addItem(d["display_name"])
            self._log(f"🔄  Wykryto {len(self._drives)} dysk(ów) fizycznych.")

    # ══════════════════════════════════════════════════════════════════════
    #  Folder Browser
    # ══════════════════════════════════════════════════════════════════════

    def _browse_output(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Wybierz folder zapisu odzyskanych plików"
        )
        if folder:
            self.output_edit.setText(folder)
            self._log(f"📁  Folder zapisu: {folder}")

    # ══════════════════════════════════════════════════════════════════════
    #  Start / Stop Logic
    # ══════════════════════════════════════════════════════════════════════

    def _toggle_scan(self):
        if self.worker and self.worker.isRunning():
            self._stop_scan()
        else:
            self._start_scan()

    def _start_scan(self):
        import time

        # ── Validation ───────────────────────────────────────────────────
        idx = self.drive_combo.currentIndex()
        if not self._drives or idx < 0 or idx >= len(self._drives):
            QMessageBox.warning(
                self, "Brak dysku",
                "Nie wybrano dysku fizycznego.\n"
                "Podłącz dysk i naciśnij ⟳ Odśwież."
            )
            return

        output_dir = self.output_edit.text().strip()
        if not output_dir or not os.path.isdir(output_dir):
            QMessageBox.warning(
                self, "Brak folderu",
                "Nie wybrano prawidłowego folderu zapisu.\n"
                "Kliknij 📁 Wybierz folder..."
            )
            return

        drive = self._drives[idx]

        # ── Reset UI ─────────────────────────────────────────────────────
        self.progress_bar.setValue(0)
        self.percent_label.setText("0%")
        self.stats_label.setText("Pliki: 0   ·   Czas: 00:00   ·   Przeskanowano: 0 MB")
        self.log_pane.clear()

        # ── Lock controls ────────────────────────────────────────────────
        self._set_controls_enabled(False)
        self.start_btn.setText("⏹   Zatrzymaj Skanowanie")
        self.start_btn.setProperty("running", True)
        self.start_btn.style().unpolish(self.start_btn)
        self.start_btn.style().polish(self.start_btn)
        self.start_btn.set_glow_color(QColor(231, 76, 60, 120))

        # ── Create and start worker ──────────────────────────────────────
        self._scan_start_time = time.time()

        self.worker = ScanWorker(
            drive_path=drive["device_id"],
            output_dir=output_dir,
            drive_size=drive["size"],
        )
        self.worker.progress.connect(self._on_progress)
        self.worker.log_message.connect(self._log)
        self.worker.file_found.connect(self._on_file_found)
        self.worker.scan_finished.connect(self._on_finished)
        self.worker.scan_error.connect(self._on_error)
        self.worker.stats_update.connect(self._on_stats)
        self.worker.start()

        self._elapsed_timer.start()
        self.statusBar().showMessage("🔥  Skanowanie w toku...")

    def _stop_scan(self):
        if self.worker:
            self.worker.request_stop()
            self._log("⏳  Zatrzymywanie skanowania...")
            self.start_btn.setEnabled(False)

    # ══════════════════════════════════════════════════════════════════════
    #  Slots (signals from worker thread)
    # ══════════════════════════════════════════════════════════════════════

    def _on_progress(self, value: int):
        self.progress_bar.setValue(value)
        self.percent_label.setText(f"{value}%")

    def _on_file_found(self, path: str):
        pass  # Already logged from worker; could add counter animation here

    def _on_stats(self, files: int, elapsed: float, bytes_scanned: int):
        mins = int(elapsed) // 60
        secs = int(elapsed) % 60
        mb = bytes_scanned / (1024 * 1024)
        if mb >= 1024:
            size_str = f"{mb/1024:.2f} GB"
        else:
            size_str = f"{mb:.1f} MB"
        self.stats_label.setText(
            f"Pliki: {files}   ·   Czas: {mins:02d}:{secs:02d}   ·   Przeskanowano: {size_str}"
        )

    def _on_error(self, msg: str):
        self._log(f"❌  BŁĄD: {msg}")
        QMessageBox.critical(self, "Błąd skanowania", msg)
        self._reset_ui()

    def _on_finished(self):
        self._elapsed_timer.stop()
        self._reset_ui()
        self.statusBar().showMessage(f"{self.APP_NAME}  ·  Skanowanie zakończone")

    # ══════════════════════════════════════════════════════════════════════
    #  Helpers
    # ══════════════════════════════════════════════════════════════════════

    def _set_controls_enabled(self, enabled: bool):
        self.drive_combo.setEnabled(enabled)
        self.refresh_btn.setEnabled(enabled)
        self.browse_btn.setEnabled(enabled)

    def _reset_ui(self):
        self._set_controls_enabled(True)
        self.start_btn.setEnabled(True)
        self.start_btn.setText("▶   Rozpocznij Odzyskiwanie")
        self.start_btn.setProperty("running", False)
        self.start_btn.style().unpolish(self.start_btn)
        self.start_btn.style().polish(self.start_btn)
        self.start_btn.set_glow_color(QColor(0, 212, 170, 120))

    def _log(self, message: str):
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self.log_pane.append(f"[{ts}]  {message}")
        # Auto-scroll to bottom
        self.log_pane.moveCursor(self.log_pane.textCursor().MoveOperation.End)
        self.log_pane.ensureCursorVisible()

    # ── Window close guard ───────────────────────────────────────────────
    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            reply = QMessageBox.question(
                self, "Skanowanie w toku",
                "Skanowanie wciąż trwa.\nCzy na pewno chcesz zamknąć?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.No:
                event.ignore()
                return
            self.worker.request_stop()
            self.worker.wait(3000)
        event.accept()
