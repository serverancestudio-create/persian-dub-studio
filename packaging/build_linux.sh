#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m pip install -e ".[dev,build]"
pyinstaller packaging/persian_dub_studio.spec --noconfirm --distpath release/linux --workpath build/pyinstaller
cp README.md LICENSE release/linux/ 2>/dev/null || true
echo "Linux build ready in release/linux/"
