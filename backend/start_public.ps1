Set-Location $PSScriptRoot
$env:PUBLIC_MODE = "1"
$env:MAX_FOLDER_PHOTOS = "2500"
$env:MAX_CONCURRENT_SCANS = "1"
.\venv\Scripts\Activate.ps1
uvicorn main:app --host 127.0.0.1 --port 8000