# AI Smart Expiry Date Scanner: Project Blueprint

This is a college software application project. This document is the single source of truth for requirements, architecture, file structure, design, code contracts, testing, and deployment.

## 1. Overview

**Problem.** Expiry dates are small, inconsistent, and easy to miss, so expired food and medicine get used and good items get wasted.

**Solution.** A mobile-first web app (PWA) that reads a packet photo, finds the MFG, EXP, and Best Before details, asks the user to confirm them, shows the status, and saves the history.

**Users.** Households, small shop owners.

**Out of scope (v1).** Barcode product lookup, native mobile app, payments.

### Functional requirements

| ID | Requirement |
| --- | --- |
| FR1 | Register, login, logout |
| FR2 | Capture from a camera or upload JPG, PNG, or WEBP (max 5 MB) |
| FR3 | OCR the image and detect MFG, EXP, and Best Before |
| FR4 | Calculate expiry from "Best before N months" |
| FR5 | User confirms or edits dates before saving |
| FR6 | Status: EXPIRED, EXPIRING_SOON (30 days or less), NOT_EXPIRED, UNKNOWN |
| FR7 | History: list, search, filter, delete |
| FR8 | Dashboard with counts and items expiring soon |

### Non-functional targets

| Area | Target |
| --- | --- |
| Speed | Scan result under 8 s on a warm server |
| Accuracy | Measured on your own 100-photo test set; report the real figure |
| Security | OWASP basics, hashed passwords, per-user data isolation |
| Privacy | Temporary analysis data is processed locally; confirmed product images are stored only for the owning user |
| Accessibility | WCAG 2.1 AA contrast; status shown as text plus colour |

### Safety rules (mandatory)

- A result is saved only after the user confirms the date on the pack.
- Never guess. Unclear or conflicting text gives UNKNOWN and manual entry.
- Never display "safe to eat" or "safe to take". Show "Not expired (by printed date)".
- Medicine screens show: "Check the pack and ask a pharmacist if unsure."

## 2. Technology stack (free)

| Layer | Choice | Why |
| --- | --- | --- |
| Frontend | React, TypeScript, Vite, Tailwind CSS | Fast, typed, PWA-ready |
| Server state | TanStack Query | Caching, loading and error states |
| Backend | Python, FastAPI, Pydantic | Typed API with automatic OpenAPI docs |
| OCR | RapidOCR on ONNX Runtime (PaddleOCR models) | Open source, lighter than full PaddlePaddle |
| Image prep | OpenCV (headless) | Resize, contrast, denoise |
| Database | SQLite locally; PostgreSQL available in Compose | Choose the deployment topology explicitly and validate migrations before cutover |
| ORM / migrations | SQLAlchemy 2, Alembic | Industry standard |
| Auth | JWT (PyJWT), Argon2 (argon2-cffi) | Secure and simple |
| Quality | pytest, Vitest, Playwright, Ruff, ESLint | Test pyramid |
| DevOps | Docker, GitHub Actions | Reproducible builds, CI |
| Hosting | Vercel Hobby (web), Render free (API) | No cost for a student demo |

**Free-tier limits (checked December 2026, re-check before the demo):**

- Render free web services have 512 MB RAM and sleep after 15 idle minutes; waking takes about a minute. Open the app before your viva.
- OCR memory use on 512 MB is a risk. Load test early. Fallback: run with Docker Compose on your laptop.
- Do not use Render's free Postgres, which expires after 30 days.
- Vercel Hobby is for non-commercial use only.

## 3. Architecture

```mermaid
flowchart LR
  U[User: PWA] -->|HTTPS| A[FastAPI]
  A --> V[Validate image]
  V --> P[OpenCV preprocess]
  P --> O[OCR engine]
  O --> D[Date parser]
  D --> C[User confirms]
  C --> S[Status service]
  S --> DB[(SQLite or PostgreSQL)]
```

**Pattern:** A modular monolith with clean layers: `router -> service -> repository`. OCR sits behind an interface so the engine can be swapped. Microservices would add cost and little value at this size.

