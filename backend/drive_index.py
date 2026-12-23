import os
import pickle
import threading
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed

import face_recognition
import requests

from drive_client import DRIVE_API, DriveError, _api_key, collect_images, extract_folder_id
from face_search import TOLERANCE
from face_worker import encode_image_bytes

# Agar scan mein "BrokenProcessPool" jaisi dikkat aaye, to ise False kar do
USE_PROCESSES = True

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INDEX_DIR = os.path.join(BASE_DIR, "drive_indexes")
os.makedirs(INDEX_DIR, exist_ok=True)

JOBS = {}
_jobs_lock = threading.Lock()

BAD_LINK = {"ok": False, "message": "Ye Google Drive folder ka link sahi nahi lag raha."}


def _index_path(folder_id):
    return os.path.join(INDEX_DIR, f"{folder_id}.pkl")


def _load_cache(folder_id):
    path = _index_path(folder_id)
    if os.path.exists(path):
        with open(path, "rb") as f:
            return pickle.load(f)
    return {}


def _save_cache(folder_id, cache):
    path = _index_path(folder_id)
    temp = path + ".tmp"
    with open(temp, "wb") as f:
        pickle.dump(cache, f)
    os.replace(temp, path)


def _worker_count():
    cores = os.cpu_count() or 2
    return max(1, min(6, cores - 1))


def _download(file_id, key, thumbnail_link=None):
    # Pehle chhota (thumbnail) version try karo: tez hai aur limit kam use karta hai
    if thumbnail_link:
        try:
            url = thumbnail_link.rsplit("=s", 1)[0] + "=s1200"
            response = requests.get(url, timeout=60)
            content_type = response.headers.get("content-type", "")
            if response.status_code == 200 and content_type.startswith("image/"):
                return response.content
        except requests.RequestException:
            pass

    # Thumbnail na mile to original download karo
    wait = 2
    for attempt in range(4):
        response = requests.get(
            f"{DRIVE_API}/{file_id}",
            params={"alt": "media", "key": key},
            timeout=120,
        )
        if response.status_code == 200:
            return response.content

        reason = ""
        message = ""
        try:
            error = response.json()["error"]
            message = str(error.get("message", ""))[:100]
            reason = error["errors"][0]["reason"]
        except Exception:
            pass

        retryable = response.status_code in (429, 500, 502, 503, 504) or reason in (
            "rateLimitExceeded",
            "userRateLimitExceeded",
            "backendError",
        )
        if retryable and attempt < 3:
            time.sleep(wait)
            wait *= 2
            continue
        raise DriveError(f"HTTP {response.status_code} {reason} {message}".strip())


def _process_item(item, key, pool):
    # Download thread mein hota hai, chehre ka kaam pool mein (alag CPU core par)
    data = _download(item["id"], key, item.get("thumbnailLink"))
    return pool.submit(encode_image_bytes, data).result()


def _run_job(folder_id):
    job = JOBS[folder_id]
    try:
        key = _api_key()
        images, _ = collect_images(folder_id, key)
        cache = _load_cache(folder_id)

        current_ids = {item["id"] for item in images}
        for old_id in list(cache):
            if old_id not in current_ids:
                del cache[old_id]

        todo = [item for item in images if item["id"] not in cache]
        job["total"] = len(images)
        job["done"] = len(images) - len(todo)
        job["status"] = "running"

        workers = _worker_count()
        started = time.time()

        if todo:
            pool_class = ProcessPoolExecutor if USE_PROCESSES else ThreadPoolExecutor
            with pool_class(max_workers=workers) as pool:
                with ThreadPoolExecutor(max_workers=workers * 2) as threads:
                    futures = {
                        threads.submit(_process_item, item, key, pool): item for item in todo
                    }
                    for number, future in enumerate(as_completed(futures), start=1):
                        item = futures[future]
                        try:
                            encodings = future.result()
                            cache[item["id"]] = {"name": item["name"], "encodings": encodings}
                        except Exception as e:
                            job["failed"] += 1
                            detail = str(e) if isinstance(e, DriveError) else ""
                            print(f"Skip: {item['name']} ({type(e).__name__} {detail})")
                        job["done"] += 1
                        if number % 25 == 0:
                            _save_cache(folder_id, cache)

        _save_cache(folder_id, cache)
        job["status"] = "done"
        print(
            f"Scan finished: {len(todo)} photos in {int(time.time() - started)} sec "
            f"({workers} workers)"
        )
    except Exception as e:
        job["status"] = "error"
        if isinstance(e, DriveError):
            job["message"] = str(e)
        else:
            job["message"] = "Indexing mein dikkat aayi. Backend terminal check karo."
        print(f"Indexing error: {type(e).__name__}")


