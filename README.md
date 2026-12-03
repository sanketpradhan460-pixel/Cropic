# CropSathi AI — Farmer Crop Disease Detection, Peer-to-Peer Advisory & Admin Portal

**CropSathi AI** is an end-to-end Django agricultural platform combining a **farmer-facing web app** (multilingual leaf disease diagnosis, AI Mentor with Perplexity API + knowledge-base fallback, peer-to-peer farmer community & prototype listing board, government scheme summaries, and external Agmarknet/e-NAM links) with a protected, role-based **Admin Portal** backed by the same SQLite/PostgreSQL database.

---

## Project Screenshots

### Farmer Homepage (CropSathi AI)
![CropSathi AI Homepage](screenshots/01_farmer_home.png)

### Farmer Registration & Login
| Farmer Registration (`/register/`) | Farmer Login (`/login/`) |
|---|---|
| ![Farmer Registration](screenshots/02_farmer_register.png) | ![Farmer Login](screenshots/03_farmer_login.png) |

### Verified Farmer Dashboard & Leaf Disease Detection (`98.3%` Prediction)
| Verified Farmer Card & Logout | Crop Disease Detection (`/detect-disease/`) |
|---|---|
| ![Verified Farmer Home](screenshots/04_farmer_verified_home.png) | ![Disease Detection](screenshots/05_disease_detection.png) |

### Protected Admin Portal (`/admin-portal/`)
| Admin Login (`/admin-portal/login/`) | Operations Overview (`/admin-portal/`) |
|---|---|
| ![Admin Login](screenshots/06_admin_login.png) | ![Admin Dashboard](screenshots/07_admin_dashboard.png) |

| Farmer Verification Queue (`/admin-portal/registrations/`) | Disease Prediction Records (`/admin-portal/predictions/`) |
|---|---|
| ![Admin Registrations](screenshots/08_admin_registrations.png) | ![Admin Predictions](screenshots/09_admin_predictions.png) |

---

## 1. End-to-End Farmer Registration & Login Flow

New farmers must be verified by an administrator before they can sign in or use protected features:

1. **Register (`/register/`)**:
   - Click **Register** in the top navigation bar or hero banner.
   - Enter Full Name, Email, 10-digit Mobile Number, District, Village/State, Main Crop, Preferred Language (`English`, `বাংলা`, `हिन्दी`, `मराठी`, `ಕನ್ನಡ`), ID Type + last 4 digits, optional profile photo, and Password (min 8 chars).
   - Submit the form → Django stores the user with a hashed password, assigns a unique Farmer ID (`CS-XXXXXX`), and sets `verification_status = pending`.
2. **Pending Login Block (`/login/`)**:
   - While `verification_status` is `pending`, `rejected`, or `suspended`, signing in at `/login/` is blocked and protected routes (`/profile/`, `/detect-disease/`, `/my-predictions/`, `/farmer-feedback/`, `/api/community/`, `/api/diagnose/`) deny access.
3. **Sign In After Approval (`/login/`)**:
   - Once an admin clicks **Approve**, the farmer can immediately log in using either their **Email** or **Farmer ID (`CS-XXXXXX`)** and password.
   - Signed-in farmers see a red **Logout** button in the top header and inside their dashboard card. When `AUTO_LOGOUT_ON_RESTART=True` (the default for single-process local runs), `AutoLogoutOnServerRestartMiddleware` also clears sessions on server restart, alongside `SESSION_EXPIRE_AT_BROWSER_CLOSE = True`. Set `AUTO_LOGOUT_ON_RESTART=False` for multi-worker or shared-session deployments.

---

## 2. Peer-to-Peer Farmer Features (Community Chat & Direct Market)

Approved farmers can connect directly with other verified farmers without exposing phone numbers or private uploads:

### A. Peer-to-Peer Village & Direct Farmer Chat (`/#community` & `/api/community/`)
1. Sign in as an approved farmer and scroll to **Community** (`/#community`).
2. **District Village Group**: Automatically joins your own district's `Village Group` (`g_<district>`) to broadcast questions and crop alerts with verified farmers in your district (cross-district room access is blocked with `403`).
3. **Nearby Approved Farmers**: Click any farmer listed under *Nearby approved farmers* to start a private peer-to-peer chat room (`dm_<CODE1>_<CODE2>`).
4. **Add Any Peer by Farmer ID (`CS-XXXXXX`)**:
   - Ask a peer for their `CS-XXXXXX` Farmer ID (shown on their dashboard card).
   - Type their `CS-XXXXXX` ID into the **Add by Farmer ID** box and press `+`.
   - CropSathi verifies the ID belongs to an approved farmer and opens a persistent 1-to-1 chat room backed by `CommunityMessage` in the database.
