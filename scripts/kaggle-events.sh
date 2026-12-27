#!/usr/bin/env bash
# Deliberately separate feature upload, submission and retrieval.
set -euo pipefail
umask 077
stage=${1:?upload, submit, status or download}
bundle=${2:?prepared Kaggle bundle}
id=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' "$bundle/kernel/kernel-metadata.json")
case $stage in
  upload)
    [[ ${ALLOW_PRIVATE_UPLOAD:-} == yes ]] || { echo "Review dataset and set ALLOW_PRIVATE_UPLOAD=yes" >&2; exit 1; }
    [[ $(find "$bundle/dataset" -mindepth 1 | wc -l) == 2 ]]
    [[ -f $bundle/dataset/windows.npz && -f $bundle/dataset/dataset-metadata.json ]]
    kaggle datasets create -p "$bundle/dataset"
    ;;
  submit)
    [[ $(find "$bundle/kernel" -mindepth 1 | wc -l) == 2 ]]
    kaggle kernels push -p "$bundle/kernel" --accelerator TpuV5E8 -t "${TIMEOUT:-3600}"
    ;;
  status) kaggle kernels status "$id" ;;
  download)
    mkdir "$bundle/output"
    kaggle kernels output "$id" -p "$bundle/output"
    ;;
  *) exit 2 ;;
esac
