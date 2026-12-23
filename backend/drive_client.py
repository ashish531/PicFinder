
import os
import re

import requests
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

DRIVE_API = "https://www.googleapis.com/drive/v3/files"
FOLDER_MIME = "application/vnd.google-apps.folder"
IMAGE_MIMES = ("image/jpeg", "image/png")


class DriveError(Exception):
    pass


def extract_folder_id(link):
    link = link.strip()
    match = re.search(r"/folders/([A-Za-z0-9_-]+)", link)
    if match:
        return match.group(1)
    match = re.search(r"[?&]id=([A-Za-z0-9_-]+)", link)
    if match:
        return match.group(1)
    return None


def _api_key():
    key = os.environ.get("GOOGLE_API_KEY")
    if not key:
        raise DriveError("GOOGLE_API_KEY .env file mein nahi mili.")
    return key


def _list_children(folder_id, key):
    items = []
    page_token = None
    while True:
        params = {
            "q": f"'{folder_id}' in parents and trashed = false",
            "fields": "nextPageToken, files(id, name, mimeType, size, thumbnailLink)",
            "pageSize": 1000,
            "key": key,
        }
        if page_token:
            params["pageToken"] = page_token
        response = requests.get(DRIVE_API, params=params, timeout=30)
        if response.status_code != 200:
            try:
                reason = response.json()["error"]["message"]
            except Exception:
                reason = f"HTTP {response.status_code}"
            raise DriveError(f"Google Drive ne mana kar diya: {reason}")
        data = response.json()
        items.extend(data.get("files", []))
        page_token = data.get("nextPageToken")
        if not page_token:
            break
    return items


def collect_images(root_folder_id, key):
    images = []
    skipped = 0
    folders = [root_folder_id]
    seen = set()
    while folders:
        folder_id = folders.pop()
        if folder_id in seen:
            continue
        seen.add(folder_id)
        for item in _list_children(folder_id, key):
            mime = item.get("mimeType", "")
            if mime == FOLDER_MIME:
                folders.append(item["id"])
            elif mime in IMAGE_MIMES:
                images.append(item)
            elif mime.startswith("image/"):
                skipped += 1
    return images, skipped


def list_drive_images(link):
    folder_id = extract_folder_id(link)
    if not folder_id:
        return {"ok": False, "message": "Ye Google Drive folder ka link sahi nahi lag raha."}
    try:
        images, skipped = collect_images(folder_id, _api_key())
    except DriveError as e:
        return {"ok": False, "message": str(e)}
    except requests.RequestException:
        return {"ok": False, "message": "Google Drive se baat nahi ho paayi. Internet check karo."}

    if not images:
        return {
            "ok": False,
            "message": "Is folder mein koi JPG/PNG photo nahi mili. Check karo ki folder 'Anyone with the link' share hai.",
        }
    return {
        "ok": True,
        "folder_id": folder_id,
        "image_count": len(images),
        "skipped_other_formats": skipped,
        "sample": [item["name"] for item in images[:10]],
    }