**Scan sequence:**

1. The browser compresses the photo to about 1600 px on the long side.
2. `POST /scans/analyze` validates the file type by content, size, and pixel count.
3. OpenCV applies grayscale, CLAHE contrast and denoise.
4. OCR returns text lines and confidence.
5. The parser returns dates, their source (printed or calculated) and a status preview.
6. The user confirms or corrects the dates.
7. `POST /scans` saves the record.

## 4. File structure

The project root is `AI smart expiry data scan/`. The tree below is the actual
source layout; generated folders such as `.venv`, `node_modules`, `dist`, caches,
database files, and build output are intentionally omitted.

```text
AI smart expiry data scan/
├── AI_Smart_Expiry_Date_Scanner.md   # This specification
├── COPILOT_BUILD_PROMPT.md           # Build instructions
├── README.md                         # Setup and demo instructions
├── LICENSE                           # MIT license
├── .gitignore                        # Ignored local/generated files
├── .env.example                      # Environment variable names
├── docker-compose.yml                # API, web, and PostgreSQL services
├── render.yaml                       # Render API deployment
├── .github/
│   └── workflows/
│       └── ci.yml                    # Backend, frontend, and E2E CI
├── docs/
│   ├── PROJECT.md                    # Exact copy of this specification
│   └── test-report.md                # Automated and accuracy report
├── backend/
│   ├── Dockerfile                    # Backend container image
│   ├── .dockerignore                 # Files excluded from backend image
│   ├── pyproject.toml                # Python dependencies and tool config
│   ├── alembic.ini                   # Alembic configuration
│   ├── start.ps1                     # Windows backend start script
│   ├── alembic/
│   │   ├── env.py                    # Alembic environment
│   │   └── versions/
│   │       └── 0001_init.py          # Initial database migration
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                   # FastAPI app factory and middleware
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py             # Environment settings
│   │   │   ├── database.py           # SQLAlchemy engine and sessions
│   │   │   ├── security.py           # Argon2 and JWT
│   │   │   ├── errors.py             # Error response handlers
│   │   │   ├── logging.py            # JSON request logging
│   │   │   └── rate_limit.py         # SlowAPI limiter
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── deps.py               # Auth and database dependencies
│   │   │   └── v1/
│   │   │       ├── __init__.py
│   │   │       ├── auth.py           # Register and login routes
│   │   │       ├── scans.py          # Analyze, save, list, delete routes
│   │   │       ├── dashboard.py      # Dashboard summary route
│   │   │       └── health.py         # Health route
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── user.py               # User table
│   │   │   └── scan.py               # Scan table
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── auth.py               # Auth request/response schemas
│   │   │   └── scan.py               # Scan schemas
│   │   ├── repositories/
│   │   │   ├── __init__.py
│   │   │   ├── user_repo.py          # User database queries
│   │   │   └── scan_repo.py          # Per-user scan queries
│   │   └── services/
│   │       ├── __init__.py
│   │       ├── auth_service.py        # Registration and login rules
│   │       ├── image_service.py       # Image validation and preprocessing
│   │       ├── ocr_service.py         # RapidOCR wrapper
│   │       ├── document_service.py    # PDF/document/text extraction
│   │       ├── date_parser.py         # Date parsing and status rules
│   │       └── scan_service.py        # Analyze, save, list, and summary logic
│   └── tests/
│       ├── conftest.py                # Test database and client fixtures
│       ├── test_date_parser.py        # Date parser tests
│       ├── test_auth.py               # Auth API tests
│       ├── test_scans.py              # Scan and isolation tests
│       ├── test_document_service.py   # PDF/text extraction tests
│       ├── test_security.py           # Password and JWT tests
│       └── fixtures/                 # Test fixture files
└── frontend/
    ├── Dockerfile                     # Frontend container image
    ├── .dockerignore                  # Files excluded from frontend image
    ├── package.json                   # npm scripts and dependencies
    ├── package-lock.json              # Exact npm dependency versions
    ├── tsconfig.json                  # TypeScript configuration
    ├── vite.config.ts                 # Vite and API proxy configuration
    ├── vitest.config.ts               # Component test configuration
    ├── playwright.config.ts           # Browser test configuration
    ├── eslint.config.js               # ESLint configuration
    ├── tailwind.config.ts             # Tailwind theme tokens
    ├── postcss.config.js              # Tailwind/PostCSS plugins
    ├── vercel.json                    # SPA route rewrite
    ├── nginx.conf                     # Container web-server and API proxy
    ├── index.html                     # HTML entry point
    ├── public/
    │   ├── manifest.webmanifest       # PWA manifest
    │   ├── sw.js                      # Service worker
    │   └── icons/
    │       ├── icon.svg               # Standard app icon
    │       └── icon-maskable.svg      # Maskable app icon
    ├── src/
    │   ├── main.tsx                   # React entry point
    │   ├── App.tsx                    # Routes and providers
    │   ├── index.css                  # Tailwind and global styles
    │   ├── vite-env.d.ts              # Vite environment types
    │   ├── lib/
    │   │   ├── api.ts                 # API fetch wrapper
    │   │   ├── auth.tsx               # Auth context
    │   │   ├── image.ts               # Image resize/compression
    │   │   └── format.ts              # Date formatting
    │   ├── types/
    │   │   └── scan.ts                # Shared frontend types
    │   ├── components/
    │   │   ├── Layout.tsx             # Authenticated page layout
    │   │   ├── ProtectedRoute.tsx     # Route guard
    │   │   ├── CameraCapture.tsx      # Camera input
    │   │   ├── ImageUpload.tsx        # File upload input
    │   │   ├── ConfirmDates.tsx       # Editable item confirmation
    │   │   ├── StatusBadge.tsx        # Status text and colour
    │   │   ├── ScanCard.tsx           # History/dashboard card
    │   │   ├── ConfirmDates.test.tsx  # Confirmation component test
    │   │   └── StatusBadge.test.tsx   # Status component test
    │   ├── pages/
    │   │   ├── Login.tsx
    │   │   ├── Register.tsx
    │   │   ├── Dashboard.tsx
    │   │   ├── Scan.tsx
    │   │   ├── History.tsx
    │   │   └── NotFound.tsx
    │   └── test/
    │       └── setup.ts                # Vitest DOM setup
    └── e2e/
        └── scan.spec.ts                # Browser registration/upload/history flow
```

