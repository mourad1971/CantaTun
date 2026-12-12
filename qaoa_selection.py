import sqlite3, itertools, time
import numpy as np
import pandas as pd
from scipy.optimize import minimize

DB_PATH = "data/bvmt.db"
SEUIL_JOURS, CAPITAL, K, N_CANDIDATS = 40, 100000, 5, 16
PART_MAX_VOLUME, JOURS_LIQ, N_APPRENTISSAGE, LISSAGE = 0.20, 20, 50, 0.4
COUCHES, ESSAIS, SHOTS, GRAINE = [1, 2, 3], 4, 1000, 7
rng = np.random.default_rng(GRAINE)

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
valeur = df.pivot(index="date", columns="ticker", values="valeur").sort_index().reindex(index=ret.index, columns=titres).fillna(0)

train = ret.iloc[:N_APPRENTISSAGE].values
val_moy = valeur.iloc[:N_APPRENTISSAGE].tail(JOURS_LIQ).mean().values
minimum = (CAPITAL / K) / PART_MAX_VOLUME
eligibles = np.where(val_moy >= minimum)[0]
idx = eligibles[np.argsort(val_moy[eligibles])[::-1][:N_CANDIDATS]]
n = len(idx)
noms = titres[idx]
print(f"Candidats ({n} qubits) : {', '.join(noms)}")

def covariance_lissee(X, a):
    S = np.cov(X, rowvar=False)
    d = np.where(np.sqrt(np.diag(S)) < 1e-8, 1e-8, np.sqrt(np.diag(S)))
    R = S / np.outer(d, d)
    k = len(d)
    rbar = (R.sum() - k) / (k * (k - 1))
    Rc = np.full((k, k), rbar)
    np.fill_diagonal(Rc, 1.0)
    return np.outer(d, d) * ((1 - a) * R + a * Rc)

Sigma = covariance_lissee(train[:, idx], LISSAGE) * 1e4
combos = list(itertools.combinations(range(n), K))
var_combos = np.array([Sigma[np.ix_(c, c)].sum() / K**2 for c in combos])
best = combos[int(np.argmin(var_combos))]
var_triees = np.sort(var_combos)
print(f"Solution exacte : {', '.join(noms[list(best)])}")

N = 2 ** n
nums = np.arange(N)
bits = ((nums[:, None] >> (n - 1 - np.arange(n))) & 1).astype(float)
poids = bits.sum(axis=1)
valide = poids == K
cout_var = ((bits @ Sigma) * bits).sum(axis=1) / K**2
idx_opt = sum(1 << (n - 1 - i) for i in best)

for P in [0.25, 0.5, 1, 2, 4, 8, 16]:
    cout = cout_var + P * (poids - K) ** 2
    if int(np.argmin(cout)) == idx_opt:
        break
print(f"Penalite retenue : {P}")
cn = (cout - cout.mean()) / cout.std()

def mixeur(psi, beta):
    c, s = np.cos(beta), -1j * np.sin(beta)
    U = np.array([[c, s], [s, c]])
    t = psi.reshape((2,) * n)
    for ax in range(n):
        t = np.moveaxis(np.tensordot(U, t, axes=([1], [ax])), 0, ax)
    return t.reshape(N)

def etat(params, p):
    g, b = params[:p], params[p:]
    psi = np.full(N, 1 / np.sqrt(N), dtype=complex)
    for l in range(p):
        psi = psi * np.exp(-1j * g[l] * cn)
        psi = mixeur(psi, b[l])
    return psi

def energie(params, p):
    return float(np.sum(np.abs(etat(params, p)) ** 2 * cn))

M = len(combos)
print(f"\nBase : tirage au hasard parmi {M:,} combinaisons valides -> P(optimum) = {SHOTS/M*100:.0f}% sur {SHOTS} tirages\n")
print(f"{'couches':<8}{'valides':>9}{'P(optimum)':>12}{'tirages val.':>14}{'rang obtenu':>13}{'rang hasard':>13}{'optimum trouve':>16}")

debut = time.time()
dernier = None
for p in COUCHES:
    meilleur = None
    for _ in range(ESSAIS):
        x0 = np.concatenate([rng.uniform(0, 0.8, p), rng.uniform(0, 0.8, p)])
        r = minimize(energie, x0, args=(p,), method="COBYLA", options={"maxiter": 150})
        if meilleur is None or r.fun < meilleur.fun:
            meilleur = r
    prob = np.abs(etat(meilleur.x, p)) ** 2
    prob /= prob.sum()
    tir = rng.choice(N, size=SHOTS, p=prob)
    tv = tir[valide[tir]]
    nv = len(tv)
    if nv > 0:
        v_best = cout_var[tv].min()
        rang = int((var_triees < v_best - 1e-12).sum()) + 1
        rang_hasard = (M + 1) / (nv + 1)
        trouve = "oui" if idx_opt in tv else "non"
        dernier = tv[np.argmin(cout_var[tv])]
    else:
        rang, rang_hasard, trouve = -1, float("nan"), "non"
    print(f"{p:<8}{prob[valide].sum()*100:>8.1f}%{prob[idx_opt]*100:>11.2f}%{nv:>14}{rang:>13}{rang_hasard:>13.1f}{trouve:>16}")

print(f"\n(Reference hasard : {valide.mean()*100:.1f}% valides ; P(optimum) brut = {100/N:.4f}%)")
if dernier is not None:
    choisis = [noms[i] for i in range(n) if (dernier >> (n - 1 - i)) & 1]
    print("Meilleur tirage valide (derniere profondeur) :", ", ".join(choisis))
print(f"Duree : {time.time()-debut:.0f} s")
