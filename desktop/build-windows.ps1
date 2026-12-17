# Build the FinWise AI Windows installer.  Run in PowerShell from the "desktop" folder:  .\build-windows.ps1
# Prerequisites: Python 3.12 or 3.13 (3.14 may lack some wheels), Node.js 18+, and Windows "Developer Mode" ON
# (Settings > System > For developers) or an Administrator PowerShell - electron-builder needs symlink permission.
$ErrorActionPreference = 'Stop'
Write-Host "Python:" (python --version); Write-Host "Node:" (node --version)

Write-Host "`n[1/3] Installing backend build dependencies..."
python -m pip install --upgrade pip
python -m pip install -r ..\backend\requirements-desktop.txt

Write-Host "`n[2/3] Installing desktop (Electron) dependencies..."
npm install

Write-Host "`n[3/3] Building frontend + backend bundle + installer (several minutes)..."
npm run dist

Write-Host "`nDone. Installer: $(Resolve-Path .\release)\FinWise-AI-Setup-1.0.0.exe"
