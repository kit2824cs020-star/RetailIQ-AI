# Smart Grocery AI — Multi-Category Business Management Platform

One application for grocery shops, supermarkets, fruit & vegetable shops, clothing, footwear, electronics, pharmacy, bakery,
stationery, cosmetics, hardware, general retail and "other". The business type chosen at signup configures product fields, units,
dashboard cards, banner imagery and festival signals — **one codebase, no per-category forks**.

| Layer | Stack | Folder |
|---|---|---|
| Web app | Next.js 15 (App Router), React 19, Recharts | `frontend/` |
| API | FastAPI + MongoDB (pymongo), JWT auth | `backend/` |
| Forecasting | FastAPI + PyTorch (TFT, LSTM) + XGBoost + baseline | `ai-service/` |
| Assistant / scanning | Gemini (server-side key) with built-in rule + Tesseract fallbacks | `backend/app/services/` |

## Features
* **Auth & multi-tenancy** — registration with business category cards, shop name/address, scrypt password hashing, JWT sessions with server-side logout (token versioning), owner/staff roles. Every query is scoped by `business_id`.
* **Dynamic UI** — category banner + store name hero, category-specific product fields (size/colour, brand/model/serial/warranty, batch/expiry…), units, and dashboard cards (`backend/app/categories.py` is the single registry).
* **Products** — CRUD, search, filter, sort, pagination, an explicit **Update** button, "add another size/colour" for variant categories, archive-instead-of-delete when history exists.
* **POS billing** — product-name search, free quantity entry per unit (kg ⇄ g, L ⇄ mL conversion), discount (₹/%), GST, **Confirm bill**, printable receipt, history, void (restores stock). Stock deduction uses guarded atomic updates with compensation, so a bill can never be saved without its deduction (and stock can't go negative).
* **Scan** handwritten notes / printed bills / supplier invoices (Gemini Vision when `GEMINI_API_KEY` is set, otherwise Tesseract) → fuzzy product match → **human verification table** → stock changes only on confirm.
* **Purchases** — suppliers, manual or scanned purchases, purchase orders (stock added only on receipt), moving-average costing, duplicate-invoice guard.
* **Inventory** — live stock, valuation (cost / retail), low/out-of-stock, expiry & near-expiry, append-only stock ledger, manual adjustments with reasons, audit log.
* **Shelves** — create/edit/delete, assign, relocate, shelf-wise units & value.
* **Analytics** — all from real documents: daily/weekly/monthly sales vs purchases vs gross profit, best sellers, slow movers, category sales, supplier purchases, valuation, stock-movement trend, date filters.
* **Forecasting** — 30-day product-wise forecast (AI service; statistical fallback is clearly labelled), stock-out dates & risk, **BUY TODAY** (lead time, safety stock at 95 %, open POs, near-expiry exclusion) that does **not** recommend purchases when stock is sufficient.
* **Model comparison** — Baseline vs XGBoost vs LSTM vs Temporal Fusion Transformer on a chronological train/validation/test split; MAE, RMSE, MAPE; best model chosen on validation only. Unavailable models are reported as unavailable — scores are never fabricated.
* **Festival signals** — Indian + Tamil Nadu calendar with illustrated cards; relevant products per business type; uplift is `measured` from your own history when available, otherwise labelled `assumed`. Baseline is always actual sales; everything else is labelled an estimate.
* **AI assistant** — runs real queries first, then Gemini answers only from that JSON; falls back to rule-based answers from the same data. Never invents numbers.

## Quick start (Docker)
```bash
cp .env.example .env            # set JWT_SECRET (and optionally GEMINI_API_KEY)
docker compose up --build
# optional demo data (synthetic history through the real services):
docker compose exec backend python seed.py --category grocery --reset
```
Open http://localhost:3000 · API docs http://localhost:8000/docs · demo login `demo@smartgrocery.ai / Demo@12345`.
Seed other types: `--category clothing`, `electronics`, `pharmacy`, `bakery`, … (`--email other@demo.com` for a second account).

## Local development (no Docker)
```bash
# MongoDB running locally (or an Atlas URL)
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
cp .env.example .env && uvicorn app.main:app --reload --port 8000
python seed.py --reset                       # optional demo data
cd ../ai-service && pip install -r requirements.txt && uvicorn app.main:app --port 8001
cd ../frontend && cp .env.example .env.local && npm install && npm run dev
```
Tesseract (for scanning without Gemini): `sudo apt install tesseract-ocr` (add `tesseract-ocr-tam` for Tamil).

## Deployment — see `docs/DEPLOYMENT.md`
Frontend → Vercel (root `frontend/`, env `NEXT_PUBLIC_API_URL`). Backend + AI service → Docker (any VM/Render/Railway/Fly/ECS). Database → MongoDB Atlas.

## Documentation
`docs/API.md` (endpoints) · `docs/DEPLOYMENT.md` · `docs/TESTING.md` (how to run tests, and exactly what has and has not been verified).

## Images
The category banners, category tiles and festival cards are **original SVG illustrations** generated by `scripts/generate_assets.py` (no licensing/network needed). To use real photographs, drop files with the same names into `frontend/public/assets/{banners,categories,festivals}/` (any format; update the extension in `frontend/lib/images.js` and `backend/app/services/festival_service.py`).

## Known limitations
* Expiry is tracked per product (earliest expiry), not per batch/lot.
* A product lives on one shelf (stock per shelf = the products on it); partial quantity splits across shelves are not modelled.
* The UI is English; the assistant understands Tamil questions when Gemini is enabled.
* Lunar-calendar festival dates are approximate (±1 day) — verify yearly in `backend/app/data/festivals.json`.
* Handwriting OCR quality depends on Gemini Vision; Tesseract handles printed text only.
