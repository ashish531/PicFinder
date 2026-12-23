import io
import os
import pickle
import threading
from urllib.parse import quote

import numpy as np
import face_recognition
from PIL import Image, ImageOps

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Photos ka folder (baad mein hum yahan asli folder ka path likhenge)
PHOTOS_FOLDER = r"C:\Users\ashis\Desktop\Camera Photos"
INDEX_FILE = os.path.join(BASE_DIR, "face_index.pkl")
TOLERANCE = 0.42
EXTENSIONS = (".jpg", ".jpeg", ".png")

_index = None
_index_stamp = None
_lock = threading.Lock()


def prepare_image(img):
    img = ImageOps.exif_transpose(img)
    img = img.convert("RGB")
    img.thumbnail((1200, 1200))
    return np.array(img)


def get_index():
    """Saved index file se fingerprints padhta hai. File badle to dobara padh leta hai."""
    global _index, _index_stamp
    with _lock:
        stamp = os.path.getmtime(INDEX_FILE) if os.path.exists(INDEX_FILE) else None
        if _index is None or stamp != _index_stamp:
            names = []
            encodings = []
            if stamp is not None:
                with open(INDEX_FILE, "rb") as f:
                    cache = pickle.load(f)
                for rel, entry in cache.items():
                    for enc in entry["encodings"]:
                        names.append(rel)
                        encodings.append(enc)
            _index = (names, encodings)
            _index_stamp = stamp
        return _index


def find_matches(image_bytes):
    try:
        selfie_image = prepare_image(Image.open(io.BytesIO(image_bytes)))
    except Exception:
        return {"ok": False, "message": "Ye image file sahi nahi lag rahi.", "matches": []}

    selfie_encodings = face_recognition.face_encodings(selfie_image)
    if len(selfie_encodings) == 0:
        return {
            "ok": False,
            "message": "Selfie mein chehra nahi mila. Saaf roshni mein dobara try karo.",
            "matches": [],
        }

    names, encodings = get_index()
    if not encodings:
        return {
            "ok": False,
            "message": "Photos ka index abhi taiyar nahi hai. Pehle build_index.py chalao.",
            "matches": [],
        }

    best = {}
    distances = face_recognition.face_distance(encodings, selfie_encodings[0])
    for rel, dist in zip(names, distances):
        if dist <= TOLERANCE and (rel not in best or dist < best[rel]):
            best[rel] = float(dist)

    matches = [
        {"filename": rel, "url": "/photos/" + quote(rel), "distance": round(d, 2)}
        for rel, d in sorted(best.items(), key=lambda item: item[1])
    ]
    return {"ok": True, "message": f"{len(matches)} photos mili.", "matches": matches}

def find_matches_for_encoding(reference_encodings):
    names, encodings = get_index()
    if not encodings:
        return {"ok": False, "message": "The photo index is not ready yet.", "matches": []}

    all_distances = [
        face_recognition.face_distance(encodings, ref) for ref in reference_encodings
    ]

    best = {}
    for i, rel in enumerate(names):
        dist = min(float(d[i]) for d in all_distances)
        if dist <= TOLERANCE and (rel not in best or dist < best[rel]):
            best[rel] = dist

    matches = [
        {"filename": rel, "url": "/photos/" + quote(rel), "distance": round(d, 2)}
        for rel, d in sorted(best.items(), key=lambda item: item[1])
    ]
    return {"ok": True, "message": f"{len(matches)} photos found.", "matches": matches}
