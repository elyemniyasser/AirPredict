import pandas as pd, numpy as np

df = pd.read_csv("../data/raw/AirQualityUCI.csv", sep=";", decimal=",")
df = df.loc[:, ~df.columns.str.startswith("Unnamed")].dropna(subset=["Date"])
print(df.shape)
print(df.head())

df = df.replace(-200, np.nan)
print("\n% de valeurs manquantes par colonne :")
print((df.isna().mean() * 100).round(1).sort_values(ascending=False))

print("\nStatistiques des polluants :")
print(df[["CO(GT)", "NOx(GT)", "NO2(GT)"]].describe())