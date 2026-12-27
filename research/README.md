# Temporal head smoke test

Run with an authenticated Kaggle CLI. Change the metadata owner for a different account.

    kaggle kernels push -p research/tpu --accelerator TpuV5E8 -t 900
    kaggle kernels output nukaladevisaiganesh/volleyai-temporal-smoke -p artifacts/tpu

Version 1 requests a private TPU session. JAX uses one device and fails without TPU access. Seed 42 generates 128 batches of 256 feature sequences and 1,024 validation examples. Three classes encode synthetic signal timing. The check requires falling validation loss and records placement in metrics.json. No footage or real event labels are used.
