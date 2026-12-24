// Tous les appels au backend AirPredict (voir CONTRAT_API_Personne_C.md).
const API_URL = import.meta.env?.VITE_API_URL || 'http://localhost:8000'

async function request(path, options) {
  let res
  try {
    res = await fetch(`${API_URL}${path}`, { signal: AbortSignal.timeout(10_000), ...options })
  } catch {
    throw new Error("Impossible de joindre AirPredict.")
  }
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    console.error('AirPredict API', res.status, data?.detail)
    if (res.status !== 503 && typeof data?.detail === 'string') throw new Error(data.detail)
    if (res.status === 422) throw new Error('Données invalides envoyées au modèle.')
    if (res.status === 503) throw new Error('Service indisponible : le modèle n’est pas chargé.')
    throw new Error(`Erreur du serveur (${res.status}).`)
  }
  if (res.status === 204) return null
  if (!data) throw new Error("Réponse illisible de l'API.")
  return data
}

export const getHealth = () => request('/health')

const postPhone = (path, body) => request(path, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})
export const subscribeAlert = (phone, profile) => postPhone('/alerts', { phone, profile })
export const unsubscribeAlert = (phone) => postPhone('/alerts/unsubscribe', { phone })

export async function getDashboard() {
  const [history, metrics, info] = await Promise.all([
    request('/sample-input?hours=168'),
    request('/metrics'),
    request('/model-info'),
  ])
  const forecast = await request('/predict', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    // Exactement les 25 dernières mesures : le Web et le Mobile doivent afficher la même valeur.
    body: JSON.stringify({ pollutant: 'NO2', measurements: history.measurements.slice(-25) }),
  })
  return { history, metrics, info, forecast }
}
