# Production Readiness Audit

**Project:** AI Smart Expiry Date Scanner  
**Audit date:** 2026-12-27  
**Target:** Vercel frontend, Render backend, PostgreSQL, privately hosted Ollama  
**Deployment performed:** No  
**Product features changed:** No; Phases 2–4 hardened upload handling, database
startup/migrations, and production detector packaging without removing features.

## Executive decision

**Not ready for public production deployment yet.** The current local application has
good automated coverage for its main flows, and its authentication, per-user
authorization, confirmation-before-save, idempotency, and fallback behavior have
useful tests. The production target is not fully wired or validated:

1. A Vercel build without `VITE_API_URL` sends API requests to the Vercel SPA
   origin, where the catch-all rewrite serves `index.html`, not the Render API.
2. The backend image now declares CPU detector dependencies and a pinned,
   build-time model cache. Local detector inference passes, but the Docker build
   did not complete because package downloads were extremely slow; image size,
   container inference, and container health remain unverified.
3. Render does not set an Ollama endpoint. Its default is loopback, which is not
   the developer's local Ollama and will not reach a separate hosted model.
4. `render.yaml` does not provision PostgreSQL; production `DATABASE_URL` remains
   an operator-supplied value. An isolated PostgreSQL 16 migration, integration,
   and backup/restore test has now passed locally, but no managed staging or
   production database was provisioned.
5. Upload limits are enforced in application and Nginx configuration, but the
   deployed Render edge has not been tested.

Do not expose the app to production users until the HIGH items below are resolved
and tested against the actual hosting topology. Do not run a production database
migration until a backup and restore have been proven.

## Scope and safety

Reviewed the requested README and project/test documents, Render/Compose/Vercel
configuration, CI, backend routes/services/models/schemas/repositories/migrations,
frontend API/auth/pages/components/PWA configuration, and relevant tests. This was
a source/configuration audit, not a penetration test or a line-by-line review of
third-party packages and generated files.

- No deployment or cloud resource operation was performed.
- The application database `backend/expiry.db` was not read, reset, migrated, or
  modified; its last-write timestamp predates this OCR-first work. PostgreSQL
  verification used only uniquely named test databases in a separate Compose
  project and volume, with synthetic records.
- **Database incident:** An initial targeted pytest run used the pre-existing
  `backend/test_expiry.db`; its autouse fixture drops and recreates its tables.
  That file was therefore reset, and its prior contents cannot be reconstructed
  from the available workspace. This was not the application database
  `backend/expiry.db`. The test fixture now creates a unique temporary database
  outside the workspace and removes it at process exit; all subsequent tests
  used that isolated path.
- Existing project `.env` files were not read. The temporary test-only
  PostgreSQL environment file was removed after testing; its credentials are not
  included in this report.
- At Phase 4's initial Docker inspection, both protected Resume AI RAG
  containers were running. A later read-only check found the frontend exited
  with code 0 and the API exited with code 143; no commands targeted those
  containers, and the cause of the status change is unknown. They were not
  restarted or otherwise modified.
- At audit time, Ollama was listening on `127.0.0.1:11434`; the FastAPI and Vite
  ports `8010` and `5173` were not listening. The E2E suite started its own
  isolated API and frontend.

## Automated verification

