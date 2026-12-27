"""Run with python -m ml.pipeline --help from the repository root."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

import numpy as np

from ml import accelerator
from ml.events import LABELS, STEP, evaluate, features, load_split


def synthetic(seed):
    rng = np.random.default_rng(seed)
    rows = rng.uniform(0, 1, (1200, 27)).astype("float32")
    events = []
    for i in range(12, len(rows)-5, 14):
        k = int(rng.integers(2))
        rows[i, [6+k, 13, 20-k]] += 3
        events.append(dict(ms=i*STEP, kind=LABELS[k]))
    return rows, events


def prepare(args):
    dest = args.data
    splits = ("train", "validation", "test")
    if args.synthetic:
        dataset = "synthetic-v1"
    else:
        groups = load_split(args.labels)
        hashes = {}
        for split in splits:
            for record in groups[split]:
                path = args.videos / (record["source"] + ".mp4")
                digest = accelerator.fingerprint(path)
                if digest in hashes:
                    raise ValueError("Duplicate video contents")
                hashes[digest] = record
        dataset = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    dest.mkdir(mode=0o700, parents=True, exist_ok=False)
    arrays = dict(dataset=dataset, synthetic=args.synthetic)
    for number, split in enumerate(splits):
        folder = dest/split
        folder.mkdir()
        xs, ys = [], []
        for n, record in enumerate([None] if args.synthetic else groups[split]):
            if args.synthetic:
                rows, events = synthetic(number)
            else:
                path = args.videos / (record["source"] + ".mp4")
                rows = np.asarray(features(path), dtype="float32")
                if abs(len(rows)*STEP - record["duration"]) > 500:
                    raise ValueError("Duration mismatch for " + record["source"])
                events = record["events"]
            np.savez(folder/f"{n}.npz", x=rows, events=json.dumps(events), dataset=dataset)
            if split == "test":
                continue
            labels = np.full(len(rows), 2, dtype="int64")
            contacts = {}
            for event in events:
                i = min(len(rows)-1, round(event["ms"]/STEP))
                if i in contacts:
                    raise ValueError("Multiple contacts in one sample. Check labels.")
                contacts[i] = LABELS.index(event["kind"])
                labels[max(0,i-4):i+5] = -1
            for i, k in contacts.items():
                labels[i] = k
            xs.append(rows[labels >= 0])
            ys.append(labels[labels >= 0])
        if split != "test":
            prefix = "v" if number else ""
            arrays[prefix+"x"] = np.concatenate(xs)
            arrays[prefix+"y"] = np.concatenate(ys)
            if set(arrays[prefix+"y"].tolist()) != {0, 1, 2}:
                raise ValueError(f"{split} requires serves, attacks and background")
    np.savez_compressed(dest/"windows.npz", **arrays)
    print("Prepared", dataset, dest)


def restore(path):
    with np.load(path, allow_pickle=False) as archive:
        model = dict(archive)
    if int(model["version"]) != 1:
        raise ValueError("Unknown model format")
    return model


def spot(model, rows):
    cfg = json.loads(str(model["config"]))
    logits = accelerator.forward((rows-model["mean"])/model["scale"], [model[k] for k in "wbvc"])
    probs = np.exp(logits-logits.max(1, keepdims=True))
    probs /= probs.sum(1, keepdims=True)
    blocked = np.zeros(len(rows), dtype=bool)
    radius = int(cfg["suppression_ms"] // STEP)
    results = []
    for i in np.argsort(-probs.max(1)):
        k = int(probs[i].argmax())
        score = float(probs[i, k])
        if blocked[i] or k == 2 or score < cfg["threshold"]:
            continue
        blocked[max(0,i-radius):i+radius+1] = True
        results.append(dict(kind=LABELS[k], ms=int(i)*STEP, score=score, state="Pending"))
    return sorted(results, key=lambda e: e["ms"])


def score(args):
    model = restore(args.run/"model.npz")
    split = "test" if args.final else "validation"
    pairs = []
    for path in sorted((args.data/split).glob("*.npz")):
        with np.load(path, allow_pickle=False) as sample:
            if str(sample["dataset"]) != str(model["dataset"]):
                raise ValueError("Wrong dataset")
            pairs.append((json.loads(str(sample["events"])), spot(model, sample["x"])))
    if not pairs:
        raise ValueError("No evaluation samples")
    result = dict(split=split, matches=len(pairs), synthetic=bool(model["synthetic"]),
                  checkpoint=accelerator.fingerprint(args.run/"model.npz"), metrics=evaluate(pairs))
    with (args.run/(split+".json")).open("x") as out:
        json.dump(result, out, indent=2)
    print(json.dumps(result, indent=2))


def bundle(args, cfg):
    source = args.data/"windows.npz"
    with np.load(source, allow_pickle=False) as data:
        if not bool(data["synthetic"]) and not args.cloud_permission:
            raise ValueError("Separate Kaggle processing permission required")
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", args.owner):
        raise ValueError("Invalid owner")
    slug = args.run.name
    if not re.fullmatch(r"[a-z0-9-]{5,40}", slug):
        raise ValueError("Use a unique lowercase run slug of 5-40 characters")
    dataset = f"{args.owner}/{slug}-features"
    metadata = json.loads(Path("research/tpu/kernel-metadata.json").read_text())
    metadata.update(id=f"{args.owner}/{slug}", title=slug, dataset_sources=[dataset])
    args.run.mkdir(parents=True, exist_ok=False)
    folder, kernel = args.run/"dataset", args.run/"kernel"
    folder.mkdir()
    kernel.mkdir()
    shutil.copyfile(source, folder/"windows.npz")
    (folder/"dataset-metadata.json").write_text(json.dumps({
        "title":slug+"-features", "id":dataset, "licenses":[{"name":"other"}]}))
    (kernel/"kernel-metadata.json").write_text(json.dumps(metadata, indent=2))
    code = Path(accelerator.__file__).read_text()
    code += f"""
