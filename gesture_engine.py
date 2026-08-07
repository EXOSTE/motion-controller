import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import numpy as np
from collections import deque
import math
import threading
import queue
import time
import os
from enum import Enum
import hud

MODEL_PATH = os.path.join(os.path.dirname(__file__), "hand_landmarker.task")

HAND_CONNECTIONS = [
    (0,1),(1,2),(2,3),(3,4),
    (0,5),(5,6),(6,7),(7,8),
    (0,9),(9,10),(10,11),(11,12),
    (0,13),(13,14),(14,15),(15,16),
    (0,17),(17,18),(18,19),(19,20),
    (5,9),(9,13),(13,17),
]

# Couleurs distinctes par main (après mirror : "Left" MediaPipe = main droite réelle)
HAND_COLORS = {"Left": (0, 255, 0), "Right": (0, 200, 255)}


class Gesture(str, Enum):
    NONE        = "none"
    OPEN_HAND   = "open_hand"
    FIST        = "fist"
    INDEX_POINT = "index_point"
    PEACE       = "peace"
    THUMBS_UP   = "thumbs_up"
    PINCH       = "pinch"
    # Swipes (détectés par vélocité)
    SWIPE_LEFT  = "swipe_left"
    SWIPE_RIGHT = "swipe_right"
    SWIPE_UP    = "swipe_up"
    SWIPE_DOWN  = "swipe_down"
    # Zoom deux mains
    ZOOM_IN     = "zoom_in"
    ZOOM_OUT    = "zoom_out"
    # Gestes spéciaux
    CIRCLE      = "circle"    # cercle dans les airs → F5
    CLUTCH      = "clutch"   # deux poings simultanés → pause/reprise


GESTURE_LABELS = {
    Gesture.NONE:        "Aucun",
    Gesture.OPEN_HAND:   "Main ouverte",
    Gesture.FIST:        "Poing",
    Gesture.INDEX_POINT: "Index pointé",
    Gesture.PEACE:       "Paix (V)",
    Gesture.THUMBS_UP:   "Pouce levé",
    Gesture.PINCH:       "Pincement",
    Gesture.SWIPE_LEFT:  "Swipe gauche ←",
    Gesture.SWIPE_RIGHT: "Swipe droite →",
    Gesture.SWIPE_UP:    "Swipe haut ↑",
    Gesture.SWIPE_DOWN:  "Swipe bas ↓",
    Gesture.ZOOM_IN:     "Zoom avant",
    Gesture.ZOOM_OUT:    "Zoom arrière",
    Gesture.CIRCLE:      "Cercle ○",
    Gesture.CLUTCH:      "Pause / Reprise",
}


class VelocityTracker:
    """Suit la position dans le temps pour calculer la vélocité."""
    def __init__(self, window: int = 6):
        self._buf: deque = deque(maxlen=window)

    def update(self, pos: tuple, t: float):
        self._buf.append((pos, t))

    def velocity(self) -> tuple[float, float]:
        if len(self._buf) < 2:
            return (0.0, 0.0)
        (px, py), pt = self._buf[0]
        (nx, ny), nt = self._buf[-1]
        dt = nt - pt
        if dt < 0.001:
            return (0.0, 0.0)
        return ((nx - px) / dt, (ny - py) / dt)

    def reset(self):
        self._buf.clear()


class SwipeDetector:
    """Détecte un swipe si la vélocité dépasse le seuil dans une direction claire."""
    def __init__(self, threshold: float = 1.0, cooldown: float = 0.7):
        self._threshold = threshold
        self._cooldown = cooldown
        self._last_t = 0.0

    def check(self, vx: float, vy: float, t: float) -> "Gesture | None":
        if t - self._last_t < self._cooldown:
            return None
        speed = math.hypot(vx, vy)
        if speed < self._threshold:
            return None
        # Direction nette : dominance 1.8x
        if abs(vx) > abs(vy) * 1.8:
            result = Gesture.SWIPE_RIGHT if vx > 0 else Gesture.SWIPE_LEFT
        elif abs(vy) > abs(vx) * 1.8:
            result = Gesture.SWIPE_DOWN if vy > 0 else Gesture.SWIPE_UP
        else:
            return None
        self._last_t = t
        return result


