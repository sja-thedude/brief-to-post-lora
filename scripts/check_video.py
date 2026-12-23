"""Check the finished video: caption changes in the picture against speech in the final audio."""
import json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MP4 = str(ROOT / "site/media/demo.mp4")
tl = json.loads((ROOT / "video/build/timeline.json").read_text())
err = lambda *a: subprocess.run(["ffmpeg", "-hide_banner", "-i", MP4, *a, "-f", "null", "-"], capture_output=True, text=True).stderr
speech = [0.0] + [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err("-vn", "-af", "silencedetect=n=-38dB:d=0.12"))]
# The caption sits in the bottom strip, over the page. Only it changes there at a line start.
cuts = [float(x) for x in re.findall(r"pts_time:([\d.]+)", err("-an", "-vf", "crop=1100:70:410:950,select='gt(scene,0.02)',showinfo"))]
worst, bad = 0, 0
for i, l in enumerate(tl["lines"]):
    a = min((abs(s - l["start"]) for s in speech))
    v = 0 if i == 0 else min((abs(c - (l["start"] - 0.12)) for c in cuts), default=9)
    worst = max(worst, a, v)
    ok = a < 0.15 and v < 0.15
    bad += not ok
    print("ok  " if ok else "FAIL", f'{l["start"]:6.2f}  voice off by {a:.2f}s, caption off by {v:.2f}s')
print(f"largest offset {worst:.2f}s")
sys.exit(bool(bad))
