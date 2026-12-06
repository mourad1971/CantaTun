import sqlite3
import numpy as np
import pandas as pd
from scipy.optimize import minimize

DB_PATH = "data/bvmt.db"
SEUIL_JOURS = 40
CAPITAL = 100000
PART_MAX_VOLUME = 0.20
POIDS_MAX = 0.10
JOURS_LIQ = 20
TAILLES_APPRENTISSAGE = [30, 35, 40, 45, 50]
INTENSITES = [0.0, 0.25, 0.5, 0.75, 1.0]

conn = sqlite3.connect(DB_PATH)
valid = set(pd.read_sql_query("SELECT ticker FROM companies WHERE COALESCE(sector, '') <> 'Indice'", conn)["ticker"])
df = pd.read_sql_query("SELECT ticker, date, close, volume FROM prices", conn)
conn.close()

df["date"] = pd.to_datetime(df["date"], errors="coerce")
df = df.dropna(subset=["date", "close"]).drop_duplicates(["ticker", "date"])
nb = df.groupby("ticker")["close"].count()
gardes = [t for t in nb[nb >= SEUIL_JOURS].index if t in valid]
df = df[df["ticker"].isin(gardes)].copy()

close = df.pivot(index="date", columns="ticker", values="close").sort_index().ffill()
ret = close.pct_change().iloc[1:].fillna(0)
titres = list(ret.columns)

df["valeur"] = df["close"] * df["volume"].fillna(0)
valeur = (df.pivot(index="date", columns="ticker", values="valeur")
            .sort_index().reindex(index=ret.index, columns=titres).fillna(0))

def covariance_lissee(train, a):
    S = np.cov(train, rowvar=False)
    d = np.sqrt(np.diag(S))
    d = np.where(d < 1e-8, 1e-8, d)
    R = S / np.outer(d, d)
    n = len(d)
    rbar = (R.sum() - n) / (n * (n - 1))
    Rc = np.full((n, n), rbar)
    np.fill_diagonal(Rc, 1.0)
    return np.outer(d, d) * ((1 - a) * R + a * Rc)

def optimiser(cov, caps):
    res = minimize(
        lambda w: w @ (cov * 1e4) @ w, caps / caps.sum(), method="SLSQP",
        bounds=[(0, c) for c in caps],
        constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}],
        options={"maxiter": 1000, "ftol": 1e-12},
    )
    return res.x

lignes = []
for n in TAILLES_APPRENTISSAGE:
    train, test = ret.iloc[:n].values, ret.iloc[n:].values
    val_moy = valeur.iloc[:n].tail(JOURS_LIQ).mean().values
    caps = np.minimum(POIDS_MAX, PART_MAX_VOLUME * val_moy / CAPITAL)
    if caps.sum() < 1:
        continue
    reel = lambda w: (test @ w).std(ddof=1) * 100
    ligne = {"apprentissage": n, "test": len(test), "naif": reel(caps / caps.sum())}
    for a in INTENSITES:
        ligne[f"lissage_{a}"] = reel(optimiser(covariance_lissee(train, a), caps))
    lignes.append(ligne)

res = pd.DataFrame(lignes).set_index("apprentissage")
print("Risque journalier REEL hors Indice (en %, plus petit = mieux) :\n")
print(res.round(3).to_string())
print("\nMoyenne hors Indice :")
print(res.drop(columns="test").mean().round(3).to_string())
