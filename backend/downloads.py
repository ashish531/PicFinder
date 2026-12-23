import os
import secrets
import tempfile
import threading
import time
import zipfile

import requests

from drive_client import DRIVE_API, DriveError, _api_key
from face_search import PHOTOS_FOLDER

ZIP_DIR = os.path.join(tempfile.gettempdir(), "findmyphotos_zips")
os.makedirs(ZIP_DIR, exist_ok=True)

MAX_FILES = 300
JOB_LIFETIME = 30 * 60  # 30 minute baad purani zip hat jati hai

JOBS = {}
_lock = threading.Lock()


def _cleanup(now):
    for job_id in [j for j, job in JOBS.items() if now - job["created"] > JOB_LIFETIME]:
        path = JOBS[job_id].get("path")
        if path and os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass
        del JOBS[job_id]


def _fetch_drive_file(file_id, key):
    # Pehle original photo try karo
    try:
        response = requests.get(
            f"{DRIVE_API}/{file_id}",
            params={"alt": "media", "key": key},
            timeout=120,
        )
        if response.status_code == 200:
            return response.content
    except requests.RequestException:
        pass

    # Original na mile to thoda chhota version
    try:
        response = requests.get(
            "https://drive.google.com/thumbnail",
            params={"id": file_id, "sz": "w2000"},
            timeout=60,
        )
        content_type = response.headers.get("content-type", "")
        if response.status_code == 200 and content_type.startswith("image/"):
            return response.content
    except requests.RequestException:
        pass

    return None


def _build_zip(job_id, items, key):
    job = JOBS[job_id]
    path = os.path.join(ZIP_DIR, f"{job_id}.zip")
    try:
        with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as zf:
            for number, item in enumerate(items, start=1):
                name = f"{number:03d}_{item['name']}"
                try:
                    if item["kind"] == "local":
                        zf.write(item["path"], name)
                    else:
                        data = _fetch_drive_file(item["file_id"], key)
                        if data is None:
                            raise ValueError("download failed")
                        zf.writestr(name, data)
                except Exception:
                    job["failed"] += 1
                job["done"] += 1

        if job["failed"] >= job["total"]:
            job["status"] = "error"
            job["message"] = "Could not download these photos."
        else:
            job["path"] = path
            job["status"] = "done"
    except Exception as e:
        job["status"] = "error"
        job["message"] = "Could not build the zip file."
        print(f"Zip error: {type(e).__name__}")


def _start(items, key=None):
    if not items:
        return {"ok": False, "message": "No photos to download."}
    items = items[:MAX_FILES]
    now = time.time()
    job_id = secrets.token_urlsafe(16)
    with _lock:
        _cleanup(now)
        JOBS[job_id] = {
            "status": "running",
            "total": len(items),
            "done": 0,
            "failed": 0,
            "message": "",
            "created": now,
            "path": None,
        }
    threading.Thread(target=_build_zip, args=(job_id, items, key), daemon=True).start()
    return {"ok": True, "job": job_id, "total": len(items)}


def start_local_zip(matches):
    root = os.path.normpath(PHOTOS_FOLDER)
    items = []
    for m in matches:
        path = os.path.normpath(os.path.join(PHOTOS_FOLDER, m["filename"]))
        if path.startswith(root) and os.path.isfile(path):
            items.append({"kind": "local", "path": path, "name": os.path.basename(m["filename"])})
    return _start(items)


def start_drive_zip(matches):
    try:
        key = _api_key()
    except DriveError as e:
        return {"ok": False, "message": str(e)}
    items = [{"kind": "drive", "file_id": m["file_id"], "name": m["filename"]} for m in matches]
    return _start(items, key)


def get_job_status(job_id):
    job = JOBS.get(job_id)
    if not job:
        return {"ok": False, "message": "This download has expired. Please start again."}
    return {
        "ok": True,
        "status": job["status"],
        "total": job["total"],
        "done": job["done"],
        "failed": job["failed"],
        "message": job["message"],
    }


def get_job_file(job_id):
    job = JOBS.get(job_id)
    if job and job["status"] == "done" and job["path"] and os.path.exists(job["path"]):
        return job["path"]
    return None