5. **Real-Time WhatsApp Layout, Live Timestamps & Secure File Sharing**:
   - Messages from other farmers appear on the **left** with their **name + Farmer ID** displayed at the top of the bubble; your own messages appear on the **right** with live local timestamps (`Asia/Kolkata`) and `✓✓`.
   - New messages poll automatically every 2.5 seconds (`?after_id=`) with a live clock indicator in the room header.
   - Use the **File** button to send photos (`JPG`, `PNG`, `WebP`) or documents (`PDF`, `TXT`, `CSV`, `DOC`, `DOCX`, up to 5 MB). Attachments are stored under `media/community_files/` and served exclusively to authorized room participants via `protected_media`.

### B. Peer-to-Peer Farmer Listing Board (`/#market` & `/api/market/`)
1. **Browse Deals**: Filter live farmer listings by `All`, `Crop`, `Seed`, `Bio fertiliser`, `Chemical fertiliser`, or `Other`, and view live average asking prices per item/unit.
2. **Privacy Policy for Seller Identity**: Anonymous visitors see `"Verified Farmer"` and a broad region/state label only — legal full names and Farmer IDs (`CS-XXXXXX`) are shown only to signed-in approved farmers.
3. **Post a Listing**: Approved farmers switch to the **Post a listing** tab, select category/item/quantity/unit/price (₹), and publish directly to the database. Sellers can remove their own listings at any time. *(Note: This prototype listing board does not process payments, orders, or escrow.)*
4. **External Official Mandi Links**: Direct external links to **Agmarknet** (`https://agmarknet.gov.in`) and **e-NAM** (`https://enam.gov.in`) — live mandi prices are not fetched in-app via API.

---

## 3. Admin Portal: How to Create Admins, Sign In & Approve Farmers

### Step 1: Create a New Admin (If None Exists)
There are **no hardcoded or default `admin/admin` credentials** in this project. Because `db.sqlite3` is not committed to Git, a fresh setup starts with **zero admin accounts**.

#### Option A — Interactive Super Admin Creation (Username + Gmail, Prompts Safely for Password)
Run these commands inside your cloned repository after `python manage.py migrate` and `python manage.py seed_cropsathi`:

```bash
cd Cropic
source .venv/bin/activate
python manage.py createsuperuser --username myadmin --email myemail@gmail.com
```
Type and confirm your **Password** when prompted. A Django superuser automatically gets full **Super Admin** access to `/admin-portal/`.

#### Option B — Single-Command Super Admin Creation (Username + Gmail + Password)
```bash
cd Cropic
source .venv/bin/activate
DJANGO_SUPERUSER_PASSWORD='YourStrongPassword@2026' python manage.py createsuperuser --noinput --username myadmin --email myemail@gmail.com
```

#### Option C — Check Existing Admins or Create a Role-Specific Admin via Terminal
To check whether any admin exists in the database:
```bash
python manage.py shell -c "from django.contrib.auth.models import User; print(list(User.objects.filter(is_staff=True).values('username', 'email', 'is_superuser')))"
```
To create a staff admin with a specific role (`Verification Admin`, `Content Admin`, `Analyst`, or `Super Admin`) using username, Gmail, and password:
```bash
python manage.py shell -c "
from django.contrib.auth.models import User, Group
from adminportal.roles import ensure_admin_roles
ensure_admin_roles()
u = User.objects.create_user(username='myadmin', email='myemail@gmail.com', password='YourStrongPassword@2026', is_staff=True)
u.groups.add(Group.objects.get(name='Verification Admin'))
print('Created admin:', u.username)
"
```

#### Option D — Create Additional Admins Inside the Admin Portal UI
Once signed in as a **Super Admin**, go to **Settings** (`http://127.0.0.1:8000/admin-portal/settings/`) → **Create New Admin User** to add accounts and assign roles via the UI.

