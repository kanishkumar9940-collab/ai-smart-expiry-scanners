# AI Smart Expiry Date Scanner: Project Blueprint

You are a senior full-stack engineer. Build the "AI Smart Expiry Date Scanner" in this workspace today. The specification is `docs/PROJECT.md`. Read all of it first and follow it.

## Today's scope (MVP)

Build: register/login, camera or upload, OCR, date detection, confirm/edit, status, history with delete, and a simple dashboard.
Skip for now: Playwright, Alembic, deployment, rate limiting, and PWA icons. List them in the README under "Next".
Database: SQLite locally through SQLAlchemy 2, configured by `DATABASE_URL` so PostgreSQL works later. Use portable column types and create tables on startup.

## Rules

1. Copy `date_parser.py` and its tests exactly from section 8 (only fix the import path). Do not rewrite them.
2. Write complete files. No TODOs, placeholders, or mock data in app code.
3. Never guess a date. An unclear result means manual entry. Never show "safe to eat".
4. Do not store uploaded images. Filter every scan query by user ID.
5. Secrets go in `.env`; commit only `.env.example`.
6. Check installed package versions before using their APIs. Pin the versions that work.
7. Detect my operating system and use matching terminal commands.

## Phases

Work in order. After each phase, run the check, fix all errors, and then continue without waiting for me. Stop only if you need something that only I can do.

| Phase | Build | Check |
| --- | --- | --- |
| 1 | Folder structure, backend venv, dependencies, and `.gitignore` | Imports succeed |
| 2 | Date parser and tests | All 11 tests pass |
| 3 | Image service, OCR service, and `POST /api/v1/scans/analyze` | Generate a test image containing "EXP 15/03/2027" and get that date back |
| 4 | Auth, models, scans CRUD, dashboard summary, and health | pytest passes, including "user A cannot delete user B's scan" |
| 5 | React + TypeScript + Vite + Tailwind frontend, all pages in section 4, and colours from section 9 | `npm run build` succeeds |
| 6 | Connect frontend to API with a Vite dev proxy for `/api`, loading/empty/error states | Register, upload, confirm, save, and see it in history |
| 7 | README with run steps and demo script | A fresh start works by following it |

To test the camera on my phone over the same Wi-Fi, run Vite with `--host`.

At the end, report what works, what you could not verify, and the two commands to start the app.

Start with Phase 1 now.