def get_status(folder_id):
    job = JOBS.get(folder_id)
    if job:
        return dict(job)
    cache = _load_cache(folder_id)
    if cache:
        return {"status": "saved", "total": len(cache), "done": len(cache), "failed": 0, "message": ""}
    return {"status": "not_started", "total": 0, "done": 0, "failed": 0, "message": ""}


def start_indexing(link):
    folder_id = extract_folder_id(link)
    if not folder_id:
        return BAD_LINK
    with _jobs_lock:
        job = JOBS.get(folder_id)
        if job and job["status"] in ("starting", "running"):
            return {"ok": True, "folder_id": folder_id, **job}
        JOBS[folder_id] = {"status": "starting", "total": 0, "done": 0, "failed": 0, "message": ""}
        threading.Thread(target=_run_job, args=(folder_id,), daemon=True).start()
        return {"ok": True, "folder_id": folder_id, **JOBS[folder_id]}


def index_status(link):
    folder_id = extract_folder_id(link)
    if not folder_id:
        return BAD_LINK
    return {"ok": True, "folder_id": folder_id, **get_status(folder_id)}


def search_folder_by_encoding(link, reference_encodings):
    folder_id = extract_folder_id(link)
    if not folder_id:
        return {**BAD_LINK, "matches": []}

    cache = _load_cache(folder_id)
    if not cache:
        return {"ok": False, "message": "This folder has not been scanned yet.", "matches": []}

    file_ids = []
    encodings = []
    for file_id, entry in cache.items():
        for enc in entry["encodings"]:
            file_ids.append(file_id)
            encodings.append(enc)

    best = {}
    if encodings:
        all_distances = [
            face_recognition.face_distance(encodings, ref) for ref in reference_encodings
        ]
        for i, file_id in enumerate(file_ids):
            dist = min(float(d[i]) for d in all_distances)
            if dist <= TOLERANCE and (file_id not in best or dist < best[file_id]):
                best[file_id] = dist

    matches = [
        {
            "file_id": fid,
            "filename": cache[fid]["name"],
            "thumb_url": f"https://drive.google.com/thumbnail?id={fid}&sz=w800",
            "view_url": f"https://drive.google.com/file/d/{fid}/view",
            "distance": round(d, 2),
        }
        for fid, d in sorted(best.items(), key=lambda item: item[1])
    ]

    status = get_status(folder_id)
    partial = status["status"] in ("starting", "running")
    message = f"{len(matches)} photos found."
    if partial:
        message += " Scanning is still running, so the result may be incomplete."
    return {"ok": True, "partial": partial, "message": message, "matches": matches}

def start_indexing_limited(link, max_photos=0, max_scans=0):
    folder_id = extract_folder_id(link)
    if not folder_id:
        return BAD_LINK

    existing = JOBS.get(folder_id)
    if existing and existing["status"] in ("starting", "running"):
        return start_indexing(link)

    if max_scans:
        running = sum(1 for j in JOBS.values() if j["status"] in ("starting", "running"))
        if running >= max_scans:
            return {
                "ok": False,
                "message": "The server is busy scanning another folder. Please try again in a few minutes.",
            }

    if max_photos:
        try:
            images, _ = collect_images(folder_id, _api_key())
        except DriveError as e:
            return {"ok": False, "message": str(e)}
        except requests.RequestException:
            return {"ok": False, "message": "Could not reach Google Drive. Please try again."}
        if len(images) > max_photos:
            return {
                "ok": False,
                "message": f"This folder has {len(images)} photos. The limit is {max_photos}.",
            }

    return start_indexing(link)