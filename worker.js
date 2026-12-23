// Serves the demo video with byte ranges, which Safari and iOS need to play and seek.
// Every other request is answered directly by static assets.
export default {
  async fetch(request, env) {
    const res = await env.ASSETS.fetch(request)
    const headers = new Headers(res.headers)
    headers.set('accept-ranges', 'bytes')
    const match = /^bytes=(\d*)-(\d*)$/.exec(request.headers.get('range') ?? '')
    if (res.status !== 200 || !match || (!match[1] && !match[2])) return new Response(res.body, { status: res.status, headers })

    const file = await res.arrayBuffer()
    const size = file.byteLength
    const start = match[1] ? Number(match[1]) : Math.max(0, size - Number(match[2]))
    const end = match[1] && match[2] ? Math.min(Number(match[2]), size - 1) : size - 1
    if (start >= size || start > end) return new Response(null, { status: 416, headers: { 'content-range': `bytes */${size}` } })
    headers.set('content-range', `bytes ${start}-${end}/${size}`)
    headers.set('content-length', String(end - start + 1))
    return new Response(file.slice(start, end + 1), { status: 206, headers })
  },
}
