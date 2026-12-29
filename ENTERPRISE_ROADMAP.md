# Enterprise Readiness Roadmap

**Project:** AI Smart Expiry Date Scanner  
**Audit date:** 2026-12-24  
**Scope:** Read-only review of the existing repository. No application code, dependencies, databases, or deployment configuration were changed for this audit.

## Executive summary

The project is a working React/TypeScript and FastAPI application with SQLAlchemy/Alembic, cookie-based JWT sessions, CSRF checks, per-user product data, OCR/image scanning, and a local Ollama integration. It has useful automated backend, frontend, and browser tests and can run through Docker Compose.

It is not yet ready to be treated as a durable multi-instance production service. Before external production exposure, make authentication configuration fail safe, close the bearer-token logout gap, verify and back up the active SQLite database, and ensure uploaded product images survive container replacement. The Compose nginx upload limit also appears lower than the backend's accepted upload limit. SQLite-to-PostgreSQL migration is a later, separately approved project—not an immediate remediation.

The focused security review found **two medium-severity findings** and several hardening opportunities. Both reported authentication/configuration findings have since been remediated in code with focused regression tests. No critical- or high-severity issue was reported in the areas reviewed; that is not a guarantee that the whole application is vulnerability-free.

## 1. Current architecture

| Area | Observed implementation |
| --- | --- |
| Frontend | React, TypeScript, Vite, and TanStack Query; frontend container serves through nginx. |
| Backend | FastAPI modular monolith, SQLAlchemy repositories/services, and Alembic migrations. |
| Data | SQLite in the local workflow; Docker Compose provisions PostgreSQL. SQLAlchemy models and migrations are the schema source. |
| Authentication | JWT in an HttpOnly cookie, session restoration, CSRF/origin validation for cookie-authenticated writes, and JTI revocation in the existing database. Bearer authentication is also accepted. |
| Scanning and AI | Image/OCR and invoice scanning run through backend request paths; product extraction can call a local Ollama service. |
| Persistence | Relational product/scan data is stored in the configured database. Product image files are stored on the backend filesystem. |
| Delivery and tests | Docker Compose, a Render API blueprint, GitHub Actions CI, backend tests, frontend tests, and Playwright coverage. |

### Existing strengths

- The application has a defined API/service/repository structure and uses Alembic for schema evolution.
- Authentication does not require JavaScript-readable token storage; cookie-authenticated writes have CSRF/origin protections.
- Data access is organized around authenticated users, which is a useful foundation for preserving ownership isolation.
- Scanner confirmation and duplicate/idempotency handling already exist in the product and invoice flows.
- CI exercises backend and frontend checks and includes browser-level coverage.
- PostgreSQL is already represented in the local container stack, so a future migration can reuse existing infrastructure rather than introducing a second application database.
- Ollama and the core stack can be run with open-source components.

## 2. Findings and priorities

Priority is based on whether an improvement should block production exposure, not solely on the security review's severity label.

### P0 — Critical security and data integrity before production exposure

1. **Make production authentication configuration fail closed.**
   - **Status: implemented.** The review found `AUTH_COOKIE_SECURE` defaulted to `false`; it now defaults to `true`. Production configuration requires a non-development JWT secret, secure cookies, and an exact HTTPS CORS origin. Local Compose/startup explicitly selects development mode.
   - Deployment still needs the actual production secret and frontend origin configured, and the public endpoint must use HTTPS.
   - **Affected files:** `backend/app/core/config.py`, `docker-compose.yml`, `render.yaml`, `.env.example`, local startup scripts, `README.md`, auth/config tests.

2. **Make logout revoke every credential form the API accepts.**
   - **Status: implemented.** Logout now revokes both the cookie JWT and a presented bearer JWT; a regression test verifies bearer replay is rejected.
   - Add account-wide revocation only if the product needs “log out all sessions” or password-change invalidation.
   - **Affected files:** `backend/app/api/v1/auth.py`, auth tests.

3. **Resolve and protect the active SQLite database before making operational changes.**
   - SQLite URLs can be relative to the process working directory, and SQLite files exist in more than one project location. Confirm which path the running configuration uses before backup, restore, or migration; do not merge or delete candidate files automatically.
   - Establish a verified backup and restore procedure before production use or any schema/data migration.
   - **Affected files:** `backend/app/core/config.py`, `backend/app/core/database.py`, startup scripts, deployment documentation, backup/restore procedure.

### P1 — Production reliability

