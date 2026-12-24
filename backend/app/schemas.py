"""
schemas.py — Contrat de l'API (Personne B)

Les schémas Pydantic décrivent EXACTEMENT la forme des requêtes et des réponses.
FastAPI les utilise pour :
  1. valider automatiquement les données reçues (sinon -> erreur 422) ;
  2. générer la documentation Swagger (/docs) ;
  3. garantir que la réponse envoyée au Web et au Mobile a toujours le même format.
"""
from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel, Field, field_validator

N_HISTORY = 25          # mesures nécessaires (t-24 ... t), cf. ml/preprocessing.py
MAX_MEASUREMENTS = 500  # limite haute pour éviter des requêtes énormes


# ---------- Entrée de POST /predict ----------

class Measurement(BaseModel):
    """Une mesure horaire de NO2."""
    timestamp: datetime = Field(..., description="Date et heure de la mesure (ISO 8601)",
                                examples=["2005-04-03T14:00:00"])
    value: float = Field(..., ge=0, le=1000,
                         description="Concentration de NO2 en µg/m³ (0 à 1000)",
                         examples=[120.5])


class PredictRequest(BaseModel):
    """Corps de la requête POST /predict."""
    pollutant: Literal["NO2"] = Field("NO2", description="Seul le NO2 est supporté (v1)")
    measurements: list[Measurement] = Field(
        ..., min_length=N_HISTORY, max_length=MAX_MEASUREMENTS,
        description=f"Au moins {N_HISTORY} mesures horaires consécutives, la dernière = instant t",
    )

    @field_validator("measurements")
    @classmethod
    def check_hourly_and_consecutive(cls, measurements: list[Measurement]):
        """Les mesures doivent être uniques, horaires et sans trou."""
        # Python ne peut pas comparer une date avec fuseau ("...Z") et une date sans fuseau :
        # on refuse ce mélange proprement (422) au lieu de planter (500).
        if len({m.timestamp.tzinfo is None for m in measurements}) > 1:
            raise ValueError("Mélange de dates avec et sans fuseau horaire : utilisez un seul format.")
        ts = sorted(m.timestamp for m in measurements)
        if len(set(ts)) != len(ts):
            raise ValueError("Timestamps en double.")
        for prev, cur in zip(ts, ts[1:]):
            if cur - prev != timedelta(hours=1):
                raise ValueError(
                    f"Les mesures doivent être horaires et consécutives : trou entre {prev} et {cur}.")
        return sorted(measurements, key=lambda m: m.timestamp)


# ---------- Sorties ----------

class PredictResponse(BaseModel):
    pollutant: str = Field(examples=["NO2"])
    predicted_value: float = Field(description="Concentration prévue à t + 24 h",
                                   examples=[135.2])
    forecast_horizon_hours: int = Field(examples=[24])
    unit: str = Field(examples=["µg/m³"])
    model_version: str = Field(examples=["1.0"])
    model_name: str = Field(examples=["random_forest"])
    last_observation_timestamp: datetime = Field(description="Instant t (dernière mesure)")
    last_observed_value: float = Field(description="Concentration à l'instant t")
    forecast_timestamp: datetime = Field(description="Instant prédit = t + 24 h")
    air_quality: str = Field(description="Indice européen (EEA) pour le NO2 prévu",
                             examples=["Moyen"])


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    model_loaded: bool
    model_version: str | None = None


class SampleResponse(BaseModel):
    pollutant: str
    unit: str
    source: str
    measurements: list[Measurement]


class HourlyForecast(BaseModel):
    timestamp: datetime
    value: float
    air_quality: str


class HourlyResponse(BaseModel):
    unit: str
    forecasts: list[HourlyForecast]


# ---------- Alertes SMS ----------

class AlertRequest(BaseModel):
    phone: str = Field(..., max_length=30, description="Numéro au format international",
                       examples=["+212612345678"])
    profile: Literal["general", "asthmatique", "sportif", "parent"] = Field(
        "general", description="Les profils autres que « general » sont prévenus dès un air « Moyen »")


class AlertResponse(BaseModel):
    sms: Literal["sent", "already_sent", "not_needed"]
    air_quality: str