### Step 2: Sign In to the Admin Portal
1. Click the **🛡️ Admin Login** button in the top navigation bar (or visit `http://127.0.0.1:8000/admin-portal/login/`).
2. Enter your **Username** (or email) and **Password**.
3. You will land on **Operations Overview** (`/admin-portal/`), showing live database counts (Total Farmers, Pending Review, Approved, Rejected, Predictions Today/Week, Feedback Awaiting) and Chart.js visualizations.

### Step 3: Approve or Reject Pending Farmers
1. Open **Registrations** (`/admin-portal/registrations/`) from the left sidebar (or click the **Pending Review** badge in the top bar).
2. Filter by `Pending` / `Approved` / `Rejected` / `All`, sort newest/oldest, or search by name, phone, email, district, or `CS-XXXXXX` Farmer ID.
3. Click **Details** (`/admin-portal/registrations/<id>/`) to inspect the full submission, or act directly from the queue:
   - **Approve**: Confirms inside a database transaction (`select_for_update()`), sets `verification_status = approved`, records your admin username & timestamp, logs `farmer_approved` in **Activity Log** (`/admin-portal/activity/`), and immediately enables farmer login.
   - **Reject**: Opens a modal requiring a **Rejection Reason**, sets `verification_status = rejected`, records the reason + reviewer + timestamp, and blocks login. Duplicate reviews on an already-reviewed record are blocked (`409` / warning).

### Step 4: How Admins Create & Manage Everything in the Portal
- **Create Additional Admin Users & Assign Roles (`/admin-portal/settings/`)**:
  - Sign in as a **Super Admin** and open **Settings**.
  - Under **Create New Admin User**, enter username, email, password (8+ chars), and choose one of the 4 RBAC roles:
    - `Super Admin`: Full access including creating/editing admin users and roles.
    - `Verification Admin`: Approve/reject registrations and suspend/reactivate farmers.
    - `Content Admin`: Manage crops, diseases knowledge base, and farmer feedback.
    - `Analyst`: Read-only dashboard analytics, prediction logs, and CSV report exports.
- **Suspend / Reactivate Farmers (`/admin-portal/farmers/`)**: Open any farmer profile to view their predictions/feedback, suspend with a mandatory reason, or reactivate.
- **Manage Crops (`/admin-portal/crops/`)**: Add, edit, or archive crops and supported disease classes.
- **Manage Disease Knowledge Base (`/admin-portal/diseases/`)**: Create/edit symptoms, prevention, and treatment guidance with `Draft` / `Published` / `Archived` review states (only `Published` entries appear on `/resources/` and AI Mentor fallback).
- **Handle Farmer Feedback (`/admin-portal/feedback/`)**: Filter `New` / `In Progress` / `Resolved`, add internal `admin_notes`, and record handler/timestamp.
- **Export Reports & Inspect Audit Trail (`/admin-portal/reports/`, `/admin-portal/activity/`)**: Date-filtered breakdowns, CSV downloads for registrations & predictions, and read-only append-only `AuditLog` entries (Django admin and ORM prevent editing or deleting audit rows; PostgreSQL DB-role restrictions can enforce database-level immutability in production).

---

## 4. How Disease Detection Percentage, Crop Support & AI Mentor Work

### Measured Model Performance (`InceptionV3-CropSathi-29c`)
Trained with [train_inception.py](train_inception.py) using staged atomic artifact publishing on a Kaggle PlantVillage split (`snikhilrao/crop-disease-detection-dataset`) and recorded in [model_metrics.json](model_metrics.json). *(Note: these benchmark percentages measure held-out dataset splits and do not guarantee field accuracy across arbitrary farm photographs or lighting conditions.)*

| Metric | Value | Sample Size |
|---|---|---|
| **Training Samples** | `53,693` images | 29 crop/disease classes |
| **Validation Accuracy** | **`97.43%`** (`val_loss: 0.0778`) | `12,067` validation images |
| **Validation Top-3 Accuracy** | **`99.84%`** | `12,067` validation images |
| **Held-Out Test Accuracy** | **`97.94%`** (`test_loss: 0.0546`) | `1,358` test images |
| **Held-Out Test Top-3 Accuracy** | **`99.85%`** | `1,358` test images |

