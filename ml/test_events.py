import json
import subprocess

import pytest

from ml.events import evaluate, load_split, run


def manifests(folder):
    for i, split in enumerate(("train", "validation", "test")):
        record = dict(schema=1, trainingPermission=True, fullyReviewed=True,
                      source=str(i)*32, match=f"m{i}", venue=f"v{i}", split=split,
                      duration=8000, events=[dict(kind="Serve", ms=1500),
                                             dict(kind="Attack", ms=5500)])
        (folder / f"{split}.json").write_text(json.dumps(record))


@pytest.mark.parametrize("field,value", [
    ("trainingPermission", False), ("fullyReviewed", False),
    ("venue", " V0 "), ("source", "0"*32), ("match", "M0"),
])
def test_reject_invalid_split(tmp_path, field, value):
    manifests(tmp_path)
    path = tmp_path / "test.json"
    record = json.loads(path.read_text())
    record[field] = value
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError):
        load_split(tmp_path)


def test_matching():
    truth = [{"kind": "Serve", "ms": 1000}]
    guesses = [{"kind": "Serve", "ms": t} for t in (500, 1200)]
    scores = evaluate([(truth, guesses), (truth, [dict(kind="Serve", ms=1800)])])
    assert scores["Serve@500ms"]["tp"] == 1
    assert scores["Serve@1000ms"]["tp"] == 2
    assert scores["Serve@1000ms"]["fp"] == 1
    assert scores["Attack@500ms"]["f1"] is None


def test_fit_and_validate_without_decoding_test(tmp_path):
    manifests(tmp_path)
    for i in range(2):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        f"testsrc2=s=160x90:r={15+i}:d=8", "-c:v", "libx264",
                        str(tmp_path / (str(i)*32 + ".mp4"))], check=True)
    result = run(tmp_path, tmp_path)
    assert result["split"] == "validation"
    assert len(result["model"]["Serve"]) == 27
    for row in result["metrics"].values():
        assert row["tp"] + row["fn"] == 1
