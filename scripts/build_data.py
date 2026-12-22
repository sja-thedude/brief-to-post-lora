"""Build train, valid and test files from data/source and check them hard."""
import json, random, re, sys
from pathlib import Path
from style import SYSTEM_PROMPT, METRICS, score, opens_with_verb

ROOT = Path(__file__).resolve().parent.parent
SEED = 20261223
SPLITS = {"train": 200, "valid": 20, "test": 20}


def load():
    rows = []
    for f in sorted((ROOT / "data/source").glob("part*.txt")):
        for n, line in enumerate(f.read_text().splitlines(), 1):
            if not line.strip():
                continue
            cells = line.split("|")
            if len(cells) != 6:
                sys.exit(f"{f.name}:{n} has {len(cells)} fields, expected 6")
            name, brief, hook, body, cta, tags = (c.strip() for c in cells)
            tag_line = " ".join("#" + t for t in tags.split())
            rows.append(dict(name=name, brief=brief, cta=cta,
                             post="\n\n".join([hook, body, cta, tag_line]), where=f"{f.name}:{n}"))
    return rows


def token_set(s):
    return set(re.findall(r"[a-z0-9]+", s.lower()))


def main():
    rows, problems = load(), []
    for r in rows:
        s = score(r["post"])
        bad = [m for m in METRICS if not s[m]] + [k for k, v in s["format_detail"].items() if not v]
        if not opens_with_verb(r["cta"]):
            bad.append("cta_verb")
        if r["name"].split()[0].lower() not in r["brief"].lower():
            bad.append("name_missing_from_brief")
        if re.search("[\u2013\u2014]", r["brief"] + r["post"]):
            bad.append("dash")
        # Any number in the post should come from the brief.
        nums = set(re.findall(r"\d+", r["post"])) - set(re.findall(r"\d+", r["brief"]))
        if nums:
            bad.append(f"number_not_in_brief:{sorted(nums)}")
        if bad:
            problems.append((r["where"], r["name"], bad))
    for key in ("name", "brief", "post"):
        seen = {}
        for r in rows:
            k = re.sub(r"\W+", " ", r[key].lower()).strip()
            if k in seen:
                problems.append((r["where"], r["name"], [f"duplicate_{key} of {seen[k]}"]))
            seen[k] = r["where"]
    if len(rows) != sum(SPLITS.values()):
        problems.append(("total", len(rows), ["expected 240"]))
    if problems:
        for p in problems:
            print(*p)
        sys.exit(f"{len(problems)} problem(s), nothing written")

    random.Random(SEED).shuffle(rows)
    start, parts = 0, {}
    for split, n in SPLITS.items():
        parts[split] = rows[start:start + n]
        start += n
        with open(ROOT / f"data/{split}.jsonl", "w") as f:
            for r in parts[split]:
                f.write(json.dumps({"messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": r["brief"]},
                    {"role": "assistant", "content": r["post"]}]}, ensure_ascii=False) + "\n")
    # Nearest training brief for each held-out brief, by word overlap.
    train = [(token_set(r["brief"]), r["name"]) for r in parts["train"]]
    for split in ("valid", "test"):
        sims = [max((len(token_set(r["brief"]) & t) / len(token_set(r["brief"]) | t), n, r["name"])
                    for t, n in train) for r in parts[split]]
        top = max(sims)
        print(f"{split}: closest brief to training is {top[2]} vs {top[1]}, word overlap {top[0]:.2f}")
    print("written:", {k: len(v) for k, v in parts.items()})


if __name__ == "__main__":
    main()
