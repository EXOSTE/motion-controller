import pyautogui
import time
from gesture_engine import Gesture
import hud

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0

SCREEN_W, SCREEN_H = pyautogui.size()
SMOOTHING = 0.5

INSTANT_GESTURES = {
    Gesture.SWIPE_LEFT, Gesture.SWIPE_RIGHT,
    Gesture.SWIPE_UP,   Gesture.SWIPE_DOWN,
    Gesture.ZOOM_IN,    Gesture.ZOOM_OUT,
    Gesture.CIRCLE,
}


class PCController:
    def __init__(self, config_manager):
        self.config = config_manager
        self._last_gesture = Gesture.NONE
        self._last_action_time = 0.0
        self._smooth_x = SCREEN_W / 2
        self._smooth_y = SCREEN_H / 2
        self._scroll_acc = 0.0
        self._paused = False
        self._dragging = False

    def handle(self, gesture: Gesture, pos, extra: dict | None = None):
        vel = extra.get("vel", (0.0, 0.0)) if extra else (0.0, 0.0)

        # ── Clutch : bascule la pause ─────────────────────────────
        if gesture == Gesture.CLUTCH:
            self._paused = not self._paused
            self._last_gesture = Gesture.NONE
            if self._dragging:
                pyautogui.mouseUp()
                self._dragging = False
            hud.notify_action()
            return

        # ── Pause globale ─────────────────────────────────────────
        if self._paused:
            return

        # ── Gestion du drag en cours ──────────────────────────────
        if self._dragging:
            if gesture == Gesture.FIST:
                if pos:
                    self._move_mouse(pos)
                self._last_gesture = gesture
                return
            else:
                pyautogui.mouseUp()
                self._dragging = False

        # ── INDEX_POINT → déplacement souris ─────────────────────
        if gesture == Gesture.INDEX_POINT and pos:
            self._move_mouse(pos)
            self._last_gesture = gesture
            return

        # ── FIST après INDEX_POINT → début du drag ────────────────
        if gesture == Gesture.FIST and self._last_gesture == Gesture.INDEX_POINT:
            pyautogui.mouseDown()
            self._dragging = True
            self._last_gesture = gesture
            return

        # ── Scroll continu avec main ouverte ─────────────────────
        if gesture == Gesture.OPEN_HAND and pos:
            vy = vel[1]
            if abs(vy) > 0.25:
                self._scroll_acc += -vy * 12
                ticks = int(self._scroll_acc)
                if ticks:
                    pyautogui.scroll(ticks)
                    self._scroll_acc -= ticks
            else:
                self._scroll_acc = 0.0
            self._last_gesture = gesture
            return

        self._scroll_acc = 0.0

        # ── Gestes instantanés (swipe, zoom, cercle) ─────────────
        now = time.monotonic()
        if gesture in INSTANT_GESTURES:
            cooldown = self.config.get_cooldown()
            if now - self._last_action_time >= cooldown:
                action = self.config.get_action(gesture)
                if action and action.get("type") not in ("none", "move_mouse"):
                    self.execute_action(action)
                    hud.notify_action()
                self._last_action_time = now
            self._last_gesture = Gesture.NONE
            return

        # ── Gestes réguliers (changement de geste + cooldown) ────
        if gesture != self._last_gesture:
            self._last_gesture = gesture
            if gesture != Gesture.NONE:
                cooldown = self.config.get_cooldown()
                if now - self._last_action_time >= cooldown:
                    action = self.config.get_action(gesture)
                    if action and action.get("type") not in ("none", "move_mouse"):
                        self.execute_action(action)
                        hud.notify_action()
                    self._last_action_time = now

    def execute_action(self, action: dict):
        t = action.get("type", "none")
        params = action.get("params", {})

        if t == "click_left":
            pyautogui.click()
        elif t == "click_right":
            pyautogui.rightClick()
        elif t == "double_click":
            pyautogui.doubleClick()
        elif t == "scroll_up":
            pyautogui.scroll(8)
        elif t == "scroll_down":
            pyautogui.scroll(-8)
        elif t == "hotkey":
            keys = params.get("keys", [])
            if keys:
                pyautogui.hotkey(*keys)

    def _move_mouse(self, pos):
        target_x = pos[0] * SCREEN_W
        target_y = pos[1] * SCREEN_H
        self._smooth_x += SMOOTHING * (target_x - self._smooth_x)
        self._smooth_y += SMOOTHING * (target_y - self._smooth_y)
        pyautogui.moveTo(int(self._smooth_x), int(self._smooth_y), duration=0)
