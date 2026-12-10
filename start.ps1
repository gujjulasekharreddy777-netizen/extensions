# One-command start (Windows): seeds + launches API/UI on http://localhost:8000
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot\backend
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
