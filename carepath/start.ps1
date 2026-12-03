<#
Starts the whole app on this laptop as one program: http://localhost:8000

  .\start.ps1            normal start
  .\start.ps1 -Fresh     start from an empty database (a clean run for a demo)
  .\start.ps1 -Network   also reachable from other devices on the same Wi-Fi, at http://<this-laptop-ip>:8000

First time only: needs Python 3.13 and Node.js installed. The script creates the Python environment,
installs packages and builds the front end if they are missing.
#>
param([switch]$Fresh, [switch]$Network, [int]$Port = 8000)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$backend = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"
$python = Join-Path $backend ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    Write-Host "Creating the Python 3.13 environment (first run only)..."
    & py -3.13 -m venv (Join-Path $backend ".venv")
    & $python -m pip install --quiet -r (Join-Path $backend "requirements.txt")
}

$model = Join-Path $backend "artifacts\readmission_model_v1.joblib"
if (-not (Test-Path $model)) {
    Write-Host "No model files found. Making the development stand-in..."
    Push-Location $backend
    & $python -m devtools.make_standin --out artifacts
    Pop-Location
}

$dist = Join-Path $frontend "dist\index.html"
$newest = Get-ChildItem (Join-Path $frontend "src") -Recurse -File | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not (Test-Path $dist) -or ($newest.LastWriteTime -gt (Get-Item $dist).LastWriteTime)) {
    Write-Host "Building the front end..."
    Push-Location $frontend
    if (-not (Test-Path "node_modules")) { npm install --silent }
    npm run build --silent
    Pop-Location
}

if ($Fresh) {
    Write-Host "Starting from an empty database."
    Get-ChildItem (Join-Path $backend "data") -Filter "readmission_sim.db*" -ErrorAction SilentlyContinue | Remove-Item -Force
}

$bind = if ($Network) { "0.0.0.0" } else { "127.0.0.1" }
Write-Host ""
Write-Host "CarePath readmission risk dashboard (simulation) on http://localhost:$Port"
if ($Network) { Write-Host "Other devices on this network: http://<this laptop's IP address>:$Port" }
Write-Host "Press Ctrl+C to stop."
Start-Process "http://localhost:$Port"
& $python -m uvicorn app.main:create_app --factory --app-dir $backend --host $bind --port $Port
