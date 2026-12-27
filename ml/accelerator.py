"""Portable temporal MLP. Also copied into the offline Kaggle kernel."""
import hashlib
import json
import time
from pathlib import Path

import numpy as np


def fingerprint(path):
    with open(path, "rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def forward(x, params):
    w, b, v, c = params
    return np.maximum(x @ w + b, 0) @ v + c


def engine(target, params, rate):
    if target == "gpu":
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError("GPU requested but CUDA unavailable")
        weights = [torch.nn.Parameter(torch.tensor(p, device="cuda")) for p in params]
        opt = torch.optim.SGD(weights, lr=rate, momentum=0.9)

        def update(x, y):
            w, b, v, c = weights
            logits = torch.relu(torch.as_tensor(x, device="cuda") @ w + b) @ v + c
            loss = torch.nn.functional.cross_entropy(logits, torch.as_tensor(y, device="cuda"))
            opt.zero_grad()
            loss.backward()
            opt.step()

        return update, lambda: [p.detach().cpu().numpy() for p in weights], {
            "device": torch.cuda.get_device_name(), "torch": str(torch.__version__),
            "cuda": torch.version.cuda}

    import jax
    import jax.numpy as jnp
    device = jax.devices(target)[0]
    weights = jax.device_put(params, device)
    velocity = [jnp.zeros_like(w) for w in weights]

    def loss(params, x, y):
        w, b, v, c = params
        logits = jax.nn.relu(x @ w + b) @ v + c
        return -jax.nn.log_softmax(logits)[jnp.arange(len(y)), y].mean()

    @jax.jit
    def step(params, speeds, x, y):
        grads = jax.grad(loss)(params, x, y)
        speeds = [0.9*s + g for s, g in zip(speeds, grads)]
        return [p - rate*s for p, s in zip(params, speeds)], speeds

    def update(x, y):
        nonlocal weights, velocity
        weights, velocity = step(weights, velocity, jax.device_put(x, device),
                                 jax.device_put(y.astype(np.int32), device))

    return update, lambda: jax.device_get(weights), {
        "device": str(device), "kind": device.device_kind, "jax": jax.__version__}


def fit(data, output, target, cfg):
    data, output = Path(data), Path(output)
    if target not in ("gpu", "tpu", "cpu"):
        raise ValueError("Unknown device")
    for key in ("epochs", "hidden", "batch"):
        if type(cfg[key]) is not int or cfg[key] < 1:
            raise ValueError(key)
    if not (0 < cfg["learning_rate"] <= 1 and 0 <= cfg["threshold"] <= 1
            and cfg["suppression_ms"] >= 0):
        raise ValueError("Invalid settings")
    with np.load(data, allow_pickle=False) as archive:
        train, labels, valid, truth = (archive[k] for k in ("x", "y", "vx", "vy"))
        synthetic = bool(archive["synthetic"])
        dataset = str(archive["dataset"])
    for x, y in ((train, labels), (valid, truth)):
        if x.shape != (len(y), 27) or set(y.tolist()) != {0, 1, 2} or not np.isfinite(x).all():
            raise ValueError("Each split needs finite 27-D windows and all three classes")
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    mean, scale = train.mean(0), train.std(0).clip(0.01)
    train, valid = (train-mean)/scale, (valid-mean)/scale
    rng = np.random.default_rng(cfg["seed"])
    h = cfg["hidden"]
    init = [rng.normal(0, (2/27)**0.5, (27,h)), np.zeros(h),
            rng.normal(0, (1/h)**0.5, (h,3)), np.zeros(3)]
    update, read, runtime = engine(target, [p.astype("float32") for p in init], cfg["learning_rate"])
    batch = cfg["batch"]
    buckets = [np.flatnonzero(labels == k) for k in range(3)]
    best, history = float("inf"), []
    start = time.monotonic()
    checkpoint = output/"model.npz"
    for epoch in range(cfg["epochs"]):
        for _ in range(0, len(train), batch):
            indices = np.concatenate([rng.choice(b, (batch+2)//3) for b in buckets])
            idx = rng.permutation(indices)[:batch]
            update(train[idx], labels[idx])
        params = read()
        logits = forward(valid, params)
        losses = np.logaddexp.reduce(logits, axis=1) - logits[np.arange(len(truth)), truth]
        score = float(np.mean([losses[truth == k].mean() for k in range(3)]))
        if not np.isfinite(score):
            raise RuntimeError("Nonfinite validation loss")
        history.append(score)
        if score < best:
            best = score
            np.savez(output/"next.npz", mean=mean, scale=scale, w=params[0], b=params[1],
                     v=params[2], c=params[3], dataset=dataset, synthetic=synthetic,
                     config=json.dumps(cfg), version=1, epoch=epoch+1)
            (output/"next.npz").replace(checkpoint)
        print(epoch+1, score, flush=True)
    result = dict(runtime=runtime, target=target, config=cfg, synthetic=synthetic,
                  dataset=dataset, train=len(train), validation=len(valid),
                  balanced_validation_loss=history, best_epoch=int(np.argmin(history))+1,
                  elapsed_s=time.monotonic()-start, model_sha256=fingerprint(checkpoint))
    (output/"metrics.json").write_text(json.dumps(result, indent=2))
    return result
