import { useEffect, useState } from 'react'
import { PROFILES } from './advice'
import AdviceSection from './AdviceSection'
import AirSample from './AirSample'
import SmsAlert from './SmsAlert'
import HistoryChart from './HistoryChart'
import {
  BANDS, bandOf, changeText, formatDateTime, formatHour, formatNumber, scalePosition, toMs,
} from './format'

function CountUp({ value, digits }) {
  const [shown, setShown] = useState(0)
  useEffect(() => {
    const duration = matchMedia('(prefers-reduced-motion: reduce)').matches ? 1 : 1400
    let frame, start
    const step = (now) => {
      start ??= now
      const p = Math.min((now - start) / duration, 1)
      setShown(value * (1 - (1 - p) ** 4))
      if (p < 1) frame = requestAnimationFrame(step)
    }
    frame = requestAnimationFrame(step)
    return () => cancelAnimationFrame(frame)
  }, [value])
  return (
    <>
      <span aria-hidden="true">{formatNumber(shown, digits)}</span>
      <span className="sr-only">{formatNumber(value, digits)}</span>
    </>
  )
}

function Forecast({ forecast }) {
  const [view, setView] = useState('prevu')
  const { predicted_value: predicted, last_observed_value: observed, unit } = forecast
  const shown = view === 'prevu' ? predicted : observed

  return (
    <section id="prevision" className="hero">
      <div className="hero-text">
        <h1>Demain, l’air sera <span className="verdict">{forecast.air_quality.toLowerCase()}<i style={{ background: bandOf(predicted).color }} /></span></h1>
        <p className="amount"><CountUp value={predicted} digits={2} /> <small>{unit} de dioxyde d’azote (NO₂)</small></p>
        <p className="source">Données historiques (Italie, 2004-2005), pas de temps réel</p>
        <dl className="facts">
          <div>
            <dt>Prévision pour le</dt>
            <dd>{formatDateTime(toMs(forecast.forecast_timestamp))}</dd>
          </div>
          <div>
            <dt>Dernière mesure</dt>
            <dd>Air {bandOf(observed).label.toLowerCase()}, le {formatDateTime(toMs(forecast.last_observation_timestamp))}</dd>
          </div>
          <div>
            <dt>D’ici demain</dt>
            <dd>{changeText(observed, predicted)}</dd>
          </div>
        </dl>
      </div>

      <figure className="sample">
        <AirSample
          value={shown} max={Math.max(predicted, observed)}
          label={`${Math.round(shown)} points en suspension, un par microgramme de NO2 par mètre cube`}
        />
        <figcaption>
          <span>
            <strong aria-live="polite">{view === 'prevu' ? 'Demain' : 'Mesuré'} : {formatNumber(shown)} {unit}</strong>
            Plus il y a de points, plus l’air est pollué
          </span>
          <span className="segmented" role="group" aria-label="Concentration représentée">
            <button aria-pressed={view === 'mesure'} onClick={() => setView('mesure')}>Mesuré</button>
            <button aria-pressed={view === 'prevu'} onClick={() => setView('prevu')}>Demain</button>
          </span>
        </figcaption>
      </figure>

      <div className="scale">
        <div className="scale-track">
          <span className="scale-marker" style={{ '--x': `${scalePosition(predicted)}%` }} />
          {BANDS.map((b) => <i key={b.label} style={{ background: b.color }} />)}
        </div>
        <ol>
          {BANDS.map((b) => (
            <li key={b.label} className={b.label === forecast.air_quality ? 'current' : undefined}>
              {b.label}
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}

function Bars({ items, unit, label }) {
  const max = Math.max(...items.map((m) => m.value), 1)
  return (
    <ol className="bars" tabIndex={0} aria-label={`${label}, en ${unit}`}>
      {items.map((m, i) => (
        <li key={m.timestamp}>
          <span className="bar-value">{formatNumber(m.value)}</span>
          <i style={{ '--h': m.value / max, '--i': i, background: bandOf(m.value).color }} />
          <span className="bar-hour">{formatHour(toMs(m.timestamp))}</span>
        </li>
      ))}
    </ol>
  )
}

function Measurements({ measurements, unit }) {
  const inputs = measurements.slice(-24)
  const worst = inputs.reduce((a, b) => (b.value > a.value ? b : a))
  const best = inputs.reduce((a, b) => (b.value < a.value ? b : a))
  return (
    <section id="mesures" className="section reveal">
      <div className="section-head">
        <h2>Les dernières 24 heures</h2>
        <p>Air le moins pollué à {formatHour(toMs(best.timestamp))}, le plus pollué à {formatHour(toMs(worst.timestamp))}. Les couleurs sont celles de l’échelle de qualité de l’air.</p>
      </div>
      <Bars items={inputs} unit={unit} label="Pollution heure par heure" />
    </section>
  )
}

function AboutNo2() {
  return (
    <section id="no2" className="section reveal">
      <div className="section-head"><h2>Le NO₂, c’est quoi ?</h2></div>
      <dl className="explain">
        <div>
          <dt>Un gaz irritant</dt>
          <dd>Le dioxyde d’azote se forme quand on brûle du carburant, du gaz ou du charbon.</dd>
        </div>
        <div>
          <dt>Surtout le trafic</dt>
          <dd>En ville, il vient en grande partie des voitures et des camions. Il monte souvent aux heures de pointe.</dd>
        </div>
        <div>
          <dt>Un effet sur les poumons</dt>
          <dd>Il irrite les bronches et peut aggraver l’asthme. Les enfants y sont plus sensibles.</dd>
        </div>
      </dl>
    </section>
  )
}

export default function Dashboard({ data }) {
  const { history, forecast } = data
  const [profile, setProfile] = useState(
    () => PROFILES.find((p) => p.id === localStorage.getItem('profile')) ?? PROFILES[0],
  )
  const chooseProfile = (p) => {
    localStorage.setItem('profile', p.id)
    setProfile(p)
  }
  return (
    <>
      <Forecast forecast={forecast} />
      <AdviceSection airQuality={forecast.air_quality} profile={profile} onChoose={chooseProfile} />
      <SmsAlert profile={profile} />
      <HistoryChart measurements={history.measurements} forecast={forecast} />
      <Measurements measurements={history.measurements} unit={history.unit} />
      <AboutNo2 />
      <footer>
        <p>
          <strong>Données historiques, pas de temps réel.</strong> Mesures UCI Air Quality d’une station italienne, 2004-2005.
        </p>
        <p><a href="#modele">À propos du modèle</a></p>
      </footer>
    </>
  )
}