## 5. File responsibilities

### Root

| File | Responsibility |
| --- | --- |
| `README.md` | Setup, screenshots, demo link |
| `.env.example` | Variable names only, no secrets |
| `docker-compose.yml` | API, web and Postgres for local run |
| `render.yaml` | API deploy definition |
| `ci.yml` | Lint, type check, test and build on every push |

### Backend

| File | Responsibility |
| --- | --- |
| `main.py` | App factory, CORS, routers, error handlers |
| `config.py` | Settings loaded from environment |
| `database.py` | Database engine and request-scoped session |
| `security.py` | Argon2 hashing and JWT creation and verification |
| `errors.py` | One error format for all responses |
| `logging.py` | JSON logs with a request ID and no personal data |
| `deps.py` | Current user and database dependencies |
| `auth.py`, `scans.py`, `dashboard.py`, `health.py` | HTTP layer only |
| `models/` | SQLAlchemy tables |
| `schemas/` | Request and response validation |
| `repositories/` | All database queries, always filtered by user ID |
| `auth_service.py` | Registration and login rules |
| `image_service.py` | Validate and preprocess images |
| `ocr_service.py` | OCR wrapper, model loaded once |
| `date_parser.py` | Converts text to dates and status |
| `scan_service.py` | Orchestrates analysis and saving |

### Frontend

