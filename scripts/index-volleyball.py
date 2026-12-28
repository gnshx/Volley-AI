"""Join the separate releases by video and center frame. Never unpickle data."""
from collections import Counter
from pathlib import Path
import json
import os

os.umask(0o077)
videos = Path("activity/data.extracted/videos")
balls = Path("extension/ball.extracted/volleyball_ball_annotation")
tracks = Path("extension/tracks.extracted/volleyball_tracking_annotation")
detections = videos.parent / "volleyball-detections"
counts, groups = Counter(), Counter()
seen = set()
with open("activity/index.tmp", "w") as out:
    for annotations in sorted(videos.glob("*/annotations.txt")):
        match = annotations.parent.name
        for line in annotations.read_text().splitlines():
            if not line.strip():
                continue
            filename, group, *_ = line.split()
            frame = Path(filename).stem
            if not frame.isdigit() or (match, frame) in seen:
                raise ValueError((match, frame))
            seen.add((match, frame))
            groups[group] += 1
            files = dict(image=videos/match/frame/filename, ball=balls/match/(frame+".txt"),
                         tracks=tracks/match/frame/(frame+".txt"),
                         person=detections/match/frame/"person_detections.txt",
                         action=detections/match/frame/"action_detections.txt")
            row = dict(video=match, center=frame, group=group)
            for key, path in files.items():
                row[key] = str(path) if path.is_file() else None
                counts[key] += int(row[key] is not None)
            print(json.dumps(row), file=out)
report = dict(total=len(seen), files=counts, activities=groups)
Path("activity/index.tmp").replace("activity/index.jsonl")
Path("activity/coverage.json").write_text(json.dumps(report, indent=2))
print(report)