1. **Persist uploaded product images.**
   - Image files are stored on the backend filesystem. The Compose setup does not provide a corresponding persistent image volume, and the Render blueprint does not configure persistent storage. A container replacement can therefore lose image files while database metadata remains.
   - Use a durable mounted volume for a single-host deployment, or an appropriately secured object store if deployment topology requires it. Back up files and database metadata together and test restore consistency.
   - **Affected files:** `backend/app/services/product_image_storage.py`, `docker-compose.yml`, `render.yaml`, storage configuration and tests.

2. **Align reverse-proxy and API upload limits.**
   - The backend accepts uploads up to 5 MB, while `frontend/nginx.conf` does not set `client_max_body_size`; nginx's default is 1 MB. Uploads above the proxy limit can fail before reaching FastAPI.
   - Set an explicit proxy limit consistent with backend validation, and test a just-under-limit and over-limit request through nginx.
   - **Affected files:** `frontend/nginx.conf`, upload endpoint tests, Compose/browser integration tests.

3. **Add operational readiness and controlled migrations.**
   - The health response is a static liveness result and does not establish database readiness or dependency state. Add a readiness check that verifies the database, and expose optional Ollama status without making the whole service unhealthy when AI is intentionally unavailable.
   - Run schema migrations as a single release step rather than concurrently in every API replica. Keep startup failure explicit if required migrations are incomplete.
   - **Affected files:** health API, `backend/app/core/database.py`, Docker/Compose health checks, deployment pipeline, migration tests.

4. **Establish backups, restore drills, and useful operational logs.**
   - No scheduled backup/restore workflow or centralized metrics/monitoring was identified in the reviewed deployment configuration.
   - Start with encrypted, access-controlled backups and a documented restore drill. Add request correlation IDs and structured, redacted logs; never log passwords, tokens, cookies, or uploaded document contents.
   - **Affected files:** backup/deployment scripts, logging configuration and middleware, operations documentation, CI or scheduled workflow.

5. **Harden auth operations and frontend response headers.**
   - Registration has no equivalent rate limit to login. Rate-limit behavior should be tested under the actual deployment topology.
   - The frontend nginx configuration does not add security headers. Configure headers at the HTTPS termination layer, including HSTS only when HTTPS is guaranteed, plus an appropriate CSP, `X-Content-Type-Options`, and frame policy.
   - **Affected files:** `backend/app/api/v1/auth.py`, rate-limit configuration/tests, `frontend/nginx.conf` or edge-proxy configuration.

6. **Reconcile architecture and test documentation.**
   - `docs/PROJECT.md` and `docs/test-report.md` describe older architecture/test state. Update them from reproducible commands and current configuration so operators do not follow stale PostgreSQL, storage, or test-count guidance.
   - **Affected files:** `docs/PROJECT.md`, `docs/test-report.md`, `README.md`.

### P2 — Scalability and performance

1. **Measure and bound data reads.**
   - `ScanService.list()` loads user scans and performs filtering/pagination in Python even though the repository has a paginated query. Product/dashboard/chat paths also materialize full per-user collections.
   - Move filtering, ordering, limits, and dashboard aggregates into indexed SQL queries. Add pagination to any user-visible list that can grow without bound.
   - **Affected files:** `backend/app/services/scan_service.py`, scan/product repositories, inventory/dashboard/chat services, API schemas and tests.

2. **Move expensive scanner work off request workers when measurements justify it.**
   - OCR/image analysis and AI extraction are synchronous request work; Ollama extraction has a finite HTTP timeout. This can tie up API workers under slow or concurrent scans.
   - First collect latency and failure metrics. If they exceed agreed budgets, introduce a bounded background-job mechanism with explicit status, retries, idempotency, and user-visible failure recovery. Do not add a queue service before measurements justify its operational cost.
   - **Affected files:** scan/document services and APIs, job status persistence, frontend scan workflow, integration tests; any queue dependency should be selected only after design approval.

3. **Validate database portability and query plans before scaling.**
   - SQLite is suitable for local/single-instance use but has a single-writer model and is not an appropriate shared local-file database for multiple API replicas.
   - Run migrations and representative integration tests on PostgreSQL. Add indexes based on actual query plans and workload measurements, not speculative indexing.
   - **Affected files:** `backend/alembic/versions/`, SQLAlchemy models/repositories, CI PostgreSQL test job, migration tests.

4. **Build scanner quality measurements.**
   - Add a small, permissioned, representative OCR/date-extraction evaluation set with expected outputs and confidence/error reporting. Include invalid dates, ambiguous two-digit years, noisy images, and multiple date labels.
   - Measure false extraction and expiry-status errors before changing parsing behavior or models.
   - **Affected files:** OCR/date parser tests, test fixtures stored without real customer data, scanner quality evaluation tooling.