| File | Responsibility |
| --- | --- |
| `api.ts` | Fetch wrapper, token, and error mapping |
| `auth.tsx` | Auth context |
| `image.ts` | Client-side resize and compression |
| `format.ts` | Displays dates as 22 Dec 2026 |
| `CameraCapture.tsx` | `<input type="file" accept="image/*" capture="environment">` |
| `ImageUpload.tsx` | Picker, preview, size check |
| `ConfirmDates.tsx` | Editable MFG and EXP form beside the photo |
| `StatusBadge.tsx` | Icon, text and colour |
| `vercel.json` | Rewrite all routes to `index.html` |

## 6. Database

```sql
CREATE TABLE users (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email         TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE scans (
  id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id      UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  product_name TEXT NOT NULL,
  category     TEXT NOT NULL CHECK (category IN ('food','medicine','cosmetic','other')),
  mfg_date     DATE,
  expiry_date  DATE NOT NULL,
  date_source  TEXT NOT NULL CHECK (date_source IN ('printed','calculated','manual')),
  ocr_text     TEXT,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (mfg_date IS NULL OR expiry_date >= mfg_date)
);

CREATE INDEX idx_scans_user_expiry ON scans (user_id, expiry_date);
```

Status is **calculated on read**, never stored, so it cannot become stale.

## 7. API contract (`/api/v1`)

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/auth/register` | Create account |
| POST | `/auth/login` | Get access token |
| POST | `/scans/analyze` | Image in, detected dates out (not saved) |
| POST | `/scans` | Save confirmed record |
| GET | `/scans?status=&q=&page=` | History |
| DELETE | `/scans/{id}` | Delete own record |
| GET | `/dashboard/summary` | Counts and expiring soon |
| GET | `/health` | Liveness check |
| GET | `/health/ready` | Database readiness check |

```json
{
  "mfg_date": "2026-08-31",
  "expiry_date": "2027-02-28",
  "source": "calculated",
  "status": "NOT_EXPIRED",
  "raw_text": "PKD 31/08/26 BEST BEFORE 6 MONTHS",
  "needs_confirmation": true
}
```

Errors: `{"error": {"code": "IMAGE_TOO_LARGE", "message": "Maximum size is 5 MB"}}`

## 8. Core code

### `backend/app/services/date_parser.py`

```python
import calendar
import re
from dataclasses import dataclass
from datetime import date

MONTHS = {m.upper(): i for i, m in enumerate(calendar.month_abbr) if m}
MON = "|".join(MONTHS)
SEP = r"\s*[/.\-]\s*"

DATE_RE = re.compile(
    rf"(?<![A-Z0-9])(?:"
    rf"(?P<iy>20\d\d)-(?P<im>\d\d)-(?P<id>\d\d)"
    rf"|(?P<d>\d{{1,2}}){SEP}(?P<m>\d{{1,2}}){SEP}(?P<y>20\d\d|\d\d)"
    rf"|(?:(?P<td>\d{{1,2}})[\s\-/.]*)?(?P<mon>{MON})[A-Z]*[\s\-/.,']*(?P<ty>20\d\d|\d\d)"
    rf"|(?P<nm>\d{{1,2}}){SEP}(?P<ny>20\d\d|\d\d)"
    rf")(?!\d)"
)
LABELS = {
    "MFG": r"MFG|MFD|MANUFACTUR\w*|PKD|PACKED",
    "EXP": r"EXP\w*|USE\s*BY|USE\s*BEFORE|BEST\s*BEFORE|\bBB\b",
}
DURATION_RE = re.compile(
    r"(?:BEST\s*BEFORE|USE\s*BEFORE|USE\s*WITHIN)\D{0,15}?(\d{1,2})\s*(DAY|MONTH|YEAR)S?"
)


@dataclass(frozen=True)
class Found:
    value: date
    kind: str | None  # "MFG", "EXP" or None when unclear
    raw: str


