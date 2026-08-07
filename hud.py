import cv2
import numpy as np
import math
import time

CYAN       = (255, 210, 0)
CYAN_DIM   = (60,  45,  0)
ORANGE     = (0,   160, 255)

HAND_COLORS = {"Left": CYAN, "Right": ORANGE}

HAND_CONNECTIONS = [
    (0,1),(1,2),(2,3),(3,4),
    (0,5),(5,6),(6,7),(7,8),
    (0,9),(9,10),(10,11),(11,12),
    (0,13),(13,14),(14,15),(15,16),
    (0,17),(17,18),(18,19),(19,20),
    (5,9),(9,13),(13,17),
]

_last_action_time = [time.time()]


def notify_action():
    _last_action_time[0] = time.time()


def _hand_hud(frame, lms, gesture_label: str, hand_label: str, pts, h, w, t):
    if not pts:
        return

    color = HAND_COLORS.get(hand_label, CYAN)

    # Squelette
    for a, b in HAND_CONNECTIONS:
        if a < len(pts) and b < len(pts):
            cv2.line(frame, pts[a], pts[b], color, 1, cv2.LINE_AA)

    # Dots pulsants sur les bouts des doigts
    for tip_idx in [4, 8, 12, 16, 20]:
        if tip_idx < len(pts):
            p = 0.5 + 0.5 * math.sin(t * 7 + tip_idx * 1.3)
            rd = int(3 + 3 * p)
            cv2.circle(frame, pts[tip_idx], rd, color, -1, cv2.LINE_AA)

    # Joints intermédiaires (plus petits)
    for i, pt in enumerate(pts):
        if i not in (4, 8, 12, 16, 20):
            cv2.circle(frame, pt, 3, color, -1, cv2.LINE_AA)

    # Arc rotatif autour de la main
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    cx = (min(xs) + max(xs)) // 2
    cy = (min(ys) + max(ys)) // 2
    r  = max(max(xs) - min(xs), max(ys) - min(ys)) // 2 + 20
    a1 = int((t * 90) % 360)
    cv2.ellipse(frame, (cx, cy), (r, r),      a1,  0, 250, color,     1, cv2.LINE_AA)
    cv2.ellipse(frame, (cx, cy), (r + 7, r + 7), -int(a1 * 0.7), 20, 180,
                (color[0]//2, color[1]//2, color[2]//2), 1, cv2.LINE_AA)

    # Réticule de visée sur l'index quand on pointe
    if gesture_label == "Index pointé" and len(pts) > 8:
        x, y = pts[8]
        pulse = 0.5 + 0.5 * math.sin(t * 9)
        r_out = int(14 + 5 * pulse)
        cv2.circle(frame, (x, y), r_out, color, 1, cv2.LINE_AA)
        gap, sz = 6, 18
        for dx, dy in [(1,0),(-1,0),(0,1),(0,-1)]:
            cv2.line(frame, (x+dx*gap, y+dy*gap), (x+dx*sz, y+dy*sz), color, 1, cv2.LINE_AA)
        cv2.circle(frame, (x, y), 2, color, -1, cv2.LINE_AA)


def draw_hud(frame, hands_data, gesture_label_display: str) -> np.ndarray:
    """
    hands_data : list de (lms, gesture, hand_label, pts, glabel)
    """
    t = time.time()
    h, w = frame.shape[:2]

    for lms, gesture, hand_label, pts, glabel in hands_data:
        _hand_hud(frame, lms, glabel, hand_label, pts, h, w, t)

    return frame