### P3 — Advanced enterprise features (only if product needs them)

- Add organization/tenant membership and role-based access control if the product becomes a shared organizational service. The current per-user model is not a substitute for organization roles or tenant administration.
- Add account-wide session revocation and security/audit events with retention controls if operational policy requires them.
- Consider SSO/OIDC, configurable data retention/export, and alerting after requirements and operational ownership are defined.
- **Affected files:** user/organization models and migrations, authorization dependencies, API/frontend navigation, audit event storage, identity-provider configuration, tests.

## 3. Security assessment

The focused review reported the following findings:

| Finding | Severity | Assessment | Status |
| --- | --- | --- | --- |
| Logout revoked only the cookie JWT; accepted bearer JWTs were not revoked. | Medium | A copied bearer token could remain valid until its 30-minute expiry after logout. | Fixed; cookie and bearer JTIs are revoked and bearer replay is tested. |
| `AUTH_COOKIE_SECURE` defaulted to `false`; Compose did not override it. | Medium | Risk was conditional on exposing the service over HTTP. | Fixed in code/config defaults; production also validates secure cookies and HTTPS CORS. |

Additional hardening recommendations from the review:

- Add a conservative registration rate limit and verify the limiter is effective across the deployed number of processes.
- Consider account-wide session invalidation for password changes or suspected compromise.
- Reject the known development JWT secret in non-development deployments.
- Validate production CORS, cookie, and SameSite settings at startup.
- Set security headers at the HTTPS edge; only enable HSTS once HTTPS is mandatory.

Preserve the current HttpOnly-cookie, CSRF/origin, session restoration, and per-user access behavior while addressing these items. No second authentication system is recommended.

## 4. Database readiness and PostgreSQL migration plan

**Do not migrate immediately.** The current repository supports SQLite locally and has PostgreSQL in Compose, but deployment and migration behavior must be validated before cutover.

### Compatibility assessment

- SQLAlchemy and Alembic are already used, and the schema uses common relational types such as UUID, date, and numeric values. This is a favorable starting point, not proof that every migration behaves identically on PostgreSQL.
- Validate the complete migration chain (`0001` through `0004`) on a disposable PostgreSQL database. Pay particular attention to raw SQL/backfills, indexes, constraints, UUID conversion, and interrupted/partially applied migration behavior.
- Current CI coverage should include a PostgreSQL-backed migration and integration job before production cutover. Keep SQLite tests for fast local development.
- SQLite relative paths and multiple existing database-file locations make selecting the authoritative source a required first step. Do not infer the active database from a filename or copy records between files without an explicit reconciliation plan.

### Safe migration sequence

1. **Inventory and freeze the source of truth:** identify the exact configured database URL, process working directory, schema revision, data files, and image storage directory. Record table counts and integrity checks without exposing customer data.
2. **Back up and prove restore:** use a SQLite-consistent backup method; include required images and configuration references. Restore into an isolated location and verify counts, relationships, and representative application reads.
3. **Validate migrations:** provision a disposable PostgreSQL instance; apply all Alembic revisions from empty and from a representative restored dataset. Run upgrade/downgrade checks only in disposable environments and record any irreversible steps.
4. **Test data conversion:** load a copy into PostgreSQL using an explicit, repeatable migration script. Compare row counts, primary/foreign-key relationships, normalized product fields, dates, numeric precision, and application-level query results.
5. **Plan a controlled cutover:** take a final consistent backup, pause writes, migrate the final delta, change only the configured database URL, and run authentication, scanner, dashboard, history, and ownership-isolation smoke tests.
6. **Keep the old database unchanged:** retain the source backup and original file read-only for the agreed recovery period. Do not dual-write as an improvised rollback mechanism.
7. **Reconcile post-cutover writes:** if PostgreSQL has accepted writes, switching back to the old SQLite copy would lose them. Define whether rollback means a short no-write validation window, a forward-fix, or a separately engineered reverse/delta replay before cutover.

### Backup and rollback strategy

- Keep encrypted, access-controlled, versioned backups with a documented retention policy.
- Back up database and product images as a consistent recovery set; test restore to an isolated environment on a schedule.
- For application releases, deploy reversible, small changes and retain the prior image/configuration. Use expand/contract schema changes.
- Prefer forward fixes over destructive production downgrades. Review each migration's downgrade behavior; do not downgrade a production schema if it would discard user data or invalidate session-revocation state.
- Do not delete, overwrite, or merge the existing SQLite files during migration preparation.

## 5. Production infrastructure roadmap

