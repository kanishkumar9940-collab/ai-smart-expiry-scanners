$ErrorActionPreference = "Stop"

$backendDirectory = Join-Path $PSScriptRoot "..\..\backend"
Set-Location $backendDirectory
$env:APP_ENV = "development"
$env:AUTH_COOKIE_SECURE = "false"
$env:AUTH_COOKIE_SAMESITE = "lax"

$python = Join-Path $backendDirectory ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Backend virtual environment not found. Run: python -m venv .venv"
}

& $python -c "from app.core.migrations import ensure_migration_baseline; ensure_migration_baseline()"
if ($LASTEXITCODE -ne 0) {
    throw "E2E database baseline check failed."
}

& $python -m alembic upgrade head
if ($LASTEXITCODE -ne 0) {
    throw "E2E database migration failed."
}

$server = Start-Process `
    -FilePath $python `
    -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", $env:E2E_API_PORT) `
    -NoNewWindow `
    -PassThru
$server.Id | Set-Content -Path (Join-Path $env:E2E_TEMP_DIRECTORY "backend.pid") -NoNewline
$server.WaitForExit()
exit $server.ExitCode
