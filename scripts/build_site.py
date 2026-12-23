"""Build the static demo page from results.json, the training log and the video script.

Every number and every model output on the page comes from those files.
Usage: python scripts/build_site.py
"""
import html, json, re, shutil
from pathlib import Path

from style import METRICS, blocks_of

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
SITE_URL = "https://brief-to-post.sjapathway.workers.dev"
LABELS = {"format_followed": "Format followed", "three_hashtags": "Exactly 3 hashtags",
          "call_to_action": "Call to action", "no_em_dashes": "No em dashes"}
DETAIL = {"four_parts": "Not in four parts separated by blank lines",
          "hook_one_short_line": "Hook is not one line of 12 words or fewer",
          "body_2_to_3_short_sentences": "Body is not 2 to 3 sentences of 25 words or fewer",
          "cta_is_one_sentence": "Call to action is not a single sentence",
          "hashtags_alone_on_last_line": "Hashtags are not alone on the last line"}
DETAIL_ROW = {"four_parts": "Four separate parts", "hook_one_short_line": "Short, one-line hook",
              "body_2_to_3_short_sentences": "2 to 3 short body sentences",
              "cta_is_one_sentence": "One-sentence call to action",
              "hashtags_alone_on_last_line": "Hashtags on their own line"}
YES = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 12.5l3.5 3.5L17 9"/></svg>'
NO = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 8l8 8M16 8l-8 8"/></svg>'
esc = html.escape


def read_log(path):
    """Return {iteration: {"train": x, "valid": y}} from an mlx_lm.lora log."""
    text = re.sub(r"\x1b\[[0-9;]*m", "", path.read_text()).replace("\r", "\n")
    points = {}
    for line in text.splitlines():
        if m := re.match(r"\s*(\d+)\s+val\s+([\d.]+)", line):
            points.setdefault(int(m[1]), {})["valid"] = float(m[2])
        elif m := re.match(r"\s*(\d+)\s+([\d.]+)\s*[^\d\s.]?\s+\d+\s+[\d.]+k?", line):
            points.setdefault(int(m[1]), {})["train"] = float(m[2])
    return dict(sorted(points.items()))


def post_html(text, scores):
    if scores["format_detail"]["four_parts"]:
        rows = zip(("Hook", "Body", "Action", "Hashtags"), blocks_of(text))
        return "".join(f'<div class="part"><b>{k}</b><span>{esc(v)}</span></div>' for k, v in rows)
    return f'<div class="raw">{esc(text)}</div>'


def checks_html(scores):
    items = []
    for m in METRICS:
        ok, why = scores[m], ""
        if m == "format_followed" and not ok:
            four = scores["format_detail"]["four_parts"]
            # Without four parts the other format checks cannot be located, so only that is reported.
            fails = [DETAIL[k] for k, v in scores["format_detail"].items() if not v] if four else [DETAIL["four_parts"]]
            why = "<small>" + "<br>".join(fails) + "</small>"
        items.append(f'<li class="{"yes" if ok else "no"}">{YES if ok else NO}'
                     f'<span><span class="sr">{"Passed" if ok else "Failed"}: </span>{LABELS[m]}{why}</span></li>')
    return f'<ul class="checks">{"".join(items)}</ul>'


def example_html(e):
    def card(key, cls, title, sub):
        r = e[key]
        return (f'<article class="out {cls}"><header><h3>{title}</h3><span>{sub}</span></header>'
                f'<div class="post">{post_html(r["output"], r["scores"])}</div>{checks_html(r["scores"])}</article>')
    return (f'<div class="brief"><h3>Brief {e["id"]} of 20</h3><p>{esc(e["brief"])}</p></div><div class="pair">'
            + card("base", "base", "Original model", "Saved result")
            + card("fine_tuned", "tuned", "Fine-tuned model", "Saved result") + "</div>")


def short_name(brief):
    """The business name: the first run of capitalised words in the brief."""
    s = re.sub(r"^(Business|Charity|Community group|post for|New flavour launch):?\s*", "", brief, flags=re.I)
    m = re.match(r"(?:(?:[A-Z][\w']*|&|for(?= [A-Z]))\s*)+", s)
    return m[0].strip() if m else s[:38]


