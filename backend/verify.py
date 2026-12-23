import io
import secrets
import threading
import time

import face_recognition
from PIL import Image

from face_search import prepare_image

# Photo aur selfie ek hi insaan ke hain ya nahi (chhota number = zyada strict)
VERIFY_TOLERANCE = 0.5
# Verification kitni der tak chalega (seconds)
TOKEN_LIFETIME = 10 * 60

_tokens = {}
_lock = threading.Lock()


def _single_face_encoding(image_bytes, label):
    try:
        image = prepare_image(Image.open(io.BytesIO(image_bytes)))
    except Exception:
        return None, f"The {label} is not a valid image file."

    locations = face_recognition.face_locations(image)
    if len(locations) == 0:
        return None, f"No face found in the {label}. Use a clear, close-up photo in good light."
    if len(locations) > 1:
        return None, f"More than one face found in the {label}. Use a photo with only you in it."

    encoding = face_recognition.face_encodings(image, known_face_locations=locations)[0]
    return encoding, ""


def _purge(now):
    for key in [k for k, v in _tokens.items() if v["expires"] < now]:
        del _tokens[key]


def verify_and_issue_token(photo_bytes, selfie_bytes):
    photo_encoding, error = _single_face_encoding(photo_bytes, "photo")
    if error:
        return {"ok": False, "message": error}

    selfie_encoding, error = _single_face_encoding(selfie_bytes, "selfie")
    if error:
        return {"ok": False, "message": error}

    distance = float(face_recognition.face_distance([photo_encoding], selfie_encoding)[0])
    if distance > VERIFY_TOLERANCE:
        return {"ok": False, "message": "Your selfie and photo do not look like the same person."}

    token = secrets.token_urlsafe(24)
    now = time.time()
    with _lock:
        _purge(now)
        _tokens[token] = {"encodings": [selfie_encoding, photo_encoding], "expires": now + TOKEN_LIFETIME}
    return {"ok": True, "token": token, "message": "Verified"}


def get_encoding(token):
    now = time.time()
    with _lock:
        _purge(now)
        entry = _tokens.get(token)
        if entry:
            return entry["encodings"]
    return None