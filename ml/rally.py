"""Research-only rally frame classifier for the GYdevy archive."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import os
from pathlib import Path
import re
import time
from zipfile import ZipFile

import numpy as np
from PIL import Image
import torch
from torch import nn

DIGEST = "a4e555653f617379376faa5740bc106ad98c6625192afcb701e4f02575fc28ca"
SPLITS = {"train": [1, 2, 3, 4, 7, 8, 9, 10, 11], "validation": [13, 14], "test": [15, 16]}


def decode(item):
    split, label, name, data = item
    with Image.open(io.BytesIO(data)) as image:
        image.draft("RGB", (160, 90))
        pixels = np.asarray(image.convert("RGB").resize((160, 90), Image.Resampling.BILINEAR))
    return split, label, name, pixels


def prepare(archive):
    with archive.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != DIGEST:
            raise ValueError("Unexpected archive")
    groups = {key: [] for key in SPLITS}
    seen = {}
    removed = 0
    with ZipFile(archive) as source, ThreadPoolExecutor(4) as workers:
        items = []
        for name in sorted(source.namelist()):
            if name.endswith("/"):
                continue
            match = re.fullmatch(r"(non_rally|rally)/match([0-9]+)_[^/]+\.jpg", name)
            if not match:
                raise ValueError(name)
            split = next(k for k, ids in SPLITS.items() if int(match[2]) in ids)
            items.append((split, int(match[1] == "rally"), name))
        # Keep test pixels out of model selection and training.
        for split in ("train", "validation"):
            inputs = [item for item in items if item[0] == split]
            for start in range(0, len(inputs), 128):
                batch = ((*item, source.read(item[2])) for item in inputs[start:start+128])
                for _, label, name, pixels in workers.map(decode, batch):
                    key = hashlib.sha256(pixels).digest()
                    if key in seen:
                        removed += 1
                        continue
                    seen[key] = name
                    groups[split].append((pixels, label))
            print(split, len(groups[split]), flush=True)
    return groups, removed


def tensors(rows):
    x, y = zip(*rows)
    return torch.from_numpy(np.stack(x)).permute(0, 3, 1, 2).cuda(), torch.tensor(y, device="cuda")


def network():
    layers = []
    for a, b in [(3, 16), (16, 32), (32, 64), (64, 96)]:
        layers.extend([nn.Conv2d(a, b, 3, 2, 1, bias=False), nn.BatchNorm2d(b), nn.ReLU()])
    return nn.Sequential(*layers, nn.AdaptiveAvgPool2d((2, 3)), nn.Flatten(), nn.Linear(576, 2))


@torch.no_grad()
def validate(model, x, y):
    model.eval()
    scores = torch.cat([model(b.float()/255) for b in x.split(128)])
    tn, fp, fn, tp = torch.bincount(y*2 + scores.argmax(1), minlength=4).tolist()
    return dict(tp=tp, fp=fp, tn=tn, fn=fn, accuracy=(tp+tn)/len(y),
                f1=2*tp/max(1, 2*tp+fp+fn), loss=nn.functional.cross_entropy(scores,y).item())


def run(archive, out):
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required")
    os.umask(0o077)
    out.mkdir(parents=True, exist_ok=False)
    torch.manual_seed(42)
    groups, removed = prepare(archive)
    x, y = tensors(groups["train"])
    vx, vy = tensors(groups["validation"])
    model = network().cuda()
    opt = torch.optim.AdamW(model.parameters(), lr=0.001)
    history = []
    start = time.monotonic()
    best = float("inf")
    for epoch in range(10):
        model.train()
        for idx in torch.randperm(len(x), device="cuda").split(128):
            batch = x[idx].float()/255
            if torch.rand(()) < 0.5:
                batch = batch.flip(3)
            loss = nn.functional.cross_entropy(model(batch), y[idx])
            opt.zero_grad()
            loss.backward()
            opt.step()
        metrics = validate(model, vx, vy)
        print(epoch+1, metrics, flush=True)
        history.append(metrics)
        if metrics["loss"] < best:
            best = metrics["loss"]
            torch.save(dict(state=model.state_dict(), epoch=epoch+1, classes=["non_rally","rally"],
                            source=DIGEST, research_only=True), out/"rally.pt")
    checkpoint = torch.load(out/"rally.pt", weights_only=True)
    restored = network().cuda()
    restored.load_state_dict(checkpoint["state"])
    result = validate(restored, vx, vy)
    assert result["tp"] == history[checkpoint["epoch"]-1]["tp"]
    report = dict(device=torch.cuda.get_device_name(), torch=str(torch.__version__), split=SPLITS,
                  train=len(y), validation=len(vy), duplicate_inputs_skipped=removed,
                  seconds=time.monotonic()-start, history=history, best_epoch=checkpoint["epoch"],
                  validation_metrics=result, test_evaluated=False)
    (out/"metrics.json").write_text(json.dumps(report, indent=2))
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, default=Path("artifacts/research-only/rally_dataset.zip"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    run(args.archive, args.out)