def score_tables(r):
    n, b, t = r["test_examples"], r["totals"]["base"], r["totals"]["fine_tuned"]
    diff = lambda x: f"+{x}" if x > 0 else ("0" if x == 0 else f"\u2212{-x}")
    cell = lambda v, cls: (f'<td class="{cls}"><span class="val">{v}<small> / {n}</small></span>'
                           f'<span class="meter" aria-hidden="true"><i style="--w:{100 * v / n:g}%"></i></span></td>')
    row = lambda name, k: f'<tr><th scope="row">{name}</th>{cell(b[k], "b")}{cell(t[k], "t")}<td>{diff(t[k] - b[k])}</td></tr>'
    head = ('<thead><tr><th scope="col">Check</th><th scope="col">Original</th>'
            '<th scope="col">Fine-tuned</th><th scope="col">Change</th></tr></thead>')
    main = (f'<table class="scores"><caption class="sr">Test briefs passed, out of {n}</caption>{head}<tbody>'
            + "".join(row(LABELS[m], m) for m in METRICS)
            + f'</tbody><tfoot>{row("All four together", "all_four")}</tfoot></table>')
    fmt = (f'<table><caption class="sr">Format rule by part, out of {n}</caption>{head}<tbody>'
           + "".join(f'<tr><th scope="row">{DETAIL_ROW[k]}</th><td>{b["format_detail"][k]} / {n}</td>'
                     f'<td>{t["format_detail"][k]} / {n}</td><td>{diff(t["format_detail"][k] - b["format_detail"][k])}</td></tr>'
                     for k in DETAIL_ROW) + "</tbody></table>"
           + '<p class="note">A post that is not in four parts fails every row, because its parts cannot be told apart.</p>')
    return main, fmt


def dots():
    out, cols, gap = [], 20, 20
    for i in range(240):
        cls = "tr" if i < 200 else "va" if i < 220 else "te"
        out.append(f'<circle class="{cls}" cx="{10 + (i % cols) * gap}" cy="{10 + (i // cols) * gap}" r="{5.5 if cls == "va" else 6.5}"/>')
    key = lambda cls, label: f'<li><svg class="dots" viewBox="0 0 14 14" aria-hidden="true"><circle class="{cls}" cx="7" cy="7" r="5.5"/></svg>{label}</li>'
    return (f'<svg class="dots" viewBox="0 0 {cols * gap} 240" role="img" aria-label="240 dots: 200 training, 20 validation, 20 test">{"".join(out)}</svg>'
            f'<ul class="key">{key("tr", "200 to train on")}{key("va", "20 to check progress during training")}{key("te", "20 kept aside for the final test")}</ul>')


def loss_chart(points, chosen):
    w, h, l, r, t, b = 520, 300, 40, 14, 12, 34
    last, top = max(points), max(v for p in points.values() for v in p.values())
    ymax = int(top) + 1
    x = lambda i: round(l + (w - l - r) * i / last, 1)
    y = lambda v: round(t + (h - t - b) * (1 - v / ymax), 1)
    s = "".join(f'<line class="grid" x1="{l}" x2="{w - r}" y1="{y(k)}" y2="{y(k)}"/><text class="tick" x="{l - 10}" y="{y(k) + 4}" text-anchor="end">{k}</text>'
                for k in range(ymax + 1))
    step = 100 if last > 100 else 10
    s += "".join(f'<text class="tick" x="{x(k)}" y="{h - 10}" text-anchor="{"end" if k == last else "middle"}">{k}</text>' for k in range(0, last + 1, step))
    s += (f'<line class="kept" x1="{x(chosen)}" x2="{x(chosen)}" y1="{t}" y2="{h - b}"/>'
          f'<text class="lab" x="{x(chosen) + 8}" y="{t + 16}">Checkpoint kept: {chosen}</text>')
    for key, cls in (("train", "train"), ("valid", "valid")):
        pts = [(x(i), y(p[key])) for i, p in points.items() if key in p]
        s += f'<polyline class="ln {cls}" points="{" ".join(f"{a},{c}" for a, c in pts)}"/>'
        if key == "valid":
            s += "".join(f'<circle class="pt valid" cx="{a}" cy="{c}" r="5"/>' for a, c in pts)
    s += f'<line class="cross" y1="{t}" y2="{h - b}" x1="{l}" x2="{l}"/>'
    svg = (f'<div class="plot"><svg viewBox="0 0 {w} {h}" tabindex="0" role="img" aria-label="Line chart of training and validation loss '
           f'over {last} iterations. Use the left and right arrow keys to read values.">{s}</svg><div class="tip" aria-hidden="true"></div></div>'
           '<ul class="legend"><li><i class="v"></i>Validation, unseen examples</li><li><i></i>Training</li></ul>')
    rows = "".join(f'<tr><th scope="row">{i}</th><td>{p["valid"]:.3f}</td><td>{p.get("train", float("nan")):.3f}</td></tr>'.replace("nan", "not logged")
                   for i, p in points.items() if "valid" in p)
    table = ('<table><thead><tr><th scope="col">Iteration</th><th scope="col">Validation</th><th scope="col">Training</th></tr></thead>'
             f"<tbody>{rows}</tbody></table>")
    return svg, table, [dict(iter=i, x=x(i), train=p.get("train"), valid=p.get("valid")) for i, p in points.items()], w