files = list(Path('/kaggle/input').rglob('windows.npz'))
if len(files) != 1 or fingerprint(files[0]) != '{accelerator.fingerprint(source)}':
    raise ValueError('Expected the exact prepared feature archive')
fit(files[0], '/kaggle/working/result', 'tpu', {cfg!r})
"""
    (kernel/"train.py").write_text(code)
    print("Prepared offline bundle", args.run)


def pack(run):
    files = ["model.npz", "metrics.json", "commit.txt", "source.tar.gz"]
    metrics = json.loads((run/"metrics.json").read_text())
    if accelerator.fingerprint(run/"model.npz") != metrics["model_sha256"]:
        raise ValueError("Checkpoint checksum mismatch")
    if subprocess.check_output(["git","status","--porcelain"]):
        raise ValueError("Commit source changes before archiving")
    (run/"commit.txt").write_bytes(subprocess.check_output(["git","rev-parse","HEAD"]))
    subprocess.run(["git","archive","--format=tar.gz","-o",run/"source.tar.gz","HEAD"], check=True)
    for name in ("validation.json", "test.json"):
        if (run/name).exists():
            files.append(name)
    (run/"SHA256SUMS").write_text("".join(
        f"{accelerator.fingerprint(run/name)}  {name}\n" for name in files))


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["prepare","train","evaluate","predict","kaggle","pack"])
    p.add_argument("--data", type=Path, default=Path("artifacts/prepared"))
    p.add_argument("--labels", type=Path, default=Path("artifacts/labels"))
    p.add_argument("--videos", type=Path, default=Path("artifacts/videos"))
    p.add_argument("--run", type=Path)
    p.add_argument("--video", type=Path)
    p.add_argument("--config", type=Path, default=Path("configs/events.json"))
    p.add_argument("--target", choices=["cpu","gpu","tpu"])
    p.add_argument("--owner")
    for flag in ("synthetic", "final", "cloud-permission"):
        p.add_argument("--"+flag, action="store_true")
    a = p.parse_args()
    if a.stage != "prepare" and not a.run:
        p.error("--run required")
    if a.stage == "prepare":
        prepare(a)
    elif a.stage == "evaluate":
        score(a)
    elif a.stage == "pack":
        pack(a.run)
    elif a.stage == "predict":
        if not a.video:
            p.error("--video required")
        model = restore(a.run/"model.npz")
        if bool(model["synthetic"]):
            p.error("Synthetic checkpoints cannot label footage")
        print(json.dumps(spot(model, np.asarray(features(a.video), dtype="float32"))))
    elif a.stage == "kaggle":
        if not a.owner:
            p.error("--owner required")
        bundle(a, json.loads(a.config.read_text()))
    else:
        if not a.target:
            p.error("--target required")
        accelerator.fit(a.data/"windows.npz", a.run, a.target, json.loads(a.config.read_text()))


if __name__ == "__main__":
    main()