| Check | Result | Notes |
| --- | --- | --- |
| Backend pytest | **153 passed on SQLite; 153 passed on PostgreSQL** | SQLite run used isolated temporary files. PostgreSQL run used a separate local test database and synthetic data. |
| Backend Ruff | **Passed** | `ruff check app tests alembic` |
| OCR-first backend regression suite | **155 passed** | Full suite rerun after isolating pytest's SQLite database. |
| Frontend ESLint | **Passed** | `npm run lint` |
| Frontend Vitest | **16 passed** | 9 test files |
| Frontend TypeScript/production build | **Passed** | `npm run build` |
| Playwright | **5 passed, 1 skipped** | The model-backed real-image test is gated by `RUN_REAL_IMAGE_E2E=1` and was not enabled. |
| Compose configuration | **Valid** | Re-parsed after OCR-first mode interpolation; isolated PostgreSQL Compose project ran in Phase 3. |
| Render YAML / Vercel JSON | **Parsed** | Syntax only; no platform deployment validation. |
| npm audit | **0 reported vulnerabilities** | Both production-only and full dependency audit runs. |
| Python dependency consistency | **Passed** | `pip check`; no Python CVE audit tool was run. |
| Ollama/model inventory | **Passed** | `qwen3:1.7b` is installed; `/api/tags` returned it. |
| Direct Ollama chat probe | **Passed** | Local model returned the requested `READY` response. |
| Product extraction service → Ollama | **Passed** | Local service extracted grounded fields from a synthetic, non-user sample. This did not exercise a running FastAPI server. |
| Alembic complete-chain migration | **Passed on SQLite and PostgreSQL** | Both isolated databases reached `0005_scan_normalized_name_not_null`; PostgreSQL `alembic check` reported no new operations. |
| PostgreSQL migration/integration | **153 passed** | PostgreSQL 16.15, psycopg 3.3.3; synthetic integration cases covered the requested workflows. |
| PostgreSQL backup/restore | **Passed** | Custom-format dump restored into a separate empty test database; row hashes, schema objects, constraints, and revision matched. |
| Docker Engine | **Available** | Docker Engine 29.10.1. No commands targeted Resume AI RAG containers; a later read-only check found them exited (exit codes 0 and 143, not OOM). |
| Isolated Docker network: PyPI | **Reachable; variable latency** | PyPI JSON returned HTTP 200 in 0.243 s; a 1 KiB sample from the NumPy simple index took 9.757 s. |
| Isolated Docker network: wheel host | **Payload throughput severely constrained** | DNS resolved and wheel-host HEAD returned HTTP 200 in 0.269 s. A 1 KiB ranged body took 8.694 s (~0.1 KiB/s); a separate 11,050-byte `six` wheel GET timed out after 15 s. |
| Isolated Docker network: CPU wheel index | **Reachable** | `download.pytorch.org/whl/cpu/torch/` returned HTTP 200 and a 1 KiB sample in 0.189 s. This is not used by OCR-first installation. |
| Detector/OCR targeted tests | **39 passed** | `test_product_detection.py`, `test_product_extraction.py`, `test_product_analysis_service.py`, and `test_scans.py`; includes OCR category precedence and unavailable-detector fallback. |
| Real-image detector smoke test | **Passed with classification caveat** | Two local sample product photos each produced one box. Labels were semantically wrong on both samples; this is not an accuracy result. |
| Detector load/inference resources | **Measured locally** | Pinned offline model initialization took 5.9–10.9 s across runs; largest observed process peak RSS was 2,916 MiB (~2.85 GiB); inference took 7.7–13.6 s, with about 46–60 CPU-seconds per image on the Windows host. |
| OCR sample-image latency | **Measured locally** | Full-image OCR took 3.05 s and 1.84 s on two existing sample photos; warm-process RSS was 183.7–185.6 MiB. This is a tiny sample, not a capacity test. |
| Production Docker image build | **Not completed** | First attempt failed on an interrupted partial PyPI wheel and transient package-host DNS errors. Retry resolved dependencies and reused cached wheels, but stalled on 183.9 MB CPU Torch download with no visible progress for over five minutes; stopped before model caching. |
| Detector inside production image / Docker health | **Not verified** | No completed Phase 4 image was available to start; no container inference or health check was performed for this build. |
| Docker image size | **Not measured** | A final image layer was not produced. The selected model's safetensors checkpoint alone is 689,359,096 bytes. |
| OCR-first Docker build | **Stopped; image not produced** | After dependency-layer caching and bounded pip retry/timeout settings were added, the single controlled build again stalled on the 15.7 MB NumPy 2.5.5 wheel and was stopped after five minutes without visible progress. No image was produced and no further build was attempted. |
| OCR-first Docker container/features/resources | **Not verified** | No image was available to start; no container, database, or volume was created for this work. Image size, memory, startup, health, OCR, document types, and runtime imports remain unmeasured. |
| Synthetic local OCR smoke test | **Passed** | Generated non-sensitive text image returned `MILK` and `EXP 01/01/2027` from local RapidOCR. This does not substitute for container OCR or representative invoice testing. |
| Load/traffic test | **Not run** | No throughput, concurrency, latency, or saturation budget has been established. |
| Real OCR / five-medicine invoice accuracy | **Not established** | No representative accuracy corpus was run; the gated real-photo browser case was skipped. |

The initial audit's first attempt to run pytest from an arbitrary temporary
working directory produced two Alembic path-resolution failures. The tests use a
relative `script_location`; rerunning from an isolated backend copy with the
expected working directory passed. Phase-specific results above supersede those
initial counts.

## OCR-first Docker variant (latest work)

**Status: Configuration and scan behavior implemented; staging image verification
is blocked.** Runtime `PRODUCT_DETECTOR_MODE` accepts only `ocr_first` and
`grounding_dino`. Python settings retain the existing detector-enabled default.
OCR-first scan analysis skips the product detector entirely, returns an explicit
unavailable status for physical detection, and keeps OCR-derived invoice rows
available for user review and confirmation. A regression test verifies that the
detector function and imports of Torch/Transformers are not attempted, the invoice
row is preserved, and analysis creates no product records.

