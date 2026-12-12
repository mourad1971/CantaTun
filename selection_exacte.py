import sqlite3, itertools
import numpy as np
import pandas as pd

DB_PATH = "data/bvmt.db"
SEUIL_JOURS = 40
CAPITAL = 100000
K = 5
N_CANDIDATS = 16
PART_MAX_VOLUME = 0.20
JOURS_LIQ = 20
N_APPRENTISSAGE = 50
LISSAGE = 0.4

conn = sqlite3.connect(DB_PATH)
valid = set(pd.read_sql_query("SELECT ticker FROM companies WHERE COALESCE(sector, '') <> 'Indice'", conn)["ticker"])
df = pd.read_sql_query("SELECT ticker, date, close, volume FROM prices", conn)
conn.close()

from bvmt_ost_adjuster import apply_ost_adjustments_bulk
df = apply_ost_adjustments_bulk(df, price_cols=("close",), db_path=DB_PATH)
df["date"] = pd.to_datetime(df["date"], errors="coerce")
df = df.dropna(subset=["date", "close"]).drop_duplicates(["ticker", "date"])
nb = df.groupby("ticker")["close"].count()
gardes = [t for t in nb[nb >= SEUIL_JOURS].index if t in valid]
df = df[df["ticker"].isin(gardes)].copy()

close = df.pivot(index="date", columns="ticker", values="close").sort_index().ffill()
ret = close.pct_change().iloc[1:].fillna(0)
titres = np.array(ret.columns)

df["valeur"] = df["close"] * df["volume"].fillna(0)
valeur = (df.pivot(index="date", columns="ticker", values="valeur")
            .sort_index().reindex(index=ret.index, columns=titres).fillna(0))

train = ret.iloc[:N_APPRENTISSAGE].values
test = ret.iloc[N_APPRENTISSAGE:].values
val_moy = valeur.iloc[:N_APPRENTISSAGE].tail(JOURS_LIQ).mean().values

minimum = (CAPITAL / K) / PART_MAX_VOLUME
eligibles = np.where(val_moy >= minimum)[0]
print(f"Titres eligibles (liquidite >= {minimum:,.0f} TND/j) : {len(eligibles)}")
idx = eligibles[np.argsort(val_moy[eligibles])[::-1][:N_CANDIDATS]]
m = len(idx)
print(f"Candidats retenus : {m} -> {', '.join(titres[idx])}")
print(f"Combinaisons a examiner : {sum(1 for _ in itertools.combinations(range(m), K)):,}\n")

def covariance_lissee(X, a):
    S = np.cov(X, rowvar=False)
    d = np.sqrt(np.diag(S))
    d = np.where(d < 1e-8, 1e-8, d)
    R = S / np.outer(d, d)
    n = len(d)
    rbar = (R.sum() - n) / (n * (n - 1))
    Rc = np.full((n, n), rbar)
    np.fill_diagonal(Rc, 1.0)
    return np.outer(d, d) * ((1 - a) * R + a * Rc)

Sigma = covariance_lissee(train[:, idx], LISSAGE)
test_c = test[:, idx]

combos = list(itertools.combinations(range(m), K))
var_train = np.array([Sigma[np.ix_(c, c)].sum() / K**2 for c in combos])
risque_test = np.array([test_c[:, list(c)].mean(axis=1).std(ddof=1) * 100 for c in combos])

i_best = int(np.argmin(var_train))
best = combos[i_best]
top5 = tuple(range(K))

print("SOLUTION EXACTE (reference pour QAOA - hors Indice)")
print("  Titres choisis :", ", ".join(titres[idx[list(best)]]))
print(f"  Risque journalier prevu (apprentissage) : {np.sqrt(var_train[i_best])*100:.3f} %")
print(f"  Risque journalier reel (jours non vus)  : {risque_test[i_best]:.3f} %")
print(f"  Les {K} plus liquides            : {risque_test[combos.index(top5)]:.3f} %")
print(f"  Mediane de toutes les combinaisons : {np.median(risque_test):.3f} %")
print(f"  Part des combinaisons moins bonnes : {(risque_test > risque_test[i_best]).mean()*100:.0f} %")
print(f"  Indices retenus : {list(best)} parmi {m} candidats")
