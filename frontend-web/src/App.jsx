import { useCallback, useEffect, useState } from 'react'
import { getDashboard, getHealth } from './api'
import Dashboard from './Dashboard'
import demo from './demo'
import Intro from './Intro'
import Logo from './Logo'
import ModelPage from './ModelPage'

const STATUS = {
  checking: 'Connexion à l’API',
  online: 'API en ligne',
  degraded: 'API en erreur',
  offline: 'API hors ligne',
  demo: 'Mode démo',
}
const reducedMotion = () => matchMedia('(prefers-reduced-motion: reduce)').matches

const isModelPage = () => window.location.hash === '#modele'

export default function App() {
  const [modelPage, setModelPage] = useState(isModelPage)
  const [intro, setIntro] = useState(() => !reducedMotion())
  const [open, setOpen] = useState(() => !intro)
  const [data, setData] = useState(null)
  const [status, setStatus] = useState('checking')
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    let reached = false
    try {
      await getHealth()
      reached = true
      setData(await getDashboard())
      setStatus('online')
    } catch (e) {
      setStatus(reached ? 'degraded' : 'offline')
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  useEffect(() => {
    const onHash = () => setModelPage(isModelPage())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  // En changeant de page, la section visée n'existe qu'après le rendu.
  useEffect(() => {
    const section = !modelPage && document.getElementById(window.location.hash.slice(1))
    if (section) section.scrollIntoView({ behavior: 'instant' })
    else window.scrollTo({ top: 0, behavior: 'instant' })
  }, [modelPage])

  const showDemo = () => {
    setData(demo)
    setStatus('demo')
    setError(null)
  }
  const openApp = useCallback(() => setOpen(true), [])
  const endIntro = useCallback(() => { setOpen(true); setIntro(false) }, [])
  const replay = () => {
    window.scrollTo(0, 0)
    if (reducedMotion()) return
    setOpen(false)
    setIntro(true)
  }

  return (
    <>
      {intro && <Intro onCovered={openApp} onDone={endIntro} />}
      {open && (
        <div className="app">
          <header>
            <button className="brand" onClick={replay} title="Revoir l’intro" aria-label="AirPredict, revoir l’intro">
              <Logo />AirPredict
            </button>
            <nav aria-label="Sections">
              <a href="#prevision">Prévision</a>
              <a href="#conseils">Conseils</a>
              <a href="#alertes">Alertes SMS</a>
              <a href="#historique">Derniers jours</a>
              <a href="#modele" aria-current={modelPage ? 'page' : undefined}>À propos</a>
            </nav>
            <span role="status">
              {!['online', 'checking'].includes(status) && (
                <span className={`status ${status}`}><i />{status === 'demo' ? 'Mode démo' : 'Service indisponible'}</span>
              )}
            </span>
            <button className="button" onClick={load} disabled={loading}>
              <svg className={loading ? 'spin' : undefined} viewBox="0 0 24 24" aria-hidden="true">
                <path d="M20 11a8 8 0 1 0-2.3 6.3M20 4v7h-7" />
              </svg>
              Actualiser
            </button>
          </header>

          <main>
            {error && (
              <div className="alert" role="alert">
                <div>
                  <strong>{error}</strong>
                  <p>
                    {data ? 'Les valeurs affichées datent du dernier chargement réussi. ' : ''}
                    {status === 'offline' ? 'Vérifiez votre connexion, puis réessayez.' : 'Réessayez dans un instant.'}
                  </p>
                </div>
                <button className="button primary" onClick={load}>Réessayer</button>
                <button className="button" onClick={showDemo}>Voir la démo enregistrée</button>
              </div>
            )}
            {status === 'demo' && (
              <p className="demo-note">Mode démo : exemple enregistré, la prévision n’est pas calculée en direct.</p>
            )}
            {data
              ? modelPage
                ? <ModelPage data={data} status={{ key: status, label: STATUS[status] }} />
                : <Dashboard data={data} />
              : loading && (
                <div className="skeleton" role="status">
                  <span className="sr-only">Chargement de la prévision</span>
                  <i /><i /><i />
                </div>
              )}
          </main>
        </div>
      )}
    </>
  )
}
