from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QSlider, QLabel, QSpinBox, QPushButton, QGroupBox, QMessageBox
)
from PyQt6.QtCore import Qt
from config_manager import ConfigManager


class CalibrationTab(QWidget):
    def __init__(self, config: ConfigManager, on_camera_change):
        super().__init__()
        self.config = config
        self.on_camera_change = on_camera_change
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)

        # Camera selection
        cam_group = QGroupBox("Caméra")
        cam_form = QFormLayout(cam_group)
        self.camera_spin = QSpinBox()
        self.camera_spin.setRange(0, 9)
        self.camera_spin.setValue(self.config.get_camera_index())
        apply_btn = QPushButton("Appliquer")
        apply_btn.clicked.connect(self._apply_camera)
        cam_row = QWidget()
        h = QHBoxLayout(cam_row)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(self.camera_spin)
        h.addWidget(apply_btn)
        cam_form.addRow("Index :", cam_row)
        layout.addWidget(cam_group)

        # Detection confidence
        conf_group = QGroupBox("Sensibilité de détection")
        conf_form = QFormLayout(conf_group)
        self.conf_label = QLabel(f"{int(self.config.get_confidence() * 100)}%")
        self.conf_slider = QSlider(Qt.Orientation.Horizontal)
        self.conf_slider.setRange(40, 95)
        self.conf_slider.setValue(int(self.config.get_confidence() * 100))
        self.conf_slider.valueChanged.connect(lambda v: self.conf_label.setText(f"{v}%"))
        conf_form.addRow("Confiance :", self.conf_slider)
        conf_form.addRow("Valeur :", self.conf_label)
        layout.addWidget(conf_group)

        # Cooldown between gestures
        cool_group = QGroupBox("Délai entre gestes")
        cool_form = QFormLayout(cool_group)
        self.cool_label = QLabel(f"{int(self.config.get_cooldown() * 1000)} ms")
        self.cool_slider = QSlider(Qt.Orientation.Horizontal)
        self.cool_slider.setRange(100, 2000)
        self.cool_slider.setValue(int(self.config.get_cooldown() * 1000))
        self.cool_slider.valueChanged.connect(lambda v: self.cool_label.setText(f"{v} ms"))
        cool_form.addRow("Cooldown :", self.cool_slider)
        cool_form.addRow("Valeur :", self.cool_label)
        layout.addWidget(cool_group)

        save_btn = QPushButton("Sauvegarder calibration")
        save_btn.setMinimumHeight(38)
        save_btn.setStyleSheet("background:#3498db; color:white; border-radius:6px; font-size:13px;")
        save_btn.clicked.connect(self._save)
        layout.addWidget(save_btn)
        layout.addStretch()

    def _apply_camera(self):
        self.config.set_camera_index(self.camera_spin.value())
        self.config.save()
        self.on_camera_change()

    def _save(self):
        self.config.set_confidence(self.conf_slider.value() / 100)
        self.config.set_cooldown(self.cool_slider.value() / 1000)
        self.config.save()
        QMessageBox.information(self, "Sauvegardé", "Calibration sauvegardée.")
