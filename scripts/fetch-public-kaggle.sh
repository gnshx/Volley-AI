#!/usr/bin/env bash
set -eu
umask 077
mkdir -p "$1"; cd "$1"
test ! -e data.zip || { echo "Already downloaded" >&2; exit 1; }
base=https://api.kaggle.com/v1/datasets
curl -fsSL --retry 3 "$base/view/$2" -o meta.json
curl -fsSL --retry 4 -C - "$base/download/$2" -o data.zip.part
python3 -c 'import zipfile;print(len(zipfile.ZipFile("data.zip.part").infolist()))'
mv data.zip.part data.zip
sha256sum data.zip > SHA256SUMS