def _build(m: re.Match, kind: str | None) -> date | None:
    g = m.groupdict()
    if g["iy"]:
        y, mo, d = g["iy"], g["im"], g["id"]
    elif g["d"]:
        y, mo, d = g["y"], g["m"], g["d"]  # day-first (Indian packs)
    elif g["mon"]:
        y, mo, d = g["ty"], MONTHS[g["mon"]], g["td"]
    else:
        y, mo, d = g["ny"], g["nm"], None
    y, mo = int(y), int(mo)
    y += 2000 if y < 100 else 0
    try:
        if d is None:  # month-only: EXP = month end, otherwise month start
            d = calendar.monthrange(y, mo)[1] if kind == "EXP" else 1
        return date(y, mo, int(d))
    except (ValueError, calendar.IllegalMonthError):
        return None


def add_months(start: date, months: int) -> date:
    y, m = divmod(start.month - 1 + months, 12)
    y, m = start.year + y, m + 1
    return date(y, m, min(start.day, calendar.monthrange(y, m)[1]))


def parse(text: str) -> dict:
    text = text.upper()
    found, last_end = [], 0
    for m in DATE_RE.finditer(text):
        before = text[max(last_end, m.start() - 30):m.start()]
        kinds = [k for k, p in LABELS.items() if re.search(p, before)]
        kind = kinds[0] if len(kinds) == 1 else None
        value = _build(m, kind)
        if value:
            found.append(Found(value, kind, m.group().strip()))
            last_end = m.end()

    mfg = next((f.value for f in found if f.kind == "MFG"), None)
    exp = next((f.value for f in found if f.kind == "EXP"), None)
    source = "printed" if exp else None

    dur = DURATION_RE.search(text)
    if not exp and mfg and dur:
        n, unit = int(dur[1]), dur[2]
        if unit == "DAY":
            exp = date.fromordinal(mfg.toordinal() + n)
        else:
            exp = add_months(mfg, n * (12 if unit == "YEAR" else 1))
        source = "calculated"

    if mfg and exp and exp < mfg:
        exp, source = None, None  # impossible pair: ask the user

    return {"mfg_date": mfg, "expiry_date": exp, "source": source,
            "candidates": found}


def status(expiry: date | None, today: date, soon_days: int = 30) -> str:
    if expiry is None:
        return "UNKNOWN"
    left = (expiry - today).days
    if left < 0:
        return "EXPIRED"
    return "EXPIRING_SOON" if left <= soon_days else "NOT_EXPIRED"
```

### `backend/tests/test_date_parser.py`

In the project, change the import to `from app.services.date_parser import parse, status`.

```python
from datetime import date
import pytest
from date_parser import parse, status

@pytest.mark.parametrize("text,expected", [
    ("MFG 12/03/2026 EXP 11/03/2027", date(2027,3,11)),
    ("EXP: 02/28", date(2028,2,29)),
    ("USE BY 05 JAN 27", date(2027,1,5)),
    ("Expiry Date MAR 2027", date(2027,3,31)),
    ("PKD 31/08/26 BEST BEFORE 6 MONTHS", date(2027,2,28)),
    ("BEST BEFORE 9 MONTHS FROM MFD: 10.2026", date(2027,7,1)),
    ("EXP 2027-01-15", date(2027,1,15)),
    ("LOT 12/45 NET WT 100 G", None),
    ("MFG EXP 01/2025 01/2026", None),
    ("EXP 31/02/2027", None),
])
def test_expiry(text, expected):
    assert parse(text)["expiry_date"] == expected

def test_status():
    t = date(2026,12,22)
    assert status(date(2026,12,21), t) == "EXPIRED"
    assert status(t, t) == "EXPIRING_SOON"
    assert status(date(2027,6,1), t) == "NOT_EXPIRED"
    assert status(None, t) == "UNKNOWN"
```

Known limitations: side-by-side headings such as "MFG EXP" followed by two dates fall back to manual entry. Dot-matrix printing, curved bottles, and glare reduce OCR accuracy. The supported formats are day-first.

### `backend/app/services/ocr_service.py`

```python
from functools import lru_cache

import numpy as np
from rapidocr import RapidOCR


@lru_cache
def _engine() -> RapidOCR:
    return RapidOCR()


def read_text(image: np.ndarray) -> str:
    result = _engine()(image)
    if result.txts is None:
        return ""
    return " ".join(t for t, s in zip(result.txts, result.scores) if s >= 0.5)
