#!/usr/bin/env bash
# Offline dry run with a fresh ID. No uploads or accelerator allocations.
set -euo pipefail
umask 077
id="check-$(date -u +%Y%m%d-%H%M%S)-$$"
python -m pytest -q ml
python -m ml.pipeline prepare --synthetic --data "artifacts/$id-data"
bash scripts/train-events.sh cpu "$id" "artifacts/$id-data"
python -m ml.pipeline kaggle --data "artifacts/$id-data" --owner example --run "artifacts/$id-tpu"
python -c 'import sys; compile(open(sys.argv[1]).read(), sys.argv[1], "exec")' "artifacts/$id-tpu/kernel/train.py"
