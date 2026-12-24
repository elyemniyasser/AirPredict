"""
predict.py — Chargement du modèle et logique de prédiction (Personne B)

On sépare la logique "métier" (charger le modèle, calculer une prédiction)
du code HTTP (main.py). Avantages : code plus lisible, testable sans serveur,
et main.py reste court.

Le modèle et le preprocessing viennent de la Personne A :
  - models/model.pkl         -> RandomForestRegressor entraîné (joblib)
  - models/model_info.json   -> version, unité, horizon, features
  - models/metrics.json      -> MAE / RMSE / R²
  - ml/preprocessing.py      -> build_features_from_measurements()
On RÉUTILISE exactement le même preprocessing qu'à l'entraînement :
c'est indispensable pour éviter un décalage entraînement / production
("training-serving skew").
"""
import json
import os
from datetime import timedelta
from pathlib import Path

import joblib

from ml.preprocessing import build_features_from_measurements

BACKEND_DIR = Path(__file__).resolve().parents[1]
# Le dossier des modèles peut être changé par variable d'environnement (utile en Docker)
MODELS_DIR = Path(os.getenv("MODELS_DIR", BACKEND_DIR / "models"))

# Seuils de l'indice européen de qualité de l'air (EEA) pour le NO2, en µg/m³
AQI_BANDS = [
    (40, "Bon"),
    (90, "Correct"),
    (120, "Moyen"),
    (230, "Mauvais"),
    (340, "Très mauvais"),
    (float("inf"), "Extrêmement mauvais"),
]


def air_quality_label(no2: float) -> str:
    for upper, label in AQI_BANDS:
        if no2 <= upper:
            return label
    return AQI_BANDS[-1][1]


def read_json(path: Path) -> dict:
    """Lit un JSON écrit sous Windows (cp1252) ou en UTF-8 : on essaie les deux."""
    raw = path.read_bytes()
    for enc in ("utf-8", "cp1252"):
        try:
            return json.loads(raw.decode(enc))
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Encodage illisible : {path}")


class ModelService:
    """Garde le modèle en mémoire : il est chargé UNE fois au démarrage, pas à chaque requête."""

    def __init__(self, models_dir: Path = MODELS_DIR):
        self.models_dir = Path(models_dir)
        self.model = None
        self.info: dict = {}
        self.metrics: dict = {}
        self.sample: dict | None = None
        self.load_error: str | None = None

    def load(self) -> None:
        try:
            self.model = joblib.load(self.models_dir / "model.pkl")
            self.info = read_json(self.models_dir / "model_info.json")
            self.info["unit"] = "µg/m³"  # corrige un éventuel souci d'encodage du fichier
            self.metrics = read_json(self.models_dir / "metrics.json")
            h2o_path = self.models_dir / "h2o" / "metrics.json"   # comparaison facultative (ml/train_h2o.py)
            if h2o_path.exists():
                h2o = read_json(h2o_path)
                self.metrics[h2o["model"]] = {"val": h2o["val"], "test": h2o["test"]}
            sample_path = self.models_dir / "sample_history.json"
            self.sample = read_json(sample_path) if sample_path.exists() else None
            self.load_error = None
        except Exception as exc:  # l'API démarre quand même, /health dira "degraded"
            self.model = None
            self.load_error = f"{type(exc).__name__}: {exc}"

    @property
    def is_loaded(self) -> bool:
        return self.model is not None

    def predict(self, measurements: list[dict]) -> dict:
        """measurements = [{'timestamp': datetime, 'value': float}, ...] triées."""
        if not self.is_loaded:
            raise RuntimeError("Modèle non chargé.")
        X = build_features_from_measurements(measurements)   # 1 ligne : instant t
        y_pred = float(self.model.predict(X)[0])
        y_pred = max(y_pred, 0.0)                             # une concentration est >= 0

        horizon = int(self.info.get("forecast_horizon_hours", 24))
        last = measurements[-1]
        return {
            "pollutant": self.info.get("pollutant", "NO2"),
            "predicted_value": round(y_pred, 2),
            "forecast_horizon_hours": horizon,
            "unit": self.info["unit"],
            "model_version": self.info.get("model_version", "unknown"),
            "model_name": self.info.get("model_name", "unknown"),
            "last_observation_timestamp": last["timestamp"],
            "last_observed_value": float(last["value"]),
            "forecast_timestamp": last["timestamp"] + timedelta(hours=horizon),
            "air_quality": air_quality_label(y_pred),
        }
