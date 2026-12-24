# Rapport des métriques — NO2 à t+24h

| Modèle | Val MAE | Val RMSE | Val R² | Test MAE | Test RMSE | Test R² |
|---|---|---|---|---|---|---|
| baseline_last_value | 35.68 | 48.63 | 0.18 | 30.46 | 39.86 | 0.35 |
| random_forest | 33.42 | 44.54 | 0.31 | 25.20 | 32.50 | 0.57 |
| gradient_boosting | 34.10 | 44.91 | 0.30 | — | — | — |

Meilleur modèle : **random_forest** (choisi sur la RMSE de validation).