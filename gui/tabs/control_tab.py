import cv2

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage, QPixmap


class ControlTab(QWidget):
    def __init__(self, toggle_callback):
        super().__init__()
        self._toggle_callback = toggle_callback
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)

        self.camera_label = QLabel("Caméra inactive")
        self.camera_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.camera_label.setMinimumSize(640, 360)
        self.camera_label.setScaledContents(False)
        self.camera_label.setStyleSheet(
            "background: #1a1a1a; color: #666; border-radius: 8px; font-size: 14px;"
        )
        layout.addWidget(self.camera_label, stretch=1)

        self.gesture_label = QLabel("Geste actuel : —")
        self.gesture_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.gesture_label.setStyleSheet("font-size: 16px; font-weight: bold; padding: 8px;")
        layout.addWidget(self.gesture_label)

        controls = QHBoxLayout()

        self.toggle_btn = QPushButton("Démarrer")
        self.toggle_btn.setCheckable(True)
        self.toggle_btn.setMinimumHeight(42)
        self.toggle_btn.setStyleSheet(
            "QPushButton { background:#2ecc71; color:white; border-radius:6px; font-size:14px; }"
            "QPushButton:checked { background:#e74c3c; }"
        )
        self.toggle_btn.toggled.connect(self._on_toggle)
        controls.addWidget(self.toggle_btn)

        self.status_label = QLabel("Inactif")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("color:gray; font-size:13px;")
        controls.addWidget(self.status_label)

        layout.addLayout(controls)

    def _on_toggle(self, checked: bool):
        self.toggle_btn.setText("Arrêter" if checked else "Démarrer")
        self._toggle_callback(checked)

    def set_status(self, text: str):
        self.status_label.setText(text)

    def update_frame(self, frame, gesture_label: str):
        self.gesture_label.setText(f"Geste actuel : {gesture_label}")
        if frame is None:
            return
        h, w = frame.shape[:2]
        rgb_bytes = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB).tobytes()
        img = QImage(rgb_bytes, w, h, w * 3, QImage.Format.Format_RGB888)
        pixmap = QPixmap.fromImage(img)
        lw = self.camera_label.width() if self.camera_label.width() > 10 else 640
        lh = self.camera_label.height() if self.camera_label.height() > 10 else 360
        self.camera_label.setPixmap(
            pixmap.scaled(lw, lh,
                          Qt.AspectRatioMode.KeepAspectRatio,
                          Qt.TransformationMode.FastTransformation)
        )

    def clear_camera(self):
        self.camera_label.clear()
        self.camera_label.setText("Caméra inactive")
        self.gesture_label.setText("Geste actuel : —")