class ZoomDetector:
    """Détecte un zoom en mesurant le changement de distance entre deux mains."""
    def __init__(self, delta: float = 0.10, cooldown: float = 0.5):
        self._prev_dist: float | None = None
        self._delta = delta
        self._cooldown = cooldown
        self._last_t = 0.0

    def update(self, pos1: tuple, pos2: tuple, t: float) -> "Gesture | None":
        dist = math.hypot(pos1[0] - pos2[0], pos1[1] - pos2[1])
        result = None
        if self._prev_dist is not None and t - self._last_t > self._cooldown:
            d = dist - self._prev_dist
            if abs(d) > self._delta:
                result = Gesture.ZOOM_IN if d > 0 else Gesture.ZOOM_OUT
                self._last_t = t
        self._prev_dist = dist
        return result

    def reset(self):
        self._prev_dist = None


class CircleDetector:
    """Détecte un geste circulaire de l'index (au moins un tour complet)."""

    def __init__(self, min_radius: float = 0.06, max_gap: float = 0.12,
                 min_pts: int = 20, cooldown: float = 1.5):
        self._buf: deque = deque(maxlen=90)
        self._min_radius = min_radius
        self._max_gap = max_gap
        self._min_pts = min_pts
        self._cooldown = cooldown
        self._last_t = 0.0

    def update(self, pos: tuple, t: float) -> bool:
        self._buf.append((pos, t))
        if t - self._last_t < self._cooldown:
            return False

        recent = [(p, pt) for p, pt in self._buf if t - pt < 2.0]
        if len(recent) < self._min_pts:
            return False

        pts = [p for p, _ in recent]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)

        avg_r = sum(math.hypot(p[0]-cx, p[1]-cy) for p in pts) / len(pts)
        if avg_r < self._min_radius:
            return False

        # Les 4 quadrants doivent être couverts (tour complet)
        quads = {(p[0] > cx, p[1] > cy) for p in pts}
        if len(quads) < 4:
            return False

        # Début et fin proches (boucle fermée)
        gap = math.hypot(pts[0][0]-pts[-1][0], pts[0][1]-pts[-1][1])
        if gap > self._max_gap:
            return False

        self._last_t = t
        self._buf.clear()
        return True

    def reset(self):
        self._buf.clear()


class GestureBuffer:
    """Exige qu'un geste soit cohérent sur plusieurs frames avant de l'émettre."""

    def __init__(self, size: int = 10, threshold: float = 0.65):
        self._buf: deque[Gesture] = deque(maxlen=size)
        self._threshold = threshold

    def update(self, gesture: Gesture) -> Gesture:
        self._buf.append(gesture)
        if len(self._buf) < 4:
            return Gesture.NONE
        counts: dict[Gesture, int] = {}
        for g in self._buf:
            counts[g] = counts.get(g, 0) + 1
        best = max(counts, key=counts.get)
        if counts[best] / len(self._buf) >= self._threshold:
            return best
        return Gesture.NONE

    def reset(self):
        self._buf.clear()


