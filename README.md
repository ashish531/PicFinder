# 🔍 PicFinder

### AI-Powered Event Photo Finder Using Face Recognition

PicFinder is an intelligent web application that helps users find their event photographs quickly using facial recognition technology.

Instead of manually searching through hundreds or thousands of event photos, users can upload a selfie and PicFinder finds matching photographs.

## ✨ Features

- Face recognition-based photo searching.
- Search event photographs using a selfie.
- Google Drive integration for photo storage and indexing.
- Secure verification system.
- Download matching photographs.
- Modern and responsive user interface.
- Rate limiting for better security.

## 🛠️ Tech Stack

**Frontend**
- React.js
- Vite
- JavaScript
- CSS

**Backend**
- Python
- FastAPI
- Face Recognition
- Google Drive API

## 📂 Project Structure

```text
PicFinder/
│
├── backend/
│   ├── main.py
│   ├── face_search.py
│   ├── face_index.py
│   ├── drive_client.py
│   ├── drive_index.py
│   ├── downloads.py
│   ├── verify.py
│   ├── rate_limit.py
│   └── requirements.txt
│
├── frontend/
│   └── frontend/
│       ├── public/
│       ├── src/
│       ├── package.json
│       └── vite.config.js
│
└── README.md
```

## 🚀 Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/ashish531/PicFinder.git
cd PicFinder
```

### 2. Backend Setup

```bash
cd backend
python -m venv venv
```

Activate virtual environment:

**Windows:**
```bash
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure your environment variables in a `.env` file.

### 3. Frontend Setup

Open another terminal:

```bash
cd frontend/frontend
npm install
npm run dev
```

## 🌐 Live Website

https://picfinder.online

## 👨‍💻 Developer

**Ashish Kumar**

B.Tech – Artificial Intelligence and Machine Learning (AIML)

GitHub: [@ashish531](https://github.com/ashish531)

---

⭐ If you find PicFinder interesting, consider giving this repository a star!
