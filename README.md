# RetailIQ AI

**A full-stack, multi-category retail management platform with POS, inventory, forecasting, OCR, analytics, and an AI assistant.**

RetailIQ AI is designed as one configurable application for many kinds of shops. During registration, a business chooses a category and the platform adapts product fields, units, dashboards, imagery, and supported workflows without maintaining separate codebases.

## Key capabilities

- **Category-aware setup** — 13 retail categories, including grocery, supermarket, fruits and vegetables, clothing, footwear, electronics, pharmacy, bakery, stationery, cosmetics, hardware, general retail, and other.
- **Authentication and tenant isolation** — JWT login, owner/staff roles, server-side logout, and business-scoped data access.
- **Products and inventory** — Category-specific fields, variants, suppliers, shelves, stock adjustments, valuation, expiry tracking, and append-only stock movements.
- **Point of sale** — Unit conversion, discounts, GST, payment methods, printable receipts, bill history, and stock restoration on void.
- **Purchases** — Supplier purchase orders, manual purchases, invoice duplicate detection, receiving workflows, and moving-average costing.
- **Document scanning** — Printed bills and supplier invoices can be scanned with Gemini Vision or Tesseract, followed by human verification before stock changes.
- **Analytics** — Sales, purchases, gross profit, best sellers, slow movers, stock trends, supplier spend, and inventory valuation.
- **Forecasting** — Baseline, XGBoost, LSTM, and Temporal Fusion Transformer models with chronological evaluation and confidence/labeled fallback behavior.
- **Buy Today** — Restocking recommendations based on stock, lead time, safety stock, open purchase orders, and near-expiry inventory.
- **Festival signals** — Indian and Tamil Nadu festival calendars, category relevance, and measured or clearly labeled assumed uplift.
- **AI assistant** — Database-backed answers with Gemini or rule-based fallback. Numbers come from real business data rather than being invented.

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 15, React 19, Recharts, Lucide |
| Backend API | Python, FastAPI, PyMongo |
| Database | MongoDB 7 |
| Forecast service | FastAPI, NumPy, XGBoost, PyTorch |
| Authentication | JWT, scrypt password hashing |
| OCR and AI | Tesseract OCR, Google Gemini |
| Deployment | Docker Compose, Docker, Vercel or any container platform |

## Architecture

```text
┌─────────────┐       ┌─────────────┐       ┌──────────────────┐
│  Next.js    │──────▶│  FastAPI    │──────▶│  MongoDB         │
│  frontend   │       │  backend    │       │  business data   │
└─────────────┘       └──────┬──────┘       └──────────────────┘
                             │
                             ▼
                      ┌──────────────┐
                      │  Forecasting │
                      │  AI service  │
                      └──────────────┘
```

The backend is the main application API. The forecasting service is called internally for evaluation, forecasts, and model comparisons.

## Supported business categories

| Category | Key | Special behavior |
|---|---|---|
| Grocery Store | `grocery` | Weight units, expiry, batches |
| Supermarket | `supermarket` | Multi-department setup, expiry, batches |
| Fruits and Vegetables | `fruits_veg` | Weight units and expiry |
| Clothing | `clothing` | Sizes, colours, variants |
| Footwear | `footwear` | Shoe sizes, colours, variants |
| Electronics | `electronics` | Brand, model, serial/IMEI, warranty |
| Pharmacy | `pharmacy` | Batch numbers, expiry, schedule |
| Bakery | `bakery` | Short shelf life and expiry |
| Stationery | `stationery` | Pack sizes and colour |
| Cosmetics | `cosmetics` | Shades, batches, expiry |
| Hardware | `hardware` | Size/specification and materials |
| General Retail | `general` | Flexible mixed inventory |
| Other | `other` | Configurable general setup |

The category registry is maintained in [`backend/app/categories.py`](backend/app/categories.py).

## Quick start with Docker

### 1. Configure environment variables

Create the root `.env` file:

```bash
cp .env.example .env
```

Set at least:

```dotenv
JWT_SECRET=replace-with-a-long-random-secret
MONGODB_URL=mongodb://mongo:27017
MONGODB_DB=smart_grocery_ai
CORS_ORIGINS=http://localhost:3000
PUBLIC_API_URL=http://localhost:8000
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.5-flash
```

`GEMINI_API_KEY` is optional. When omitted, OCR uses Tesseract and the assistant uses rule-based database answers.

### 2. Start the stack

```bash
docker compose up --build
```

Open:

