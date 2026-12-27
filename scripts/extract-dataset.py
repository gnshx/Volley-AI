"""Verify ZIP CRCs while extracting privately into a new directory."""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import zipfile

os.umask(0o077)
p = argparse.ArgumentParser()
p.add_argument("archive", type=Path)
p.add_argument("--sha256")
a = p.parse_args()
dest = a.archive.with_suffix(".extracted")
temp = dest.with_suffix(".extracting")
if dest.exists():
    raise FileExistsError(dest)
with a.archive.open("rb") as f:
    digest = hashlib.file_digest(f, "sha256").hexdigest()
if a.sha256 and digest != a.sha256:
    raise ValueError("Upstream checksum mismatch")
with zipfile.ZipFile(a.archive) as z:
    total = sum(m.file_size for m in z.infolist())
    if total > min(180*1024**3, shutil.disk_usage(dest.parent).free - 30*1024**3):
        raise ValueError("Insufficient extraction budget")
    temp.mkdir()
    counts = collections.Counter()
    for m in z.infolist():
        path = Path(m.filename)
        if (path.is_absolute() or ".." in path.parts or stat.S_ISLNK(m.external_attr >> 16)
                or not path.parts or m.flag_bits & 1):
            raise ValueError("Unsafe archive entry")
        if m.is_dir():
            continue
        target = temp/path
        target.parent.mkdir(parents=True, exist_ok=True)
        with z.open(m) as source, target.open("xb") as out:
            shutil.copyfileobj(source, out, 1024*1024)
        counts[path.suffix.lower() or "no_suffix"] += 1
    report = dict(archive=a.archive.name, sha256=digest, bytes=a.archive.stat().st_size,
                  extracted_bytes=total, files=counts, crc_verified=True)
    temp.rename(dest)
    dest.with_suffix(".inventory.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report))