class GestureEngine:
    def __init__(self, frame_queue: queue.Queue, on_gesture, camera_index: int = 0, confidence: float = 0.7):
        self.frame_queue = frame_queue
        self.on_gesture = on_gesture
        self.camera_index = camera_index
        self.confidence = confidence
        self.running = False
        self.error: str | None = None
        self._thread: threading.Thread | None = None

    def start(self):
        self.running = True
        self.error = None
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self.running = False
        if self._thread:
            self._thread.join(timeout=3)

    def _is_extended(self, lms, tip: int, dip: int, pip: int, mcp: int) -> bool:
        # Ratio tip/pip depuis l'articulation MCP — invariant à l'orientation et à la taille
        tip_d = np.hypot(lms[tip].x - lms[mcp].x, lms[tip].y - lms[mcp].y)
        pip_d = np.hypot(lms[pip].x - lms[mcp].x, lms[pip].y - lms[mcp].y)
        return tip_d > pip_d * 1.7

    def _thumb_extended(self, lms) -> bool:
        tip, index_mcp, wrist = lms[4], lms[5], lms[0]
        tip_to_index = np.hypot(tip.x - index_mcp.x, tip.y - index_mcp.y)
        wrist_to_index = np.hypot(wrist.x - index_mcp.x, wrist.y - index_mcp.y)
        return tip_to_index > wrist_to_index * 0.65

    def _index_extended_enough(self, lms) -> bool:
        tip_to_mcp = np.hypot(lms[8].x - lms[5].x, lms[8].y - lms[5].y)
        wrist_to_mcp = np.hypot(lms[0].x - lms[5].x, lms[0].y - lms[5].y)
        return tip_to_mcp > wrist_to_mcp * 0.6

    def _classify(self, lms) -> Gesture:
        pinch_dist = float(np.hypot(lms[4].x - lms[8].x, lms[4].y - lms[8].y))
        if pinch_dist < 0.06 and self._index_extended_enough(lms):
            return Gesture.PINCH

        fingers = [
            self._is_extended(lms, 8,  7,  6,  5),
            self._is_extended(lms, 12, 11, 10, 9),
            self._is_extended(lms, 16, 15, 14, 13),
            self._is_extended(lms, 20, 19, 18, 17),
        ]
        thumb = self._thumb_extended(lms)
        n = sum(fingers)

        if n >= 3:
            return Gesture.OPEN_HAND
        if n == 2 and fingers[0] and fingers[1]:
            return Gesture.PEACE
        if fingers[0] and not fingers[1]:
            return Gesture.INDEX_POINT
        if n == 0 and thumb:
            return Gesture.THUMBS_UP
        if n == 0:
            return Gesture.FIST
        return Gesture.NONE

    def _push_frame(self, frame, label: str):
        try:
            self.frame_queue.put_nowait((frame, label))
        except queue.Full:
            try:
                self.frame_queue.get_nowait()
                self.frame_queue.put_nowait((frame, label))
            except queue.Empty:
                pass

    def _select_gesture(self, hand_results, zoom, circle=False, clutch=False):
        """
        Priorité :
        0. Clutch (pause globale) / Circle (geste spécial)
        1. Zoom deux mains
        2. Swipe (instantané)
        3. INDEX_POINT (souris, continu)
        4. Premier geste non-NONE
        """
        if clutch:
            return Gesture.CLUTCH, None, 0.0, 0.0
        if circle:
            return Gesture.CIRCLE, None, 0.0, 0.0
        if zoom:
            return zoom, None, 0.0, 0.0
        for g, pos, vx, vy in hand_results:
            if g in (Gesture.SWIPE_LEFT, Gesture.SWIPE_RIGHT,
                     Gesture.SWIPE_UP, Gesture.SWIPE_DOWN):
                return g, pos, vx, vy
        for g, pos, vx, vy in hand_results:
            if g == Gesture.INDEX_POINT:
                return g, pos, vx, vy
        for g, pos, vx, vy in hand_results:
            if g != Gesture.NONE:
                return g, pos, vx, vy
        return Gesture.NONE, None, 0.0, 0.0

    def _run(self):
        if not os.path.exists(MODEL_PATH):
            self.error = "Modèle hand_landmarker.task introuvable."
            self.running = False
            return

        base_options = python.BaseOptions(model_asset_path=MODEL_PATH)
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            num_hands=2,
            min_hand_detection_confidence=self.confidence,
            min_hand_presence_confidence=self.confidence,
            min_tracking_confidence=self.confidence,
        )

        cap = cv2.VideoCapture(self.camera_index)
        if not cap.isOpened():
            self.error = f"Impossible d'ouvrir la caméra {self.camera_index}"
            self.running = False
            return

        bufs: dict[str, GestureBuffer] = {
            "Left":  GestureBuffer(size=8, threshold=0.65),
            "Right": GestureBuffer(size=8, threshold=0.65),
        }
        vel_trackers: dict[str, VelocityTracker] = {
            "Left":  VelocityTracker(),
            "Right": VelocityTracker(),
        }
        swipe_detectors: dict[str, SwipeDetector] = {
            "Left":  SwipeDetector(threshold=1.0, cooldown=0.7),
            "Right": SwipeDetector(threshold=1.0, cooldown=0.7),
        }
        zoom_det = ZoomDetector(delta=0.10, cooldown=0.5)
        circle_det = CircleDetector()
        _clutch_counter = 0
        _clutch_emitted = False
        start_ms = int(time.time() * 1000)

        try:
            with vision.HandLandmarker.create_from_options(options) as landmarker:
                while self.running:
                    ret, frame = cap.read()
                    if not ret:
                        time.sleep(0.5)
                        continue

                    t = time.time()
                    frame = cv2.flip(frame, 1)
                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

                    timestamp_ms = int(t * 1000) - start_ms
                    result = landmarker.detect_for_video(mp_image, timestamp_ms)

                    detected_labels: set[str] = set()
                    hand_results = []
                    wrist_positions: list[tuple] = []

                    fh, fw = frame.shape[:2]
                    hud_hands = []

                    for i, lms in enumerate(result.hand_landmarks):
                        hand_label = result.handedness[i][0].category_name
                        detected_labels.add(hand_label)

                        raw_gesture = self._classify(lms)
                        gesture = bufs[hand_label].update(raw_gesture)

                        wrist_pos = (lms[0].x, lms[0].y)
                        index_pos = (lms[8].x, lms[8].y)
                        wrist_positions.append(wrist_pos)

                        vel_trackers[hand_label].update(wrist_pos, t)
                        vx, vy = vel_trackers[hand_label].velocity()

                        swipe = None
                        if gesture not in (Gesture.INDEX_POINT,):
                            swipe = swipe_detectors[hand_label].check(vx, vy, t)

                        pts = [(int(lm.x * fw), int(lm.y * fh)) for lm in lms]
                        final_gesture = swipe if swipe else gesture
                        glabel = GESTURE_LABELS[final_gesture]

                        hud_hands.append((lms, final_gesture, hand_label, pts, glabel))
                        hand_results.append((final_gesture, index_pos if gesture == Gesture.INDEX_POINT else wrist_pos, vx, vy))

                    # Réinitialise les trackers des mains absentes
                    for label in ("Left", "Right"):
                        if label not in detected_labels:
                            bufs[label].reset()
                            vel_trackers[label].reset()
                    if len(detected_labels) < 2:
                        zoom_det.reset()

                    # Zoom deux mains
                    zoom = None
                    if len(wrist_positions) == 2:
                        zoom = zoom_det.update(wrist_positions[0], wrist_positions[1], t)

                    # Circle — tracke la position de l'index quand il pointe
                    circle_now = False
                    for g, pos_h, _, _ in hand_results:
                        if g == Gesture.INDEX_POINT and pos_h:
                            if circle_det.update(pos_h, t):
                                circle_now = True
                            break

                    # Clutch — deux poings simultanés pendant ~15 frames
                    fist_count = sum(1 for g, _, _, _ in hand_results if g == Gesture.FIST)
                    if fist_count >= 2 and len(hand_results) >= 2:
                        _clutch_counter += 1
                        if _clutch_counter >= 15 and not _clutch_emitted:
                            clutch_now = True
                            _clutch_emitted = True
                        else:
                            clutch_now = False
                    else:
                        _clutch_counter = 0
                        _clutch_emitted = False
                        clutch_now = False

                    # Sélection du geste dominant
                    gesture, pos, vx, vy = self._select_gesture(
                        hand_results, zoom, circle_now, clutch_now
                    )

                    # Rendu HUD
                    frame = hud.draw_hud(frame, hud_hands,
                                         GESTURE_LABELS[gesture] if gesture != Gesture.NONE else "")

                    # Label UI
                    if len(hand_results) == 2:
                        label_str = f"{GESTURE_LABELS[hand_results[0][0]]}  |  {GESTURE_LABELS[hand_results[1][0]]}"
                    elif hand_results:
                        label_str = GESTURE_LABELS[hand_results[0][0]]
                    else:
                        label_str = "Aucun"

                    self._push_frame(frame.copy(), label_str)
                    self.on_gesture(gesture, pos, {"vel": (vx, vy)})

        except Exception as e:
            import traceback
            traceback.print_exc()
            self.error = str(e)
            self.running = False
        finally:
            cap.release()
