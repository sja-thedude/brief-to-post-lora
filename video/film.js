// Drives the real demo page as a function of time, so every frame lands exactly on the narration.
(timeline) => {
  const css = document.createElement('style')
  css.textContent = `
    *,*::before{animation:none!important;transition:none!important}
    html{scroll-behavior:auto!important;scrollbar-width:none}
    #cap{position:fixed;left:50%;bottom:14px;transform:translateX(-50%);max-width:1130px;width:max-content;z-index:99;
      background:#0f1613;color:#fff;font:600 24px/1.35 Atkinson;padding:10px 22px;border-radius:10px;text-align:center;text-wrap:balance}
    body{padding-bottom:300px}
    #scores details{visibility:hidden}
    .dim{opacity:.22}`
  document.head.append(css)
  const cap = document.createElement('div')
  cap.id = 'cap'
  document.body.append(cap)
  const ease = (x) => (x <= 0 ? 0 : x >= 1 ? 1 : 1 - Math.pow(1 - x, 3))
  const inOut = (x) => (x <= 0 ? 0 : x >= 1 ? 1 : x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2)
  const MOVE = 0.9
  let example = null
  const setExample = (n) => {
    if (n === example) return
    example = n
    const pick = document.getElementById('pick')
    pick.value = n - 1
    pick.dispatchEvent(new Event('change'))
  }
  // Measure the scroll position for each line once, with that line's example loaded.
  let last = 1
  const stops = timeline.lines.map((l) => {
    if (l.example) last = l.example
    setExample(last)
    const el = document.querySelector(l.to)
    const r = el.getBoundingClientRect()
    const room = innerHeight - 100
    const top = r.top + scrollY
    const y = r.height < room ? top - (room - r.height) / 2 : top - (l.offset ?? 20)
    return { y: Math.max(0, Math.round(y)), example: last }
  })
  const meters = [...document.querySelectorAll('.scores .meter i')]
  const firstScore = timeline.lines.findIndex((l) => l.to.startsWith('#scores'))
  window.seek = (t) => {
    let i = timeline.lines.findIndex((l, k) => t < (timeline.lines[k + 1]?.start ?? Infinity) - 0.12)
    const line = timeline.lines[i]
    const from = i ? stops[i - 1].y : stops[0].y
    const since = t - (i ? line.start - 0.12 : 0)
    setExample(stops[i].example)
    scrollTo(0, from + (stops[i].y - from) * inOut(since / MOVE))
    cap.textContent = line.text
    const k = ease(since / 0.4)
    document.querySelectorAll('.dim').forEach((e) => e.classList.remove('dim'))
    document.querySelectorAll('[data-lit]').forEach((e) => { e.style.boxShadow = ''; delete e.dataset.lit })
    if (line.dim) document.querySelectorAll(line.dim).forEach((e) => e.classList.add('dim'))
    if (line.lit) document.querySelectorAll(line.lit).forEach((e) => {
      e.dataset.lit = 1
      e.style.boxShadow = `0 0 0 ${3 * k}px var(--accent)`
    })
    const grow = i < firstScore ? 0 : i > firstScore ? 1 : ease((since - 0.5) / 1.1)
    meters.forEach((m) => { m.style.transform = `scaleX(${grow})` })
    return i
  }
  return stops
}
