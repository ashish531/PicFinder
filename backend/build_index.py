import os
import pickle
import time

import face_recognition
from PIL import Image

from face_search import PHOTOS_FOLDER, INDEX_FILE, EXTENSIONS, prepare_image


def save_cache(cache):
    temp_file = INDEX_FILE + ".tmp"
    with open(temp_file, "wb") as f:
        pickle.dump(cache, f)
    os.replace(temp_file, INDEX_FILE)


# 1) Purana index (agar pehle se bana hai)
cache = {}
if os.path.exists(INDEX_FILE):
    with open(INDEX_FILE, "rb") as f:
        cache = pickle.load(f)

# 2) Folder ki saari photos dhundo
found = {}
for folder, _, files in os.walk(PHOTOS_FOLDER):
    for name in files:
        if name.lower().endswith(EXTENSIONS):
            path = os.path.join(folder, name)
            rel = os.path.relpath(path, PHOTOS_FOLDER).replace("\\", "/")
            found[rel] = path

# 3) Jo photos ab folder mein nahi hain, unhe index se hatao
for rel in list(cache):
    if rel not in found:
        del cache[rel]

# 4) Sirf nayi ya badli hui photos process karo
todo = []
for rel, path in found.items():
    stamp = os.path.getmtime(path)
    if rel not in cache or cache[rel]["mtime"] != stamp:
        todo.append((rel, path, stamp))

print(f"Folder: {PHOTOS_FOLDER}")
print(f"Kul photos: {len(found)} | Pehle se ready: {len(found) - len(todo)} | Ab banani hain: {len(todo)}")

start = time.time()
try:
    for number, (rel, path, stamp) in enumerate(todo, start=1):
        try:
            image = prepare_image(Image.open(path))
            locations = face_recognition.face_locations(image)
            encodings = face_recognition.face_encodings(image, known_face_locations=locations)
        except Exception as e:
            print(f"[{number}/{len(todo)}] Skip: {rel} ({e})")
            continue
        cache[rel] = {"mtime": stamp, "encodings": encodings}
        print(f"[{number}/{len(todo)}] {rel} - {len(encodings)} chehre")
        if number % 25 == 0:
            save_cache(cache)
except KeyboardInterrupt:
    print("\nRok diya gaya. Ab tak ka kaam save kar raha hoon...")

save_cache(cache)
total_faces = sum(len(e["encodings"]) for e in cache.values())
print(f"\nKhatam! {len(cache)} photos, {total_faces} chehre index mein. Time: {int(time.time() - start)} sec")