# AI Smart Expiry Date Scanner

Mobile-first web app for scanning printed expiry dates, confirming them, and saving a
per-user history. The backend uses FastAPI and SQLite locally; the frontend uses React,
TypeScript, Vite, and Tailwind CSS.

## Requirements

- Windows PowerShell
- Python 3.13+
- Node.js 24+

## Run in VS Code (Windows PowerShell)

Open the existing project folder in VS Code. From a PowerShell terminal, run:

```powershell
code "C:\projects\AI smart expiry data scan"
```

Alternatively, open VS Code and choose **File > Open Folder**, then select
`C:\projects\AI smart expiry data scan`.

In VS Code, choose **Terminal > New Terminal** three times. Keep one terminal open
for each service. Start them in this order: Ollama, FastAPI, then React/Vite.

The local configuration in `backend\.env` uses Ollama at
`http://127.0.0.1:11434` with model `qwen3:1.7b`. The root `.env.example`,
Python fallback, and Docker Compose model setting now use `qwen3:1.7b` as well.
Docker Compose uses `host.docker.internal:11434` to reach Ollama from its
container. Do not paste or publish other `.env` values.

### Terminal 1: Ollama

Check whether Ollama is already listening on port 11434:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 11434 -ErrorAction SilentlyContinue
```

If the command returns no rows, start Ollama and leave this terminal open:

```powershell
ollama serve
```

Do not start `ollama serve` a second time if the Ollama Windows application is
already running in the system tray.

Before starting FastAPI, use Terminal 2 (before entering the backend command) to
check the installed model:

```powershell
ollama list
```

If `qwen3:1.7b` is not listed, pull it:

```powershell
ollama pull qwen3:1.7b
```

### Terminal 2: FastAPI backend

After checking the model above, start the backend in Terminal 2:

```powershell
cd "C:\projects\AI smart expiry data scan\backend"
$env:APP_ENV = "development"
$env:AUTH_COOKIE_SECURE = "false"
$env:AUTH_COOKIE_SAMESITE = "lax"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

The project also provides `.\start.ps1`, which checks and applies Alembic
migrations before starting Uvicorn. For an existing database, do not delete or
replace its SQLite file. The active `backend\.env` uses SQLite; these local
instructions do not introduce MongoDB or change database settings.

### Terminal 3: React/Vite frontend

```powershell
cd "C:\projects\AI smart expiry data scan\frontend"
npm run dev
```

If dependencies have not been installed in this checkout, run `npm install` in
the frontend folder once before `npm run dev`. Vite uses port 5173 when it is
available; keep the terminal open while using the app.

### Verify the services

