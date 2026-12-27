"""From the SportsMOT mirror directory, verify and unpack only volleyball."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tarfile
import time

os.umask(0o077)
parser = argparse.ArgumentParser()
parser.add_argument("split", choices=["train", "val", "test"])
parser.add_argument("--wait", action="store_true")
args = parser.parse_args()
name = args.split
archive = Path(name + ".tar")
partial = Path(name + ".tar.part")
meta = next(x for x in json.loads(Path("tree.json").read_text())
            if x["path"] == "dataset/" + archive.name)
deadline = time.monotonic() + 24*3600
while not archive.exists():
    if partial.exists() and partial.stat().st_size == meta["size"]:
        with partial.open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != meta["lfs"]["oid"]:
                raise ValueError("Checksum mismatch")
        partial.rename(archive)
        break
    if not args.wait or time.monotonic() > deadline:
        raise RuntimeError("Incomplete download")
    time.sleep(30)
else:
    with archive.open("rb") as handle:
        if hashlib.file_digest(handle, "sha256").hexdigest() != meta["lfs"]["oid"]:
            raise ValueError("Checksum mismatch")
allowed = set(Path("volleyball.txt").read_text().split())
folder = Path(name + ".extracting")
folder.mkdir()
counts = {}
size = 0
with tarfile.open(archive, "r|*") as data:
    for entry in data:
        path = Path(entry.name)
        seq = allowed.intersection(path.parts)
        if not seq or not entry.isfile():
            continue
        if path.is_absolute() or ".." in path.parts or entry.size > 100*1024**2:
            raise ValueError("Invalid file")
        target = folder/path
        target.parent.mkdir(parents=True, exist_ok=True)
        with data.extractfile(entry) as src, target.open("xb") as dst:
            shutil.copyfileobj(src, dst)
        key = seq.pop()
        counts[key] = counts.get(key, 0) + 1
        size += entry.size
if not counts:
    raise ValueError("No matching volleyball clips")
folder.rename(name + ".extracted")
report = dict(sha256=meta["lfs"]["oid"], files=counts, extracted_bytes=size)
Path(name + ".inventory.json").write_text(json.dumps(report, indent=2))
print(name, len(counts), sum(counts.values()))
