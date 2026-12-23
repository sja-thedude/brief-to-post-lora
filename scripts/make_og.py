"""Render site/og.png, the 1200x630 social preview, from the saved scores."""
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
r = json.loads((ROOT / "results.json").read_text())
n, b, t = r["test_examples"], r["totals"]["base"]["all_four"], r["totals"]["fine_tuned"]["all_four"]
with sync_playwright() as p:
    br = p.chromium.launch()
    page = br.new_page(viewport={"width": 1200, "height": 630}, color_scheme="light", reduced_motion="reduce")
    page.goto((ROOT / "site/index.html").as_uri())
    page.evaluate("""([n, b, t]) => {
      const art = document.querySelector('.art').outerHTML
      document.body.innerHTML = `<div style="height:630px;padding:64px 70px;display:grid;grid-template-columns:1.25fr .75fr;gap:40px;align-items:center">
        <div><h1 style="font-size:84px">Teaching a model one house style</h1>
        <p style="font-size:29px;line-height:1.4;margin-top:28px;color:var(--soft)">Posts passing all four style checks, out of ${n}:<br><b style="color:var(--ink)">original model ${b}, fine-tuned model ${t}</b></p>
        <p style="font-size:25px;margin-top:28px;color:var(--soft)">A project by Syeda Juveria Afreen</p></div>${art}</div>`
    }""", [n, b, t])
    page.evaluate("document.fonts.ready")
    page.screenshot(path=ROOT / "site/og.png")
    br.close()