The Dockerfile defaults to `ocr_first`, installs only the core OCR/document/auth/
database dependencies, and skips model caching. The dependency list is read from
`pyproject.toml` in a separate layer before application source is copied, so source
edits no longer invalidate the dependency layer. A BuildKit pip cache mount uses
locked sharing, pip progress is enabled, and retry/read timeout limits are bounded.
This improves cache reuse and diagnosability but cannot compensate for a stalled
wheel-content connection. An explicit
`--build-arg PRODUCT_DETECTOR_MODE=grounding_dino` retains the CPU detector build
and pre-caches the pinned model. Docker Compose passes the same configurable mode
at build and runtime; Render explicitly selects `ocr_first`. Test/lint tools now
live in the `dev` optional dependency group, and CI installs that group. The
Grounding DINO implementation and existing model-cache path remain available.

**Verification:** Backend pytest **155 passed** and Ruff **passed**. Compose
configuration and Render YAML parsed successfully after the final Compose
interpolation change. A synthetic host-side OCR smoke test returned `MILK` and
`EXP 01/01/2027`; this is not container validation. Frontend code was not
changed, so frontend tests were not rerun. The optimized Docker build processed
cached dependency metadata in about 48 seconds, then stalled at the uncached
NumPy wheel with no visible progress for five minutes and was stopped. The
isolated network probe found DNS resolution and successful HTTPS/HEAD requests,
but wheel-content body traffic was only about 0.1 KiB/s for a 1 KiB range;
another 11 KB wheel download timed out. This points to outbound CDN/file-transfer
throughput rather than DNS or certificate negotiation. Thus
there is no OCR-first image, container health check, authenticated container
test, image-size measurement, OCR latency, or memory measurement. No staging or
production deployment was attempted.

**Files changed for this variant:**

- `backend/app/core/config.py`
- `backend/app/services/scan_service.py`
- `backend/pyproject.toml`
- `backend/Dockerfile`
- `backend/.dockerignore`
- `backend/tests/test_config.py`
- `backend/tests/test_scans.py`
- `backend/tests/conftest.py`
- `.github/workflows/ci.yml`
- `docker-compose.yml`
- `render.yaml`
- `README.md`
- `docs/production-readiness-report.md`

**Files changed for the download diagnosis:** `backend/Dockerfile` and
`docs/production-readiness-report.md`. No database, Compose volume, or application
container was used or modified. The three short-lived network-probe containers ran
with `--rm`, no volume, and no ports; they were removed automatically.

**Remaining blockers:** Resolve Docker package-download throughput, build the
OCR-first image, confirm Torch/Transformers and detector model files are absent,
start it with a unique test-only SQLite database and no mounts, then verify
startup, health, auth/CSRF, actual OCR, PDF/DOCX/XLSX/PPTX extraction, invoice
rows/import confirmation, duplicate idempotency, dashboard/history/chat,
container logs, size, and peak memory. Do not infer cloud capacity from host or
unit-test results. The separate detector-enabled image still requires its own
build/inference and resource verification.

## Feature verification

| Feature | Evidence and result |
| --- | --- |
| FastAPI startup and health | Backend API tests passed against PostgreSQL; migrations reached `0005_scan_normalized_name_not_null`. Playwright's earlier isolated server covered health and local app startup. |
| Registration, login, logout, JWT/CSRF | Backend and browser tests cover cookie sessions, logout/replay rejection, CSRF/origin enforcement, and auth restoration. |
| Per-user data isolation and delete permissions | Backend tests cover ownership checks for inventory, products, image reads, and scans. |
| File upload and document processing | Unit/API and browser tests cover accepted sample uploads and document image processing. No hostile/boundary-sized multipart stress test was run; see HIGH finding H4. |
| OCR/date extraction | Unit/parser coverage passes. Real-world OCR accuracy, especially five-medicine invoices and varied image quality, is unmeasured. |
| Multi-medicine extraction/confirmation | Parser tests exercise two- and three-row text examples. Frontend component tests render five separate medicine cards, and backend import tests insert five items. No real five-medicine invoice was OCR'd and confirmed end to end. |
| Confirmation-based saving | Analysis is tested not to persist products before confirmation; confirmation and product persistence have API/E2E coverage. |
| Duplicate detection/fingerprinting/quantity | Backend tests cover same-fingerprint idempotency, per-user fingerprint isolation, matching item updates, unchanged records, and quantity replacement without accidental addition. |
| Dashboard/history/delete | API and browser tests cover summary, history, product persistence, and logout protection. |
| Chat inventory facts/user isolation/safety | Tests cover deterministic SQL-derived counts, dates, per-user isolation, medicine exclusion, and unsupported questions. **This route does not call Ollama**; it uses rule-based intent matching and fixed response templates. |
| Product attribute AI/fallback | The extraction service calls configured Ollama, is covered by mocked tests, and was probed locally with a synthetic sample. Offline extraction fallback is tested. |
| Responsive UI | A small-screen Playwright navigation test passes. This is not a full device/browser/accessibility audit. |
| PWA | Manifest and service worker are present; the worker does not cache `/api/` responses. Installability and offline behavior were not verified on real mobile devices. |
| Production API routing | **Not ready by default.** The API base falls back to `/api/v1`; the Vercel rewrite sends paths to the SPA. Set and verify the production `VITE_API_URL`. |

