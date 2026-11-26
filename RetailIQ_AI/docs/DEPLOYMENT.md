# Deployment guide

## 1. MongoDB Atlas
Create a cluster (M0 is enough to start) → Database Access: create a user → Network Access: allow your backend host's IP → copy the
`mongodb+srv://…` URL into `MONGODB_URL`. Indexes are created automatically on backend start.

## 2. Backend (Docker)
```bash
cd backend && docker build -t sg-backend .
docker run -d -p 8000:8000 --env-file .env sg-backend
```
Required env: `APP_ENV=production`, `MONGODB_URL`, `JWT_SECRET` (long random), `CORS_ORIGINS=https://<your-vercel-domain>`,
`AI_SERVICE_URL=https://<ai-service-host>`; optional `GEMINI_API_KEY`. Health: `GET /api/health`, `GET /api/health/ready`.
Behind a platform (Render/Railway/Fly) set the port via `PORT`. Serve over HTTPS.

## 3. AI service (Docker)
```bash
cd ai-service && docker build -t sg-ai . && docker run -d -p 8001:8001 -v sg_models:/data/models sg-ai
```
Mount a volume at `/data/models` so evaluation results persist. Needs ≈1–2 GB RAM for torch. Keep it private (internal network) — only the backend calls it.

## 4. Frontend on Vercel
Import the repo → **Root Directory: `frontend`** → Environment variable `NEXT_PUBLIC_API_URL=https://<backend-host>` (no trailing slash) → Deploy.
Then add the Vercel URL to the backend's `CORS_ORIGINS` (or set `CORS_ORIGIN_REGEX=https://.*\.vercel\.app` for previews).

## 5. Everything on one VM
`cp .env.example .env`, set `JWT_SECRET` and `PUBLIC_API_URL`, run `docker compose up -d --build`. Put Caddy/Nginx in front for HTTPS.

## 6. Selling to a shop — checklist
1. Create the owner account via the signup page (never ship the demo account). 2. Add suppliers, shelves, products with opening stock.
3. Set GST rate, GSTIN and receipt footer in Settings. 4. Back up MongoDB daily (Atlas continuous backup). 5. Rotate `JWT_SECRET` only if compromised (it logs everyone out).
6. After ~3 months of real bills, run **Model comparison** and **Generate forecast**.
