"""
main.py — API FastAPI d'AirPredict (Personne B)

Lancer en local depuis le dossier backend/ :
    uvicorn app.main:app --reload --port 8000
Documentation interactive (Swagger) : http://localhost:8000/docs
"""
import os
import threading
from contextlib import asynccontextmanager
from functools import cache

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app import alerts
from app.predict import ModelService
from app.schemas import (AlertRequest, AlertResponse, HealthResponse, HourlyResponse,
                         Measurement, PredictRequest, PredictResponse, SampleResponse)

service = ModelService()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Exécuté au démarrage du serveur : on charge le modèle une seule fois."""
    service.load()
    if service.load_error:
        print(f"[AirPredict] ATTENTION modèle non chargé : {service.load_error}")
    else:
        print(f"[AirPredict] Modèle chargé : {service.info.get('model_name')} "
              f"v{service.info.get('model_version')}")
        if service.sample:
            hourly_forecasts()  # environ 2 s de calcul, fait une fois ici plutôt qu'à la 1re visite
        if alerts.is_configured() and service.sample:
            # En arrière-plan : un téléphone injoignable ne doit pas retarder le démarrage.
            threading.Thread(target=lambda: alerts.notify_all(sample_forecast()), daemon=True).start()
    yield


app = FastAPI(
    title="AirPredict API",
    description=(
        "Prévision de la concentration de NO2 à horizon 24 h (dataset historique UCI Air "
        "Quality). Les prédictions sont faites à partir des mesures fournies en entrée : "
        "ce ne sont pas des mesures en temps réel."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# CORS : autorise le navigateur (React sur http://localhost:5173) et Expo à appeler l'API.
# En production on listerait les domaines exacts ; ici on accepte tout pour la démo.
origins = os.getenv("CORS_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def require_model():
    if not service.is_loaded:
        raise HTTPException(status_code=503, detail=f"Modèle indisponible : {service.load_error}")


@cache  # les mesures du serveur ne changent pas pendant son exécution
def hourly_forecasts() -> list[dict]:
    """
    Les 24 prochaines heures. Le modèle prédit toujours à t + 24 h : on l'applique à chacune
    des 24 dernières heures (celle de 9 h donne demain 9 h, etc.).
    """
    if service.sample is None:
        raise HTTPException(status_code=404, detail="sample_history.json absent.")
    history = [Measurement(**m).model_dump() for m in service.sample["measurements"]]
    return [service.predict(history[end - 25:end])
            for end in range(len(history) - 23, len(history) + 1)]


def sample_forecast() -> dict:
    """Prévision à partir de la dernière mesure, la même que sur le dashboard."""
    return hourly_forecasts()[-1]


def valid_phone(request: AlertRequest) -> str:
    try:
        return alerts.normalize_phone(request.phone)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/", include_in_schema=False)
def root():
    return {"message": "AirPredict API — voir /docs"}


@app.get("/health", response_model=HealthResponse, tags=["Monitoring"])
def health():
    """Le backend répond-il, et le modèle est-il chargé ?"""
    return HealthResponse(
        status="ok" if service.is_loaded else "degraded",
        model_loaded=service.is_loaded,
        model_version=service.info.get("model_version"),
    )


@app.post("/predict", response_model=PredictResponse, tags=["Prédiction"])
def predict(request: PredictRequest):
    """Prédit le NO2 à t + 24 h à partir d'au moins 25 mesures horaires consécutives."""
    require_model()
    measurements = [m.model_dump() for m in request.measurements]
    try:
        return service.predict(measurements)
    except ValueError as exc:  # erreur levée par le preprocessing
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/forecast/hourly", response_model=HourlyResponse, tags=["Prédiction"])
def forecast_hourly():
    """Prévision heure par heure des 24 heures qui suivent la dernière mesure de /sample-input."""
    require_model()
    return {"unit": service.info["unit"],
            "forecasts": [{"timestamp": f["forecast_timestamp"], "value": f["predicted_value"],
                           "air_quality": f["air_quality"]} for f in hourly_forecasts()]}


@app.get("/metrics", tags=["Modèle"])
def metrics():
    """Métriques MAE / RMSE / R² de tous les modèles comparés par la Personne A."""
    require_model()
    return {
        "best_model": service.info.get("model_name"),
        "selection_criterion": "RMSE de validation",
        "unit": service.info["unit"],
        "results": service.metrics,
    }


@app.get("/model-info", tags=["Modèle"])
def model_info():
    """Version, features, horizon, périodes d'entraînement et de test."""
    require_model()
    return service.info


@app.get("/sample-input", response_model=SampleResponse, tags=["Données de démo"])
def sample_input(hours: int = Query(25, ge=25, le=168,
                                    description="Nombre de mesures renvoyées (25 à 168)")):
    """
    Renvoie les dernières mesures RÉELLES (historiques) d'une fenêtre du dataset.
    Le résultat peut être envoyé tel quel à POST /predict.
    """
    if service.sample is None:
        raise HTTPException(status_code=404, detail="sample_history.json absent.")
    return {**service.sample, "measurements": service.sample["measurements"][-hours:]}


@app.post("/alerts", response_model=AlertResponse, tags=["Alertes SMS"])
def subscribe_alert(request: AlertRequest):
    """Inscrit un numéro et lui envoie un SMS si la qualité de l'air prévue est mauvaise."""
    require_model()
    phone = valid_phone(request)
    if not alerts.is_configured():
        raise HTTPException(status_code=501, detail="L'envoi de SMS n'est pas configuré sur le serveur.")
    forecast = sample_forecast()
    try:
        return {"sms": alerts.subscribe(phone, forecast, request.profile), "air_quality": forecast["air_quality"]}
    except alerts.QuotaExceeded as exc:
        raise HTTPException(status_code=429, detail=str(exc))
    except OSError as exc:
        print(f"[AirPredict] Infobip : {exc}")
        raise HTTPException(status_code=502, detail=(
            "Le SMS n'a pas pu être envoyé. En compte d'essai, le numéro doit être vérifié chez Infobip."))


@app.post("/alerts/unsubscribe", status_code=204, tags=["Alertes SMS"])
def unsubscribe_alert(request: AlertRequest):
    """Supprime le numéro. POST plutôt que DELETE : le numéro reste hors de l'URL et des logs."""
    alerts.unsubscribe(valid_phone(request))