## Findings

### HIGH

**H1 — Vercel production API requests are not routed to Render by default.**  
**Phase 1 status:** Fixed in code. The frontend now normalizes `VITE_API_URL`,
requires HTTPS for production absolute URLs, and preserves the local `/api/v1`
proxy fallback. Vercel still requires the real build-time environment variable
and deployment-origin verification; no Vercel deployment was performed.

`frontend/src/lib/api.ts` resolved `VITE_API_URL` or the `/api/v1` fallback. `frontend/vercel.json`
rewrites every path to `/index.html`; it contains no Render API proxy. If the Vercel
build omits `VITE_API_URL`, API calls receive the frontend HTML instead of API
JSON, so login and all authenticated features fail. The Docker frontend's build
argument does not configure a Vercel build.

**Required before deployment:** Set Vercel's build-time `VITE_API_URL` to
`https://<render-api-host>/api/v1`, use `frontend/` as the Vercel root directory,
and verify login, cookie/CSRF behavior, upload, and image retrieval from the
production origin. Set Render `CORS_ORIGIN` to the exact HTTPS Vercel custom
domain. Do not put credentials or private keys in any `VITE_` variable.

**H2 — Production detector image build and resource validation remain unverified.**  
**Phase 4 status: Dependencies and model-cache strategy implemented; Docker image
verification blocked by package-download throughput.** `backend/pyproject.toml`
now has a CPU-only `vision-cpu` extra pinning Torch 2.8.0+cpu, torchvision
0.23.0+cpu, Transformers 4.57.6, and Pillow 11.3.0. The Dockerfile installs that
extra from the PyTorch CPU wheel index and bakes the Grounding DINO Tiny model at
immutable revision
`a2bb814dd30d776dcf7e30523b00659f4f141c71` into the Hugging Face cache. It
includes the safetensors weights and required processor/tokenizer metadata, not
the duplicate `pytorch_model.bin` weights. The image sets the Hugging Face cache
path and offline flags, so request-time inference must not download model files.
The model's license is Apache-2.0.

The local Python 3.13 environment already had the pinned optional packages and
model cache. With offline flags enabled, initialization of the pinned revision
took 5.9–10.9 seconds across separate processes. Two local product sample images
each yielded one detection; inference took 7.7–13.6 seconds across runs and
consumed about 46–60 process CPU-seconds per image on the Windows host. The
largest observed peak process RSS was 2,916 MiB (about 2.85 GiB). OCR of the
same two full images took 3.05 and 1.84 seconds; OCR process RSS was about
184–186 MiB. Two photos are not representative of device, lighting, packaging,
image-size, or concurrency variation.

**Why labels were wrong:** `PRODUCT_QUERIES` contains eight broad phrases joined
into one prompt. Grounding DINO is open-vocabulary localization, not a product
classifier or brand/name recognizer; its `text_labels` reflect caption phrase
matching and may combine phrases, as observed. The 0.35 box and 0.25 text
thresholds discard weaker scores but are not calibrated accuracy guarantees.
NMS removes overlapping/contained boxes; it does not correct semantic labels.
The local milk sample's label was cosmetic/grocery; the cocoa sample's label was
medicine/product bottle. These results demonstrate the labels cannot be
presented as product identity.

The existing analysis path keeps detector boxes separate from OCR extraction:
product names are parsed from OCR text and Ollama fields are merged only when
grounded in that text. Preview category selection prioritizes OCR text over the
detector category, and the UI presents the detection confidence for review.
Existing regression coverage verifies OCR category wins over an incorrect
detector category, OCR continues if the detector is unavailable, product
confirmation requires a name, and products are not saved before confirmation.
No low-score boxes below the configured thresholds are returned by
post-processing; scores that pass can still be false positives, so user review
remains essential. The raw generic model label must not be interpreted as a
verified product name.

**Build diagnosis:** The prior build log showed the 27.8 MB ONNX Runtime wheel
stopped at 21.8 MB, followed by DNS resolution errors for
`files.pythonhosted.org`. This points to transient package-host connectivity,
not an incompatible pinned package. On the follow-up, clean Docker containers
resolved/reached PyPI and the PyTorch CPU index, and the Hugging Face model URL
resolved to `us.aws.cdn.hf.co`; pinned dependency metadata resolved successfully.
The persistent pip cache reused many wheels, but uncached downloads remained very
slow: RapidOCR (27.3 MB) took 2:08 at about 125 kB/s, Ruff (11.2 MB) took 46 s,
and the 183.9 MB CPU Torch wheel showed no visible progress for over five
minutes. The bounded retry was stopped there, before the model download.

