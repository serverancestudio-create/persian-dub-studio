$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
python -m pip install -e ".[dev,build]"
pyinstaller packaging/persian_dub_studio.spec --noconfirm --distpath release/windows --workpath build/pyinstaller
Copy-Item README.md, LICENSE release/windows/ -ErrorAction SilentlyContinue
Write-Host "Windows build ready in release/windows/"
