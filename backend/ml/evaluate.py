"""evaluate.py — Métriques et graphiques (Personne A)"""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def regression_metrics(y_true, y_pred) -> dict:
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "r2": float(r2_score(y_true, y_pred)),
    }


def plot_predictions(y_true, y_pred, title: str, path: str, n_last: int = 24 * 14):
    """Réel vs prédit sur les 2 dernières semaines du jeu de test."""
    fig, ax = plt.subplots(figsize=(12, 4))
    ax.plot(y_true.index[-n_last:], y_true.values[-n_last:], label="Réel (t+24)")
    ax.plot(y_true.index[-n_last:], np.asarray(y_pred)[-n_last:], label="Prédit", alpha=0.8)
    ax.set_title(title); ax.set_ylabel("NO2 (µg/m³)"); ax.legend()
    fig.tight_layout(); fig.savefig(path, dpi=120); plt.close(fig)
    return path


def plot_feature_importance(model, features, path: str):
    imp = getattr(model, "feature_importances_", None)
    if imp is None:
        return None
    order = np.argsort(imp)
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.barh(np.array(features)[order], imp[order])
    ax.set_title("Importance des variables")
    fig.tight_layout(); fig.savefig(path, dpi=120); plt.close(fig)
    return path