No Phase 4 image was produced; image size, package presence inside the image,
model cache inside the image, container startup/health, OCR/detector inference
and offline fallback inside Docker remain unverified. No model download during
inference can be proven until this container test runs.

`scan_service.py` already turns `ProductDetectorUnavailable` into an explicit
`unavailable` detection/product-analysis status while preserving OCR-derived
invoice items. Targeted scan tests confirm OCR still succeeds when the detector
is unavailable and products are not saved before user confirmation. Backend
pytest passed 153 tests and Ruff passed after the dependency/revision changes.

**Phase 4 files changed:**

- `backend/Dockerfile`
- `backend/pyproject.toml`
- `backend/app/core/config.py`
- `backend/app/services/product_detection_service.py`
- `backend/tests/test_product_detection.py`
- `docs/production-readiness-report.md`

**Required before deployment:** Complete a clean Docker build in an environment
with reliable PyPI and Hugging Face access; confirm the baked revision loads with
network disabled; record final image size; start the container and verify
liveness/readiness; run detector and OCR fallback tests in that image. No Render
plan is specified in `render.yaml`. The local detector peak does not include
API/OCR concurrency overhead. Use at least a 4 GiB class for staging evaluation;
that leaves limited headroom above the detector alone, so the combined service
may require 6 GiB or more after realistic concurrency testing. Do not infer
production capacity from these host-only measurements.

**H3 — Hosted Ollama is not configured, and the default endpoint is loopback.**  
`render.yaml` has no `OLLAMA_BASE_URL` or `OLLAMA_MODEL`; the backend default is
`http://localhost:11434`. In a Render API container, that points to the API
container itself, not this Windows Ollama process or a separate hosted Ollama
service. Product-attribute extraction will fail/timeout and fall back to OCR.
The inventory chat route is deterministic and does not use Ollama at all, despite
the README describing Ollama-generated natural-language explanations.

**Required before deployment:** Decide whether Ollama is needed for product
extraction only or whether chat must also use an LLM. Host Ollama on a private,
adequately sized service/VM; keep port 11434 off the public internet; restrict
network access to the API; use an authenticated TLS gateway/service identity if
traffic crosses a trust boundary. Configure `OLLAMA_BASE_URL` to that private
endpoint and verify connection, timeout, model availability, and offline fallback
from the deployed API network. Never point a cloud service at developer localhost.

**H4 — Upload routes previously materialized unbounded request bodies before size validation.**  
**Phase 2 status:** Fixed in code. The two analysis endpoints now have a 6 MiB
ASGI request-body cap, bounded chunk reads with the existing 5 MiB per-file cap,
extension and content validation, and explicit 413 responses for oversized
uploads. The nginx API proxy permits 6 MiB to allow multipart/OCR form overhead.
The cap still needs verification on the actual Render deployment edge.

Before Phase 2, `backend/app/api/v1/scans.py` read both upload routes with
unbounded `.read()` calls; the 5 MiB checks happened later in document or image
processing. Also, `document_service.supported` checked only for a non-empty
filename. An authenticated client could send very large request bodies or
disguised/unsupported files before meaningful validation.

**Phase 2 validation results:**

- Backend pytest: **146 passed** (temporary isolated source/database).
- Backend Ruff: **passed**.
- Frontend ESLint: **passed**.
- Frontend Vitest: **22 passed**.
- Frontend production build: **passed**.
- Playwright: **5 passed, 1 model-backed real-image test skipped**.
- Docker Compose syntax: **passed**; the local Docker daemon was not available for
  image/container testing.
- Regression coverage includes files just below and exactly at 5 MiB, file over
  5 MiB, very large request bodies with and without `Content-Length`, unsupported
  extension, mismatched/binary content, supported text/office/PDF formats,
  five-row invoice parsing (existing coverage), authentication (existing
  coverage), and no persistence during analysis.

**Required before public exposure:** Verify just-under/over-limit behavior through
the actual deployed proxy and API, and add concurrency/resource limits for OCR
and document parsing.

**Remaining:** Verify the configured limit through the real Render edge and
staging deployment. The 6 MiB request cap and 5 MiB per-file cap bound upload
bytes, but do not by themselves establish OCR concurrency capacity or protect
against all parser/inference resource exhaustion.

**H5 — PostgreSQL production readiness.**  
**Phase 3 status: Local PostgreSQL verification complete; managed staging and
production remain unprovisioned.** `render.yaml` keeps `DATABASE_URL` as an
operator-supplied secret and does not create a cloud database. `database.py`
normalizes Render-style PostgreSQL URLs to the installed psycopg v3 driver and
enables SQLAlchemy connection pre-ping. The forward migration backfills missing
normalized names, enforces non-null, and widens Alembic's version column to
`VARCHAR(64)` so `0005_scan_normalized_name_not_null` fits PostgreSQL's version
table. Redundant single-column indexes were removed from ORM metadata where
existing unique/composite indexes already cover the leading columns.

