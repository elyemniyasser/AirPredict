import { formatDay, formatNumber, modelName, toMs } from './format'

function Results({ metrics, info }) {
  const best = metrics.results[metrics.best_model].test
  const baseline = metrics.results.baseline_last_value.test
  const h2oKey = Object.keys(metrics.results).find((key) => key.startsWith('h2o_'))
  const h2o = metrics.results[h2oKey]
  const gain = Math.round((1 - best.rmse / baseline.rmse) * 100)
  const bars = [
    { label: modelName(metrics.best_model), scores: best },
    ...(h2o ? [{ label: 'H2O AutoML', scores: h2o.test, color: 'h2o' }] : []),
    { label: 'Dernière valeur connue', scores: baseline, color: 'naive' },
  ]
  const cards = [
    { key: 'mae', name: 'MAE', help: 'Erreur moyenne, plus bas = mieux', digits: 1, unit: metrics.unit },
    { key: 'rmse', name: 'RMSE', help: 'Pénalise les grosses erreurs, plus bas = mieux', digits: 1, unit: metrics.unit },
    { key: 'r2', name: 'R²', help: 'Variance expliquée, plus haut = mieux', digits: 2, unit: '' },
  ]
  return (
    <section className="section reveal">
      <div className="section-head">
        <h2>{gain} % d’erreur en moins qu’une prévision naïve</h2>
        <p>
          {modelName(metrics.best_model)} comparé à « demain sera comme maintenant » (RMSE),
          sur la période de test du {formatDay(toMs(info.test_period[0]))} au {formatDay(toMs(info.test_period[1]))}.
        </p>
      </div>
      <div className="metrics">
        {cards.map(({ key, name, help, digits, unit }) => {
          const top = Math.max(...bars.map(({ scores }) => scores[key]))
          return (
            <article key={key}>
              <h3>{name}</h3>
              <p className="metric-value">{formatNumber(best[key], digits)} <small>{unit}</small></p>
              <p className="metric-help">{help}</p>
              {bars.map(({ label, scores, color }) => (
                <div className="compare" key={label}>
                  <span>{label}</span><span>{formatNumber(scores[key], digits)}</span>
                  <i className={color} style={{ '--w': Math.max(scores[key] / top, 0) }} />
                </div>
              ))}
            </article>
          )
        })}
      </div>
      <div className="table-wrap" tabIndex={0} role="region" aria-label="Comparaison des modèles en validation">
        <table>
          <caption>Choix du modèle, sur la période de validation (critère : {metrics.selection_criterion})</caption>
          <thead><tr><th scope="col">Modèle</th><th scope="col">MAE</th><th scope="col">RMSE</th><th scope="col">R²</th></tr></thead>
          <tbody>
            {Object.entries(metrics.results).map(([key, { val }]) => (
              <tr key={key} className={key === metrics.best_model ? 'chosen' : undefined}>
                <th scope="row">{modelName(key)}{key === metrics.best_model && <span>Retenu</span>}</th>
                <td>{formatNumber(val.mae, 2)}</td><td>{formatNumber(val.rmse, 2)}</td><td>{formatNumber(val.r2, 3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {h2o && (
        <p className="metric-help">
          H2O AutoML est affiché à titre de comparaison et ne sert pas aux prévisions. Sur la période de test, sa RMSE est
          de {formatNumber(h2o.test.rmse, 2)} contre {formatNumber(best.rmse, 2)} pour {modelName(metrics.best_model)}.
        </p>
      )}
    </section>
  )
}

export default function ModelPage({ data, status }) {
  const { metrics, info } = data
  return (
    <>
      <section className="about">
        <a href="#prevision">Retour à la prévision</a>
        <h1>À propos du modèle</h1>
        <p>
          AirPredict lit les {info.n_history_required} dernières mesures horaires de NO₂ et estime la concentration{' '}
          {info.forecast_horizon_hours} heures plus tard.
        </p>
        <dl className="facts">
          <div><dt>État de l’API</dt><dd className={`status ${status.key}`}><i />{status.label}</dd></div>
          <div><dt>Modèle</dt><dd>{modelName(info.model_name)} v{info.model_version}</dd></div>
          <div>
            <dt>Entraîné sur</dt>
            <dd>{formatDay(toMs(info.train_period[0]))} au {formatDay(toMs(info.train_period[1]))}</dd>
          </div>
          <div><dt>Données</dt><dd>UCI Air Quality, station italienne, historiques</dd></div>
        </dl>
      </section>
      <Results metrics={metrics} info={info} />
    </>
  )
}
