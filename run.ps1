# Lanzador del sistema de planning de barandas.
# Crea el entorno (si no existe), instala dependencias y arranca el servidor.

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

if (-not (Test-Path ".venv")) {
    Write-Host "Creando entorno virtual..."
    python -m venv .venv
}

& ".\.venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
& ".\.venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt

if (-not (Test-Path ".env") -or -not (Select-String -Path ".env" -Pattern "^\s*DATABASE_URL\s*=\s*\S" -Quiet)) {
    Write-Host ""
    Write-Host "AVISO: falta configurar DATABASE_URL en el archivo .env" -ForegroundColor Yellow
    Write-Host "Copia la cadena de conexion de Supabase (Dashboard -> Connect) en .env antes de continuar."
    Write-Host ""
}

Write-Host ""
Write-Host "Servidor en  http://localhost:8000"
Write-Host "(Ctrl+C para detener)"
Write-Host ""

Start-Process "http://localhost:8000"
& ".\.venv\Scripts\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
