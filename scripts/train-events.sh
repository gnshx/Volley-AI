#!/usr/bin/env bash
# Usage: bash scripts/train-events.sh gpu run-name artifacts/prepared
set -euo pipefail
umask 077
target=${1:?gpu, cpu or tpu}
id=${2:?unique run name}
data=${3:?prepared dataset directory}
[[ $id =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]] || exit 2
[[ -z $(git status --porcelain) ]] || { echo 'Commit source changes first' >&2; exit 1; }
run=artifacts/$id
python -m ml.pipeline train --data "$data" --run "$run" --target "$target" --config "${CONFIG:-configs/events.json}"
python -m ml.pipeline evaluate --data "$data" --run "$run"
python -m ml.pipeline pack --run "$run"
(cd "$run" && sha256sum --check SHA256SUMS)
