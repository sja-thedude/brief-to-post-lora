const $ = (id) => document.getElementById(id)
const data = JSON.parse($('data').textContent)
const root = document.documentElement

// Theme: follow the system until the visitor chooses.
const systemDark = matchMedia('(prefers-color-scheme: dark)')
const isDark = () => (root.dataset.theme ? root.dataset.theme === 'dark' : systemDark.matches)
const labelTheme = () => $('theme').setAttribute('aria-label', isDark() ? 'Switch to light mode' : 'Switch to dark mode')
$('theme').addEventListener('click', () => {
  root.dataset.theme = isDark() ? 'light' : 'dark'
  try { localStorage.setItem('theme', root.dataset.theme) } catch (e) {}
  labelTheme()
})
systemDark.addEventListener('change', labelTheme)
labelTheme()

// Comparison: every example is pre-rendered HTML from the build.
const pick = $('pick')
const show = (i) => {
  const n = data.examples.length
  const k = (i + n) % n
  pick.value = k
  $('stage').innerHTML = data.examples[k]
  $('stage').classList.remove('swap')
  void $('stage').offsetWidth
  $('stage').classList.add('swap')
}
pick.addEventListener('change', () => show(+pick.value))
$('prev').addEventListener('click', () => show(+pick.value - 1))
$('next').addEventListener('click', () => show(+pick.value + 1))
pick.value = data.first

// Score bars grow the first time they are seen.
const table = document.querySelector('.scores')
if ('IntersectionObserver' in window) {
  new IntersectionObserver((entries, o) => entries.forEach((e) => {
    if (e.isIntersecting) { e.target.classList.add('seen'); o.disconnect() }
  }), { threshold: 0.2 }).observe(table)
} else table.classList.add('seen')

// Loss chart: crosshair and tooltip, by pointer or arrow keys.
const plot = document.querySelector('.plot')
const svg = plot.querySelector('svg')
const tip = plot.querySelector('.tip')
const cross = plot.querySelector('.cross')
let at = 0
const point = (i) => {
  at = Math.max(0, Math.min(data.loss.length - 1, i))
  const d = data.loss[at]
  cross.setAttribute('x1', d.x)
  cross.setAttribute('x2', d.x)
  cross.style.opacity = 1
  tip.innerHTML = `Iteration ${d.iter}` + (d.train != null ? `<br>Training ${d.train.toFixed(3)}` : '') + (d.valid != null ? `<br>Validation ${d.valid.toFixed(3)}` : '')
  const x = (d.x / data.chartWidth) * svg.clientWidth
  tip.style.left = Math.min(Math.max(0, x + 12), svg.clientWidth - tip.offsetWidth) + 'px'
  if (x + 12 + tip.offsetWidth > svg.clientWidth) tip.style.left = Math.max(0, x - tip.offsetWidth - 12) + 'px'
  tip.style.opacity = 1
}
const hide = () => { tip.style.opacity = 0; cross.style.opacity = 0 }
svg.addEventListener('pointermove', (e) => {
  const r = svg.getBoundingClientRect()
  const x = ((e.clientX - r.left) / r.width) * data.chartWidth
  let best = 0
  data.loss.forEach((d, i) => { if (Math.abs(d.x - x) < Math.abs(data.loss[best].x - x)) best = i })
  point(best)
})
svg.addEventListener('pointerleave', hide)
svg.addEventListener('focus', () => point(at))
svg.addEventListener('blur', hide)
svg.addEventListener('keydown', (e) => {
  const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key]
  if (step) { e.preventDefault(); point(at + step) }
})