def main():
    r = json.loads((ROOT / "results.json").read_text())
    copy = json.loads((ROOT / "web/copy.json").read_text())
    points = read_log(ROOT / "logs/run600.log")
    first = copy["first_example"] - 1
    examples = [example_html(e) for e in r["examples"]]
    scores, fmt = score_tables(r)
    chart, loss_table, loss, width = loss_chart(points, copy["chosen_iteration"])
    b, t, n = r["totals"]["base"], r["totals"]["fine_tuned"], r["test_examples"]
    run = json.loads((ROOT / "logs/run600-summary.json").read_text())
    facts = dict(n=n, chosen=copy["chosen_iteration"], tuned_miss=n - t["format_followed"], pauses=len(run["segments"]) - 1, base_all=b["all_four"], tuned_all=t["all_four"], base_format=b["format_followed"],
                 tuned_format=t["format_followed"], val_first=f'{points[1]["valid"]:.2f}',
                 iters=max(points))
    transcript = ""
    if (ROOT / "video/script.json").exists():
        transcript = '<div class="transcript">' + "".join(
            f'<p>{esc(" ".join(s["lines"]))}</p>' for s in json.loads((ROOT / "video/script.json").read_text())["scenes"]) + "</div>"
    fill = {
        "SITE_URL": SITE_URL, "VIDEO_LENGTH": copy["video_length"],
        "OPTIONS": "".join(f'<option value="{i}"{" selected" if i == first else ""}>{e["id"]}. {esc(short_name(e["brief"]))}</option>'
                           for i, e in enumerate(r["examples"])),
        "FIRST_EXAMPLE": examples[first], "SCORE_SENTENCE": copy["score_sentence"].format(**facts),
        "TRAIN_SENTENCE": copy["train_sentence"].format(**facts), "SCORE_TABLE": scores, "FORMAT_TABLE": fmt,
        "DOTS": dots(), "LOSS_CHART": chart, "LOSS_TABLE": loss_table, "TRANSCRIPT": transcript,
        "LIMITS": "\n    ".join(f"<li><strong>{esc(a)}</strong>{esc(c.format(**facts))}</li>" for a, c in copy["limits"]),
        "DATA": json.dumps(dict(examples=examples, first=first, loss=loss, chartWidth=width), ensure_ascii=False).replace("<", "\\u003c"),
    }
    page = (ROOT / "web/template.html").read_text()
    page = re.sub(r"\{\{(\w+)\}\}", lambda m: fill[m[1]], page)
    SITE.mkdir(exist_ok=True)
    (SITE / "index.html").write_text(page)
    for f in ("style.css", "app.js", "favicon.svg", "_headers"):
        shutil.copy(ROOT / "web" / f, SITE / f)
    shutil.copy(ROOT / "results.json", SITE / "results.json")
    print("built", SITE / "index.html", f"{len(page) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
