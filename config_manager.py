import json
import os
from gesture_engine import Gesture

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")

DEFAULT: dict = {
    "mappings": {
        "open_hand":   {"type": "none",        "params": {}},
        "fist":        {"type": "double_click", "params": {}},
        "index_point": {"type": "move_mouse",   "params": {}},
        "peace":       {"type": "hotkey",       "params": {"keys": ["alt", "tab"]}},
        "thumbs_up":   {"type": "hotkey",       "params": {"keys": ["volumeup"]}},
        "pinch":       {"type": "scroll_up",    "params": {}},
        "none":        {"type": "none",         "params": {}},
        # Swipes
        "swipe_left":  {"type": "hotkey", "params": {"keys": ["alt", "left"]}},
        "swipe_right": {"type": "hotkey", "params": {"keys": ["alt", "right"]}},
        "swipe_up":    {"type": "hotkey", "params": {"keys": ["ctrl", "shift", "tab"]}},
        "swipe_down":  {"type": "hotkey", "params": {"keys": ["ctrl", "tab"]}},
        # Zoom
        "zoom_in":     {"type": "hotkey", "params": {"keys": ["ctrl", "="]}},
        "zoom_out":    {"type": "hotkey", "params": {"keys": ["ctrl", "-"]}},
        # Gestes spéciaux
        "circle":      {"type": "hotkey", "params": {"keys": ["f5"]}},
        "clutch":      {"type": "none",   "params": {}},
    },
    "camera_index": 0,
    "confidence": 0.7,
    "cooldown": 0.5,
}


class ConfigManager:
    def __init__(self):
        self._data = self._load()

    def _load(self) -> dict:
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH) as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError):
                pass
        return DEFAULT.copy()

    def save(self):
        with open(CONFIG_PATH, "w") as f:
            json.dump(self._data, f, indent=2)

    def get_action(self, gesture: Gesture) -> dict | None:
        return self._data["mappings"].get(gesture.value)

    def set_action(self, gesture: Gesture, action: dict):
        self._data["mappings"][gesture.value] = action

    def get_camera_index(self) -> int:
        return self._data.get("camera_index", 0)

    def set_camera_index(self, idx: int):
        self._data["camera_index"] = idx

    def get_confidence(self) -> float:
        return self._data.get("confidence", 0.7)

    def set_confidence(self, v: float):
        self._data["confidence"] = v

    def get_cooldown(self) -> float:
        return self._data.get("cooldown", 0.5)

    def set_cooldown(self, v: float):
        self._data["cooldown"] = v
