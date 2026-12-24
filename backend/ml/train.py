"""
train.py — Entraînement + comparaison + MLflow + sauvegarde (Personne A)
Lancer depuis le dossier backend/ :  python -m ml.train
"""
import json
from datetime import datetime
from pathlib import Path

import joblib
import mlflow
import mlflow.sklearn
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor

from ml.preprocessing import (FEATURES, HORIZON, N_HISTORY, TARGET,
                              clean, load_raw, make_dataset)
from ml.evaluate import plot_feature_importance, plot_predictions, regression_metrics

ROOT = Path(__file__).resolve().parents[2]            # dossier AirPredict/
DATA_PATH = ROOT / "data" / "raw" / "AirQualityUCI.csv"
MODELS_DIR = ROOT / "backend" / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)
MODEL_VERSION = "1.0"

mlflow.set_tracking_uri(f"sqlite:///{ROOT / 'mlflow.db'}")   # sqlite => Model Registry dispo
mlflow.set_experiment("AirPredict-NO2-24h")


def chrono_split(X, y, train=0.70, val=0.15):
    """Découpage chronologique, SANS mélange."""
    n = len(X); i1 = int(n * train); i2 = int(n * (train + val))
    return (X.iloc[:i1], y.iloc[:i1]), (X.iloc[i1:i2], y.iloc[i1:i2]), (X.iloc[i2:], y.iloc[i2:])


def main():
    # 1. Données
    df = clean(load_raw(DATA_PATH))
    X, y = make_dataset(df, TARGET)
    (X_tr, y_tr), (X_va, y_va), (X_te, y_te) = chrono_split(X, y)
    print(f"Train {X_tr.index.min()} -> {X_tr.index.max()} ({len(X_tr)})")
    print(f"Val   {X_va.index.min()} -> {X_va.index.max()} ({len(X_va)})")
    print(f"Test  {X_te.index.min()} -> {X_te.index.max()} ({len(X_te)})")

    candidates = {
        "random_forest": RandomForestRegressor(
            n_estimators=300, max_depth=15, min_samples_leaf=5, n_jobs=-1, random_state=42),
        "gradient_boosting": GradientBoostingRegressor(
            n_estimators=300, learning_rate=0.05, max_depth=4, subsample=0.8, random_state=42),
    }
    results = {}

    # 2. Baseline : dernière valeur connue (y(t+24) ≈ y(t))
    with mlflow.start_run(run_name="baseline_last_value"):
        m_va = regression_metrics(y_va, X_va["value_t"])
        m_te = regression_metrics(y_te, X_te["value_t"])
        mlflow.log_params({"model": "baseline_last_value", "horizon_h": HORIZON})
        mlflow.log_metrics({f"val_{k}": v for k, v in m_va.items()})
        mlflow.log_metrics({f"test_{k}": v for k, v in m_te.items()})
        results["baseline_last_value"] = {"val": m_va, "test": m_te}

    # 3. Modèles ML
    for name, model in candidates.items():
        with mlflow.start_run(run_name=name):
            model.fit(X_tr, y_tr)
            m_va = regression_metrics(y_va, model.predict(X_va))
            mlflow.log_params({"model": name, "horizon_h": HORIZON, "target": TARGET,
                               "n_features": len(FEATURES), **model.get_params()})
            mlflow.log_metrics({f"val_{k}": v for k, v in m_va.items()})
            results[name] = {"val": m_va}
            print(f"{name:20s} VAL  {m_va}")

    # 4. Choix du meilleur modèle sur la VALIDATION (RMSE)
    best_name = min(candidates, key=lambda n: results[n]["val"]["rmse"])
    print(f"\n>>> Meilleur modèle : {best_name}")

    # 5. Ré-entraînement sur train+val, évaluation finale UNE seule fois sur le test
    best = candidates[best_name]
    X_full, y_full = pd.concat([X_tr, X_va]), pd.concat([y_tr, y_va])
    with mlflow.start_run(run_name=f"{best_name}_final") as run:
        best.fit(X_full, y_full)
        y_pred = best.predict(X_te)
        m_te = regression_metrics(y_te, y_pred)
        results[best_name]["test"] = m_te
        mlflow.log_params({"model": best_name, "final": True, **best.get_params()})
        mlflow.log_metrics({f"test_{k}": v for k, v in m_te.items()})
        p1 = plot_predictions(y_te, y_pred, f"{best_name} — test", str(MODELS_DIR / "pred_vs_true.png"))
        p2 = plot_feature_importance(best, FEATURES, str(MODELS_DIR / "feature_importance.png"))
        mlflow.log_artifact(p1)
        if p2: mlflow.log_artifact(p2)
        mlflow.sklearn.log_model(best, name="model", input_example=X_te.head(3),
                                 registered_model_name="AirPredict-NO2",
                                 serialization_format="cloudpickle")
        print(f"{best_name:20s} TEST {m_te}")
        run_id = run.info.run_id

    # 6. Sauvegarde pour l'API (Personne B)
    joblib.dump(best, MODELS_DIR / "model.pkl")
    info = {
        "model_name": best_name, "model_version": MODEL_VERSION, "mlflow_run_id": run_id,
        "pollutant": "NO2", "target_column": TARGET, "unit": "µg/m³",
        "forecast_horizon_hours": HORIZON, "n_history_required": N_HISTORY,
        "features": FEATURES, "trained_at": datetime.now().isoformat(timespec="seconds"),
        "train_period": [str(X_full.index.min()), str(X_full.index.max())],
        "test_period": [str(X_te.index.min()), str(X_te.index.max())],
    }
    (MODELS_DIR / "model_info.json").write_text(json.dumps(info, indent=2, ensure_ascii=False))
    (MODELS_DIR / "metrics.json").write_text(json.dumps(results, indent=2))

    # 7. Rapport des métriques (Markdown)
    lines = ["# Rapport des métriques — NO2 à t+24h\n",
             "| Modèle | Val MAE | Val RMSE | Val R² | Test MAE | Test RMSE | Test R² |",
             "|---|---|---|---|---|---|---|"]
    for n, r in results.items():
        v, t = r["val"], r.get("test", {})
        f = lambda d, k: f"{d[k]:.2f}" if k in d else "—"
        lines.append(f"| {n} | {f(v,'mae')} | {f(v,'rmse')} | {f(v,'r2')} | "
                     f"{f(t,'mae')} | {f(t,'rmse')} | {f(t,'r2')} |")
    lines.append(f"\nMeilleur modèle : **{best_name}** (choisi sur la RMSE de validation).")
    (MODELS_DIR / "metrics_report.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()