import argparse
import json
import shutil
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
from ml import pipeline
from ml.test_events import manifests


def test_synthetic_pipeline(tmp_path):
    pytest.importorskip("jax")
    args = argparse.Namespace(data=tmp_path/"data", synthetic=True, run=tmp_path/"run",
                              final=False, owner="example", cloud_permission=False)
    pipeline.prepare(args)
    cfg = json.loads(Path("configs/events.json").read_text())
    cfg["epochs"] = 5
    pipeline.accelerator.fit(args.data/"windows.npz", args.run, "cpu", cfg)
    pipeline.score(args)
    assert json.loads((args.run/"validation.json").read_text())["metrics"]["Serve@500ms"]["f1"] > .9
    assert not (args.run/"test.json").exists()
    args.final = True
    pipeline.score(args)
    with pytest.raises(FileExistsError):
        pipeline.score(args)
    args.run = tmp_path/"smoke-check"
    pipeline.bundle(args, cfg)
    assert {p.name for p in (args.run/"dataset").iterdir()} == {"windows.npz", "dataset-metadata.json"}
    code = (args.run/"kernel/train.py").read_text()
    compile(code, "train.py", "exec")
    assert "'tpu'" in code


def test_real_pipeline_and_permissions(tmp_path):
    import subprocess
    manifests(tmp_path)
    args = argparse.Namespace(data=tmp_path/"data", synthetic=False, labels=tmp_path,
                              videos=tmp_path, cloud_permission=False)
    for i in range(3):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        f"testsrc2=s=160x90:r={15+i}:d=8", "-c:v", "libx264",
                        str(tmp_path / (str(i)*32 + ".mp4"))], check=True)
    pipeline.prepare(args)
    with pytest.raises(ValueError, match="permission"):
        pipeline.bundle(args, {})
    shutil.copy(tmp_path/("0"*32+".mp4"), tmp_path/("1"*32+".mp4"))
    with pytest.raises(ValueError, match="Duplicate video"):
        pipeline.prepare(args)
    pytest.importorskip("jax")
    cfg = json.loads(Path("configs/events.json").read_text())
    cfg["epochs"] = 2
    run = tmp_path/"fixture-run"
    pipeline.accelerator.fit(args.data/"windows.npz", run, "cpu", cfg)
    model = pipeline.restore(run/"model.npz")
    video = tmp_path / ("0"*32 + ".mp4")
    predictions = pipeline.spot(model, np.asarray(pipeline.features(video), dtype="float32"))
    assert all(p["state"] == "Pending" and 0 <= p["ms"] < 8000 for p in predictions)
