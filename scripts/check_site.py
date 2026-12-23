"""Browser checks for the built page. Run: python scripts/check_site.py [url]

Checks every example against results.json, both themes, phone width, tap targets,
keyboard use, contrast and broken files. Uses a local server unless a URL is given.
"""
import functools, http.server, json, sys, threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "logs/screens"
CONTRAST = """() => {
  const rgb = (c) => { const x = document.createElement('canvas').getContext('2d'); x.fillStyle = c; x.fillRect(0,0,1,1); return [...x.getImageData(0,0,1,1).data] }
  const lum = (c) => { const f = c.slice(0,3).map(v => { v/=255; return v<=.03928 ? v/12.92 : ((v+.055)/1.055)**2.4 }); return .2126*f[0]+.7152*f[1]+.0722*f[2] }
  const bad = []
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
  while (walk.nextNode()) {
    const n = walk.currentNode, e = n.parentElement
    if (!n.data.trim() || !e.checkVisibility() || e.closest('script,.sr,.tip,.skip,svg,noscript,video')) continue
    let b = e, bg = [0,0,0,0]
    while (b && bg[3] < 255) { bg = rgb(getComputedStyle(b).backgroundColor); b = b.parentElement }
    const s = getComputedStyle(e), a = lum(rgb(s.color)), c = lum(bg)
    const ratio = (Math.max(a,c)+.05)/(Math.min(a,c)+.05)
    const px = parseFloat(s.fontSize), large = px >= 24 || (px >= 18.66 && +s.fontWeight >= 700)
    if (ratio < (large ? 3 : 4.5)) bad.push(n.data.trim().slice(0,40) + ' ' + ratio.toFixed(2))
  }
  return bad
}"""
TARGETS = """() => [...document.querySelectorAll('a,button,select,summary')].filter(e => e.checkVisibility() && !e.closest('.skip'))
  .map(e => [e.textContent.trim().slice(0,30) || e.getAttribute('aria-label'), e.getBoundingClientRect()])
  .filter(([, r]) => r.height < 44 || r.width < 44).map(([t, r]) => `${t} ${Math.round(r.width)}x${Math.round(r.height)}`)"""


def main():
    results = json.loads((ROOT / "results.json").read_text())
    url = sys.argv[1] if len(sys.argv) > 1 else None
    if not url:
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a): pass
        class Server(http.server.ThreadingHTTPServer):
            def handle_error(self, *a): pass  # the browser drops video requests when a page closes
        srv = Server(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT / "site")))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{srv.server_port}/"
    SHOTS.mkdir(parents=True, exist_ok=True)
    fails = []
    def check(name, ok, info=""):
        print("ok  " if ok else "FAIL", name, info if not ok else "")
        if not ok: fails.append(name)

    with sync_playwright() as p:
        b = p.chromium.launch()
        for theme in ("light", "dark"):
            for w, h in ((390, 844), (768, 1024), (1440, 900)):
                tag = f"{theme} {w}px"
                page = b.new_page(viewport={"width": w, "height": h}, color_scheme=theme, reduced_motion="reduce")
                errors, missing = [], []
                page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("response", lambda r: missing.append(r.url) if r.status >= 400 else None)
                page.goto(url, wait_until="load")
                page.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
                page.evaluate("document.fonts.ready")
                check(f"{tag}: no errors or missing files", not errors and not missing, errors + missing)
                over = page.evaluate("document.documentElement.scrollWidth - innerWidth")
                check(f"{tag}: no sideways scroll", over <= 0, over)
                bad = page.evaluate(CONTRAST)
                check(f"{tag}: text contrast", not bad, bad[:6])
                if w == 390:
                    small = page.evaluate(TARGETS)
                    check(f"{tag}: tap targets", not small, small)
                page.screenshot(path=SHOTS / f"{theme}-{w}.png", full_page=True)
                page.close()

        page = b.new_page(viewport={"width": 1280, "height": 800}, color_scheme="light")
        page.goto(url)
        wrong = []
        for i, e in enumerate(results["examples"]):
            page.select_option("#pick", str(i))
            squash = lambda s: "".join(s.split())
            if page.inner_text(".brief p") != e["brief"]: wrong.append((i, "brief"))
            for cls, key in (("base", "base"), ("tuned", "fine_tuned")):
                got = page.locator(f".out.{cls} .part span, .out.{cls} .raw").all_text_contents()
                if squash("".join(got)) != squash(e[key]["output"]): wrong.append((i, key))
                passed = page.locator(f".out.{cls} .checks li.yes").count()
                if passed != sum(e[key]["scores"][m] for m in ("format_followed", "three_hashtags", "call_to_action", "no_em_dashes")):
                    wrong.append((i, key, "checks"))
        check("all 20 examples match results.json", not wrong, wrong)
        table = [t.split("/")[0].strip() for t in page.locator(".scores .val").all_text_contents()]
        want = [str(results["totals"][m][k]) for k in ("format_followed", "three_hashtags", "call_to_action", "no_em_dashes", "all_four")
                for m in ("base", "fine_tuned")]
        check("score table matches results.json", table == want, (table, want))
        page.select_option("#pick", "19"); page.click("#next")
        check("next wraps from 20 to 1", page.input_value("#pick") == "0")
        page.click("#prev")
        check("previous wraps from 1 to 20", page.input_value("#pick") == "19")
        page.click("#theme"); page.reload()
        check("theme choice is remembered", page.evaluate("document.documentElement.dataset.theme") == "dark")
        page.keyboard.press("Tab")
        check("skip link is first and visible", page.evaluate("document.activeElement.className") == "skip")
        page.focus(".plot svg"); page.keyboard.press("ArrowRight")
        check("chart reads values from the keyboard", "Iteration" in page.inner_text(".tip"))
        check("one h1, page language set", page.locator("h1").count() == 1 and page.get_attribute("html", "lang") == "en")
        meta = page.evaluate("""new Promise(r => { const v = document.querySelector('video'); v.preload = 'auto'; v.load();
          v.onloadeddata = () => r([v.videoWidth, v.videoHeight, v.duration]); v.onerror = () => r(null); setTimeout(() => r(null), 15000) })""")
        check("video loads at 1080p, 60 to 90 s", bool(meta) and meta[:2] == [1920, 1080] and 60 <= meta[2] <= 90, meta)
        nojs = b.new_context(java_script_enabled=False).new_page()
        nojs.goto(url)
        check("works without JavaScript", nojs.locator(".scores .val").count() == 10 and nojs.locator(".out").count() == 2)
        b.close()
    print(f"\n{len(fails)} failed" if fails else "\nall passed")
    sys.exit(bool(fails))


if __name__ == "__main__":
    main()
