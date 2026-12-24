"""
train_h2o.py — Comparaison avec H2O AutoML (hors production)
Lancer depuis le dossier backend/ :  python -m ml.train_h2o
Prérequis : Java 17 et  pip install -r requirements-h2o.txt

N'écrit que dans models/h2o/ : model.pkl et l'API ne sont pas modifiés.
Le modèle H2O n'est pas exporté (MOJO réservé à la version sous licence) : ses
hyperparamètres sont enregistrés dans metrics.json pour pouvoir le ré-entraîner.

Protocole (même découpage chronologique que train.py) :
  1. AutoML s'entraîne sur le début du train ; la fin du train sert à l'arrêt anticipé.
  2. Les modèles sont classés sur la validation (RMSE), jamais sur le test.
  3. Le meilleur est ré-entraîné sur tout le train (score de validation), puis sur
     train+val (score de test), exactement comme les modèles de train.py.
"""
import argparse
import json

import h2o
import mlflow
import numpy as np
import pandas as pd
from h2o.automl import H2OAutoML
from h2o.estimators import (H2OGeneralizedLinearEstimator, H2OGradientBoostingEstimator,
                            H2ORandomForestEstimator)

from ml.evaluate import plot_predictions, regression_metrics
from ml.preprocessing import FEATURES, HORIZON, TARGET, clean, load_raw, make_dataset
from ml.train import DATA_PATH, MODELS_DIR, chrono_split  # configure aussi MLflow

OUT_DIR = MODELS_DIR / "h2o"
LABEL = "y"
TREE_PARAMS = ["max_depth", "min_rows", "nbins", "nbins_cats", "nbins_top_level", "sample_rate",
               "col_sample_rate_per_tree", "col_sample_rate_change_per_level",
               "min_split_improvement", "histogram_type", "seed"]


def to_h2o(X, y):
    return h2o.H2OFrame(X.assign(**{LABEL: y}).reset_index(drop=True))


def predict(model, X):
    frame = h2o.H2OFrame(X.reset_index(drop=True))
    return model.predict(frame).as_data_frame(use_multi_thread=False)["predict"].to_numpy()


def refit_config(model):
    """Classe et hyperparamètres du modèle, avec le nombre d'arbres trouvé par l'arrêt anticipé."""
    output, params = model._model_json["output"], model.actual_params
    if model.algo == "glm":
        return H2OGeneralizedLinearEstimator, {
            "family": "gaussian", "alpha": output["alpha_best"], "lambda_": output["lambda_best"]}
    n_trees = int(output["model_summary"]["number_of_trees"][0])
    if model.algo == "gbm":
        names, cls = TREE_PARAMS + ["learn_rate", "learn_rate_annealing", "col_sample_rate"], \
            H2OGradientBoostingEstimator
    elif model.algo == "drf":
        names, cls = TREE_PARAMS + ["mtries"], H2ORandomForestEstimator
    else:
        raise ValueError(f"Algorithme non géré : {model.algo}")
    return cls, {"ntrees": n_trees, **{k: params[k] for k in names if params.get(k) is not None}}


def fit(cls, params, X, y):
    model = cls(**params)
    model.train(x=FEATURES, y=LABEL, training_frame=to_h2o(X, y))
    return model


def main(max_models: int, max_seconds: int):
    X, y = make_dataset(clean(load_raw(DATA_PATH)), TARGET)
    (X_tr, y_tr), (X_va, y_va), (X_te, y_te) = chrono_split(X, y)
    cut = int(len(X_tr) * 0.85)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    h2o.init(ip="127.0.0.1", bind_to_localhost=True, max_mem_size="2G")
    try:
        # nfolds=0 : la validation croisée par défaut mélange les dates (fuite du futur).
        aml = H2OAutoML(max_models=max_models, max_runtime_secs=max_seconds, seed=42, nfolds=0,
                        sort_metric="RMSE", stopping_metric="RMSE",
                        include_algos=["GBM", "DRF", "GLM"], project_name="airpredict_no2")
        aml.train(x=FEATURES, y=LABEL,
                  training_frame=to_h2o(X_tr.iloc[:cut], y_tr.iloc[:cut]),
                  validation_frame=to_h2o(X_tr.iloc[cut:], y_tr.iloc[cut:]),
                  leaderboard_frame=to_h2o(X_va, y_va))
        board = aml.leaderboard.as_data_frame(use_multi_thread=False)
        board.to_csv(OUT_DIR / "leaderboard.csv", index=False)
        print(board[["model_id", "rmse", "mae"]].head(10).to_string(index=False))

        cls, params = refit_config(aml.leader)
        name = f"h2o_{aml.leader.algo}"
        m_va = regression_metrics(y_va, predict(fit(cls, params, X_tr, y_tr), X_va))
        final = fit(cls, params, pd.concat([X_tr, X_va]), pd.concat([y_tr, y_va]))
        y_pred = np.asarray(predict(final, X_te))
        m_te = regression_metrics(y_te, y_pred)

        plot = plot_predictions(y_te, y_pred, f"{name} — test", str(OUT_DIR / "pred_vs_true.png"))
        result = {"model": name, "h2o_version": h2o.__version__, "n_models": len(board),
                  "params": params, "val": m_va, "test": m_te}
        (OUT_DIR / "metrics.json").write_text(json.dumps(result, indent=2), encoding="utf-8")

        with mlflow.start_run(run_name=f"{name}_automl"):
            mlflow.log_params({"model": name, "horizon_h": HORIZON, "target": TARGET,
                               "n_features": len(FEATURES), "automl_models": len(board), **params})
            mlflow.log_metrics({f"val_{k}": v for k, v in m_va.items()})
            mlflow.log_metrics({f"test_{k}": v for k, v in m_te.items()})
            for path in (plot, str(OUT_DIR / "leaderboard.csv")):
                mlflow.log_artifact(path)
    finally:
        h2o.cluster().shutdown()

    results = {**json.loads((MODELS_DIR / "metrics.json").read_text()), name: result}
    print(f"\n{'Modèle':22s}{'Val RMSE':>10s}{'Test RMSE':>11s}{'Test R²':>9s}")
    for n, r in results.items():
        t = r.get("test")
        print(f"{n:22s}{r['val']['rmse']:10.2f}" + (f"{t['rmse']:11.2f}{t['r2']:9.3f}" if t else ""))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-models", type=int, default=40)
    parser.add_argument("--max-seconds", type=int, default=600)
    args = parser.parse_args()
    main(args.max_models, args.max_seconds)
