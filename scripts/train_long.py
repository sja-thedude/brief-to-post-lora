"""Run the long training job on a Mac that is also doing other work.

Trains with the same settings as train.py, but in segments. It saves every 25
iterations, stops at once if another large job appears or the Mac starts to swap,
waits for memory to be quiet, then resumes from the last saved adapter.

Resuming restores the adapter weights only. The Adam state starts fresh and each
segment shuffles the data with a new seed. The segments are listed in the summary.
"""
import argparse, csv, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

from train import MODEL, ROOT, free_percent, swap_mb, swapouts

SAVE, BIG_KB = 25, 1_200_000


def other_big_job(own_pid=None):
    out = subprocess.run(["ps", "-axo", "pid=,rss=,comm="], capture_output=True, text=True).stdout
    for line in out.splitlines():
        pid, rss, name = line.split(None, 2)
        if int(rss) > BIG_KB and int(pid) not in (own_pid, os.getpid()):
            return f"{Path(name).name} using {int(rss) / 1048576:.1f} GB"


def wait_until_quiet(deadline):
    quiet = 0
    while quiet < 4:
        if time.time() > deadline:
            return False
        quiet = quiet + 1 if not other_big_job() and free_percent() >= 55 else 0
        time.sleep(4)
    return True


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--iters", type=int, default=600)
    p.add_argument("--name", default="run600")
    p.add_argument("--max-hours", type=float, default=3)
    a = p.parse_args()
    out, logs = ROOT / "adapters" / a.name, ROOT / "logs"
    state_file, log = logs / f"{a.name}-summary.json", logs / f"{a.name}.log"
    state = (json.loads(state_file.read_text()) if state_file.exists()
             else dict(name=a.name, iters=a.iters, done=0, seconds=0, segments=[]))
    out.mkdir(parents=True, exist_ok=True)
    deadline = time.time() + a.max_hours * 3600
    mem = open(logs / f"{a.name}-memory.csv", "a", newline="")
    w = csv.writer(mem)
    while state["done"] < a.iters:
        if not wait_until_quiet(deadline):
            sys.exit("Memory was never quiet long enough. Progress is saved.")
        start, k = state["done"], len(state["segments"])
        seg = out / f"segment{k + 1}"
        cmd = ["mlx_lm.lora", "--model", MODEL, "--train", "--data", str(ROOT / "data"),
               "--iters", str(a.iters - start), "--batch-size", "1", "--num-layers", "8", "--grad-checkpoint",
               "--mask-prompt", "--learning-rate", "1e-5", "--max-seq-length", "512", "--val-batches", "-1",
               "--steps-per-eval", "100", "--steps-per-report", "10", "--save-every", str(SAVE),
               "--seed", str(7 + k), "--adapter-path", str(seg)]
        if start:
            cmd += ["--resume-adapter-file", str(out / f"{start:07d}_adapters.safetensors")]
        t0, swap0, reason, window = time.time(), swap_mb(), None, []
        seg_log = logs / f"{a.name}-segment{k + 1}.log"
        with open(seg_log, "w") as lf:
            proc = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT)
            while proc.poll() is None:
                now, s = time.time(), swap_mb()
                window = [x for x in window if now - x[0] <= 60] + [(now, swapouts())]
                recent = (window[-1][1] - window[0][1]) * 16384 / 1048576
                w.writerow([k + 1, round(now - t0, 1), s, round(recent), free_percent()])
                mem.flush()
                if s - swap0 > 2048 or recent > 1024:
                    reason = f"heavy swapping, {recent:.0f} MB in a minute"
                elif big := other_big_job(proc.pid):
                    reason = f"made room for {big}"
                if reason:
                    proc.terminate()
                    proc.wait()
                    break
                time.sleep(2)
        if not reason and proc.returncode:
            sys.exit(f"Training failed, see {seg_log}")
        saved = sorted(int(f.name[:7]) for f in seg.glob("0*_adapters.safetensors"))
        end = start + (saved[-1] if saved else 0)
        for n in saved:
            shutil.copy(seg / f"{n:07d}_adapters.safetensors", out / f"{start + n:07d}_adapters.safetensors")
        # Append only the iterations that were kept, renumbered to the whole run.
        text = re.sub(r"\x1b\[[0-9;]*m", "", seg_log.read_text()).replace("\r", "\n")
        with open(log, "a") as f:
            for line in text.splitlines():
                m = re.match(r"\s*(\d+)(\s+(?:val\s+)?[\d.]+.*)", line)
                if m and int(m[1]) <= end - start:
                    f.write(f"{start + int(m[1]):6}{m[2]}\n")
        if end > start:
            state["segments"].append(dict(start=start, end=end, seed=7 + k, stopped=reason,
                                          seconds=round(time.time() - t0, 1)))
            state["done"] = end
        else:
            state["restarts_without_progress"] = state.get("restarts_without_progress", 0) + 1
        state["seconds"] = round(sum(x["seconds"] for x in state["segments"]), 1)
        state_file.write_text(json.dumps(state, indent=2) + "\n")
        print(f"iteration {end} of {a.iters}", reason or "finished", flush=True)


if __name__ == "__main__":
    main()
