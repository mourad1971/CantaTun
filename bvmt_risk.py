"""Module d'analyse de risque BVMT : liquidite et selection a correlations lissees."""
import sqlite3, itertools
import numpy as np
import pandas as pd

DB_PATH = "data/bvmt.db"
MIN_JOURS, LISSAGE, PART_MAX_VOLUME, JOURS_LIQ = 40, 0.4, 0.20, 20
AVERTISSEMENT = "Analyse statistique sur un historique court (environ trois mois) : elle ne constitue pas un conseil en investissement."

def _charger(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    try:
        soc = pd.read_sql_query("SELECT ticker, name, sector FROM companies", conn)
        px = pd.read_sql_query("SELECT ticker, date, close, volume FROM prices", conn)
    finally:
        conn.close()
    px["date"] = pd.to_datetime(px["date"], errors="coerce")
    px = px.dropna(subset=["date", "close"]).drop_duplicates(["ticker", "date"]).sort_values(["ticker", "date"])
    soc["sector"] = soc["sector"].fillna("")
    return soc, px

def _covariance_lissee(X, a=LISSAGE):
    S = np.cov(X, rowvar=False)
    d = np.where(np.sqrt(np.diag(S)) < 1e-8, 1e-8, np.sqrt(np.diag(S)))
    R = S / np.outer(d, d)
    k = len(d)
    rbar = (R.sum() - k) / (k * (k - 1))
    Rc = np.full((k, k), rbar)
    np.fill_diagonal(Rc, 1.0)
    return np.outer(d, d) * ((1 - a) * R + a * Rc)

def diagnostic_titre(ticker, db_path=DB_PATH):
    ticker = str(ticker).strip().upper()
    soc, px = _charger(db_path)
    fiche = soc[soc["ticker"].str.upper() == ticker]
    if fiche.empty:
        return {"statut": "inconnu", "ticker": ticker, "message": f"Le code {ticker} n'existe pas dans la base BVMT."}
    if (fiche["sector"] == "Indice").any():
        return {"statut": "non_applicable", "ticker": ticker, "message": f"{ticker} est un indice et non une action : pas d'analyse de liquidite possible."}
    d = px[px["ticker"].str.upper() == ticker].copy()
    nb = len(d)
    if nb < 5:
        return {"statut": "donnees_insuffisantes", "ticker": ticker, "nb_jours": nb, "message": f"Donnees insuffisantes pour {ticker} : {nb} jour(s) de cours seulement, aucune mesure fiable n'est possible."}
    d["ret"] = d["close"].pct_change()
    d["valeur"] = d["close"] * d["volume"].fillna(0)
    pct_vol_nul = float((d["volume"].fillna(0) == 0).mean() * 100)
    pct_ret_nul = float((d["ret"].dropna() == 0).mean() * 100)
    valeur_moy = float(d["valeur"].tail(JOURS_LIQ).mean())
    taille_max = PART_MAX_VOLUME * valeur_moy
    niveau = "liquide" if (valeur_moy >= 100000 and pct_vol_nul <= 10) else ("moyennement liquide" if valeur_moy >= 20000 else "peu liquide")
    msg = (f"{ticker} : {niveau}. Sur {nb} jours de cours, {pct_vol_nul:.0f} % des seances sans volume et {pct_ret_nul:.0f} % sans variation de prix. "
           f"Montant moyen echange ({JOURS_LIQ} derniers jours) : ~{valeur_moy:,.0f} TND/j. Position max recommandee : ~{taille_max:,.0f} TND.")
    statut = "ok"
    if nb < MIN_JOURS:
        statut = "donnees_insuffisantes"
        msg += f" Attention : seulement {nb} jours de cours (minimum {MIN_JOURS} requis), chiffres indicatifs."
    return {"statut": statut, "ticker": ticker, "niveau": niveau, "nb_jours": nb, "pct_volume_nul": pct_vol_nul, "pct_rendement_nul": pct_ret_nul, "montant_moyen_tnd": valeur_moy, "position_max_tnd": taille_max, "message": msg}


def selection_portefeuille(k=5, capital=100000, n_candidats=16, db_path=DB_PATH):
    soc, px = _charger(db_path)
    actions = set(soc[soc["sector"] != "Indice"]["ticker"])
    nb = px.groupby("ticker")["close"].count()
    fiables = [t for t in nb[nb >= MIN_JOURS].index if t in actions]
    if len(fiables) < k:
        return {"statut": "donnees_insuffisantes",
                "message": f"Donnees insuffisantes : seulement {len(fiables)} titre(s) ont au moins {MIN_JOURS} jours de cours, il en faut au moins {k}."}

    d = px[px["ticker"].isin(fiables)].copy()
    d["valeur"] = d["close"] * d["volume"].fillna(0)
    close = d.pivot(index="date", columns="ticker", values="close").sort_index().ffill()
    ret = close.pct_change().iloc[1:].fillna(0)
    valeur = (d.pivot(index="date", columns="ticker", values="valeur").sort_index()
                .reindex(index=ret.index, columns=ret.columns).fillna(0))
    titres = np.array(ret.columns)
    val_moy = valeur.tail(JOURS_LIQ).mean().values

    minimum = (capital / k) / PART_MAX_VOLUME
    eligibles = np.where(val_moy >= minimum)[0]
    if len(eligibles) < k:
        return {"statut": "donnees_insuffisantes",
                "message": f"Avec {capital:,.0f} TND reparti sur {k} lignes, seulement {len(eligibles)} titre(s) sont assez liquides (minimum {minimum:,.0f} TND/j). Baissez le capital ou le nombre de lignes."}

    idx = eligibles[np.argsort(val_moy[eligibles])[::-1][:n_candidats]]
    cand = titres[idx]
    Sigma = _covariance_lissee(ret[cand].values)
    combos = list(itertools.combinations(range(len(cand)), k))
    var = np.array([Sigma[np.ix_(c, c)].sum() / k**2 for c in combos])
    best = combos[int(np.argmin(var))]
    choisis = [str(cand[i]) for i in best]
    top = tuple(range(k))
    risque = float(np.sqrt(var.min()) * 100)
    risque_top = float(np.sqrt(var[combos.index(top)]) * 100)

    noms = dict(zip(soc["ticker"], soc["name"]))
    msg = (f"Selection de {k} titres a poids egaux ({capital/k:,.0f} TND/ligne) parmi les {len(cand)} plus liquides : {', '.join(choisis)}. "
           f"Risque journalier estime : {risque:.2f} % (contre {risque_top:.2f} % pour les {k} plus liquides). {AVERTISSEMENT}")
    return {"statut": "ok", "titres": choisis, "noms": [noms.get(t, t) for t in choisis],
            "risque_journalier_pct": risque, "risque_top_liquides_pct": risque_top,
            "nb_jours": len(ret), "nb_candidats": len(cand), "nb_titres_liquides": int(len(eligibles)),
            "message": msg, "avertissement": AVERTISSEMENT}

if __name__ == "__main__":
    for code in ["SFBT", "SIMPA", "PX1", "XXXX"]:
        print(diagnostic_titre(code)["message"], "\n")
    print(selection_portefeuille()["message"], "\n")
    print(selection_portefeuille(capital=50000000)["message"])
