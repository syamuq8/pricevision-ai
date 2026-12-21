# PriceVision AI — Project Documentation & Guide

Welcome to the official developer and user documentation for **PriceVision AI**. This document provides an easy-to-understand overview of the platform's architecture, setup instructions, core files, and usage.

---

## 📐 Architecture & Workflow

PriceVision AI runs on **Vercel Services** in production (`vercel.json`) and supports a **Unified Single-Port Architecture** locally where the React frontend compiles into static files served alongside the FastAPI backend.

```text
  ┌─────────────────────────────────────────────────────────┐
  │                     Browser Client                      │
  └────────────┬─────────────────────────────▲──────────────┘
               │ /api/* -> Backend Service   │ /* -> Frontend CDN
               ▼                             │
  ┌──────────────────────────────────────────┴──────────────┐
  │      Vercel Edge Routing / Local FastAPI (Port 8000)    │
  └────────────┬─────────────────────────────▲──────────────┘
               │ Processes Requests          │ Reads / Writes
               ▼                             ▼
  ┌────────────────────────┐    ┌───────────────────────────┐
  │   13 E-Commerce APIs   │    │  Database Controller      │
  │   (Amazon, Flipkart)   │    │  (MongoDB / SQLite /tmp)  │
  └────────────────────────┘    └───────────────────────────┘
```

---

## 📁 Project Directory Structure

Here is a map of the key directories and files in the repository:

```text
pricevision-ai/
├── vercel.json                # Vercel Services routing (Frontend Vite + Backend FastAPI)
├── .python-version            # Pinned Python 3.12 runtime for Vercel
├── app.py                     # Root runner (starts unified FastAPI server with hot-reload)
├── run_app.bat                # 1-Click Windows launcher script
├── README.md                  # Quick start instructions & live URL link
├── backend/                   # Python FastAPI Server
│   ├── main.py                # Vercel ASGI entrypoint exporting FastAPI app
│   ├── app/
│   │   ├── config.py          # Environment, serverless /tmp paths, and DB settings
│   │   ├── database.py        # MongoDB / SQLite fallback adapter
│   │   ├── main.py            # API routing, CORS, health check, and static asset mount
│   │   ├── routes/            # API Router handlers (Auth, Wishlist, Admin, etc.)
│   │   └── services/          # Business logic (Vision matching, Scrapers)
│   ├── run.py                 # Backend-only runner script
│   └── requirements.txt       # Python backend dependencies
└── frontend/                  # React Vite Frontend Application
    ├── dist/                  # Precompiled production build assets (HTML, CSS, JS)
    ├── src/
    │   ├── components/        # Reusable UI Elements (Sidebar, Charts)
    │   ├── context/           # React State Contexts (Auth, Theme)
    │   ├── pages/             # Layout Pages (Dashboard, SearchResults, Wishlist)
    │   ├── App.jsx            # Application root component
    │   └── main.jsx           # Application entry point
    ├── vite.config.js         # Vite config with /api dev proxy
    └── tailwind.config.js     # Theme color and font setup
```

---

## 🌟 Core Features

### 1. Multi-Modal AI & ML Price Comparison
* **Image Scan (ONNX Vision + RapidOCR)**: Users upload product photos. The backend runs a **MobileNetV3-Large ONNX CNN** to classify visual object categories and **RapidOCR ONNX** (`PP-OCRv6`) to extract brand/model text, fused via fuzzy matching (`RapidFuzz`).
* **Smart Text & Unmatched Product ML Engine**: Combines word/character TF-IDF similarity with a **Scikit-Learn `LogisticRegression` Category Classifier** and **`Ridge` Log-Price Estimator** so both catalog and brand-new/unmatched products get accurate categories, specs, and realistic INR price bands without mismatching unrelated items.
* **URL Metadata & Slug Extractor**: Parses URL slugs, query parameters, and OpenGraph/JSON-LD product tags cleanly.

### 2. Multi-Store Coverage (13 Platforms)
Searches are dynamically executed across 13 leading e-commerce platforms in India:
* **Electronics**: Amazon, Flipkart, Croma, Reliance Digital, Vijay Sales, JioMart
* **Fashion & Cosmetics**: Myntra, Ajio, Nykaa, Tata Cliq
* **Baby Products & Family**: FirstCry, Meesho, Snapdeal

### 3. Smart AI Recommendation Engine
Ranks offers into categories:
* 🟢 **Best Value**: The absolute lowest price.
* 🟡 **Highest Rated**: The offer from the store with the highest user score.
* 🔵 **Fastest Delivery**: The product arriving earliest.

### 4. Interactive Analytics & Admin Panel
Accessible via the administrator account, the Admin Panel shows:
* User registration directories.
* Real-time metrics on searches, clicks, and affiliate earnings.
* Configuration inputs to update affiliate tracking IDs.

---

## 🔑 Default Credentials

For testing and reviewing the Admin features, log in using:
* **Email**: `admin@pricevision.ai`
* **Password**: `admin123`

---

## 💻 How to Run Locally

### Option A: The 1-Click Launcher (Easiest)
1. Navigate to the project root folder:
   `C:\Users\pisin\.gemini\antigravity\scratch\pricevision-ai`
2. **Double-click** the **`run_app.bat`** file.
3. The script will automatically start the server and launch the app in your browser at **`http://localhost:8000/`**.

### Option B: Terminal Command
1. Open PowerShell or Terminal and navigate to the project directory.
2. Activate the virtual environment:
   ```bash
   cd backend
   .venv\Scripts\activate
   cd ..
   ```
3. Run the root launcher script:
   ```bash
   python app.py
   ```
4. Open **`http://localhost:8000/`** in your browser.

---

## 🌐 Live Hosting on Vercel

The project is hosted live on Vercel at:
🚀 **[https://pricevision-ai-mu.vercel.app](https://pricevision-ai-mu.vercel.app)**

### Setup Configuration on Vercel:
* **Architecture**: Vercel Services (Beta) defined in root `vercel.json`
* **Frontend Service**: `frontend/` (Vite React SPA with catch-all `/index.html` rewrite)
* **Backend Service**: `backend/` (Python `3.12`, FastAPI entrypoint `main:app` on Fluid Compute)
* **Routing**: `/api/*`, `/uploads/*`, `/docs`, and `/openapi.json` route to `backend`; all other routes serve `frontend`
* **Optional Environment Variables**:
  * `MONGODB_URL`: MongoDB Atlas connection string for persistent users, wishlists, and search history (falls back to ephemeral `/tmp` SQLite without it)
  * `SECRET_KEY`: JWT signing secret for production auth tokens
