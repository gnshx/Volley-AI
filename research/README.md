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
