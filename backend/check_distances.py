import os
import pickle
import sys

import face_recognition
from PIL import Image

from drive_client import extract_folder_id
from face_search import TOLERANCE, prepare_image

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SHOW_UPTO = 0.60

if len(sys.argv) < 3:
    print('Use karo: python check_distances.py "DRIVE_LINK" selfie1.jpg selfie2.jpg')
    raise SystemExit

folder_id = extract_folder_id(sys.argv[1])
if not folder_id:
    print("Drive link sahi nahi lag raha.")
    raise SystemExit

index_path = os.path.join(BASE_DIR, "drive_indexes", f"{folder_id}.pkl")
if not os.path.exists(index_path):
    print("Is folder ka index nahi mila. Pehle website ya /docs se scan karo.")
    raise SystemExit

with open(index_path, "rb") as f:
    cache = pickle.load(f)

selfies = []
for path in sys.argv[2:]:
    try:
        image = prepare_image(Image.open(path))
    except Exception as e:
        print(f"{path}: file nahi khuli ({type(e).__name__}), ise chhod raha hoon")
        continue
    found = face_recognition.face_encodings(image)
    if not found:
        print(f"{path}: chehra nahi mila, ise chhod raha hoon")
        continue
    selfies.append((path, found[0]))

if not selfies:
    print("Koi selfie use nahi ho payi.")
    raise SystemExit

rows = []
for file_id, entry in cache.items():
    best = None
    for enc in entry["encodings"]:
        for path, selfie_enc in selfies:
            dist = float(face_recognition.face_distance([enc], selfie_enc)[0])
            if best is None or dist < best[0]:
                best = (dist, path)
    if best is not None and best[0] <= SHOW_UPTO:
        rows.append((best[0], entry["name"], best[1]))

rows.sort()
print(f"\nSelfies: {', '.join(os.path.basename(p) for p, _ in selfies)}")
print(f"Abhi ki limit: {TOLERANCE} | Dikha raha hoon: {SHOW_UPTO} tak\n")

crossed = False
for dist, name, selfie_path in rows:
    if not crossed and dist > TOLERANCE:
        print(f"------ yahan se neeche ki photos abhi ki limit ({TOLERANCE}) ke BAHAR hain ------")
        crossed = True
    print(f"{dist:.2f}  {name}  ({os.path.basename(selfie_path)})")

inside = sum(1 for r in rows if r[0] <= TOLERANCE)
print(f"\nLimit ke andar: {inside} | Limit ke bahar (par {SHOW_UPTO} tak): {len(rows) - inside}")