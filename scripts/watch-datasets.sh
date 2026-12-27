#!/usr/bin/env bash
# Run inside the private dataset directory after starting transfers.
set -eu
umask 077
for n in {1..1440}; do
  python3 dataset-status.py > STATUS.tmp
  date -u >> STATUS.tmp
  mv STATUS.tmp STATUS.txt
  if grep -q 'Traceback' activity.extract.log sportsmot/*.extract.log; then
    echo "Check extraction logs" >> STATUS.txt
    exit 1
  fi
  if [[ $(grep -c 'verified and extracted' STATUS.txt) == 10 ]]; then
    python3 - <<'PY'
import json
from pathlib import Path
base = Path("sportsmot")
seqs = set()
for split in ("train", "val", "test"):
    ids = set(json.loads((base/(split+".inventory.json")).read_text())["files"])
    if seqs.intersection(ids):
        raise ValueError("Repeated sequences")
    seqs.update(ids)
if seqs != set((base/"volleyball.txt").read_text().split()):
    raise ValueError("Unexpected SportsMOT IDs")
print("Verified all volleyball sequence IDs:", len(seqs))
PY
    echo "All expected inventories present and SportsMOT sequence IDs checked" >> STATUS.txt
    exit 0
  fi
  sleep 60
done
echo "Transfer monitor timed out. Check the logs." >> STATUS.txt
exit 1