The Docker image no longer runs migrations in every API container. Render's
`preDeployCommand` runs `alembic upgrade head` once before the service starts;
Docker Compose retains a migration command for its single local API service, and
`backend/start.ps1` retains its existing development migration workflow.

**Isolated PostgreSQL setup:** Docker Engine 29.10.1 was available. A dedicated
Compose project `expiry-pg-phase3-20261227-a41f9c8b` ran
`postgres:16-alpine` / PostgreSQL **16.15**, bound only to `127.0.0.1:55438`.
It used test-only credentials, database `expiry_phase3_test_a41f9c8b`, and fresh
named volume `expiry_phase3_pgdata_a41f9c8b`; it did not reuse the app Compose
volume. Separate integration and restore databases were
`expiry_phase3_test_int_a41f9c8b` and
`expiry_phase3_test_restore_a41f9c8b`. Psycopg **3.3.3** and SQLAlchemy's
`psycopg` dialect connected successfully. The two
`resume-ai-rag-{frontend,api}-1` containers remained healthy on ports 8080 and
8000 and were not touched at the time of that PostgreSQL verification.

**Migration and schema results:** The migration database was confirmed empty
before migration. Alembic applied revisions `0001` through
`0005_scan_normalized_name_not_null`; `alembic current` reported that revision as
head, and `alembic check` reported no new upgrade operations. Schema inspection
confirmed all five application tables plus `alembic_version`, user foreign keys,
unique constraints, indexes, check constraints, required non-null columns, and
the invoice import fingerprint/count columns. A synthetic legacy scan exercised
the normalized-name backfill. The PostgreSQL run exposed the original
`VARCHAR(32)` version-column limit; the migration now expands it to 64 and
re-runs successfully.

**PostgreSQL integration:** The full backend suite passed **153/153** against the
separate local PostgreSQL integration database. It covers registration/login,
scan creation, five-item import, duplicate/fingerprint idempotency, quantity
updates, distinct batches, dashboard/history, delete permissions, per-user
isolation, and transaction rollback. Its guarded fixture rebuilds only the
local integration database's app tables from ORM metadata per test; the
independent migration database retains the Alembic-created schema. The test URL
guard accepts only loopback PostgreSQL databases with names beginning
`expiry_phase3_test_`. Ruff passed.

**Backup and restore:** `pg_dump -Fc` produced a 15,400-byte test backup and
`pg_restore` loaded it into a separately created empty database. No `--clean`,
overwrite, or production connection was used. Source and restored counts matched:
1 user, 5 scans, 1 invoice import, 1 product record, 0 revoked tokens, and the
Alembic version row. Row-data hashes matched; schema columns, keys, indexes, and
check-constraint names matched; the restored database reported the same Alembic
head. PostgreSQL deparsed some equivalent CHECK expressions with different cast
formatting after restore, so the restored foreign-key, unique, CHECK, and
NOT-NULL constraints were also exercised directly and rejected invalid writes.

**Render configuration:** Provision/select a managed PostgreSQL instance in the
Render dashboard or a separately approved Blueprint change. Use its private
internal connection string as the Render `DATABASE_URL` secret; the current
`sync: false` declaration keeps credentials out of source. Use the same region
and private networking as the API, enable TLS, and verify the provided URL scheme
works through the new normalization. No database or other cloud resource was
created.

**Required before production data:** Provision a managed PostgreSQL instance
separately, use its private TLS connection string in Render's `DATABASE_URL`,
and establish production backup/PITR retention and restore procedures. The
default SQLAlchemy pool sizing is not capacity-tested; align per-process pool
limits with the database connection budget before scaling.

**Files changed for Phase 3:**

- `backend/app/core/database.py`
- `backend/alembic/env.py`
- `backend/alembic/versions/0005_scan_normalized_name_not_null.py` (new)
- `backend/alembic.ini`
- `backend/app/models/user.py`
- `backend/app/models/scan.py`
- `backend/app/models/invoice_import.py`
- `backend/tests/conftest.py`
- `backend/tests/test_config.py`
- `backend/tests/test_imports.py`
- `backend/tests/test_migrations.py`
- `backend/Dockerfile`
- `docker-compose.yml`
- `render.yaml`
- `docs/production-readiness-report.md`

### Phase 3 verification details

