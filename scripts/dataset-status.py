"""Run in the private dataset directory. Partial transfers are never ready."""
import json
from pathlib import Path

for name, filename, expected in [
    ("ball", "data.zip", 34234679), ("court", "data.zip", 50116198),
    ("players", "data.zip", 11077851), ("extension", "ball", 1656122),
    ("extension", "tracks", 13278635), ("rally", "rally_dataset.zip", 3572349170),
    ("activity", "data.zip", 62263112075),
    ("sportsmot", "train.tar", 6703191552), ("sportsmot", "val.tar", 6592876544),
    ("sportsmot", "test.tar", 23208035328),
]:
    path = Path(name)/filename
    inventory = path.with_suffix(".inventory.json")
    partial = Path(str(path)+".part")
    if inventory.exists() and path.with_suffix(".extracted").is_dir():
        info = json.loads(inventory.read_text())
        print(path, "verified and extracted", sum(info["files"].values()), "files")
    elif path.exists():
        print(path, "awaiting verification or extraction")
    elif partial.exists():
        current = partial.stat().st_size
        print(path, f"partial {current/1e9:.2f}/{expected/1e9:.2f} GB")
    else:
        print(path, "missing")
