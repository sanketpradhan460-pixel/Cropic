# CropSathi AI — Production Deployment & Operations Guide

## 1. Architecture Overview (Vercel + Managed Persistence)

- **Web & Admin Application:** Zero-configuration Django (`manage.py` + `farmersproject/wsgi.py`) deployed on Vercel with Python `3.12` (`.python-version`) and Fluid Compute (`vercel.json`, `VERCEL_SUPPORT_LARGE_FUNCTIONS=1` for up to 5 GB Python bundle size).
- **Database (`DATABASE_URL` / `POSTGRES_URL`):** Managed PostgreSQL (Prisma Postgres or Neon Postgres via Vercel Marketplace) storing all farmer profiles, admin RBAC roles, predictions, P2P community messages, market listings, feedback tickets, and read-only audit logs. Never uses SQLite in production.
- **Private Media Storage (`BLOB_READ_WRITE_TOKEN`):** Vercel Private Blob store (`farmersproject.blob_storage.VercelPrivateBlobStorage` with `VERCEL_BLOB_ACCESS=private`). Every media URL routes through `/media/<path>` (`farmerapp.views.protected_media`), which enforces authentication, prediction ownership, approved profile access, DM participant checks, and district group ACLs before streaming private bytes with `Cache-Control: private, no-store`.
- **Shared Rate-Limit Cache (`REDIS_URL`):** Upstash Redis via Vercel Marketplace so login, registration, and AI Mentor rate limits apply consistently across serverless instances.
- **ML Inference (`InceptionV3-CropSathi-29c`):** Loaded lazily from `model_inception.h5` (29 classes, `model_labels.json`, `model_metrics.json`) using `tf-keras` / `tensorflow-cpu` with strict shape/label/metrics validation and no mock predictions in production (`MOCK_ML_INFERENCE` disabled whenever `DEBUG=False`). If Vercel Git builds omit the 165 MB Git LFS binary, `_resolve_model_path()` can lazily fetch it into `/tmp/model_inception.h5` from Private Blob (`models/model_inception.h5`) or `MODEL_DOWNLOAD_URL`.
- **Platform Request Body Constraint (4.5 MB on Vercel Hobby):** Farmer browsers automatically downscale >3.8 MB photos before upload on the diagnosis widget while Django enforces the 5 MB server upload cap cleanly.
- **Split Container Fallback (`Dockerfile`):** If TensorFlow builds ever exceed free Hobby build time, `Dockerfile` runs Gunicorn + TensorFlow in a dedicated container without `|| true` build suppression.

---

## 2. Required Production Environment Variables

Configure these in **Vercel Dashboard -> Project (`cropsathi-ai`) -> Settings -> Environment Variables** (never commit secrets to Git):

| Variable | Target | Purpose |
|---|---|---|
| `SECRET_KEY` | Production, Preview | Cryptographically strong secret (>= 32 chars, non-placeholder) |
| `DEBUG` | Production, Preview | Set to `False` (Django raises `ImproperlyConfigured` if `SECRET_KEY` is invalid) |
| `ALLOWED_HOSTS` | Production, Preview | Comma-separated hostnames, e.g. `.vercel.app,your-domain.com` |
| `CSRF_TRUSTED_ORIGINS` | Production, Preview | HTTPS origins, e.g. `https://*.vercel.app,https://your-domain.com` |
| `DATABASE_URL` | Production, Preview | Managed PostgreSQL connection URL (auto-injected by Prisma/Neon integration) |
| `REDIS_URL` | Production, Preview | Shared Upstash Redis URL (auto-injected or copied from Upstash TLS URL) |
| `BLOB_READ_WRITE_TOKEN` | Production, Preview | Token for Private Vercel Blob store (`cropsathi-private-media`) |
| `VERCEL_BLOB_ACCESS` | Production, Preview | Set to `private` |
| `AUTO_LOGOUT_ON_RESTART` | Production, Preview | Set to `False` in multi-instance serverless production |
| `USE_X_FORWARDED_FOR` | Production, Preview | Set to `True` behind Vercel edge proxy |
| `VERCEL_SUPPORT_LARGE_FUNCTIONS` | Production, Preview | Set to `1` to unlock Fluid Compute 5 GB Python bundle ceiling |
| `PERPLEXITY_API_KEY` | Production, Preview | Optional server-side Perplexity API key (falls back to grounded KB if blank) |
| `MODEL_DOWNLOAD_URL` | Optional | Optional HTTPS / Private Blob fallback (`MODEL_BLOB_PATH=models/model_inception.h5`) if Git LFS isn't pulled in CI build |

---

## 3. Step-by-Step Database, Storage & Deployment Setup

### Step 1: Provision Managed PostgreSQL & Shared Redis (Vercel Dashboard — Free Tiers)
1. Open the Vercel project **`cropsathi-ai`** -> **Storage** -> **Create Database**:
   - Add **Prisma Postgres** (Free plan) or **Neon** (Free plan) -> connects `DATABASE_URL` automatically.
   - Add **Upstash Redis** (Free plan) -> connects `REDIS_URL` / KV URL (ensure `REDIS_URL=rediss://...` is set in Project Env Vars if Upstash injects `KV_URL`).
2. **Private Blob Store (`cropsathi-private-media`)** is already attached via `BLOB_READ_WRITE_TOKEN` with `access=private`.

### Step 2: Pull Production Env Vars Locally & Run One-Time Migrations / Seed
Never run `migrate` on every HTTP cold start. Run migrations once per release from an authorized terminal connected to production env vars:

```bash
npx vercel login
npx vercel link --project cropsathi-ai
npx vercel env pull .env.prod --environment=production

set -a && source .env.prod && set +a
python manage.py check --deploy
python manage.py migrate --noinput
python manage.py seed_cropsathi
```

### Step 3: Create the Initial Production Super Admin Safely
No default/hardcoded admin credentials exist:

```bash
python manage.py createsuperuser --username admin_user --email admin@example.com
```
Remove `.env.prod` immediately afterwards (`rm -f .env.prod`).

### Step 4: Connect GitHub (`sanketpradhan460-pixel/Cropic`, `main` branch) for Auto-Deploy
1. In **GitHub -> Repository Settings / Vercel GitHub App**, ensure the Vercel GitHub App has access to `sanketpradhan460-pixel/Cropic`.
2. In **Vercel Project -> Settings -> Git**, connect `sanketpradhan460-pixel/Cropic` with production branch `main` and enable **Git LFS** in Git Settings so `model_inception.h5` is fetched during builds.
3. Also verify **Deployment Protection** (`Vercel Authentication` / Password Protection) is **Disabled** for Production so farmers and visitors can open the public URL directly without logging into Vercel.

---

## 4. Verification & Maintenance

### Health Check Endpoint
- `GET /api/health/` returns HTTP `200` (`{"status": "ok", "database": {"ok": true}, "inference": {...}}`) when PostgreSQL is reachable, or HTTP `503` without exposing sensitive error internals when `DEBUG=False`.

### Automated Pre-Deploy Checks
```bash
python manage.py check
DEBUG=False SECRET_KEY="<strong-32+-char-key>" python manage.py check --deploy
python manage.py makemigrations --check --dry-run
python manage.py test -v 2
```