| Requirement | Result |
| --- | --- |
| Docker Engine | **Available**; Docker 29.10.1. Only the unique Phase 3 project was started. |
| PostgreSQL version | **16.15**; `postgres:16-alpine`, healthy. |
| Isolated storage and connection | Unique project, volume, databases, test credentials, and loopback port 55438; psycopg 3.3.3 connection succeeded. |
| PostgreSQL schema/migrations | **Passed**; revision `0005_scan_normalized_name_not_null`; no Alembic drift detected. |
| PostgreSQL API integration | **153 passed**; includes the requested auth, scans, imports, idempotency, dashboard/history, permissions/isolation, and rollback scenarios. |
| Backup and restore | **Passed**; data hashes/counts, schema objects, constraints, and revision verified in a separate empty test database. |
| Multi-instance migration safety | Render pre-deploy migration step configured; app container startup no longer migrates. Render execution itself is not deployed/verified. |
| Deployment readiness | **Not ready**; H1-H4 and managed staging/production operations remain outstanding. |

### MEDIUM

**M1 — Rate limiting uses process-local storage.**  
`backend/app/core/rate_limit.py` creates a default SlowAPI limiter keyed by remote
address. The configured limits are useful for a single process, but no shared
store or multi-instance behavior is configured or tested. Limits may reset or
diverge across workers/replicas; proxy address behavior must also be verified.

**Recommendation:** Use a shared rate-limit store or an edge/API gateway policy
when scaling beyond one process; test the actual proxy/client-address behavior.

**M2 — Render database-readiness health check requires staging verification.**  
**Phase 3 status:** `render.yaml` now uses `/api/v1/health/ready`, which checks the
database, instead of the liveness-only endpoint. Confirm its behavior against
PostgreSQL and the Render deployment lifecycle in staging.

**M3 — Cross-site cookie/CORS deployment needs explicit environment setup.**  
Vercel and Render are separate sites. The Render defaults in the blueprint use
`AUTH_COOKIE_SAMESITE=none` and secure cookies, which is appropriate only over
HTTPS, but the exact `CORS_ORIGIN` is a required operator input. Preview domains
will not match a single exact production origin.

**Recommendation:** Use a stable HTTPS custom domain, set the exact production
origin, avoid broad credentialed CORS, and test browser cookies and CSRF from the
real origin. Treat preview deployment access as a separate environment.

**M4 — Persisted image storage is a paid/single-service operational dependency.**  
The Render disk mount matches the backend's product-image path, but Render's
documentation says persistent disks attach to paid web/private services/workers.
The 1 GB disk has no application retention policy, and no coordinated database +
image backup/restore drill exists. A disk is not a substitute for a recovery plan.

**Recommendation:** Budget for the required Render service/disk plan or use a
secured object store; establish image retention and perform database/image restore
drills. Evaluate single-instance disk constraints before using multiple API
instances.

**M5 — Medicine advisory text is not present on every medicine confirmation path.**  
`ConfirmDates` displays “Check the pack and ask a pharmacist if unsure” for
medicine items. `ProductPreview` also permits a medicine category but does not
render this advisory. This is inconsistent with the documented medicine safety
requirement.

**Recommendation:** Before enabling medicine product detection for users, display
the advisory anywhere a medicine record can be reviewed/confirmed and add a
focused UI test.

**M6 — OCR and AI work are synchronous and not load-tested.**  
Image/document processing, model inference, and external Ollama calls run in
request paths. The current endpoint limits are not a capacity plan, and there is
no queue, inference concurrency limit, or performance budget measured under
representative load.

**Recommendation:** Measure latency and memory with the target CPU/RAM and
concurrent uploads. Bound concurrent inference and request sizes; introduce a
job queue only if measured latency/throughput requires it.

### LOW

**L1 — Test documentation overstates current chat/Ollama coverage.**  
`docs/test-report.md` says “Chat query ... and Ollama-offline tests” together.
Chat tests validate deterministic SQL-derived responses; Ollama offline behavior
is covered by product-analysis tests, not by the chat route. Update the wording
when the documentation is next revised.

**L2 — Automated coverage does not demonstrate scanner accuracy.**  
The 5-item confirmation UI and 5-item bulk persistence are separately tested, but
there is no real invoice-to-OCR-to-confirmation accuracy result. No accuracy
percentage is claimed by this audit.

## Deployment audit and answers

### Can the existing Render configuration be used?

**Partially, after changes and operator setup.** It has production mode,
generated JWT secret, secure cookies, exact-origin CORS input, Docker runtime,
database-readiness health check, and a product-image disk declaration. It does
not provision PostgreSQL or Ollama. The Dockerfile now installs CPU detector
dependencies and prepares an offline cache for a pinned model, but its build
did not complete locally. A one-time pre-deploy migration command replaces
per-container startup migration. Persistent disks require a paid Render service.
No live Render validation was performed.

### Can the existing Vercel configuration be used?

**For SPA deep links, yes; for backend API routing, not by itself.** Configure
Vercel's project root as `frontend/` and set `VITE_API_URL` at build time to the
Render API base URL. The Vercel catch-all rewrite is for frontend routes and is
not an API proxy. Confirm the production CORS origin and cross-site cookies.

### How should Ollama be hosted?

