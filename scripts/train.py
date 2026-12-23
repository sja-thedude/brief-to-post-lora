"""Run mlx_lm.lora, keep the log, record memory, and stop if the Mac swaps heavily.

Usage: python scripts/train.py --iters 50 --name smoke
"""
import argparse, csv, json, re, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODEL = "mlx-community/Qwen2.5-7B-Instruct-4bit"


def swap_mb():
    out = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True).stdout
    return float(re.search(r"used = ([\d.]+)M", out).group(1))


def swapouts():
    out = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout
    return int(re.search(r"Swapouts:\s+(\d+)", out).group(1))


def free_percent():
    out = subprocess.run(["sysctl", "-n", "kern.memorystatus_level"], capture_output=True, text=True).stdout
    return int(out.strip() or -1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--iters", type=int, default=600)
    p.add_argument("--name", default="run")
    p.add_argument("--save-every", type=int, default=100)
    p.add_argument("--learning-rate", default="1e-5")
    p.add_argument("--max-swap-growth-mb", type=float, default=2048)
    p.add_argument("--max-swapout-mb-per-minute", type=float, default=1024)
    a = p.parse_args()
    adapters, log = ROOT / "adapters" / a.name, ROOT / "logs" / f"{a.name}.log"
    adapters.mkdir(parents=True, exist_ok=True)
    cmd = ["mlx_lm.lora", "--model", MODEL, "--train", "--data", str(ROOT / "data"),
           "--iters", str(a.iters), "--batch-size", "1", "--num-layers", "8", "--grad-checkpoint",
           "--mask-prompt", "--learning-rate", a.learning_rate, "--max-seq-length", "512",
           "--val-batches", "-1", "--steps-per-eval", "100" if a.iters > 100 else "25",
           "--steps-per-report", "10", "--save-every", str(a.save_every),
           "--seed", "7", "--adapter-path", str(adapters)]
    base_swap, base_out, start, stopped = swap_mb(), swapouts(), time.time(), False
    peak, low, stop_reason, window = base_swap, 100, None, []
    with open(log, "w") as lf, open(ROOT / "logs" / f"{a.name}-memory.csv", "w", newline="") as mf:
        w = csv.writer(mf)
        w.writerow(["seconds", "swap_used_mb", "swapouts_since_start", "system_free_percent"])
        proc = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT)
        while proc.poll() is None:
            s, free = swap_mb(), free_percent()
            peak, low = max(peak, s), min(low, free)
            w.writerow([round(time.time() - start, 1), s, swapouts() - base_out, free])
            mf.flush()
            # Two guards: total growth, and sustained swapping within a minute.
            now = time.time()
            window = [(t, n) for t, n in window if now - t <= 60] + [(now, swapouts())]
            recent_mb = (window[-1][1] - window[0][1]) * 16384 / 1048576
            if s - base_swap > a.max_swap_growth_mb:
                stop_reason = f"swap grew by {s - base_swap:.0f} MB"
            elif recent_mb > a.max_swapout_mb_per_minute:
                stop_reason = f"{recent_mb:.0f} MB swapped out within a minute"
            if stop_reason:
                stopped = True
                proc.terminate()
                proc.wait()
                break
            time.sleep(2)
    summary = dict(name=a.name, iters=a.iters, seconds=round(time.time() - start, 1),
                   exit_code=proc.returncode, stopped_for_swap=stopped, stop_reason=stop_reason,
                   swap_before_mb=base_swap, swap_peak_mb=peak, lowest_free_percent=low)
    (ROOT / "logs" / f"{a.name}-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    sys.exit(3 if stopped else proc.returncode)


if __name__ == "__main__":
    main()
