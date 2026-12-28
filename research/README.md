# Temporal head smoke test

Run with an authenticated Kaggle CLI. Change the metadata owner for a different account.

    kaggle kernels push -p research/tpu --accelerator TpuV5E8 -t 900
    kaggle kernels output nukaladevisaiganesh/volleyai-temporal-smoke -p artifacts/tpu

Version 1 requests a private TPU session. JAX uses one device and fails without TPU access. Seed 42 generates 128 batches of 256 feature sequences and 1,024 validation examples. Three classes encode synthetic signal timing. The check requires falling validation loss and records placement in metrics.json. No footage or real event labels are used.

## Local event spotting baseline

This CPU experiment is separate from the synthetic TPU test. Use only permitted recordings and keep a private record of authorization. The current website is a synthetic-only prototype. Before using athlete data complete the access, retention and consent gates in docs/ROADMAP.md.

1. Mark serve and attack contacts at the instant of ball contact. Resolve unknown actions and review all unmarked intervals because the trainer treats distant windows as background.
2. In Match report, open Export labels for local training. Use stable pseudonymous match and venue codes. Assign whole venues to training, validation or test before tuning. Supply one manifest per match. The two checkboxes attest to complete review and permission. They do not grant rights.
3. Place downloaded JSON files in ignored artifacts/labels beside artifacts/videos. Recording IDs link labels to local MP4 files. Exclude reuploads and alternate edits manually because ID checks cannot detect them. Never commit these files or upload them to Kaggle.
4. From the checkout root with FFmpeg installed, run the following for validation.

       .venv/bin/python -m ml.events > artifacts/validation.json

   Only after freezing settings, evaluate the held-out set.

       .venv/bin/python -m ml.events --final > artifacts/final.json

All three splits must be declared. Only the selected evaluation split and training footage are decoded. Training needs both actions and background. Missing metrics appear as null. Run the CLI on small clips because features accumulate in RAM.

### motion-centroid-v1

FFmpeg samples grayscale 48 × 27 frames at 4 Hz. Each sample uses nine frames of absolute brightness changes in three vertical strips, with zero padding at the edges. The nearest average vector among Serve, Attack and Background wins. Training excludes samples within four steps of labeled contacts from background. Predictions within one second of a stronger candidate are suppressed across classes. The ranking uses distance relative to background and is uncalibrated.

Evaluation sorts timestamps within each recording and class, pairing contacts one-to-one at inclusive 500 and 1000 ms tolerances. Counts are pooled before calculating precision, recall and F1. No predictions are written to coach reports.

### Integration check

Run the repository pytest suite. ml/test_events.py generates two eight-second FFmpeg testsrc2 clips at 15 and 16 fps with artificial labels at 1500 and 5500 ms. The test checks a 27-value centroid and support counts while leaving test video absent to detect accidental test decoding. Synthetic fixtures verify plumbing only. No volleyball accuracy has been measured.

## CUDA run rtx3060-4146596

Source commit 4146596b66f638abe8d69d8c9e5a4824885173c0. Run from a clean checkout using PyTorch 2.11.0+cu128 on an RTX 3060.

    d=artifacts/rtx3060-4146596
    python -m ml.temporal --synthetic --output "$d"
    git rev-parse HEAD > "$d/commit.txt"
    git archive --format=tar.gz -o "$d/source.tar.gz" HEAD
    (cd "$d" && sha256sum temporal.pt metrics.json commit.txt source.tar.gz > SHA256SUMS)

Seed 42, 6,144 synthetic training windows and 1,536 validation windows. Two temporal convolutions process nine samples of three motion channels. AdamW used a 0.003 learning rate and batches of 256 for six epochs. GPU training and validation took 2.178 seconds with 26,626,048 peak bytes allocated by PyTorch. Validation loss fell from 0.015630 after epoch one to 0.000728 after epoch six. Reloaded logits matched. The 100% classification result measures artificial direction signals only. It provides no estimate of serve or attack detection on real video.

Checkpoint SHA-256 is cd5bcb69ba1540f7325056c0da6675c139f2a7a9e6c5a0afb0f33ce88184dd51. The private backup host verified all four files against SHA256SUMS and listed the source archive successfully. To back up a new run from a workstation with SSH access to the backup host, use

    ssh "$BACKUP_HOST" "bash -s -- $GPU_HOST $RUN_ID" < scripts/backup-run.sh

Use trusted SSH aliases and a fresh run ID. The script expects the GPU checkout at ~/workspace/Volley-AI and stores verified bundles under ~/VolleyAI-backups/artifacts on the backup host. For a restore, verify SHA256SUMS before extracting source.tar.gz into an empty directory. No videos, labels, credentials or database contents are copied.

For approved local datasets omit --synthetic and use a new output directory. This requires FFmpeg on PATH and the manifest layout above. The CUDA head measures window classification only. The CPU baseline separately scores time-localized events.

## Shared event pipeline check, gpu-33f3b94

The [training runbook](../docs/TRAINING.md) covers CPU, GPU and TPU commands. At commit 33f3b94 the RTX 3060 ran the shared MLP using PyTorch 2.11.0+cu128 and CUDA 12.8, seed 42, 20 epochs, batch 256, 128 hidden units and learning rate 0.02. Synthetic-v1 supplied 520 eligible windows per training and validation split. The training loop including validation and checkpoint writes took 0.462 seconds. Best balanced validation loss was 0.002716 at epoch 20. JAX 0.12.2 on CPU produced the same rounded loss. This exercise checked synthetic patterns only.

Checkpoint 8db60bff39b0bbd4bb2cf3a10fb88367cc1c30b53959805f040ed21160441c6b was backed up as gpu-33f3b94 with metrics, validation results, source and commit. Five checksums verified. The generated Kaggle kernel compiled offline. TPU hardware performance is unverified.

## Rally frame classification, rally-4dfb673

Research only. The [GYdevy archive](https://huggingface.co/datasets/GYdevy/volleyball_rally_no_rally/tree/25a955193a1d84ef1c52abb21da142533b833cfb) matched the SHA-256 pinned in ml/rally.py. Use commit 4dfb673, Pillow 12.3.0, PyTorch 2.11.0+cu128 and a fresh output directory.

    python -m ml.rally --out artifacts/rally-4dfb673

The RTX 3060 trained a four-layer convolutional classifier on 7,998 frames from matches 1–4 and 7–11. Validation used 1,908 frames from matches 13 and 14. Matches 15 and 16 remain unevaluated. No exact duplicate resized inputs were found in the training and validation sets. This split controls filename match IDs only. Venue separation and independence of neighboring validation frames are unverified.

Seed 42, AdamW at 0.001, 128 frames per batch, 160 × 90 RGB input, random horizontal flips. Training, validation and reload took 7.28 seconds after input preparation. Epoch 9 of 10 minimized validation cross-entropy at 0.5420. Reloaded checkpoint results were 850 true positives, 319 false positives, 635 true negatives and 104 false negatives. Validation accuracy was 77.83% and rally F1 was 0.8008. Epoch accuracy ranged from 51.68% to 77.83%. The model needs more validation before deployment. These numbers measure frame classification only. No boundary timing or serve and attack metrics were measured.

The private GPU and tailnet copies of rally-4dfb673/rally.pt share SHA-256 70b4e3459f6965f980d647560f6957f5c7c1969d27a68346c0ad422a0e774dbd. Both bundles include the source archive, metrics, commit and checksums.