Use a private service or VM with enough RAM/CPU (or GPU if required) for the model
and measured concurrency. Do not expose unauthenticated port 11434 publicly.
Place an authenticated TLS gateway or private-network access control between the
Render API and Ollama if they do not share an isolated private network. Restrict
inbound access to the backend only, store credentials in the hosting secret
manager, configure a private `OLLAMA_BASE_URL`, pin the intended model, and
monitor model load, memory, latency, and timeouts. Test behavior when Ollama is
unavailable.

### Hosting and operations requirements

- **API:** Paid/appropriately sized service after benchmarking OCR and detector
  memory. Detector-only local process RSS peaked at about 2.85 GiB; use at least
  4 GiB for staging evaluation, then validate full OCR/API concurrency. More
  memory may be required under realistic concurrent workloads.
- **Database:** Managed PostgreSQL in the same region/private network as the API;
  TLS-enabled connection string injected through `DATABASE_URL`, never committed.
- **Images:** Durable storage with access controls and retention. Keep the product
  image directory aligned with the Render disk mount or move it to object storage.
- **Secrets:** Generate `JWT_SECRET` in the hosting secret manager; do not put
  private tokens in Vite variables, image layers, Git, or logs.
- **Backups:** Enable the chosen PostgreSQL backup/PITR plan, additionally keep
  encrypted independent backups according to retention requirements, back up
  product images as a consistent recovery set, and test restore into an isolated
  environment before launch.
- **Migrations:** The complete chain was validated on isolated PostgreSQL. Run
  migrations once per release and use expand/contract changes for rolling
  deployments.
- **Traffic:** Use distributed rate limiting/WAF policy, conservative upload caps,
  OCR concurrency limits, database connection limits, request timeouts, and
  monitoring before accepting public traffic.
- **Monitoring:** Track 4xx/5xx, request latency, rate-limit counts, database
  readiness, disk usage, memory, inference latency/failures, and backup success.
  Redact credentials, cookies, tokens, OCR text, and user data from logs.

## Production checklist

- [ ] Configure and verify Vercel `VITE_API_URL` against the deployed Render API.
- [ ] Set Render `CORS_ORIGIN` to the exact HTTPS frontend origin; verify cookies,
      SameSite, and CSRF from a real browser.
- [ ] Provision managed PostgreSQL and repeat smoke/integration checks in staging
      without touching production data. Local PostgreSQL validation passed.
- [ ] Configure production database backups/PITR and prove database plus
      product-image recovery; isolated database dump/restore passed, but image
      recovery was not tested.
- [ ] Complete the detector-enabled Docker build, verify its baked model offline,
      and decide whether its measured accuracy/resources are acceptable.
- [ ] Host Ollama privately, configure its URL/model, and verify API-to-model
      requests from the deployed network.
- [ ] Decide whether inventory chat is intentionally deterministic or must use an
      LLM; align implementation and documentation before describing it as AI chat.
- [ ] Enforce body-size limits before reading uploads; reject unsupported files;
      test the request limits through the deployed edge.
- [ ] Use a shared limiter or edge policy for multi-instance production.
- [ ] Run a representative real-photo/invoice evaluation set and report false
      detections separately from no-result/manual-entry cases.
- [ ] Load-test API, OCR, database, and model inference on the chosen service
      size; set explicit latency and availability budgets.
- [ ] Verify medicine advisory text on each medicine confirmation path.
- [ ] Build/test production Docker images and perform a staging end-to-end test.
- [ ] Confirm alerting, disk capacity, retention, secret rotation, rollback, and
      incident contacts.

## Final recommendation

**Do not deploy yet.** Phase 3 PostgreSQL migration, integration, and
backup/restore checks passed in an isolated local test setup. Resolve H1–H4,
complete H2 Docker-image and staging validation, provision and verify managed
PostgreSQL in staging, and finish the remaining production checklist. The
immediate blockers include the Vercel API base URL, private/reachable Ollama,
detector image validation and resource sizing, and upload-edge verification.

Phases 3 and 4 updated database URL/migration handling and detector packaging.
PostgreSQL validation is complete against isolated synthetic databases; detector
inference worked locally, but Docker image validation remains incomplete. No
product features were removed, no existing SQLite data or Docker volumes were
modified, and no cloud resources or deployments were used. Managed
staging/production setup remains pending. The application database
`backend/expiry.db` and Docker volumes were not modified; the
`backend/test_expiry.db` reset is disclosed above. No cloud
resources or deployments were used.

## External platform references

- [Vercel: Vite environment variables and SPA rewrites](https://vercel.com/docs/frameworks/frontend/vite)
- [Render: Persistent disks and plan requirements](https://render.com/docs/disks)
- [Render: PostgreSQL operations and backups](https://render.com/docs/postgresql)
- [Ollama: Local server configuration](https://docs.ollama.com/faq)
