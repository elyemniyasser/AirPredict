import { useEffect } from 'react'
import { BANDS } from './format'
import Logo from './Logo'

const STRIPES = 44
const BLUES = ['#0b5fff', '#0a3fae', '#6ea0ff']
// Ordre pseudo-aléatoire mais fixe : l'intro est identique à chaque lecture.
const stripes = Array.from({ length: STRIPES }, (_, i) => {
  const r = (i * 17) % STRIPES
  return {
    background: r % 3 ? BLUES[r % BLUES.length] : BANDS[(r / 3) % BANDS.length].color,
    '--in': `${1520 + (r / STRIPES) * 270}ms`,
    '--out': `${2250 + (((i * 29) % STRIPES) / STRIPES) * 550}ms`,
    transformOrigin: `${r % 2 ? 'left' : 'right'} ${r % 4 < 2 ? 'top' : 'bottom'}`,
  }
})

// Le « A » se dessine, la caméra plonge dedans, il éclate en bandes qui s'ouvrent sur l'application.
export default function Intro({ onCovered, onDone }) {
  useEffect(() => {
    const covered = setTimeout(onCovered, 2150)
    const done = setTimeout(onDone, 3400)
    const onKey = (e) => e.key === 'Escape' && onDone()
    window.addEventListener('keydown', onKey)
    return () => {
      clearTimeout(covered)
      clearTimeout(done)
      window.removeEventListener('keydown', onKey)
    }
  }, [onCovered, onDone])

  return (
    <div className="intro">
      <div className="intro-stage" aria-hidden="true">
        <Logo className="intro-mark" />
        <p className="intro-name">AirPredict</p>
      </div>
      <div className="intro-stripes" aria-hidden="true">
        {stripes.map((style, i) => <span key={i} style={style} />)}
      </div>
      <button className="button intro-skip" onClick={onDone}>Passer l’intro</button>
    </div>
  )
}
