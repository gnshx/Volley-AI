"""Train a small temporal head on motion features or a synthetic device check."""
import argparse
import json
import time
from pathlib import Path

import torch
from torch import nn

from ml.events import STEP, LABELS, features, load_split

CLASSES = (*LABELS, "Background")


def network():
    return nn.Sequential(
        nn.Conv1d(3, 32, 3, padding=1), nn.ReLU(),
        nn.Conv1d(32, 32, 3, padding=1), nn.ReLU(),
        nn.Flatten(), nn.Linear(32 * 9, len(CLASSES)),
    )


def synthetic(size):
    # Opposite motion directions and a no-signal background class.
    x = torch.rand(size, 3, 9) * 2
    y = torch.arange(size) % 3
    for label in (0, 1):
        for strip in range(3):
            x[y == label, strip, 2 + 2 * (strip if label == 0 else 2 - strip)] += 3
    return x, y


def windows(records, videos):
    examples, targets = [], []
    for record in records:
        rows = features(videos / (record["source"] + ".mp4"))
        excluded = set()
        for event in record["events"]:
            index = min(len(rows)-1, round(event["ms"] / STEP))
            examples.append(rows[index])
            targets.append(CLASSES.index(event["kind"]))
            excluded.update(range(index-4, index+5))
        for index, row in enumerate(rows):
            if index not in excluded:
                examples.append(row)
                targets.append(2)
    if set(targets) != {0, 1, 2}:
        raise ValueError("Each used split needs both event classes and background")
    return torch.tensor(examples).reshape(-1, 9, 3).transpose(1, 2), torch.tensor(targets)


def train(args):
    if not torch.cuda.is_available():
        raise RuntimeError("This experiment requires CUDA")
    torch.manual_seed(42)
    if args.synthetic:
        train_data, valid_data = synthetic(6144), synthetic(1536)
    else:
        groups = load_split(args.labels)
        train_data, valid_data = (windows(groups[s], args.videos) for s in ("train", "validation"))
    args.output.mkdir(parents=True, exist_ok=False)
    x, y, vx, vy = [tensor.cuda() for tensor in (*train_data, *valid_data)]
    model = network().cuda()
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.003)
    criterion = nn.CrossEntropyLoss(weight=1 / y.bincount().float())
    torch.cuda.synchronize()
    start = time.perf_counter()
    losses = []
    for epoch in range(6):
        for indices in torch.randperm(len(y), device="cuda").split(256):
            optimizer.zero_grad()
            loss = criterion(model(x[indices]), y[indices])
            loss.backward()
            optimizer.step()
        with torch.no_grad():
            losses.append(criterion(model(vx), vy).item())
    torch.cuda.synchronize()
    elapsed = time.perf_counter() - start
    checkpoint = args.output / "temporal.pt"
    torch.save(dict(weights=model.state_dict(), classes=CLASSES, synthetic=args.synthetic,
                    step_ms=STEP, version=1), checkpoint)
    restored = network().cuda()
    restored.load_state_dict(torch.load(checkpoint, weights_only=True)["weights"])
    with torch.no_grad():
        logits = restored(vx)
        torch.testing.assert_close(logits, model(vx))
        accuracy = (logits.argmax(1) == vy).float().mean().item()
    if args.synthetic and (accuracy < .95 or losses[-1] >= losses[0]):
        raise RuntimeError("Synthetic check failed")
    metrics = dict(device=torch.cuda.get_device_name(), torch=str(torch.__version__),
                   cuda=torch.version.cuda, synthetic=args.synthetic, seed=42,
                   training=len(y), validation=len(vy), seconds=elapsed,
                   peak_bytes=torch.cuda.max_memory_allocated(), validation_loss=losses,
                   window_accuracy=accuracy, reload_verified=True)
    output = json.dumps(metrics, indent=2)
    (args.output / "metrics.json").write_text(output + "\n")
    print(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic", action="store_true")
    parser.add_argument("--labels", type=Path, default=Path("artifacts/labels"))
    parser.add_argument("--videos", type=Path, default=Path("artifacts/videos"))
    parser.add_argument("--output", type=Path, required=True)
    train(parser.parse_args())
