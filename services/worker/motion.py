"""Fixed-camera motion candidates, sampled at four frames per second."""
import subprocess


def intervals(scores, duration):
    start = last = None
    hits = 0
    for frame, score in enumerate([*scores, 0, 0, 0, 0]):
        if score >= 2:
            if start is None:
                start = frame
            last = frame
            hits += 1
        elif start is not None and frame - last >= 4:
            left = max(0, (start - 1) * 250)
            right = min(duration, (last + 2) * 250)
            if hits >= 6 and right > left:
                yield left, right
            start = None
            hits = 0


def scan(path, duration):
    result = subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file",
        "-threads", "2", "-f", "mov", "-i", str(path), "-an", "-sn",
        "-vf", "fps=4,scale=96:54,signalstats,metadata=print:key=lavfi.signalstats.YDIF:file=-",
        "-f", "null", "-"
    ], timeout=90, capture_output=True, check=True, text=True)
    values = [float(row.split("=")[1]) for row in result.stdout.splitlines()
              if row.startswith("lavfi.signalstats.YDIF=")]
    return list(intervals(values, duration))
