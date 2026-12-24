// Conseils selon la qualité de l'air prévue. Quatre degrés : air bon, moyen, mauvais, très mauvais.
const SEVERITY = {
  Bon: 0, Correct: 0, Moyen: 1, Mauvais: 2, 'Très mauvais': 3, 'Extrêmement mauvais': 3,
}

const TOPICS = {
  aerer: {
    title: 'Aérer la maison',
    icon: 'M4 4h16v16H4zM12 4v16M4 12h16',
    texts: [
      'Ouvrez les fenêtres quand vous voulez.',
      'Aérez 10 minutes, en dehors des heures de pointe.',
      'Aérez 10 minutes au moment le moins pollué, puis refermez.',
      'Gardez les fenêtres fermées et aérez très brièvement, au moment le moins pollué.',
    ],
  },
  sport: {
    title: 'Sport dehors',
    icon: 'M2 12h4l3-8 5 16 3-8h5',
    texts: [
      'Aucune limite, profitez-en.',
      'Possible, mais évitez les routes très fréquentées.',
      'Préférez un effort léger, ou une séance à l’intérieur.',
      'Faites votre séance à l’intérieur.',
    ],
  },
  fragiles: {
    title: 'Enfants et asthmatiques',
    icon: 'M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21a7 7 0 0 1 14 0M18 13a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5zM18.5 16a4.5 4.5 0 0 1 3.5 4.5',
    texts: [
      'Sorties normales.',
      'Sorties possibles, en surveillant la toux ou une gêne.',
      'Limitez les longues sorties et les efforts dehors.',
      'Évitez de sortir si possible.',
    ],
  },
  asthme: {
    title: 'Votre asthme',
    icon: 'M12 20s-8-5-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 9c0 6-8 11-8 11z',
    texts: [
      'Suivez votre traitement habituel.',
      'Gardez votre traitement de secours sur vous.',
      'Gardez votre traitement de secours sur vous et limitez les efforts dehors.',
      'Restez à l’intérieur si possible. En cas de gêne, suivez le plan donné par votre médecin.',
    ],
  },
  enfants: {
    title: 'Jeux dehors',
    icon: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM8.5 14.5a4.5 4.5 0 0 0 7 0M9 9.5v.01M15 9.5v.01',
    texts: [
      'Les enfants peuvent jouer dehors normalement.',
      'Jouer dehors reste possible, loin des grands axes.',
      'Préférez des jeux calmes et des sorties courtes, loin du trafic.',
      'Gardez les enfants à l’intérieur autant que possible.',
    ],
  },
  trajet: {
    title: 'Aller à l’école',
    icon: 'M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21zM12 12a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z',
    texts: [
      'À pied ou à vélo, sans souci.',
      'À pied, par les rues les plus calmes.',
      'Passez par les petites rues, loin des voitures.',
      'Réduisez le plus possible le temps passé dehors.',
    ],
  },
  seance: {
    title: 'Votre séance',
    icon: 'M2 12h4l3-8 5 16 3-8h5',
    texts: [
      'Séance intense possible.',
      'Séance modérée plutôt qu’intense.',
      'Remplacez la course ou le vélo par une séance en salle.',
      'Pas de sport dehors, entraînez-vous en salle.',
    ],
  },
  lieu: {
    title: 'Où s’entraîner',
    icon: 'M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21zM12 12a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z',
    texts: [
      'Où vous voulez.',
      'Dans un parc, loin des grands axes.',
      'En salle. Si vous sortez, choisissez un parc au moment le moins pollué.',
      'En salle uniquement.',
    ],
  },
}

// `extra` rend un conseil plus prudent d'un degré. Les `id` et les seuils suivent backend/app/alerts.py.
export const PROFILES = [
  { id: 'general', label: 'Tous', alertFrom: 'mauvais', topics: ['aerer', 'sport', 'fragiles'] },
  { id: 'asthmatique', label: 'Asthmatique', alertFrom: 'moyen ou pire', topics: ['asthme', 'sport', 'aerer'], extra: 'sport' },
  { id: 'sportif', label: 'Sportif', alertFrom: 'moyen ou pire', topics: ['seance', 'lieu', 'aerer'] },
  { id: 'parent', label: 'Parent', alertFrom: 'moyen ou pire', topics: ['enfants', 'trajet', 'aerer'] },
]

export const adviceFor = (profile, airQuality) => profile.topics.map((key) => {
  const { title, icon, texts } = TOPICS[key]
  const severity = Math.min(SEVERITY[airQuality] + (profile.extra === key ? 1 : 0), 3)
  return { title, icon, text: texts[severity] }
})