| Capability | Current observation | Recommended next step |
| --- | --- | --- |
| Containers | Compose describes frontend, API, PostgreSQL, and Ollama. | Add readiness checks, durable image storage, explicit upload limits, and production-only secret injection. |
| HTTPS | Local proxy configuration is not itself an HTTPS deployment. | Require TLS at the public edge; configure secure cookies and HSTS consistently. |
| Environment | Authentication settings include defaults intended for development. | Validate required production values at startup and document a safe environment template. |
| Health | Current health response is static. | Separate liveness from database readiness; report optional AI dependency state without leaking internals. |
| Backups | No verified automated backup/restore procedure was identified. | Implement encrypted backups and restore drills before production data is accepted. |
| CI/CD | GitHub Actions runs core CI checks; deployment/migration gates need strengthening. | Add PostgreSQL migration/integration tests, dependency/security checks, and an explicit release migration step. |
| Logs/monitoring | No centralized operational metrics workflow was identified. | Add structured redacted logs, request IDs, latency/error metrics, and actionable alerts using a cost-effective stack. |
| Deployment parity | Render blueprint provisions the API; local Compose is more complete. | Document frontend, database, image storage, HTTPS, and Ollama topology for each supported deployment target. |

Prefer existing tools and open-source components. Avoid introducing a paid hosted queue, OCR service, or monitoring platform until requirements and measured needs justify it.

## 6. Implementation phases and dependencies

| Phase | Scope | Dependencies / exit criteria |
| --- | --- | --- |
| 0 — Production safety baseline | Secure auth configuration, bearer logout revocation, source database identification, tested backup/restore, and production exposure checklist. | No new database or auth system. Complete security regression tests and restore drill before public exposure. |
| 1 — Durable operations | Persistent image storage, nginx/API upload-limit alignment, readiness checks, single-step migrations, redacted structured logs, and current documentation. | Decide deployment topology and storage target. Validate scanner flow through the actual proxy and test container replacement/restore. |
| 2 — Database and performance readiness | PostgreSQL migration validation, controlled cutover rehearsal, SQL-side pagination/aggregates, and query-plan-based indexes. | Phase 0 backups and PostgreSQL CI; written cutover/rollback decision; no production migration until separately approved. |
| 3 — Measured scanner scaling | OCR/AI metrics, evaluation corpus, and—only if needed—a bounded asynchronous scan workflow. | Agreed latency/accuracy budgets, idempotency/status design, bounded resource/retry policy. |
| 4 — Enterprise identity/operations | Organization roles, account-wide session controls, audit events, SSO, retention, and enhanced monitoring as required. | Product and compliance requirements, tenant model, retention/access policy, and operational owner. |

## 7. Testing strategy

- **Authentication/security:** cookie and bearer logout revocation; expired/revoked tokens; CSRF and origin rejection; exact-origin credentialed CORS; production-secret/config startup rejection; login and registration rate limiting; authorization/ownership checks for every user-data endpoint.
- **Database:** run all Alembic revisions on SQLite and PostgreSQL; test fresh install, upgrade from representative prior revisions, partial-failure recovery, constraints, and restore. Keep destructive downgrade tests isolated.
- **Scanner integration:** exercise upload through nginx and FastAPI at boundary sizes; reject invalid file types/content; verify OCR/date extraction, user confirmation, duplicate handling, persistence, image retrieval, dashboard refresh, and expiry counts.
- **Reliability:** simulate database unavailable and Ollama unavailable/slow; check explicit API errors and timeouts; verify retries do not duplicate products.
- **Performance:** establish representative scan, dashboard, and history workloads; measure API latency, DB query counts, memory, CPU, and concurrency before tuning or adding workers.
- **End-to-end:** preserve the existing login → scan → confirm → dashboard → refresh → logout paths; include separate users to verify no cross-user data access.
- **Release checks:** backend tests, frontend tests/typecheck/lint/build, browser tests, PostgreSQL migration tests, dependency scanning, and backup restore validation.

## 8. Safest first implementation phase

**Phase 0 is partially complete after approval:** production auth configuration now fails closed and logout revokes bearer credentials. The remaining safest step is to identify the authoritative SQLite path without modifying any database and prove a backup can be restored. These actions address the highest-risk security and data-integrity concerns without changing the UI, replacing authentication, migrating data, or adding paid services.

Then address durable image storage and the nginx upload-limit mismatch before accepting production scans. Treat PostgreSQL migration as a later, separately approved cutover with a tested backup and rollback plan.

## Audit limitations

This was a repository-based review, not a penetration test, production configuration inspection, or load test. No local `.env` secrets or database records were examined. Findings about cookie transport depend on deployment exposure and HTTPS termination. Recommendations should be revalidated against the chosen production topology before implementation.