```

### `backend/app/services/image_service.py`

```python
import cv2
import numpy as np

MAX_BYTES = 5 * 1024 * 1024


def preprocess(data: bytes) -> np.ndarray:
    if len(data) > MAX_BYTES:
        raise ValueError("IMAGE_TOO_LARGE")
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("INVALID_IMAGE")
    scale = 1600 / max(img.shape[:2])
    if scale < 1:
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
```

Run OCR in a plain `def` route so FastAPI uses a worker thread.

## 9. UI design

**Style:** Clean, mobile-first design with large touch targets (44 px) and one primary action per screen.

| Token | Value |
| --- | --- |
| Primary | `#1D4ED8` |
| Background / surface | `#F8FAFC` / `#FFFFFF` |
| Text | `#0F172A` |
| Expired | `#B91C1C` |
| Expiring soon | `#B45309` |
| Not expired | `#15803D` |
| Unknown | `#475569` |
| Font | Inter, system-ui |

| Screen | Content |
| --- | --- |
| Dashboard | Three count cards, expiring list, and large Scan button |
| Scan | Camera, upload, preview, and progress |
| Confirm | Photo, editable fields, product name, and Save |
| History | Search, status filters, cards, and delete |

Every screen needs loading, empty and error states.

## 10. Security checklist

- Argon2 password hashing, short-lived JWT (30 minutes).
- Keep the token in memory; the user logs in again after refresh (a simple v1 choice).
- CORS limited to the frontend origin.
- Rate-limit login and analyze requests (slowapi).
- Check file content, byte size, and pixel dimensions.
- Every scan query filters by `user_id`; test that user A cannot delete user B's record.
- Secrets only in environment variables: `DATABASE_URL`, `JWT_SECRET`, `CORS_ORIGIN`.

## 11. Testing

| Level | Tool | Covers |
| --- | --- | --- |
| Unit | pytest | Parser, status, security |
| API | pytest, TestClient | Auth, scans, data isolation |
| UI | Vitest, Testing Library | Forms and badge |
| End to end | Playwright | Login, upload, confirm, and history |
| Accuracy | 100 real photos | Correct expiry %, wrong date %, and manual entry % |

A wrong date is worse than no date, so report that number separately.

## 12. Run and deploy

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install fastapi "uvicorn[standard]" python-multipart rapidocr onnxruntime \
  opencv-python-headless sqlalchemy alembic "psycopg[binary]" pydantic-settings \
  pyjwt argon2-cffi slowapi pytest httpx ruff
alembic upgrade head
uvicorn app.main:app --reload

# frontend
cd frontend
npm install
npm run dev
```

After the first successful run, pin exact versions in `pyproject.toml` and commit `package-lock.json`.

**Deploy:** Create a Neon database, deploy `backend/` to Render with the environment variables, then deploy `frontend/` to Vercel with `VITE_API_URL`.

## 13. Delivery plan (6 weeks)

| Week | Output |
| --- | --- |
| 1 | Repo, CI, parser and tests |
| 2 | OCR pipeline, test on real packets, memory check |
| 3 | Auth, database, APIs |
| 4 | Frontend screens |
| 5 | Integration, end-to-end tests, deploy |
| 6 | Accuracy report, documentation, demo |

## 14. Definition of done

- [ ] All functional requirements work on a phone
- [ ] CI is green
- [ ] Accuracy report written from real photos
- [ ] No secrets in the repository
- [ ] Live demo and offline backup ready

## 15. Future scope

Expiry reminders, barcode lookup, Tamil interface, on-device OCR, optional vision-model fallback for hard images.

## 16. Viva Talking Points

- **Why OCR plus rules, not an LLM?** Predictable, testable, free, and private.
- **Why confirm dates?** OCR can misread a digit, and medicine safety matters.
- **Why store confirmed images?** The product preview and history retain evidence for review; deployments use per-user access plus durable storage.
- **Why a modular monolith?** Simple to deploy and still cleanly separable.
