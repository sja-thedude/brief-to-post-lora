"""Film the demo page at 1920x1080, 30 fps, and join it to the narration.

Usage: python video/narrate.py && python video/make.py
"""
import json, os, shutil, subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
BUILD, SITE = HERE / "build", HERE.parent / "site"
FPS = 30


def sh(*a):
    subprocess.run(a, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def main():
    tl = json.loads((BUILD / "timeline.json").read_text())
    frames = BUILD / "frames"
    shutil.rmtree(frames, ignore_errors=True)
    frames.mkdir()
    total = round(tl["duration"] * FPS)
    starts = [0.0] + [l["start"] - 0.12 for l in tl["lines"][1:]]
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1.5, color_scheme="light")
        page.goto((SITE / "index.html").as_uri())
        page.evaluate("document.fonts.ready")
        page.evaluate("(" + (HERE / "film.js").read_text().split("\n", 1)[1].strip() + ")(" + json.dumps(tl) + ")")
        shots, prev = 0, None
        for f in range(total):
            t = f / FPS
            since = t - max(s for s in starts if s <= t + 1e-9)
            path = frames / f"{f:05d}.jpg"
            # The picture only changes just after a line starts, so still frames are linked, not re-shot.
            line = max((l for l, s in zip(tl["lines"], starts) if s <= t + 1e-9), key=lambda l: l["start"])
            settle = 1.75 if line["scene"] == "scores" else 1.0
            if prev is None or since <= settle:
                page.evaluate("t => window.seek(t)", t)
                page.screenshot(path=path, type="jpeg", quality=96)
                prev, shots = path, shots + 1
            else:
                os.link(prev, path)
        # Poster: the comparison without a caption, so nothing hides behind the player controls.
        poster = next(l for l in tl["lines"] if l["scene"] == "compare" and "dim" in l)["start"] - 1
        page.evaluate("t => { window.seek(t); document.getElementById('cap').style.display = 'none' }", poster)
        (SITE / "media").mkdir(exist_ok=True)
        page.screenshot(path=SITE / "media/poster.jpg", type="jpeg", quality=82)
        b.close()
    media = SITE / "media"
    media.mkdir(exist_ok=True)
    sh("ffmpeg", "-y", "-framerate", str(FPS), "-i", str(frames / "%05d.jpg"), "-i", str(BUILD / "narration.wav"),
       "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
       "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
       "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "160k",
       "-movflags", "+faststart", "-shortest", str(media / "demo.mp4"))
    print(f"{total} frames, {shots} captured, {total / FPS:.1f} s, {(media / 'demo.mp4').stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