- Frontend: open [http://localhost:5173](http://localhost:5173).
- FastAPI and its interactive API documentation:
  [http://127.0.0.1:8010/docs](http://127.0.0.1:8010/docs).
- Ollama: open [http://localhost:11434](http://localhost:11434). The page should
  report that Ollama is running. `ollama list` should show `qwen3:1.7b`.

To see which requested ports are listening:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 5173,8010,11434 -ErrorAction SilentlyContinue
```

Expect one or more rows for each running service, with its local address,
port, and owning process ID. If a port has no row, that service is not listening;
check that service's VS Code terminal for startup errors. To identify a process
from an `OwningProcess` value, run `Get-Process -Id <PID>`.

The frontend's `/api` proxy is configured to forward requests to FastAPI on
port 8010. Do not change ports unless you first update and verify the existing
frontend proxy and backend configuration.
These instructions use the local SQLite configuration. The separate
`docker-compose.yml` setup uses PostgreSQL and serves the frontend on port 5174;
do not use that Docker setup for this SQLite/5173 workflow.

Authentication uses an HttpOnly JWT cookie with a 30-minute lifetime; the
frontend restores the session through `/api/v1/auth/session` and does not store
the JWT in browser storage. For local HTTP development, use
`APP_ENV=development`, `AUTH_COOKIE_SECURE=false`, and
`AUTH_COOKIE_SAMESITE=lax`. Production must explicitly set
`APP_ENV=production`, configure a non-development `JWT_SECRET`, and use HTTPS
with `AUTH_COOKIE_SECURE=true`; startup rejects the development secret or
insecure cookies in production. When the frontend and API are on separate
sites, use `AUTH_COOKIE_SAMESITE=none`. Set `CORS_ORIGIN` to the exact frontend
origin (scheme and host, no trailing slash). Credentialed cookie requests also
require the CSRF token returned by the session endpoint.

### Correct startup order

1. Start Ollama and verify the `qwen3:1.7b` model.
2. Start FastAPI in Terminal 2.
3. Start React/Vite in Terminal 3.
4. Open the application in Chrome at `http://localhost:5173`.
5. Log in and test product scanning.

### Shut down

In each service terminal, press **Ctrl+C**. If Windows displays
`Terminate batch job (Y/N)?`, type only `Y` and press Enter. If Ollama was
started by the Windows application and is still running in the background,
right-click its system-tray icon and choose **Quit**.

### Troubleshooting

- **Port already in use:** Check it with
  `Get-NetTCPConnection -State Listen -LocalPort 5173,8010,11434 -ErrorAction SilentlyContinue`.
  Identify the owning process before stopping anything. The Vite configuration
  expects the backend on 8010; do not pick another port without updating the
  proxy and verifying the whole route.
- **Backend connection refused:** Confirm FastAPI is running in Terminal 2 on
  8010, started from the `backend` folder, and has no import or startup errors.
  Check `http://127.0.0.1:8010/docs`.
- **Ollama unavailable:** Check port 11434. If it is not listening and the
  Ollama Windows application is closed, run `ollama serve` once.
- **Qwen model missing:** Run `ollama list`; if needed, run
  `ollama pull qwen3:1.7b`. Confirm `backend\.env` contains the Qwen model and
  local Ollama URL listed above.
- **Python virtual environment missing:** In the backend folder, create it and
  install the existing backend dependencies:
  `python -m venv .venv`, then
  `.\.venv\Scripts\python.exe -m pip install -e ".[vision]"`.
- **Frontend not loading:** Confirm the frontend terminal reports
  `http://localhost:5173`, run `npm install` if dependencies are missing, and
  check whether port 5173 is already in use.
- **Upload returns HTTP 500:** Read the traceback in the FastAPI terminal; it
  identifies the failing backend stage. Check that the local detector and OCR
  dependencies are installed and that Ollama is reachable. After backend code
  changes, stop and restart FastAPI so it loads the updated code.
- **Authentication returns HTTP 401:** Log in again in the frontend and retry.
  The analysis endpoint requires an authenticated session; do not paste tokens
  into the README or share them in logs.

## Fresh start

From the project root, create the environment and install dependencies:

```powershell
Copy-Item .env.example backend\.env
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[vision]"
```

Start the backend from the project root:

```powershell
.\backend\start.ps1
```

If the terminal is already in `backend`, do not run `cd backend`. Instead:

```powershell
.\start.ps1
```

The start script always uses port `8010` because another service owns port `8000`.

Open a second PowerShell window for the frontend:

```powershell
Set-Location "C:\projects\AI smart expiry data scan\frontend"
npm install
npm run dev -- --host
```

Open `http://localhost:5173`. The backend uses port `8010` because Windows has
another service using port `8000` in this environment.

To test the camera from a phone on the same Wi-Fi, use the network URL printed by Vite.
Camera access on a different device generally requires HTTPS; `localhost` is allowed for local development.

## Document scanner

On the **Scan** page, choose **Scan Document** to capture a page with the device camera.
If camera access is unavailable or denied, choose **Choose a photo** to select an image
from the device; supported mobile browsers may offer the rear camera from that picker.
The backend uses its existing OpenCV dependency to detect and straighten the page edges
and enhance contrast. Adjust the crop or rotate the image, preview it, and optionally
save it as a PDF. **Use scan** runs Tesseract.js OCR in the browser and submits its
recognized text to the same analysis flow used for uploaded documents. If OCR finds no
text, the app sends the image through the existing OCR path instead. Depending on
`PRODUCT_DETECTOR_MODE`, the image may also be sent to physical-product detection.

## Physical product detection

Image analysis runs the Apache-2.0 Grounding DINO Tiny open-vocabulary detector locally
with product-package text queries. It returns physical detections, confidence scores,
pixel bounding boxes, and a count separately from OCR-derived expiry items. Class-agnostic
NMS removes highly overlapping duplicate boxes (IoU 0.75); separated instances with the
same label remain distinct. If detector dependencies or model weights are unavailable,
the API reports detection as unavailable and preserves OCR uploads rather than inventing
a count.

For local Python runs, the model downloads from Hugging Face (the weights are about
657 MB) and is cached on the backend host on first use; images are processed locally
and are not sent to hosted inference. CPU inference is supported but slower than GPU
inference. Hosting environments need enough memory to load the model; the existing
512 MB Render free tier is not suitable. Set
`PRODUCT_DETECTOR_MODEL` to another compatible Grounding DINO model ID if needed.

`PRODUCT_DETECTOR_MODE` selects `ocr_first` or `grounding_dino`. Local Python settings
default to `grounding_dino` for compatibility. Docker images and the Render blueprint
default to `ocr_first`: invoice OCR remains enabled, while physical product boxes are
reported as unavailable and PyTorch, Transformers, and model weights are not installed.
To build the full CPU detector image, use:

```powershell
docker build --build-arg PRODUCT_DETECTOR_MODE=grounding_dino `
  -t ai-smart-expiry-api:grounding-dino .\backend
```

The detector mode is included in the image build, so the full-detector build also
pre-caches its pinned model. Do not change a lightweight image's runtime mode to
`grounding_dino`; rebuild with that mode so dependencies and model files are present.

To set up the scanner and local detector on Windows PowerShell from a fresh checkout:

```powershell
Set-Location "C:\projects\AI smart expiry data scan\backend"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[vision,dev]"

Set-Location "C:\projects\AI smart expiry data scan\frontend"
npm install

Set-Location "C:\projects\AI smart expiry data scan"
.\backend\start.ps1
```

In a second PowerShell window, start the frontend:

```powershell
Set-Location "C:\projects\AI smart expiry data scan\frontend"
npm run dev -- --host
```

The first OCR scan downloads the open-source English Tesseract language data, so an
internet connection is needed for that first use. The detector model also needs an
internet connection the first time an image is analyzed. Camera access is requested by
the browser when **Scan Document** is opened.

## Product analysis and confirmed records

The existing `/api/v1/scans/analyze` endpoint remains the automatic analysis
entry point. In `grounding_dino` mode, image uploads run the existing local detector,
apply IoU-based duplicate suppression, crop each detected package, and extract its
printed information with RapidOCR and the existing OpenCV preprocessing. In
`ocr_first` mode, invoice OCR continues normally and physical-product analysis is
explicitly unavailable. For a single package image with identifiable product text,
the API provides one editable OCR-derived candidate, not a physical product count.
Multi-item invoices remain in the existing OCR row-confirmation flow.
The configured local Ollama model extracts
text-backed product attributes; candidate values are checked against the OCR text
before use. OCR labels are parsed separately for manufacturing, packing, printed
expiry, and best-before dates. A best-before duration is calculated only when its
manufacturing date and duration are present and the start date is unambiguous;
packing-only references or durations measured from opening remain undated.
Grounding-DINO analysis includes detector confidence and bounding boxes; OCR-only
previews leave detector metadata and physical product count unavailable. The
analysis response does **not** write to the database.

The preview lets users edit the detected values and save with **Confirm & Save**.
Only `POST /api/v1/products/confirm` persists confirmed rows. `GET /api/v1/products`
lists the signed-in user's records; `PATCH /api/v1/products/{id}` edits one and
`DELETE /api/v1/products/{id}` removes it. Repeated confirmation of the same
analysis is idempotent. Records use the additive `product_records` SQL table and
confirmed product images are stored under `backend/data/product-images/`; the
existing `scans` table and legacy upload/import flow are retained.

Date extraction is deterministic and based on readable OCR text; Ollama is not
used to create or alter dates. Missing or unsupported attribute values stay empty
for review instead of being fabricated. If Ollama is offline, the API reports a
visible warning and retains its OCR-only extraction results. Grounding DINO weights download on first use
(about 657 MB). If the detector is unavailable, the response says so and does not
invent a product count; OCR/document uploads can still use the existing workflow.

### Windows PowerShell setup and run

From a fresh checkout, use one PowerShell window to install and start the backend.
Copy `.env.example` only if `backend\.env` does not already exist:

```powershell
Set-Location "C:\projects\AI smart expiry data scan"
if (-not (Test-Path .\backend\.env)) { Copy-Item .\.env.example .\backend\.env }
Set-Location .\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[vision,dev]"
Set-Location ..
.\backend\start.ps1
```

In a second PowerShell window, install/start the React frontend:

```powershell
Set-Location "C:\projects\AI smart expiry data scan\frontend"
npm install
npm run dev -- --host
```

Open `http://localhost:5173`. `backend\start.ps1` applies Alembic migrations,
including the additive product-record migration, before starting the API on
`http://localhost:8010`. To run the local inventory assistant as well, start Ollama
in a third PowerShell window:

```powershell
ollama pull qwen3:1.7b
ollama serve
```

The frontend uses its existing API URL configuration; no extra product-scanner
dependency or MongoDB service is required.

## Demo script

1. Register with a new email and a password of at least 8 characters.
2. Open **Scan**, use the camera or upload a clear JPG, PNG, or WEBP.
3. Check the detected manufacturing and expiry dates against the pack.
4. Enter a product name and category, edit unclear dates manually, and save.
5. Open **History** to see the saved item.
6. Search or filter by status, then delete the item if needed.

The app accepts images and common document formats, including PDF, DOCX, XLSX,
PPTX, RTF, CSV, JSON, XML, HTML, Markdown, and plain text. PDFs with selectable
text are read directly; scanned PDF pages are OCR'd. Unknown extensions are also
attempted as text or image files.

For documents with multiple items, every line containing a manufacturing or
expiry date becomes a separate confirmation card. Product name, manufacturing
date, expiry date, and source are filled automatically when they are readable.
The user confirms or edits every item before saving.

Legacy document/date analysis does not save files. A product image is retained only
when the user confirms and saves product records. Date-only expiry is evaluated
through the printed expiry day, and the app displays the extracted status rather
than making a food or medicine safety claim.

## Bulk medicine imports

After analysis, every detected medicine appears in a separate confirmation card.
The user can edit the medicine name, batch number, quantity, category,
manufacturing date, and expiry date. Saving sends the complete confirmed invoice
in one request.

The backend uses one database transaction, rejects invalid rows explicitly, and
returns inserted, updated, unchanged, and rejected counts. Reuploading the same
invoice fingerprint is idempotent and does not add quantity again.

## Local AI inventory assistant

The **Assistant** page asks questions about the authenticated user's inventory.
The backend runs deterministic SQLAlchemy queries for counts and expiry
calculations, then sends only those database facts to local Ollama for a natural
language explanation.

Install the Ollama Windows application from [ollama.com/download/windows](https://ollama.com/download/windows),
then pull the model configured in the active `backend\.env` (`qwen3:1.7b`):

```powershell
ollama pull qwen3:1.7b
# Run this only if the Ollama app/service is not already running.
ollama serve
```

The model and URL can be changed with `OLLAMA_MODEL` and `OLLAMA_BASE_URL`.
If Ollama is offline, the assistant displays a clear error.

When using Docker Compose, the API uses `host.docker.internal:11434` to reach
Ollama running on the Windows host.

The assistant does not provide dosage advice or declare medicines safe.

## Tests

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check app tests alembic
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Frontend build:

```powershell
Set-Location frontend
npm run build
npm run lint
npm run test
npx playwright install chromium
npm run test:e2e
```

Current automated checks:

- Backend: 69 tests
- Frontend: 7 component tests
- Browser: 2 Playwright tests

## Docker

```powershell
docker compose up --build
```

Docker Compose defaults to OCR-first mode. Set
`$env:PRODUCT_DETECTOR_MODE="grounding_dino"` before building to opt into the full
CPU detector image; its large model weights are cached during the image build, not
the first scan.

The web app is available at `http://localhost:5174`; the API is available at
`http://localhost:8010/api/v1`.

## Production frontend API configuration

The frontend uses `VITE_API_URL` for deployed API requests. It defaults to
`/api/v1` for local Vite development, which is preserved by the existing Vite
proxy.

When deploying `frontend/` to Vercel, set `VITE_API_URL` to the exact HTTPS
Render API URL as a build-time environment variable, for example:

```text
VITE_API_URL=https://your-render-service.onrender.com/api/v1
```

The `/api/v1` suffix is optional: an origin-only value such as
`https://your-render-service.onrender.com` is normalized to `/api/v1`.
Do not use an HTTP URL in production. Configure Render's `CORS_ORIGIN` with the
exact HTTPS Vercel origin and retain secure cross-site cookies and CSRF headers.

For an isolated local demo, `npm run proxy:demo` serves the existing production
bundle through a small loopback-only proxy. It listens on HTTPS at
`https://localhost:5173` for local validation and HTTP at `127.0.0.1:5174` as a
local origin reserved for a future approved tunnel. Both listeners serve `/`
from `frontend/dist` and proxy `/api/v1` to the isolated demo API at
`127.0.0.1:8011`; port `8010` remains available for the development backend.
The proxy does not expose Vite development endpoints. Configure the HTTPS
listener with `LOCAL_HTTPS_PFX` and `LOCAL_HTTPS_PASSPHRASE`. Keep
`AUTH_COOKIE_SECURE=true`, `AUTH_COOKIE_SAMESITE=lax`, and `CORS_ORIGIN` set to
the exact HTTPS browser origin. A self-signed local certificate can trigger
service-worker TLS errors; use a browser-trusted certificate for that check.
Do not commit the PFX or its password. The HTTP listener is loopback-only and
must not be exposed directly; a future tunnel setup must preserve the external
HTTPS `Origin` and forwarded-protocol information and use a local Host override.

## Environment

Copy `.env.example` to `backend\.env`. `DATABASE_URL` accepts SQLite locally and
PostgreSQL later. Set `JWT_SECRET` to a long random value for a real deployment.

## Next

- Measure accuracy with at least 100 real package photos.
- Re-check free-tier limits before the demo.
#   a i - s m a r t - e x p i r y - s c a n n e r  
 #   a i - s m a r t - e x p i r y - d a t a - s c a n n e r  
 #   a i - s m a r t - e x p i r y - s c a n n e r  
 