# Train a serve and attack spotter

This workflow covers a first motion-based baseline. It learns Serve, Attack and Background from nine time samples at 4 Hz. It does not identify players, track a ball or infer outcomes. Use the same prepared dataset on either accelerator. Run commands at the repository root. Keep all inputs, credentials and outputs private. None of the local preparation commands contact Kaggle.

## 1. Check the installation before collecting data

Install Git, FFmpeg with H.264 support, Bash and Python 3.12. For offline testing use the CPU dependencies below. They are separate from the API environment.

```bash
uv venv artifacts/cpu --python 3.12
source artifacts/cpu/bin/activate
uv pip install -r ml/requirements-cpu.txt
bash scripts/check-events.sh
```

The check generates synthetic motion, tests real MP4 decoding with FFmpeg patterns, trains with JAX CPU, scores validation, verifies the archive and builds a private Kaggle package offline. Synthetic checkpoints are blocked from video prediction. Use a clean Git checkout for packaging. Choose fresh dataset and run names on every attempt.

## 2. Collect and label

Obtain documented permission for each recording and purpose, including processing location. The current website is for test footage until the private deployment gates in ROADMAP.md are met. For authorized offline data, follow the same label schema. Keep one full reviewed recording per match. Do not split adjacent frames or re-encoded copies across sets.

- Record the full court from one fixed camera. Keep original MP4/H.264 timestamps.
- Mark the instant of contact for each serve and attack. Review the entire timeline. Check tips, free balls and ambiguous contacts with a second reviewer. Never assume incomplete footage has no other actions.
- Reserve separate venues for train, validation and test before tuning. Each training and validation set needs both classes and background. Use at least three venues. Test support should include both actions.
- Use Match report → Export labels for local training or equivalent JSON. Use anonymous codes. Keep an independent permissions record. A checkbox is an attestation.
- Put each JSON under artifacts/labels and the matching MP4 under artifacts/videos. The source must be a unique string of 32 lowercase hexadecimal characters. The file name is that string followed by .mp4. Times and duration are integer milliseconds.

Example of one record, with illustrative values only

```json
{
  "schema": 1,
  "source": "0123456789abcdef0123456789abcdef",
  "match": "match_001",
  "venue": "venue_a",
  "split": "train",
  "duration": 12000,
  "trainingPermission": true,
  "fullyReviewed": true,
  "events": [
    {"kind": "Serve", "ms": 1500},
    {"kind": "Attack", "ms": 6700}
  ]
}
```

## 3. Prepare a frozen dataset

```bash
python -m ml.pipeline prepare --data artifacts/set01
```

Optional --labels and --videos override input directories. The command checks permissions, duplicate IDs and bytes, cross-split venues, duration and contact collisions. Manually check alternate edits. It decodes all splits locally, including held-out data, for later scoring. Only training and validation windows go into windows.npz. The model sees average absolute luminance changes in three vertical strips, with a one-second exclusion zone around positives for background samples. Arrays must fit in RAM. Failed preparation may leave a partial directory. Pick a fresh path after fixing the input.

## 4. Train on CUDA or TPU

On the existing GPU machine the Python and FFmpeg paths are

```bash
cd ~/workspace/Volley-AI
export PATH="$HOME/miniforge3/bin:$HOME/miniforge3/envs/test/bin:$PATH"
python -c 'import torch,numpy; print(torch.cuda.get_device_name())'
bash scripts/train-events.sh gpu gpu-set01 artifacts/set01
```

On another GPU use CUDA-enabled PyTorch, NumPy and Python 3.11 or later. For a TPU VM with working JAX TPU runtime use the same wrapper with tpu instead of gpu. The JAX code uses one TPU device. Missing accelerators raise an error. For a local rehearsal replace gpu with cpu in the CPU environment.

The wrapper trains, reloads the best checkpoint for validation spotting and packs a verified archive. Edit configs/events.json before freezing a run or supply CONFIG=artifacts/custom.json. Both backends balance classes, normalize on training data only and use SGD with momentum. The best epoch minimizes class-balanced validation loss. Adjust threshold and suppression only on validation. A checkpoint is inference-only. Restart failed training with a new run name.

## 5. Optional private Kaggle TPU run

Use an authenticated Kaggle CLI and a unique unused slug. Separate cloud processing permission is required for derived features too. Keep private recordings off Kaggle. Review the output dataset folder and licensing metadata before upload. The bundle contains numeric training and validation windows, labels and a dataset fingerprint. It contains no test windows, athlete names or video. An opaque fingerprint does not make a dataset anonymous.

```bash
B=artifacts/volley-set01-tpu
python -m ml.pipeline kaggle --data artifacts/set01 --run "$B" --owner YOUR_KAGGLE_USERNAME --cloud-permission
ALLOW_PRIVATE_UPLOAD=yes bash scripts/kaggle-events.sh upload "$B"
# Wait for the private dataset to become available in the account.
bash scripts/kaggle-events.sh submit "$B"
bash scripts/kaggle-events.sh status "$B"
# After completion only
bash scripts/kaggle-events.sh download "$B"
find "$B/output" -name model.npz
```

The default request is TpuV5E8 for up to 3600 seconds. No automatic upload or submission occurs. Use the directory containing model.npz and metrics.json as RUN below. Verify the reported device is a TPU. Keep the checkout at the same commit as bundle generation. Evaluate downloaded weights locally before packing. If the run was queued or failed do not claim TPU measurements.

## 6. Evaluate, infer and back up

```bash
RUN=artifacts/gpu-set01
# For downloaded TPU runs only, run validation first
# python -m ml.pipeline evaluate --data artifacts/set01 --run "$RUN"
# After freezing all settings, score the held-out test once
python -m ml.pipeline evaluate --data artifacts/set01 --run "$RUN" --final
python -m ml.pipeline predict --run "$RUN" --video artifacts/new.mp4 > artifacts/proposals.json
python -m ml.pipeline pack --run "$RUN"
(cd "$RUN" && sha256sum -c SHA256SUMS)
```

Evaluation writes separate JSON reports with class-specific counts, precision, recall and F1 at ±500 and ±1000 ms. Matching is one-to-one within each recording and action type. Undefined rates are null. Existing reports are protected from overwrite. Scores are uncalibrated. Predictions remain pending JSON for review and are never written to confirmed statistics.

The backup helper pulls one named directory under ~/workspace/Volley-AI/artifacts on the GPU host. For TPU outputs first place the packed directory there using a unique run ID. Set BACKUP_HOST and GPU_HOST to the trusted SSH destinations accessible from the workstation and backup host respectively.

```bash
ssh "$BACKUP_HOST" "bash -s -- $GPU_HOST gpu-set01" < scripts/backup-run.sh
```

A verified copy appears under ~/VolleyAI-backups/artifacts on the backup host. The bundle includes model, metrics, source archive, commit, available evaluation reports and checksums. It excludes training data. Preserve authorized datasets separately under their retention policy. Existing backup IDs cannot be overwritten.
