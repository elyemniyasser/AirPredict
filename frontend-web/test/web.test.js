import assert from 'node:assert/strict'
import { test } from 'node:test'
import { adviceFor, PROFILES } from '../src/advice.js'
import { getDashboard, getHealth } from '../src/api.js'
import { BANDS, bandOf, changeText, formatDateTime, scalePosition, toMs } from '../src/format.js'

const reply = (status, body) => new Response(JSON.stringify(body), { status })

test('niveaux de qualité : bornes incluses, comme le backend', () => {
  assert.equal(bandOf(40).label, 'Bon')
  assert.equal(bandOf(40.1).label, 'Correct')
  assert.equal(bandOf(150.33).label, 'Mauvais')
  assert.equal(bandOf(900).label, 'Extrêmement mauvais')
  assert.equal(scalePosition(0), 0)
  assert.equal(scalePosition(120), 50)
  assert.equal(scalePosition(1000), 100)
})

test('trois conseils pour chaque profil et chaque niveau', () => {
  for (const profile of PROFILES) {
    for (const { label } of BANDS) {
      const items = adviceFor(profile, label)
      assert.equal(items.length, 3)
      assert.ok(items.every((a) => a.title && a.text && a.icon), `${profile.id} / ${label}`)
    }
  }
})

test('un asthmatique reçoit un conseil sport plus prudent', () => {
  const sport = (id) => adviceFor(PROFILES.find((p) => p.id === id), 'Moyen').find((a) => a.title === 'Sport dehors').text
  assert.notEqual(sport('asthmatique'), sport('general'))
})

test('évolution en mots simples', () => {
  assert.equal(changeText(168, 150.33), 'Pollution en baisse de 11 %')
  assert.equal(changeText(100, 130), 'Pollution en hausse de 30 %')
  assert.equal(changeText(100, 103), 'Pollution stable')
  assert.match(changeText(0, 30), /en hausse/)
})

test("l'heure affichée est celle de l'API, quel que soit le fuseau", () => {
  assert.equal(formatDateTime(toMs('2005-04-05T14:00:00')), '5 avril 2005 à 14 h')
})

test('erreurs API traduites', async (t) => {
  t.mock.method(console, 'error', () => {})
  const fetch = t.mock.method(globalThis, 'fetch', async () => reply(503, { detail: 'x' }))
  await assert.rejects(getHealth(), /Service indisponible/)
  fetch.mock.mockImplementation(async () => reply(422, { detail: [] }))
  await assert.rejects(getHealth(), /Données invalides/)
  fetch.mock.mockImplementation(async () => reply(502, { detail: "Le SMS n’est pas parti." }))
  await assert.rejects(getHealth(), /Le SMS/)
  fetch.mock.mockImplementation(async () => { throw new TypeError('Failed to fetch') })
  await assert.rejects(getHealth(), /Impossible de joindre/)
})

test('/predict reçoit les 25 dernières mesures', async (t) => {
  const measurements = Array.from({ length: 168 }, (_, i) => ({ timestamp: `${i}`, value: i }))
  let sent
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    if (url.endsWith('/predict')) sent = JSON.parse(options.body)
    return reply(200, { measurements })
  })
  await getDashboard()
  assert.equal(sent.measurements.length, 25)
  assert.equal(sent.measurements.at(-1).value, 167)
})
