import os

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from downloads import get_job_file, get_job_status, start_drive_zip, start_local_zip
from drive_client import list_drive_images
from drive_index import index_status, search_folder_by_encoding, start_indexing_limited
from face_search import PHOTOS_FOLDER, find_matches_for_encoding
from rate_limit import allowed
from verify import get_encoding, verify_and_issue_token

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Online (public) mode: computer ki photos band, /docs band, limits chalu
PUBLIC_MODE = os.environ.get("PUBLIC_MODE", "0") == "1"
MAX_FOLDER_PHOTOS = int(os.environ.get("MAX_FOLDER_PHOTOS", "0"))  # 0 = koi limit nahi
MAX_CONCURRENT_SCANS = int(os.environ.get("MAX_CONCURRENT_SCANS", "0"))  # 0 = koi limit nahi
FRONTEND_DIR = os.path.join(BASE_DIR, "..", "frontend", "frontend", "dist")

app = FastAPI(
    title="FindMyPhotos API",
    docs_url=None if PUBLIC_MODE else "/docs",
    redoc_url=None if PUBLIC_MODE else "/redoc",
    openapi_url=None if PUBLIC_MODE else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_UPLOAD_BYTES = 15 * 1024 * 1024

NEED_VERIFY = {
    "ok": False,
    "code": "verify_required",
    "message": "Please verify your photo and selfie first. Your verification may have expired.",
    "matches": [],
}

LOCAL_DISABLED = {
    "ok": False,
    "message": "Searching local photos is turned off online. Please paste a Google Drive folder link.",
    "matches": [],
}


def _read_upload(upload):
    data = upload.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        return None
    return data


def _client_ip(request: Request):
    real_ip = request.headers.get("cf-connecting-ip")
    if real_ip:
        return real_ip
    return request.client.host if request.client else "unknown"


def _too_many(request: Request, action: str, limit: int, window_seconds: int):
    """Online mode mein ek IP se bahut zyada requests rokta hai."""
    if not PUBLIC_MODE:
        return None
    if allowed(f"{action}:{_client_ip(request)}", limit, window_seconds):
        return None
    return {
        "ok": False,
        "message": "Too many attempts. Please wait a few minutes and try again.",
        "matches": [],
    }


if not PUBLIC_MODE:

    @app.get("/")
    def home():
        return {
            "message": "Welcome to FindMyPhotos!",
            "status": "Backend is running",
        }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }


if not PUBLIC_MODE:
    app.mount("/photos", StaticFiles(directory=PHOTOS_FOLDER), name="photos")


@app.post("/verify")
def verify(request: Request, photo: UploadFile = File(...), selfie: UploadFile = File(...)):
    blocked = _too_many(request, "verify", 60, 10 * 60)
    if blocked:
        return blocked
    photo_bytes = _read_upload(photo)
    selfie_bytes = _read_upload(selfie)
    if photo_bytes is None or selfie_bytes is None:
        return {"ok": False, "message": "Image is too large. Please keep each image under 15 MB."}
    return verify_and_issue_token(photo_bytes, selfie_bytes)


@app.post("/search")
def search(token: str):
    if PUBLIC_MODE:
        return LOCAL_DISABLED
    encoding = get_encoding(token)
    if encoding is None:
        return NEED_VERIFY
    return find_matches_for_encoding(encoding)


@app.get("/drive/list")
def drive_list(link: str):
    if PUBLIC_MODE:
        return {"ok": False, "message": "Not available online."}
    return list_drive_images(link)


@app.post("/drive/index")
def drive_index(request: Request, link: str):
    blocked = _too_many(request, "index", 30, 60 * 60)
    if blocked:
        return blocked
    return start_indexing_limited(link, MAX_FOLDER_PHOTOS, MAX_CONCURRENT_SCANS)


@app.get("/drive/status")
def drive_status(link: str):
    return index_status(link)


@app.post("/drive/search")
def drive_search(link: str, token: str):
    encoding = get_encoding(token)
    if encoding is None:
        return NEED_VERIFY
    return search_folder_by_encoding(link, encoding)


@app.post("/download/start")
def download_start(request: Request, token: str, link: str = ""):
    blocked = _too_many(request, "download", 30, 60 * 60)
    if blocked:
        return blocked
    encoding = get_encoding(token)
    if encoding is None:
        return NEED_VERIFY
    if link.strip():
        result = search_folder_by_encoding(link, encoding)
        if not result.get("ok"):
            return result
        return start_drive_zip(result["matches"])
    if PUBLIC_MODE:
        return LOCAL_DISABLED
    result = find_matches_for_encoding(encoding)
    if not result.get("ok"):
        return result
    return start_local_zip(result["matches"])


@app.get("/download/status")
def download_status(job: str):
    return get_job_status(job)


@app.get("/download/file")
def download_file(job: str):
    path = get_job_file(job)
    if path is None:
        return JSONResponse(
            {"ok": False, "message": "The file is not ready or has expired."},
            status_code=404,
        )
    return FileResponse(path, media_type="application/zip", filename="my_photos.zip")


# Sabse neeche: online mode mein website (frontend build) bhi yahin se dikhegi
if PUBLIC_MODE:
    if os.path.isdir(FRONTEND_DIR):
        app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
    else:
        print("WARNING: frontend build not found. Run 'npm run build' in frontend/frontend.")