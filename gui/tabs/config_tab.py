from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QLineEdit, QPushButton, QGroupBox, QFormLayout, QMessageBox, QScrollArea
)
from PyQt6.QtCore import Qt
from gesture_engine import Gesture, GESTURE_LABELS
from config_manager import ConfigManager

ACTIONS = [
    ("Aucune action", "none"),
    ("Déplacer souris", "move_mouse"),
    ("Clic gauche", "click_left"),
    ("Clic droit", "click_right"),
    ("Double clic", "double_click"),
    ("Scroll haut", "scroll_up"),
    ("Scroll bas", "scroll_down"),
    ("Raccourci clavier", "hotkey"),
]

GESTURES_CONFIGURABLE = [
    Gesture.OPEN_HAND,
    Gesture.FIST,
    Gesture.INDEX_POINT,
    Gesture.PEACE,
    Gesture.THUMBS_UP,
    Gesture.PINCH,
    Gesture.SWIPE_LEFT,
    Gesture.SWIPE_RIGHT,
    Gesture.SWIPE_UP,
    Gesture.SWIPE_DOWN,
    Gesture.ZOOM_IN,
    Gesture.ZOOM_OUT,
    Gesture.CIRCLE,
    Gesture.CLUTCH,
]


class ConfigTab(QWidget):
    def __init__(self, config: ConfigManager, controller):
        super().__init__()
        self.config = config
        self.controller = controller
        self._rows: dict[Gesture, dict] = {}
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)

        header = QLabel("Assignez une action à chaque geste :")
        header.setStyleSheet("font-size: 14px; padding: 6px;")
        outer.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        layout = QVBoxLayout(content)

        for gesture in GESTURES_CONFIGURABLE:
            group = QGroupBox(GESTURE_LABELS[gesture])
            form = QFormLayout(group)

            action_combo = QComboBox()
            for label, value in ACTIONS:
                action_combo.addItem(label, value)

            hotkey_field = QLineEdit()
            hotkey_field.setPlaceholderText("ex: alt+tab  /  ctrl+c  /  volumeup")
            hotkey_field.setVisible(False)

            current = self.config.get_action(gesture) or {"type": "none", "params": {}}
            for i, (_, v) in enumerate(ACTIONS):
                if v == current.get("type"):
                    action_combo.setCurrentIndex(i)
                    break
            if current.get("type") == "hotkey":
                hotkey_field.setText("+".join(current.get("params", {}).get("keys", [])))
                hotkey_field.setVisible(True)

            def _on_change(idx, hf=hotkey_field, combo=action_combo):
                hf.setVisible(combo.currentData() == "hotkey")

            action_combo.currentIndexChanged.connect(_on_change)

            test_btn = QPushButton("Tester")
            test_btn.setMaximumWidth(80)

            def _on_test(checked=False, g=gesture):
                action = self._get_action_for(g)
                if action.get("type") not in ("none", "move_mouse"):
                    self.controller.execute_action(action)

            test_btn.clicked.connect(_on_test)

            row = QHBoxLayout()
            row.addWidget(action_combo, stretch=1)
            row.addWidget(hotkey_field, stretch=1)
            row.addWidget(test_btn)

            row_widget = QWidget()
            row_widget.setLayout(row)
            form.addRow(row_widget)
            layout.addWidget(group)

            self._rows[gesture] = {"combo": action_combo, "hotkey": hotkey_field}

        scroll.setWidget(content)
        outer.addWidget(scroll, stretch=1)

        save_btn = QPushButton("Sauvegarder")
        save_btn.setMinimumHeight(38)
        save_btn.setStyleSheet("background:#3498db; color:white; border-radius:6px; font-size:13px;")
        save_btn.clicked.connect(self._save)
        outer.addWidget(save_btn)

    def _get_action_for(self, gesture: Gesture) -> dict:
        row = self._rows[gesture]
        action_type = row["combo"].currentData()
        params = {}
        if action_type == "hotkey":
            raw = row["hotkey"].text().strip()
            params["keys"] = [k.strip() for k in raw.split("+") if k.strip()]
        return {"type": action_type, "params": params}

    def _save(self):
        for gesture in GESTURES_CONFIGURABLE:
            self.config.set_action(gesture, self._get_action_for(gesture))
        self.config.save()
        QMessageBox.information(self, "Sauvegardé", "Configuration sauvegardée.")
