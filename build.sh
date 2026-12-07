#!/usr/bin/env bash
# Build dist/condor_landscape_verify.exe on Linux (Docker + wine + PyInstaller).
set -euo pipefail
cd "$(dirname "$0")"
docker build -t condor-landscape-verify-build --build-arg UID="$(id -u)" --build-arg GID="$(id -g)" .
docker run --rm -v "$PWD:/work" condor-landscape-verify-build bash -c '
  /usr/lib/wine/wine64 "Z:\opt\winpy\python.exe" -m PyInstaller --onefile --clean --noconfirm \
    --distpath dist --workpath build condor_landscape_verify.py
  /usr/lib/wine/wineserver64 -w'
(cd dist && sha256sum condor_landscape_verify.exe > SHA256SUMS && cat SHA256SUMS)
