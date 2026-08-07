import queue

from PyQt6.QtWidgets import (
    QMainWindow, QTabWidget, QSystemTrayIcon, QMenu, QApplication, QMessageBox
)
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QAction

from gesture_engine import GestureEngine
from pc_controller import PCController
from config_manager import ConfigManager
from gui.tabs.control_tab import ControlTab
from gui.tabs.config_tab import ConfigTab
from gui.tabs.calibration_tab import CalibrationTab


class MainWindow(QMainWindow):
    def __init__(self, config: ConfigManager):
        super().__init__()
        self.config = config
        self.frame_queue: queue.Queue = queue.Queue(maxsize=2)
        self.controller = PCController(config)
        self.engine: GestureEngine | None = None
        self._error_shown = False

        self._build_ui()
        self._build_tray()

        self._frame_timer = QTimer()
        self._frame_timer.timeout.connect(self._poll_frame)
        self._frame_timer.start(33)  # ~30fps

        self.setWindowTitle("Motion Controller")
        self.resize(760, 600)

        # Auto-démarrer la caméra après que la fenêtre soit affichée
        QTimer.singleShot(500, lambda: self.control_tab.toggle_btn.setChecked(True))

    def _build_ui(self):
        tabs = QTabWidget()
        self.control_tab = ControlTab(self._toggle_detection)
        self.config_tab = ConfigTab(self.config, self.controller)
        self.calibration_tab = CalibrationTab(self.config, self._on_camera_change)
        tabs.addTab(self.control_tab, "Contrôle")
        tabs.addTab(self.config_tab, "Configuration")
        tabs.addTab(self.calibration_tab, "Calibration")
        self.setCentralWidget(tabs)

    def _build_tray(self):
        self.tray = QSystemTrayIcon(self)
        self.tray.setIcon(self.style().standardIcon(self.style().StandardPixmap.SP_ComputerIcon))
        menu = QMenu()
        show_action = QAction("Afficher", self)
        show_action.triggered.connect(self.show)
        quit_action = QAction("Quitter", self)
        quit_action.triggered.connect(QApplication.quit)
        menu.addAction(show_action)
        menu.addSeparator()
        menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    def _tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.show()

    def closeEvent(self, event):
        event.ignore()
        self.hide()
        self.tray.showMessage("Motion Controller", "Application réduite dans la barre système.")

    def _toggle_detection(self, active: bool):
        if active:
            self._start_engine()
        else:
            self._stop_engine()

    def _start_engine(self):
        if self.engine and self.engine.running:
            return
        self._error_shown = False
        self.engine = GestureEngine(
            frame_queue=self.frame_queue,
            on_gesture=self.controller.handle,
            camera_index=self.config.get_camera_index(),
            confidence=self.config.get_confidence(),
        )
        self.engine.start()
        self.control_tab.set_status("Actif")

    def _stop_engine(self):
        if self.engine:
            self.engine.stop()
            self.engine = None
        self.control_tab.set_status("Inactif")
        self.control_tab.clear_camera()

    def _on_camera_change(self):
        if self.engine and self.engine.running:
            self._stop_engine()
            self._start_engine()

    def _poll_frame(self):
        if self.engine and self.engine.error and not self._error_shown:
            self._error_shown = True
            error_msg = self.engine.error
            self.control_tab.toggle_btn.setChecked(False)
            QMessageBox.critical(self, "Erreur caméra", error_msg)
            return

        try:
            frame, gesture_label = self.frame_queue.get_nowait()
            self.control_tab.update_frame(frame, gesture_label)
        except queue.Empty:
            pass
