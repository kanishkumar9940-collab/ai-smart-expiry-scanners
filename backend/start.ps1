$ErrorActionPreference = "Stop"

$backendDirectory = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $backendDirectory
if (-not $env:APP_ENV) {
    $env:APP_ENV = "development"
}
if (-not $env:AUTH_COOKIE_SECURE) {
    if ($env:APP_ENV -eq "production") {
        $env:AUTH_COOKIE_SECURE = "true"
    } else {
        $env:AUTH_COOKIE_SECURE = "false"
    }
}
if (-not $env:AUTH_COOKIE_SAMESITE) {
    $env:AUTH_COOKIE_SAMESITE = "lax"
}

$python = Join-Path $backendDirectory ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Backend virtual environment not found. Run: python -m venv .venv"
}

& $python -c "from app.core.migrations import ensure_migration_baseline; ensure_migration_baseline()"
if ($LASTEXITCODE -ne 0) {
    throw "Migration baseline check failed."
}

& $python -m alembic upgrade head
if ($LASTEXITCODE -ne 0) {
    throw "Database migration failed."
}

& $python -m uvicorn app.main:app --reload --port 8010
