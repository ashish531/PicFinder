import threading
import time

_hits = {}
_lock = threading.Lock()


def allowed(key, limit, window_seconds):
    """True deta hai agar is key ne window mein limit se kam baar try kiya hai."""
    now = time.time()
    with _lock:
        hits = [t for t in _hits.get(key, []) if now - t < window_seconds]
        if len(hits) >= limit:
            _hits[key] = hits
            return False
        hits.append(now)
        _hits[key] = hits
        return True