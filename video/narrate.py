"""Narrate video/script.json with Kokoro and write the timeline the film is cut to.

Voice af_heart, lang_code "a", 24 kHz. Each caption is spoken separately, so its
start and end times are measured from the audio rather than estimated.
"""
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro import KPipeline

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"
SR, LEAD, GAP, SCENE_GAP, TAIL = 24000, 0.5, 0.28, 0.75, 1.6


def trim(x, level=0.008, pad=0.05):
    loud = np.flatnonzero(np.abs(x) > level)
    return x[max(0, loud[0] - int(pad * SR)): loud[-1] + int(pad * SR)]


def main():
    BUILD.mkdir(exist_ok=True)
    scenes = json.loads((HERE / "script.json").read_text())["scenes"]
    voice = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
    audio, t, lines = [np.zeros(int(LEAD * SR), np.float32)], LEAD, []
    for s, scene in enumerate(scenes):
        for i, text in enumerate(scene["lines"]):
            shot = dict(scene["shots"][i])
            say = shot.pop("say", text)
            wav = trim(np.concatenate([r.audio.numpy() for r in voice(say, voice="af_heart", speed=1.0)]))
            gap = SCENE_GAP if i == len(scene["lines"]) - 1 else GAP
            if s == len(scenes) - 1 and i == len(scene["lines"]) - 1:
                gap = TAIL
            n = len(wav) + int(gap * SR)
            lines.append(dict(scene=scene["id"], text=text, start=round(t, 3), end=round(t + len(wav) / SR, 3), **shot))
            audio += [wav.astype(np.float32), np.zeros(n - len(wav), np.float32)]
            t += n / SR
    full = np.concatenate(audio)
    full *= 0.89 / np.abs(full).max()
    sf.write(BUILD / "narration.wav", full, SR)
    (BUILD / "timeline.json").write_text(json.dumps(dict(duration=len(full) / SR, lines=lines), indent=2))
    for l in lines:
        print(f'{l["start"]:6.2f} {l["end"]:6.2f}  {l["scene"]:9} {l["text"]}')
    print(f"total {len(full) / SR:.2f} s")


if __name__ == "__main__":
    main()
