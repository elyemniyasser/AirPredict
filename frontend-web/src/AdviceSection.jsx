import { adviceFor, PROFILES } from './advice'

export default function AdviceSection({ airQuality, profile, onChoose }) {
  return (
    <section id="conseils" className="section reveal">
      <div className="section-head">
        <h2>Nos conseils pour demain</h2>
        <div className="segmented" role="group" aria-label="Votre profil">
          {PROFILES.map((p) => (
            <button key={p.id} aria-pressed={p.id === profile.id} onClick={() => onChoose(p)}>{p.label}</button>
          ))}
        </div>
      </div>
      {/* La clé relance l'animation à chaque changement de profil. */}
      <ul className="advice" key={profile.id}>
        {adviceFor(profile, airQuality).map(({ title, icon, text }, i) => (
          <li key={title} style={{ '--i': i }}>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d={icon} /></svg>
            <h3>{title}</h3>
            <p>{text}</p>
          </li>
        ))}
      </ul>
      <p className="note">Conseils généraux, qui ne remplacent pas l’avis d’un médecin.</p>
    </section>
  )
}
