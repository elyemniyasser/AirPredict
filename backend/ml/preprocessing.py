"""
preprocessing.py — Chargement, nettoyage et feature engineering (Personne A)
Utilisé à la fois par train.py ET par l'API FastAPI (Personne B).
"""
from pathlib import Path
import numpy as np
import pandas as pd

TARGET = "NO2(GT)"          # polluant cible (µg/m³)
HORIZON = 24                # on prédit t + 24 h
LAGS = [1, 3, 6, 12, 24]    # retards en heures
WINDOWS = [3, 6, 12, 24]    # fenêtres des moyennes mobiles
N_HISTORY = max(LAGS) + 1   # = 25 mesures horaires nécessaires (t-24 ... t)

FEATURES = (
    ["value_t"]
    + [f"lag_{l}" for l in LAGS]
    + [f"roll_mean_{w}" for w in WINDOWS]
    + ["roll_std_24", "hour", "dayofweek"]
)


def load_raw(path: str | Path) -> pd.DataFrame:
    """Lit le CSV UCI (séparateur ';', décimale ',') et crée un index datetime."""
    df = pd.read_csv(path, sep=";", decimal=",")
    df = df.loc[:, ~df.columns.str.startswith("Unnamed")]   # 2 colonnes vides
    df = df.dropna(subset=["Date", "Time"])                  # lignes vides en fin
    df["timestamp"] = pd.to_datetime(
        df["Date"] + " " + df["Time"], format="%d/%m/%Y %H.%M.%S"
    )
    df = df.drop(columns=["Date", "Time"]).set_index("timestamp").sort_index()
    return df


def clean(df: pd.DataFrame, max_gap_hours: int = 3) -> pd.DataFrame:
    """-200 -> NaN, grille horaire régulière, interpolation des petits trous."""
    df = df.replace(-200, np.nan)
    df = df[~df.index.duplicated()].asfreq("h")              # 1 ligne par heure
    df = df.interpolate(method="time", limit=max_gap_hours, limit_area="inside")
    return df


def make_features(series: pd.Series) -> pd.DataFrame:
    """Features calculées UNIQUEMENT avec le passé (<= t) : pas de fuite."""
    X = pd.DataFrame(index=series.index)
    X["value_t"] = series
    for l in LAGS:
        X[f"lag_{l}"] = series.shift(l)
    for w in WINDOWS:
        X[f"roll_mean_{w}"] = series.rolling(w, min_periods=w).mean()
    X["roll_std_24"] = series.rolling(24, min_periods=24).std()
    X["hour"] = series.index.hour
    X["dayofweek"] = series.index.dayofweek
    return X[FEATURES]


def make_dataset(df: pd.DataFrame, target: str = TARGET):
    """Renvoie X (features à t) et y (valeur à t+24), sans lignes incomplètes."""
    s = df[target]
    X = make_features(s)
    y = s.shift(-HORIZON).rename("y_t_plus_24")
    data = pd.concat([X, y], axis=1).dropna()
    return data[FEATURES], data["y_t_plus_24"]


def build_features_from_measurements(measurements: list[dict]) -> pd.DataFrame:
    """
    Pour l'API : reçoit les mesures [{'timestamp': ..., 'value': ...}, ...]
    (au moins 25 mesures horaires consécutives) et renvoie 1 ligne de features
    correspondant au dernier instant t.
    """
    s = (
        pd.DataFrame(measurements)
        .assign(timestamp=lambda d: pd.to_datetime(d["timestamp"]))
        .set_index("timestamp")["value"]
        .sort_index()
        .astype(float)
    )
    if len(s) < N_HISTORY:
        raise ValueError(f"Il faut au moins {N_HISTORY} mesures horaires, reçu {len(s)}.")
    s = s.asfreq("h").interpolate(limit_area="inside")
    X = make_features(s).iloc[[-1]]
    if X.isna().any(axis=None):
        raise ValueError("Mesures incomplètes ou non consécutives (trous > 1 h).")
    return X