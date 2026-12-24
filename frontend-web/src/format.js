// Seuils NO2 de l'indice européen (EEA), identiques à AQI_BANDS dans backend/app/predict.py.
export const BANDS = [
  { max: 40, label: 'Bon', color: '#50F0E6' },
  { max: 90, label: 'Correct', color: '#50CCAA' },
  { max: 120, label: 'Moyen', color: '#F0E641' },
  { max: 230, label: 'Mauvais', color: '#FF5050' },
  { max: 340, label: 'Très mauvais', color: '#960032' },
  { max: Infinity, label: 'Extrêmement mauvais', color: '#7D2181' },
]

export const bandOf = (value) => BANDS.find((b) => value <= b.max)

// Position (0-100 %) sur une échelle où les 6 niveaux ont la même largeur.
export function scalePosition(value) {
  const i = BANDS.indexOf(bandOf(value))
  const min = i ? BANDS[i - 1].max : 0
  const max = Math.min(BANDS[i].max, 1000)
  return ((i + (value - min) / (max - min)) / BANDS.length) * 100
}

// Les dates de l'API n'ont pas de fuseau : on les lit et on les affiche en UTC pour ne jamais décaler l'heure.
export const toMs = (timestamp) => Date.parse(`${timestamp.replace(' ', 'T')}Z`)

const dateFormat = (options) => {
  const f = new Intl.DateTimeFormat('fr-FR', { timeZone: 'UTC', ...options })
  return (ms) => f.format(ms)
}
export const formatDay = dateFormat({ day: 'numeric', month: 'long', year: 'numeric' })
export const formatShortDay = dateFormat({ day: '2-digit', month: '2-digit' })
export const formatHour = (ms) => `${new Date(ms).getUTCHours()} h`
export const formatDateTime = (ms) => `${formatDay(ms)} à ${formatHour(ms)}`

export const formatNumber = (n, digits = 0) =>
  n.toLocaleString('fr-FR', { minimumFractionDigits: digits, maximumFractionDigits: digits })

export function changeText(from, to) {
  const percent = Math.round((to / Math.max(from, 1) - 1) * 100)
  if (Math.abs(percent) < 5) return 'Pollution stable'
  return `Pollution en ${percent < 0 ? 'baisse' : 'hausse'} de ${Math.abs(percent)} %`
}

const MODEL_NAMES = {
  random_forest: 'Random Forest',
  gradient_boosting: 'Gradient Boosting',
  baseline_last_value: 'Dernière valeur connue',
  h2o_gbm: 'H2O AutoML (Gradient Boosting)',
  h2o_drf: 'H2O AutoML (Random Forest)',
  h2o_glm: 'H2O AutoML (modèle linéaire)',
}
export const modelName = (key) => MODEL_NAMES[key] ?? key