**Covered 29 Classes (9 Crops):**
- **Apple**: `Apple Scab` (F1 `0.9748`), `Black Rot` (`0.9842`), `Cedar Apple Rust` (`0.9826`), `Healthy` (`0.9789`)
- **Bell Pepper**: `Bacterial Spot` (`0.9780`), `Healthy` (`0.9797`)
- **Cherry**: `Healthy` (`0.9903`), `Powdery Mildew` (`0.9960`)
- **Corn (Maize)**: `Cercospora Leaf Spot` (`0.9530`), `Common Rust` (`0.9953`), `Healthy` (`0.9988`), `Northern Leaf Blight` (`0.9634`)
- **Grape**: `Black Rot` (`0.9718`), `Esca (Black Measles)` (`0.9767`), `Healthy` (`0.9974`), `Leaf Blight` (`0.9961`)
- **Peach**: `Bacterial Spot` (`0.9816`), `Healthy` (`0.9923`)
- **Potato**: `Early Blight` (`0.9909`), `Healthy` (`0.9778`), `Late Blight` (`0.9525`)
- **Strawberry**: `Healthy` (`0.9988`), `Leaf Scorch` (`0.9962`)
- **Tomato**: `Bacterial Spot` (`0.9410`), `Early Blight` (`0.9271`), `Healthy` (`0.9758`), `Late Blight` (`0.8912`), `Septoria Leaf Spot` (`0.9258`), `Yellow Leaf Curl Virus` (`0.9821`)

### How Per-Image Detection Percentage is Calculated
When a farmer uploads a leaf photo at `/detect-disease/` or `/#diagnose`:
1. **Image Quality & Integrity Check** (`inspect_image_quality` in [farmerapp/ml_service.py](farmerapp/ml_service.py)):
   - Validates format (JPG/PNG/WebP), 5 MB limit, brightness (`mean < 45` warns dark photo), and Laplacian sharpness (`< 25` warns blurry photo).
2. **Preprocessing & InceptionV3 Softmax Inference** (`predict_crop_disease`):
   - Image is EXIF-transposed, resized to `224 × 224`, scaled to `[-1, 1]` via `inception_v3.preprocess_input`, and passed through [model_inception.h5](model_inception.h5).
   - Output softmax probabilities are mapped via [model_labels.json](model_labels.json).
3. **Crop-Aware Candidate Ranking & Percentage**:
   - When the selected crop (e.g., `Tomato`, `Potato`, `Apple`) matches trained classes in `model_labels.json`, candidates for that crop are normalized (`sub_probs / sum`) to show the **Top 3 Model Candidates** with exact confidence percentages (e.g., `98.3%`, `1.5%`, `0.2%`).
   - If the selected crop is not yet in the trained model (e.g., `Rice` or `Cotton`), CropSathi warns clearly instead of pretending it was trained on that crop.
   - If the top confidence is **below `60%`**, CropSathi displays a low-confidence warning advising not to spray yet and to consult the nearest KVK.
   - If TensorFlow or `model_inception.h5` is missing (or model/label/metric counts mismatch), CropSathi returns HTTP `503` / `"Prediction service unavailable"` and never fakes a prediction.

### Crop Catalogue vs. ML Classifier Support
- Seeded ML-supported crops (`is_ml_supported=True`, **9 crops / 29 classes**): **Apple, Bell Pepper, Cherry, Corn (Maize), Grape, Peach, Potato, Strawberry, Tomato**.
- Knowledge-base-only seeded crops (`is_ml_supported=False`): **Rice, Cotton** — these provide curated disease guidance in the knowledge base and warn users that they are not yet covered by the shipped 29-class CNN weights.

### AI Mentor Modes (`/api/mentor/`)
- When `PERPLEXITY_API_KEY` is configured on the server, queries go through Perplexity's `sonar` model with safety prompts instructing the assistant never to invent pesticide dosages.
- When `PERPLEXITY_API_KEY` is blank or unreachable, CropSathi uses a **deterministic rule-based and database knowledge-base fallback** (matching published `Disease` records plus multilingual advisories), not a locally trained generative LLM. Both paths enforce per-client rate limits and a `2,000`-character message limit.

---

## 5. Full Setup, Training & Run Command Prompts

### A. Clone Repository & Pull Git LFS Model Weights
```bash
git lfs install
git clone https://github.com/sanketpradhan460-pixel/Cropic.git
cd Cropic
git lfs pull
```

