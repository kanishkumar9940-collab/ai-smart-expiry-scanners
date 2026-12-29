# Test and Accuracy Report

## Automated checks

- Backend parser, auth, scan, isolation, document, and PDF tests: passing.
- Bulk import, idempotency, transaction-count, and duplicate tests: passing.
- Chat query, user-isolation, and Ollama-offline tests: passing.
- Backend Ruff lint: passing.
- Frontend Vitest component tests: passing.
- Frontend ESLint: passing.
- Frontend production build: passing.
- Playwright end-to-end flow: available via `npm run test:e2e`.
- Current automated result: 124 backend tests, 16 frontend tests, and 5 passing browser tests.
- One Playwright real-photo test is intentionally skipped unless its permissioned fixture and environment are available.

## Real-photo accuracy

No real-photo test set was supplied, so no accuracy percentage is claimed.

Before a live demo, test at least 100 real package photos and report:

- Correct expiry date percentage
- Wrong expiry date percentage
- Manual-entry percentage
- OCR/no-result percentage

A wrong date is worse than no date and must be reported separately.
