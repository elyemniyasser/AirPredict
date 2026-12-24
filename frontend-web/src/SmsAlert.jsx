import { useState } from 'react'
import { subscribeAlert, unsubscribeAlert } from './api'

const RESULTS = {
  sent: (q) => `Numéro inscrit. Air ${q.toLowerCase()} prévu : le SMS est parti, il arrive sous peu.`,
  already_sent: () => 'Ce numéro a déjà été prévenu pour cette prévision.',
  not_needed: (q) => `Numéro inscrit. Air ${q.toLowerCase()} prévu : aucun SMS nécessaire pour l’instant.`,
}

export default function SmsAlert({ profile }) {
  const [phone, setPhone] = useState('+212 ')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState(null)

  const run = async (action) => {
    setBusy(true)
    setResult(null)
    try {
      setResult({ ok: true, text: await action() })
    } catch (e) {
      setResult({ ok: false, text: e.message })
    } finally {
      setBusy(false)
    }
  }
  const subscribe = (e) => {
    e.preventDefault()
    run(async () => {
      const { sms, air_quality } = await subscribeAlert(phone, profile.id)
      return RESULTS[sms](air_quality)
    })
  }
  const unsubscribe = () => run(async () => {
    await unsubscribeAlert(phone)
    return 'Numéro supprimé : il ne recevra plus d’alerte.'
  })

  return (
    <section id="alertes" className="section sms reveal">
      <div>
        <h2>Être prévenu par SMS</h2>
        <p>Un SMS part automatiquement quand l’air prévu pour le lendemain est {profile.alertFrom}.</p>
        <p className="hint">Réglage du profil « {profile.label} », à changer dans les conseils ci-dessus.</p>
      </div>
      <form onSubmit={subscribe}>
        <label htmlFor="phone">Votre numéro de mobile</label>
        <div className="sms-row">
          <input
            id="phone" type="tel" autoComplete="tel" required maxLength={30} aria-describedby="phone-hint"
            value={phone} onChange={(e) => setPhone(e.target.value)}
          />
          <button className="button primary" disabled={busy}>{busy ? 'Envoi…' : 'M’alerter'}</button>
        </div>
        <p id="phone-hint" className="hint">
          Exemple : +212 6 12 34 56 78. Le numéro est conservé uniquement pour ces alertes.{' '}
          <button type="button" className="link" onClick={unsubscribe} disabled={busy}>Me désinscrire</button>
        </p>
        <div role="status">
          {result && <p className={`result ${result.ok ? 'ok' : 'bad'}`}>{result.text}</p>}
        </div>
      </form>
    </section>
  )
}