### B. Setup Python 3.11 Virtual Environment & Install Dependencies
```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```
*(Optional on Apple Silicon Macs for GPU acceleration: `pip install tensorflow-metal==1.1.0`.)*

*(If running on Python 3.14+ without TensorFlow 2.15 wheels, use `pip install -r requirements-local.txt` — all web, auth, and Admin Portal features run normally while ML inference reports service unavailable.)*

### C. Configure Environment, Migrate & Seed Database
```bash
cp .env.example .env
python manage.py check
python manage.py migrate
python manage.py seed_cropsathi
python manage.py createsuperuser
```

### D. Start the Server
```bash
python manage.py runserver
```
Open in browser:
- **Farmer Website:** `http://127.0.0.1:8000/`
- **Farmer Register:** `http://127.0.0.1:8000/register/`
- **Farmer Login:** `http://127.0.0.1:8000/login/`
- **Admin Portal Login:** `http://127.0.0.1:8000/admin-portal/login/`

### E. Retrain or Add New Crops to the Model
Place labeled class folders in `dataset/<Crop - Disease>/*.jpg` (or `dataset/Train/`, `dataset/Val/`, `dataset/Test/`) and run:
```bash
python train_inception.py --dataset "dataset/Plant Village Dataset" --epochs 3 --finetune-epochs 3 --batch-size 64
```
Restart `python manage.py runserver` afterwards so Django loads the updated `model_inception.h5`, `model_labels.json`, and `model_metrics.json`.

### F. Run Automated Verification Tests
```bash
python manage.py test -v 2
```

---

## 6. Environment Variables & Production Deployment

| Variable | Purpose | Default |
|---|---|---|
| `SECRET_KEY` | Django cryptographic secret key (`>= 32` chars) | Dev-only fallback when `DEBUG=True`; **required** when `DEBUG=False` |
| `DEBUG` | `True` only for local dev; defaults safe (`False`) | `False` |
| `ALLOWED_HOSTS` | Comma-separated hostnames | `localhost,127.0.0.1,.onrender.com,.hf.space` |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated HTTPS origins | `https://*.onrender.com,https://*.hf.space` |
| `REDIS_URL` | Shared Redis cache for multi-worker rate limiting | `""` (`LocMemCache` for single-process local dev) |
| `USE_X_FORWARDED_FOR` | Honor `X-Forwarded-For` behind a trusted proxy | `False` |
| `TRUSTED_PROXY_IPS` | Comma-separated trusted reverse proxy IPs | `""` |
| `MEDIA_ROOT` | Persistent upload storage path | `<BASE_DIR>/media` |
| `PERPLEXITY_API_KEY` | Optional server-side Perplexity AI key | `""` (rule/DB knowledge-base fallback) |
| `MODEL_PATH` | Path to Inception HDF5 weights | `<BASE_DIR>/model_inception.h5` |
| `AUTO_LOGOUT_ON_RESTART` | Invalidate sessions when server restarts | `True` (set `False` for multi-worker prod) |
| `DATABASE_URL` | Optional PostgreSQL connection URL | SQLite (`db.sqlite3`) when unset |
| `DB_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Alternative explicit PostgreSQL settings | — |

### Production Checklist
1. Set `DEBUG=False`, a unique `>= 32`-character `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `REDIS_URL`, and `AUTO_LOGOUT_ON_RESTART=False` for multi-worker deployments.
2. Configure **persistent managed PostgreSQL** (`DATABASE_URL` or `DB_ENGINE=postgresql`) and **persistent shared storage / object storage** (`MEDIA_ROOT`) — do not rely on local SQLite or ephemeral `/tmp` directories in serverless/multi-instance hosting.
3. Run `python manage.py check --deploy`, `python manage.py collectstatic --noinput`, and `python manage.py migrate --noinput`.
4. Ensure `model_inception.h5` is pulled via Git LFS (`git lfs pull`) and validated against `model_labels.json` and `model_metrics.json`.
5. Run behind HTTPS with `gunicorn farmersproject.wsgi:application --bind 0.0.0.0:8000 --workers 1 --timeout 180` and configure reverse-proxy upload limits alongside `USE_X_FORWARDED_FOR` / `TRUSTED_PROXY_IPS`.
