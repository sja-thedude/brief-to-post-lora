"""Run the base and fine-tuned models on the 20 test briefs and score both.

Both models get the same system prompt, the same brief and the same settings
(greedy decoding, 220 new tokens at most). The only difference is the adapter.

Usage: python scripts/evaluate.py --adapter adapters/final
"""
import argparse, json, platform, time
from importlib.metadata import version
from pathlib import Path

import mlx.core as mx
from mlx_lm import load, stream_generate
from mlx_lm.sample_utils import make_sampler

from style import CTA_VERBS, HOOK_MAX_WORDS, METRICS, SENTENCE_MAX_WORDS, SYSTEM_PROMPT, score

ROOT = Path(__file__).resolve().parent.parent
MODEL = "mlx-community/Qwen2.5-7B-Instruct-4bit"
MAX_TOKENS = 220


def run(briefs, adapter):
    model, tokenizer = load(MODEL, adapter_path=adapter)
    sampler, out = make_sampler(temp=0.0), []
    for brief in briefs:
        prompt = tokenizer.apply_chat_template(
            [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": brief}],
            add_generation_prompt=True)
        text, start, last = "", time.time(), None
        for last in stream_generate(model, tokenizer, prompt, max_tokens=MAX_TOKENS, sampler=sampler):
            text += last.text
        out.append({"output": text.strip(), "tokens": last.generation_tokens,
                    "finish_reason": last.finish_reason, "seconds": round(time.time() - start, 2),
                    "scores": score(text)})
        print(".", end="", flush=True)
    print()
    del model
    mx.clear_cache()
    return out


def totals(rows):
    t = {m: sum(r["scores"][m] for r in rows) for m in METRICS}
    t["all_four"] = sum(all(r["scores"][m] for m in METRICS) for r in rows)
    t["format_detail"] = {k: sum(r["scores"]["format_detail"][k] for r in rows)
                          for k in rows[0]["scores"]["format_detail"]}
    return t


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--adapter", default="adapters/final")
    a = p.parse_args()
    data = [json.loads(line)["messages"] for line in (ROOT / "data/test.jsonl").read_text().splitlines()]
    briefs = [m[1]["content"] for m in data]
    base = run(briefs, None)
    tuned = run(briefs, str(ROOT / a.adapter))
    results = {
        "model": MODEL,
        "adapter": a.adapter,
        "test_examples": len(briefs),
        "settings": {"temperature": 0.0, "max_tokens": MAX_TOKENS, "system_prompt": SYSTEM_PROMPT},
        "rules": {"hook_max_words": HOOK_MAX_WORDS, "sentence_max_words": SENTENCE_MAX_WORDS,
                  "cta_verbs_accepted": len(CTA_VERBS)},
        "environment": {"chip": "Apple M1 Pro, 16 GB", "macos": platform.mac_ver()[0],
                        "python": platform.python_version(),
                        "mlx": version("mlx"), "mlx_lm": version("mlx-lm")},
        "totals": {"base": totals(base), "fine_tuned": totals(tuned)},
        "examples": [{"id": i + 1, "brief": b, "reference": m[2]["content"], "base": x, "fine_tuned": y}
                     for i, (b, m, x, y) in enumerate(zip(briefs, data, base, tuned))],
    }
    (ROOT / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")
    n = len(briefs)
    for m in METRICS + ["all_four"]:
        print(f"{m:18} base {results['totals']['base'][m]:2}/{n}   "
              f"fine-tuned {results['totals']['fine_tuned'][m]:2}/{n}")


if __name__ == "__main__":
    main()
