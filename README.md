# KrishiMitra AI — Intelligent Farming Assistant

A full-stack commercial-grade AgriTech web platform built strictly with **Python Flask**, **Jinja2**, **Bootstrap 5 (layout foundation + bespoke custom CSS)**, **Chart.js**, **JavaScript ES6+ Fetch API**, and **Laragon MySQL (`utf8mb4` / `InnoDB`)**.

No React, Vue, Next.js, TypeScript, Vite, Tailwind CSS, FastAPI, Django, or Node.js is required.

## Quick Start (Windows + Laragon MySQL)

1. Start **MySQL** in Laragon (`127.0.0.1:3306`).
2. Run `python setup.py` inside `KrishiMitra-AI/`.
   - Creates `.venv`, installs dependencies from `requirements.txt`, generates a fresh `SECRET_KEY` in `.env`, creates the `krishimitra_ai` database if missing, and initializes tables/roles/settings.
3. Optional development reference seed (adds published field guides & clearly tagged **demo reference** market rows — zero hardcoded passwords):
   ```powershell
   & "C:\laragon\bin\mysql\mysql-8.4.3-winx64\bin\mysql.exe" -h 127.0.0.1 -u root krishimitra_ai < database\seed.sql
   ```
4. Create an administrator account securely (prompts for password interactively — no hardcoded password):
   ```powershell
   $env:FLASK_APP="run.py"
   flask create-admin
   ```
   *(Optional, **local development only**)* Load realistic demo Farmer & Admin accounts with populated plots, crops, 6 months of expenses, harvests, calendar events, EN/BN/HI resources, and mandi prices:
   ```powershell
   python database\seed_demo.py
   ```
   Local dev credentials created by `seed_demo.py`:
   - **Farmer (Rajesh Mondal):** `farmer.demo@krishimitra.local` / `Farmer@2026` (Mobile: `9830011223`)
   - **Farmer (Suresh Patel):** `suresh.patel@krishimitra.local` / `Farmer@2026` (Mobile: `9825044556`)
   - **Admin (Ananya Sen):** `admin.demo@krishimitra.local` / `Admin@2026`

   *(One-click **Fill** buttons appear on `/auth/login` only when `FLASK_DEBUG=1`.)*
5. Run `python run.py` (auto-uses `.venv` automatically) and visit:
   **http://127.0.0.1:5000**

## Key Modules Implemented

1. Public editorial website (Home, Features, Resources, Resource Detail, About, Contact, Legal)
2. Secure authentication with Flask-Login, Argon2id/bcrypt hashing, email or mobile login, show/hide password, remember me, expiring SHA-256 reset tokens, CSRF protection, and rate limiting
3. Farmer dashboard with KPIs, live weather card, Chart.js cash-flow & expense-mix charts, quick task toggle via Fetch API
4. Plant Disease Detection (private UUID image vault + lazy Keras/MobileNetV2 loader + objective OpenCV image/HSV diagnostics when untrained)
5. AI Crop Recommendation (Scikit-learn RandomForest + one-click soil card autofill from farm profiles)
6. Real Weather Dashboard (OpenWeatherMap current & 5-day forecast + archived MySQL snapshots)
7. Agricultural Market Price Tracker (Data.gov.in Agmarknet API sync + min/modal/max spread charts + transparent `is_demo` badge)
8. Smart Irrigation Advisory (manual session logs + weather-derived watering hints)
9. Multilingual AI Voice Assistant (English, Bengali, Hindi — Google Gemini + Web Speech API + optional `edge-tts` MP3 synthesis)
10. Farm Management, Crop Management, Farming Calendar, Task Management, Expense Tracking, Harvest Management
11. Notifications, User Profile & Theme Preference (Light Cream/Forest & Dark Night Soil)
12. PDF Farm Report (ReportLab) & multi-dataset CSV exports
13. Full Administrator Console (overview, users/roles/activation, resources CRUD, contact inquiry workflow, market rates, system settings, audit logs, AI/API health)

## Environment Variables (`.env`)

Copy `.env.example` to `.env` (never commit `.env`):

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | Strong 64-char hex secret for sessions & CSRF |
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | Laragon MySQL connection (empty password allowed ONLY in local dev) |
| `WEATHER_API_KEY` | OpenWeatherMap API key (https://openweathermap.org/api) |
| `MARKET_API_KEY` | Data.gov.in Agmarknet API key (https://data.gov.in) |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Google Gemini API for multilingual assistant |
| `SMTP_EMAIL`, `SMTP_PASSWORD`, `SMTP_SERVER`, `SMTP_PORT` | SMTP email for password reset links |

## Training Real ML Models (Optional)

The web application **never** runs model training on startup and **never** fabricates predictions if models are missing:

- **Crop Recommendation (Scikit-learn RandomForest)**:
  Place `Crop_recommendation.csv` in `datasets/` and run:
  ```powershell
  python ml/crop_recommendation/train.py --data datasets/Crop_recommendation.csv
  ```
- **Plant Disease Detection (Keras MobileNetV2)**:
  Place PlantVillage-style class folders inside `datasets/plant_disease/` and run:
  ```powershell
  python ml/disease_detection/train.py --data datasets/plant_disease --epochs 12
  ```

## Security & Testing Posture

- Strict user-data isolation on every farmer query and upload route.
- Private leaf uploads stored in `instance/private_uploads/` with UUID filenames and served exclusively through an authenticated owner-or-admin route.
- Role-protected `/admin/*` routes returning HTTP 403 to non-admins.
- Custom error pages for HTTP 400, 403, 404, 429, and 500.
- Run automated tests:
  ```powershell
  pytest -v
  ```

## Known Limitations

- External live features (Weather, Agmarknet live sync, Gemini assistant, SMTP email) require valid keys in your local `.env`.
- Disease detection & crop recommendation require local training datasets to generate real model artifacts in `trained_models/`.
- Browser speech-to-text depends on Web Speech API support (best in Chrome/Edge).
