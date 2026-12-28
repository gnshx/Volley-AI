#!/usr/bin/env bash
# Run on the backup host. Only fetch the named experiment bundle.
set -euo pipefail
umask 077
host=${1:?GPU SSH destination required}
run=${2:?Run ID required}
[[ $run =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]] || exit 2
root="$HOME/VolleyAI-backups/artifacts"
mkdir -p "$root"
cd "$root"
[[ ! -e $run ]] || { echo "Backup already exists" >&2; exit 1; }
stage=$(mktemp -d .incoming.XXXXXXXX)
ssh -n -o BatchMode=yes -- "$host" "set -e; cd ~/workspace/Volley-AI/artifacts/$run; if test -f model.npz; then
    set -- model.npz
    for f in validation.json test.json; do
      if grep -q \"  \$f\$\" SHA256SUMS; then set -- \"\$@\" \"\$f\"; fi
    done
  elif test -f rally.pt; then set -- rally.pt
  else set -- temporal.pt; fi
  tar cf - \"\$@\" metrics.json commit.txt source.tar.gz SHA256SUMS" |
  tar xf - -C "$stage" --no-same-owner --no-same-permissions
(cd "$stage" && sha256sum --check --strict SHA256SUMS && tar tzf source.tar.gz >/dev/null)
mv -T "$stage" "$run"
echo "Verified $root/$run"
