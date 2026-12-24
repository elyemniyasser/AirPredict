"""
test_api.py — Tests automatiques de l'API (Personne B)

Lancer depuis le dossier backend/ :  python -m pytest -v
TestClient simule un navigateur : il envoie de vraies requêtes HTTP à l'application
sans démarrer de serveur. Le "with" déclenche le lifespan -> le modèle est chargé.
"""
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app, service
from ml.preprocessing import build_features_from_measurements


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def make_measurements(n=25, start="2005-03-01T00:00:00", base=80.0):
    """Génère n mesures horaires consécutives (données synthétiques)."""
    t0 = datetime.fromisoformat(start)
    return [{"timestamp": (t0 + timedelta(hours=i)).isoformat(), "value": base + (i % 6) * 5}
            for i in range(n)]


# ---------- Monitoring ----------

def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["model_loaded"] is True


def test_model_info(client):
    r = client.get("/model-info")
    assert r.status_code == 200
    info = r.json()
    assert info["pollutant"] == "NO2"
    assert info["forecast_horizon_hours"] == 24
    assert info["unit"] == "µg/m³"
    assert len(info["features"]) == 13


def test_metrics(client):
    r = client.get("/metrics")
    assert r.status_code == 200
    results = r.json()["results"]
    assert {"mae", "rmse", "r2"} <= set(results["random_forest"]["test"])


def test_metrics_include_h2o_comparison(client):
    """H2O apparaît dans la comparaison, mais le modèle servi reste le Random Forest."""
    body = client.get("/metrics").json()
    h2o = [r for name, r in body["results"].items() if name.startswith("h2o_")]
    assert len(h2o) == 1
    assert {"mae", "rmse", "r2"} <= set(h2o[0]["val"])
    assert body["best_model"] == "random_forest"


# ---------- Prédiction : cas valides ----------

def test_predict_ok(client):
    r = client.post("/predict", json={"pollutant": "NO2", "measurements": make_measurements()})
    assert r.status_code == 200
    body = r.json()
    assert body["forecast_horizon_hours"] == 24
    assert body["predicted_value"] >= 0
    assert body["unit"] == "µg/m³"
    # t + 24 h : dernière mesure 2005-03-02T00:00 -> prévision 2005-03-03T00:00
    assert body["forecast_timestamp"].startswith("2005-03-03T00:00")
    assert body["air_quality"] in {"Bon", "Correct", "Moyen", "Mauvais",
                                   "Très mauvais", "Extrêmement mauvais"}


def test_predict_unsorted_input_is_accepted(client):
    """L'ordre n'a pas d'importance : l'API trie les mesures."""
    m = make_measurements()
    r1 = client.post("/predict", json={"measurements": m})
    r2 = client.post("/predict", json={"measurements": list(reversed(m))})
    assert r1.status_code == r2.status_code == 200
    assert r1.json()["predicted_value"] == r2.json()["predicted_value"]


def test_predict_matches_model_directly(client):
    """L'API doit renvoyer exactement ce que donne le modèle de la Personne A."""
    m = make_measurements(30)
    api_value = client.post("/predict", json={"measurements": m}).json()["predicted_value"]
    parsed = [{"timestamp": datetime.fromisoformat(x["timestamp"]), "value": x["value"]} for x in m]
    direct = float(service.model.predict(build_features_from_measurements(parsed))[0])
    assert api_value == pytest.approx(round(direct, 2))


def test_sample_input_roundtrip(client):
    """Les données de démo peuvent être renvoyées telles quelles à /predict."""
    sample = client.get("/sample-input").json()
    assert len(sample["measurements"]) == 25
    r = client.post("/predict", json={"pollutant": "NO2", "measurements": sample["measurements"]})
    assert r.status_code == 200


def test_sample_input_hours(client):
    assert len(client.get("/sample-input?hours=168").json()["measurements"]) == 168
    assert client.get("/sample-input?hours=10").status_code == 422


def test_hourly_forecast(client):
    """24 heures consécutives ; la dernière est la prévision affichée par le dashboard."""
    forecasts = client.get("/forecast/hourly").json()["forecasts"]
    times = [datetime.fromisoformat(f["timestamp"]) for f in forecasts]
    assert len(times) == 24
    assert all(b - a == timedelta(hours=1) for a, b in zip(times, times[1:]))
    sample = client.get("/sample-input").json()["measurements"]
    direct = client.post("/predict", json={"measurements": sample}).json()
    assert forecasts[-1] == {"timestamp": direct["forecast_timestamp"],
                             "value": direct["predicted_value"], "air_quality": direct["air_quality"]}


# ---------- Prédiction : validation des erreurs (422) ----------

@pytest.mark.parametrize("payload, reason", [
    ({"measurements": make_measurements(10)}, "trop peu de mesures"),
    ({"pollutant": "CO", "measurements": make_measurements()}, "polluant non supporté"),
    ({"measurements": [{**x, "value": -5} if i == 3 else x
                       for i, x in enumerate(make_measurements())]}, "valeur négative"),
    ({"measurements": make_measurements()[:12] + make_measurements(30)[14:]}, "trou d'1 h"),
    ({"measurements": make_measurements() + make_measurements()[-1:]}, "timestamp en double"),
    ({"measurements": [{"timestamp": "pas une date", "value": 1}] * 25}, "date invalide"),
    ({}, "corps vide"),
    ({"measurements": [{**x, "timestamp": x["timestamp"] + "Z"} if i == 0 else x
                       for i, x in enumerate(make_measurements())]}, "fuseaux mélangés"),
])
def test_predict_invalid_inputs(client, payload, reason):
    r = client.post("/predict", json=payload)
    assert r.status_code == 422, reason
