import threading
import time

try:
    import winsound
    _OK = True
except ImportError:
    _OK = False

_last = [0.0]
_MIN_GAP = 0.08


def _beep(freq: int, dur: int):
    if _OK:
        try:
            winsound.Beep(max(37, min(32767, freq)), dur)
        except Exception:
            pass


def _play(seq):
    """Play a sequence of (freq, dur, delay_after) in a daemon thread."""
    def _run():
        for freq, dur, gap in seq:
            _beep(freq, dur)
            if gap:
                time.sleep(gap)
    t = threading.Thread(target=_run, daemon=True)
    t.start()


_SOUNDS = {
    "fist":       [(380, 55, 0)],
    "peace":      [(700, 35, 0.03), (1050, 50, 0)],
    "thumbs_up":  [(500, 25, 0.03), (750, 25, 0.03), (1100, 60, 0)],
    "pinch":      [(950, 35, 0)],
    "open_hand":  [(600, 30, 0)],
    "activate":   [(880, 40, 0.04), (1320, 60, 0)],
}


def play(name: str):
    now = time.monotonic()
    if now - _last[0] < _MIN_GAP:
        return
    _last[0] = now
    seq = _SOUNDS.get(name)
    if seq:
        _play(seq)
