"""Offline event spotting baseline. All inputs and outputs stay local."""
import argparse
import json
import math
import statistics
import subprocess
from pathlib import Path

LABELS = ("Serve", "Attack")
STEP = 250
VERSION = "motion-centroid-v1"


def load_split(directory):
    groups = {"train": [], "validation": [], "test": []}
    venues, matches, sources = {}, set(), set()
    for path in sorted(directory.glob("*.json")):
        record = json.loads(path.read_text())
        if record.get("schema") != 1 or record.get("trainingPermission") is not True:
            raise ValueError(f"Missing permission or invalid schema in {path}")
        if record.get("fullyReviewed") is not True:
            raise ValueError("Negative windows require a complete review")
        split = record["split"]
        venue = record["venue"].strip().casefold()
        match = record["match"].strip().casefold()
        source = record["source"]
        if not venue or not match or split not in groups:
            raise ValueError("Specify venue, match and split")
        if match in matches or source in sources or venues.setdefault(venue, split) != split:
            raise ValueError("Duplicate recording, match or overlapping venue")
        if len(source) != 32 or any(c not in "0123456789abcdef" for c in source):
            raise ValueError("Invalid recording ID")
        matches.add(match)
        sources.add(source)
        for event in record["events"]:
            if event["kind"] not in LABELS or not 0 <= event["ms"] <= record["duration"]:
                raise ValueError("Invalid action or timestamp")
        groups[split].append(record)
    if not all(groups.values()):
        raise ValueError("Provide separate training, validation and test venues")
    return groups


def features(path):
    # Measure motion in left, middle and right thirds at 4 Hz.
    process = subprocess.Popen([
        "ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-protocol_whitelist",
        "file", "-f", "mov", "-i", str(path), "-an", "-vf", "fps=4,scale=48:27",
        "-pix_fmt", "gray", "-f", "rawvideo", "-"
    ], stdout=subprocess.PIPE)
    frames = []
    previous = None
    with process:
        while frame := process.stdout.read(48 * 27):
            if len(frame) != 48 * 27:
                raise ValueError("Truncated frame")
            motion = [0.0] * 3
            for i, (a, b) in enumerate(zip(frame, previous or frame)):
                motion[i % 48 // 16] += abs(a - b) / 432
            previous = frame
            frames.append(motion)
    if process.returncode or not frames:
        raise ValueError(f"Cannot decode {path}")
    padded = [[0.0]*3]*4 + frames + [[0.0]*3]*4
    return [sum(padded[i:i+9], []) for i in range(len(frames))]


def train(samples):
    buckets = {kind: [] for kind in (*LABELS, "Background")}
    for record, rows in samples:
        occupied = set()
        for event in record["events"]:
            index = min(len(rows)-1, round(event["ms"] / STEP))
            buckets[event["kind"]].append(rows[index])
            occupied.update(range(index-4, index+5))
        buckets["Background"].extend(row for i, row in enumerate(rows) if i not in occupied)
    if not all(buckets.values()):
        raise ValueError("Training needs serves, attacks and background windows")
    return {key: list(map(statistics.fmean, zip(*rows))) for key, rows in buckets.items()}


def predict(model, rows):
    candidates = []
    for i, row in enumerate(rows):
        distances = {k: math.dist(row, center) for k, center in model.items()}
        kind = min(distances, key=distances.get)
        if kind in LABELS:
            candidates.append((distances[kind] - distances["Background"], i*STEP, kind))
    results = []
    for _, ms, kind in sorted(candidates):
        if all(abs(ms - old["ms"]) > 1000 for old in results):
            results.append(dict(ms=ms, kind=kind))
    return sorted(results, key=lambda event: event["ms"])


def counts(truth, guesses, kind, tolerance):
    expected, observed = [sorted(e["ms"] for e in events if e["kind"] == kind)
                          for events in (truth, guesses)]
    i = j = hits = 0
    while i < len(expected) and j < len(observed):
        delta = observed[j] - expected[i]
        if abs(delta) <= tolerance:
            hits += 1
            i += 1
            j += 1
        elif delta < 0:
            j += 1
        else:
            i += 1
    return hits, len(observed)-hits, len(expected)-hits


def evaluate(pairs):
    metrics = {}
    for kind in LABELS:
        for tolerance in (500, 1000):
            tp, fp, fn = map(sum, zip(*(counts(t, p, kind, tolerance) for t, p in pairs)))
            metrics[f"{kind}@{tolerance}ms"] = dict(
                tp=tp, fp=fp, fn=fn, precision=tp/(tp+fp) if tp+fp else None,
                recall=tp/(tp+fn) if tp+fn else None,
                f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None)
    return metrics


def run(directory, videos, final=False):
    groups = load_split(directory)
    def samples(split):
        for record in groups[split]:
            yield record, features(videos / (record["source"] + ".mp4"))
    model = train(samples("train"))
    split = "test" if final else "validation"
    results = [(r["events"], predict(model, rows)) for r, rows in samples(split)]
    return dict(version=VERSION, model=model, split=split, metrics=evaluate(results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", type=Path, default=Path("artifacts/labels"))
    parser.add_argument("--videos", type=Path, default=Path("artifacts/videos"))
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.labels, args.videos, args.final), indent=2))
