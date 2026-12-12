import sqlite3
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.covariance import LedoitWolf

DB_PATH = "data/bvmt.db"
SEUIL_JOURS = 40
CAPITAL = 100000
PART_MAX_VOLUME = 0.20
POIDS_MAX = 0.10
JOURS_LIQ = 20

conn = sqlite3.connect(DB_PATH)
valid = set(pd.read_sql_query("SELECT ticker FROM companies", conn)["ticker"])
df = pd.read_sql_query("SELECT ticker, date, close, volume FROM prices", conn)
conn.close()

from bvmt_ost_adjuster import apply_ost_adjustments_bulk
df = apply_ost_adjustments_bulk(df, price_cols=("close",), db_path=DB_PATH)
df["date"] = pd.to_datetime(df["date"], errors="coerce")
df = df.dropna(subset=["date", "close"]).drop_duplicates(["ticker", "date"])

nb = df.groupby("ticker")["close"].count()
gardes = [t for t in nb[nb >= SEUIL_JOURS].index if t in valid]
df = df[df["ticker"].isin(gardes)]

close = df.pivot(index="date", columns="ticker", values="close").sort_index().ffill()
ret = close.pct_change().iloc[1:].fillna(0)
titres = list(ret.columns)

df["valeur"] = df["close"] * df["volume"].fillna(0)
valeur = df.pivot(index="date", columns="ticker", values="valeur").sort_index().fillna(0)
val_moy = valeur.tail(JOURS_LIQ).mean().reindex(titres).fillna(0)

caps = np.minimum(POIDS_MAX, PART_MAX_VOLUME * val_moy.values / CAPITAL)
print(f"Valeurs : {len(titres)} | Jours : {len(ret)} | Capital : {CAPITAL:,.0f} TND")
print(f"Capacit? totale des plafonds : {caps.sum():.2f} (doit ?tre au moins 1)")
if caps.sum() < 1:
    print("Capital trop ?lev? pour la liquidit? du march? : baissez CAPITAL et relancez.")
    raise SystemExit

X = ret.values
S = np.cov(X, rowvar=False)
C = LedoitWolf().fit(X).covariance_

def optimiser(cov, nom):
    x0 = caps / caps.sum()
    res = minimize(
        lambda w: w @ (cov * 1e4) @ w, x0, method="SLSQP",
        bounds=[(0, c) for c in caps],
        constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}],
        options={"maxiter": 1000, "ftol": 1e-12},
    )
    print(f"{nom} : convergence = {res.success} ({res.message})")
    return res.x

w_S = optimiser(S, "classique")
w_C = optimiser(C, "robuste")

def rapport(nom, w):
    risque = np.sqrt(w @ C @ w) * 100
    print(f"\n{nom}")
    print(f"  Risque journalier (mesur? avec la covariance robuste) : {risque:.2f} %")
    print(f"  Nombre de titres avec plus de 1 % : {(w > 0.01).sum()}")
    top = pd.Series(w, index=titres).sort_values(ascending=False).head(8)
    print("  Plus gros poids :", ", ".join(f"{t} {p*100:.1f}%" for t, p in top.items()))

rapport("Covariance classique", w_S)
rapport("Covariance robuste (Ledoit-Wolf)", w_C)
print(f"\nDiff?rence entre les deux portefeuilles : {np.abs(w_S - w_C).sum()/2*100:.0f} % du capital ? changer")

pd.DataFrame({"poids_classique": w_S, "poids_robuste": w_C,
              "plafond": caps, "valeur_moy_quotidienne": val_moy.values},
             index=titres).round(4).to_csv("poids_min_variance.csv", encoding="utf-8-sig")
print("Fichier poids_min_variance.csv cr??.")
