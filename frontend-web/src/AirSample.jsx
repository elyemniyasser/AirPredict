import { useEffect, useRef } from 'react'

// Un point = 1 µg/m³. La densité visible est donc la concentration elle-même.
export default function AirSample({ value, max, label }) {
  const canvasRef = useRef(null)
  const count = useRef(value)
  const redraw = useRef(null)

  useEffect(() => {
    count.current = Math.round(value)
    redraw.current?.()
  }, [value])

  useEffect(() => {
    const canvas = canvasRef.current
    const ctx = canvas.getContext('2d')
    const still = matchMedia('(prefers-reduced-motion: reduce)').matches
    const dots = Array.from({ length: Math.ceil(max) }, () => ({
      x: Math.random(), y: Math.random(), depth: 0.4 + Math.random() * 0.6,
      phase: Math.random() * 6.28, alpha: 0,
    }))
    let w, h, frame, previous

    function draw(now) {
      const dt = Math.min(now - (previous ?? now), 50) / 1000
      previous = now
      ctx.clearRect(0, 0, w, h)
      ctx.fillStyle = '#0b5fff'
      dots.forEach((d, i) => {
        const target = i < count.current ? 0.35 + d.depth * 0.65 : 0
        d.alpha = still ? target : d.alpha + (target - d.alpha) * Math.min(dt * 4, 1)
        d.x = (d.x + dt * 0.035 * d.depth) % 1
        const y = d.y * h + Math.sin(now / 1600 + d.phase) * 12 * d.depth
        ctx.globalAlpha = d.alpha
        ctx.beginPath()
        ctx.arc(d.x * (w + 16) - 8, y, 1.8 + d.depth * 3.2, 0, 6.29)
        ctx.fill()
      })
      if (!still) frame = requestAnimationFrame(draw)
    }

    function resize() {
      const ratio = window.devicePixelRatio || 1
      w = canvas.clientWidth
      h = canvas.clientHeight
      canvas.width = w * ratio
      canvas.height = h * ratio
      ctx.scale(ratio, ratio)
      if (still) draw(0)
    }
    if (still) redraw.current = () => draw(0)

    const resizer = new ResizeObserver(resize)
    resizer.observe(canvas)
    // Pas de calcul quand le canvas est hors écran.
    const visibility = new IntersectionObserver(([entry]) => {
      cancelAnimationFrame(frame)
      previous = undefined
      if (entry.isIntersecting && !still) frame = requestAnimationFrame(draw)
    })
    visibility.observe(canvas)
    return () => {
      cancelAnimationFrame(frame)
      resizer.disconnect()
      visibility.disconnect()
      redraw.current = null
    }
  }, [max])

  return <canvas ref={canvasRef} role="img" aria-label={label} />
}
