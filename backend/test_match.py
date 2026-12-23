import os
import numpy as np
import face_recognition
from PIL import Image, ImageOps

SELFIE = "my_selfie.jpg"
PHOTOS_FOLDER = "test_photos"
TOLERANCE = 0.5  # chhota number = zyada strict matching
EXTENSIONS = (".jpg", ".jpeg", ".png")


def load_image(path):
    img = Image.open(path)
    img = ImageOps.exif_transpose(img)  # phone photos ko seedha karta hai
    img = img.convert("RGB")
    img.thumbnail((1200, 1200))  # badi photos ko chhota karta hai (tez chalne ke liye)
    return np.array(img)


# 1) Selfie ka chehra pehchano
selfie_image = load_image(SELFIE)
selfie_encodings = face_recognition.face_encodings(selfie_image)

if len(selfie_encodings) == 0:
    print("Selfie mein koi chehra nahi mila. Doosri selfie try karo.")
    raise SystemExit

if len(selfie_encodings) > 1:
    print("Selfie mein 1 se zyada chehre mile, pehle wala use kar raha hoon.")

selfie_encoding = selfie_encodings[0]
print("Selfie ka chehra mil gaya. Ab photos check kar raha hoon...\n")

# 2) Folder ki saari photos check karo
total = 0
with_faces = 0
matches = []

for folder, _, files in os.walk(PHOTOS_FOLDER):
    for name in files:
        if not name.lower().endswith(EXTENSIONS):
            continue
        path = os.path.join(folder, name)
        total += 1
        try:
            image = load_image(path)
            locations = face_recognition.face_locations(image)
            encodings = face_recognition.face_encodings(image, known_face_locations=locations)
        except Exception as e:
            print(f"Skip: {name} ({e})")
            continue

        if len(encodings) == 0:
            continue
        with_faces += 1

        distances = face_recognition.face_distance(encodings, selfie_encoding)
        best = float(min(distances))
        if best <= TOLERANCE:
            matches.append((best, path))

# 3) Result dikhao
print(f"Kul photos: {total}")
print(f"Jinme chehra mila: {with_faces}")
print(f"Tumse match hui: {len(matches)}\n")

for distance, path in sorted(matches):
    print(f"{path}  (distance: {distance:.2f})")