- Frontend: <http://localhost:3000>
- Backend API: <http://localhost:8000>
- Swagger documentation: <http://localhost:8000/docs>
- AI service: <http://localhost:8001/health>

### 3. Load demo data

From another terminal:

```bash
docker compose exec backend python seed.py --category grocery --reset
```

Default demo account:

```text
Email: demo@smartgrocery.ai
Password: Demo@12345
```

Generate a demo account for a different category:

```bash
docker compose exec backend python seed.py --category electronics --reset
```

Available category keys are documented in [`backend/app/categories.py`](backend/app/categories.py).

## Local development

### Backend

Requires Python 3.12 and a running MongoDB instance.

```bash
cd backend
python -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

For demo data:

```bash
python seed.py --category grocery --reset
```

### Forecasting service

```bash
cd ai-service
python -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
```

The AI service requires substantial RAM when PyTorch or XGBoost is used.

### Frontend

Requires Node.js 20 or later.

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

Set `NEXT_PUBLIC_API_URL=http://localhost:8000` in `.env.local`.

### Tesseract OCR

The Docker backend image includes Tesseract and its Tamil language package. For a local Python installation:

```bash
# Ubuntu/Debian
sudo apt install tesseract-ocr tesseract-ocr-tam

# Windows
# Install Tesseract OCR and ensure tesseract.exe is available on PATH.
```

## Environment variables

| Variable | Where | Purpose |
|---|---|---|
| `JWT_SECRET` | Backend | JWT signing secret; required in production |
| `MONGODB_URL` | Backend | MongoDB connection URL |
| `MONGODB_DB` | Backend | MongoDB database name |
| `CORS_ORIGINS` | Backend | Comma-separated allowed frontend origins |
| `CORS_ORIGIN_REGEX` | Backend | Optional CORS origin regex |
| `AI_SERVICE_URL` | Backend | URL of the forecasting service |
| `GEMINI_API_KEY` | Backend | Optional Gemini API key |
| `GEMINI_MODEL` | Backend | Gemini model name |
| `APP_ENV` | Backend | Set to `production` outside development |
| `APP_TIMEZONE` | Backend | Default: `Asia/Kolkata` |
| `NEXT_PUBLIC_API_URL` | Frontend build | Public backend URL |
| `PUBLIC_API_URL` | Docker Compose | Backend URL baked into the frontend build |

Never commit real API keys or secrets.

## Testing

Backend tests use an in-memory MongoDB test double and do not require MongoDB:

```bash
cd backend
python -m unittest discover -s tests -v
```

AI service tests:

```bash
cd ai-service
python -m unittest discover -s tests -v
```

Frontend build:

```bash
cd frontend
npm install
npm run build
```

The test strategy and manual end-to-end checklist are in [`docs/TESTING.md`](docs/TESTING.md).

## Deployment

Common deployment options:

- **Frontend:** Vercel or a Next.js Node server
- **Backend:** Docker container on Render, Railway, Fly.io, ECS, Azure, AWS, or a VM
- **AI service:** Private Docker container or internal service
- **Database:** MongoDB Atlas

Before deploying, configure:

1. A strong `JWT_SECRET`
2. MongoDB Atlas or another managed MongoDB instance
3. `CORS_ORIGINS` for the frontend domain
4. `NEXT_PUBLIC_API_URL` or `PUBLIC_API_URL`
5. The backend's `AI_SERVICE_URL`
6. HTTPS and regular database backups

See [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) for Docker, Vercel, MongoDB Atlas, and VM deployment guidance.

## Documentation

- [`docs/API.md`](docs/API.md) — API endpoint reference
- [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) — deployment guide
- [`docs/TESTING.md`](docs/TESTING.md) — test suite and verification status

## Project structure

```text
RetailIQ_AI/
├── frontend/       Next.js web application
├── backend/        FastAPI API and MongoDB business services
├── ai-service/     Forecasting and model evaluation service
├── docs/           API, deployment, and testing documentation
├── scripts/        Asset generation utilities
└── docker-compose.yml
```

## Demo and verification notes

- Demo data is synthetic and created through the real purchase and billing services.
- OCR may require a Gemini key for reliable handwritten text; Tesseract is better suited to printed documents.
- Model availability depends on installed ML dependencies. Unavailable models are reported rather than assigned fabricated scores.
- Replace the demo account and rotate all secrets before a production launch.

## License

Add your preferred license file here (for example, MIT, Apache-2.0, or a proprietary license) before publishing the repository.
