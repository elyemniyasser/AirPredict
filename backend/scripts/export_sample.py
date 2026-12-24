"""
export_sample.py — Exporte un petit historique réel de NO2 pour l'API (Personne B)

Pourquoi ? Le dataset complet n'est ni sur GitHub ni dans l'image Docker.
On exporte donc une fenêtre de 7 jours (168 h) de mesures CONSÉCUTIVES
de la période de test. L'API la sert via GET /sample-input : les interfaces
Web et Mobile (Personne C) peuvent ainsi afficher un historique et appeler
POST /predict avec de vraies données, sans avoir le CSV.

Lancer depuis le dossier backend/ :  python -m scripts.export_sample
"""
import json
from pathlib import Path

from ml.preprocessing import TARGET, clean, load_raw

ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = ROOT / "data" / "raw" / "AirQualityUCI.csv"
OUT_PATH = ROOT / "backend" / "models" / "sample_history.json"
N_HOURS = 168  # 7 jours


def main():
    s = clean(load_raw(DATA_PATH))[TARGET]
    # On part de la fin du dataset et on cherche la dernière fenêtre sans trou
    for end in range(len(s), N_HOURS, -1):
        window = s.iloc[end - N_HOURS:end]
        if window.notna().all():
            break
    else:
        raise RuntimeError("Aucune fenêtre complète trouvée.")

    measurements = [
        {"timestamp": ts.isoformat(), "value": round(float(v), 1)}
        for ts, v in window.items()
    ]
    payload = {"pollutant": "NO2", "unit": "µg/m³", "source": "UCI Air Quality (historique)",
               "measurements": measurements}
    OUT_PATH.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(measurements)} mesures exportées : {measurements[0]['timestamp']} -> "
          f"{measurements[-1]['timestamp']}  ->  {OUT_PATH}")


if __name__ == "__main__":
    main()
