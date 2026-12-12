import bvmt_guardrails as _bg
# -*- coding: utf-8 -*-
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
    from bvmt_ost_adjuster import apply_ost_adjustments_bulk
    px = apply_ost_adjustments_bulk(px, price_cols=("close",), db_path=db_path)
    px["date"] = pd.to_datetime(px["date"], errors="coerce")
    px = px.dropna(subset=["date", "close"]).drop_duplicates(["ticker", "date"]).sort_values(["ticker", "date"])
    soc["sector"] = soc["sector"].fillna("")
    return soc, px

def _covariance_lissee(X, a=None):
    X = np.asarray(X, dtype=float)
    T, k = X.shape
    if k == 1:
        return np.array([[max(float(np.var(X, ddof=1)) if T > 1 else 1e-8, 1e-8)]])
    S = np.cov(X, rowvar=False)
    d = np.where(np.sqrt(np.diag(S)) < 1e-8, 1e-8, np.sqrt(np.diag(S)))
    R = np.clip(S / np.outer(d, d), -1.0, 1.0)
    Rc = np.full((k, k), (R.sum() - k) / (k * (k - 1)))
    np.fill_diagonal(Rc, 1.0)
    if a is None:
        a = float(np.clip(0.25 + 0.55 * (k / max(T, 1)), 0.20, 0.75))
    return np.outer(d, d) * ((1.0 - a) * R + a * Rc)
def _calculer_beta_tunindex(d_ret: pd.Series, px: pd.DataFrame):
    mkt = px[px["ticker"].str.upper() == "PX1"].sort_values("date").copy()
    if len(mkt) < 20: return None
    mkt["mkt_ret"] = mkt["close"].pct_change()
    m = pd.merge(d_ret.dropna().rename("a"), mkt[["date", "mkt_ret"]].dropna(), on="date", how="inner")
    if len(m) < 15 or m["mkt_ret"].var(ddof=1) <= 1e-12: return None
    return round(float(m["a"].cov(m["mkt_ret"]) / m["mkt_ret"].var(ddof=1)), 2)

def diagnostic_titre(ticker, db_path=DB_PATH):
    ticker = str(ticker).strip().upper()
    soc, px = _charger(db_path)
    if soc[soc["ticker"].str.upper() == ticker].empty:
        return {"statut": "introuvable", "ticker": ticker, "message": f"Titre '{ticker}' introuvable."}
    d = px[px["ticker"].str.upper() == ticker].sort_values("date").copy()
    nb = len(d)
    if nb < 10:
        return {"statut": "donnees_insuffisantes", "ticker": ticker, "message": f"{ticker} : {nb} jour(s) seulement."}
    d["ret"] = d["close"].pct_change()
    d["valeur"] = d["close"] * d["volume"].fillna(0)
    pct_vol_nul = float((d["volume"].fillna(0) == 0).mean() * 100)
    pct_ret_nul = float((d["ret"].dropna() == 0).mean() * 100)
    valeur_moy = float(d["valeur"].tail(JOURS_LIQ).mean())
    taille_max = PART_MAX_VOLUME * valeur_moy
    rets_val = d["ret"].dropna()
    rets_act = d.loc[d["volume"].fillna(0) > 0, "ret"].dropna()
    rets_ref = rets_act if len(rets_act) >= 15 else rets_val
    vol_ann = round(float(rets_ref.std(ddof=1)) * np.sqrt(252) * 100, 2) if len(rets_ref) > 1 else 0.0
    q05 = float(np.percentile(rets_val, 5)) if len(rets_val) >= 10 else 0.0
    var_95 = round(abs(min(q05, 0.0)) * 100, 2)
    tail = rets_val[rets_val <= q05] if len(rets_val) >= 10 else pd.Series(dtype=float)
    cvar_95 = round(abs(float(tail.mean())) * 100, 2) if len(tail) > 0 else var_95
    max_dd = round(abs(float(((d["close"] - d["close"].cummax()) / d["close"].cummax()).min())) * 100, 2)
    actifs = d[(d["valeur"] > 0) & d["ret"].notna()]
    amihud = round(float((actifs["ret"].abs() / (actifs["valeur"] / 1e6)).mean()), 4) if len(actifs) >= 5 else None
    beta = _calculer_beta_tunindex(d.set_index("date")["ret"], px)
    niveau = "liquide" if (valeur_moy >= 100000 and pct_vol_nul <= 10) else ("moyennement liquide" if valeur_moy >= 20000 else "peu liquide")
    b_txt = f" | B\u00eata TUNINDEX : {beta:.2f}" if beta is not None else ""
    a_txt = f" | Amihud : {amihud:.3f}" if amihud is not None else ""
    msg = (f"{ticker} : {niveau}. Sur {nb}j, {pct_vol_nul:.0f}% sans volume. Moy. ({JOURS_LIQ}j) : ~{valeur_moy:,.0f} TND/j (pos. max ~{taille_max:,.0f} TND). "
           f"Vol. ann. : {vol_ann:.1f}% | VaR 95% : -{var_95:.2f}% | MaxDD : -{max_dd:.1f}%{b_txt}{a_txt}.")
    statut = "ok" if nb >= MIN_JOURS else "donnees_insuffisantes"
    return {"statut": statut, "ticker": ticker, "niveau": niveau, "nb_jours": nb, "pct_volume_nul": pct_vol_nul,
            "pct_rendement_nul": pct_ret_nul, "montant_moyen_tnd": valeur_moy, "position_max_tnd": taille_max,
            "volatilite_annuelle_pct": vol_ann, "var_95_pct": var_95, "cvar_95_pct": cvar_95,
            "max_drawdown_pct": max_dd, "beta_tunindex": beta, "amihud_illiq": amihud, "message": msg}

def selection_portefeuille(k=5, capital=100000, n_candidats=16, db_path=DB_PATH):
    soc, px = _charger(db_path)
    actions = set(soc[soc["sector"] != "Indice"]["ticker"])
    nb = px.groupby("ticker")["close"].count()
    fiables = [t for t in nb[nb >= MIN_JOURS].index if t in actions]
    if len(fiables) < k:
        return {"statut": "donnees_insuffisantes", "message": f"Seulement {len(fiables)} titres fiables (< {k})."}
    d = px[px["ticker"].isin(fiables)].copy()
    d["valeur"] = d["close"] * d["volume"].fillna(0)
    close = d.pivot(index="date", columns="ticker", values="close").sort_index().ffill()
    ret_1d = close.pct_change().iloc[1:].fillna(0)
    ret_3d = (close.pct_change(3).iloc[3:] / np.sqrt(3.0)).fillna(0)
    val = d.pivot(index="date", columns="ticker", values="valeur").sort_index().reindex(index=ret_1d.index, columns=ret_1d.columns).fillna(0)
    titres, val_moy = np.array(ret_1d.columns), val.tail(JOURS_LIQ).mean().values
    eligibles = np.where(val_moy >= (capital / k) / PART_MAX_VOLUME)[0]
    if len(eligibles) < k:
        return {"statut": "donnees_insuffisantes", "message": f"Seulement {len(eligibles)} titres assez liquides."}
    cand = titres[eligibles[np.argsort(val_moy[eligibles])[::-1][:n_candidats]]]
    Sigma = 0.70 * _covariance_lissee(ret_1d[cand].values) + 0.30 * (_covariance_lissee(ret_3d[cand].values) if len(ret_3d) >= 20 else _covariance_lissee(ret_1d[cand].values))
    combos = list(itertools.combinations(range(len(cand)), k))
    var = np.array([Sigma[np.ix_(c, c)].sum() / (k ** 2) for c in combos])
    choisis = [str(cand[i]) for i in combos[int(np.argmin(var))]]
    risque, risque_top = float(np.sqrt(var.min())) * 100, float(np.sqrt(var[combos.index(tuple(range(k)))])) * 100
    noms = dict(zip(soc["ticker"], soc["name"]))
    msg = f"S\u00e9lection de {k} titres ({capital/k:,.0f} TND/ligne) : {', '.join(choisis)}. Risque/j : {risque:.2f}% ({risque*np.sqrt(252):.1f}%/an, vs {risque_top:.2f}%/j top liquides). {AVERTISSEMENT}"
    return {"statut": "ok", "titres": choisis, "noms": [noms.get(t, t) for t in choisis], "risque_journalier_pct": risque, "risque_annuel_pct": round(risque*np.sqrt(252), 2), "risque_top_liquides_pct": risque_top, "nb_jours": len(ret_1d), "nb_candidats": len(cand), "nb_titres_eligibles": int(len(eligibles)), "message": msg, "avertissement": AVERTISSEMENT}

if __name__ == "__main__":
    for code in ["SFBT", "BIAT", "PX1", "XXXX"]: print(diagnostic_titre(code)["message"], "\n")
    print(selection_portefeuille()["message"], "\n")

def radar_anomalies_bvmt(jours_recents=5, fenetre_ref=20, db_path=DB_PATH):
    """Detecte les anomalies de volume (RVOL), de prix (Z-score) et reveils de titres dormants sur les 5 dernieres seances."""
    soc, px = _charger(db_path)
    actions = soc[soc["sector"] != "Indice"].set_index("ticker")
    alertes = []
    for tk, g in px[px["ticker"].isin(actions.index)].groupby("ticker"):
        g = g.sort_values("date").copy()
        if len(g) < fenetre_ref + jours_recents: continue
        g["ret"] = g["close"].pct_change()
        g["val_tnd"] = g["close"] * g["volume"].fillna(0)
        hist, rec = g.iloc[-(fenetre_ref + jours_recents):-jours_recents], g.iloc[-jours_recents:]
        vol_moy_hist = float(hist["val_tnd"].mean())
        pct_nul_hist = float((hist["volume"].fillna(0) == 0).mean() * 100)
        std_ret = float(hist.loc[hist["volume"].fillna(0) > 0, "ret"].std(ddof=1)) if (hist["volume"].fillna(0) > 0).sum() >= 5 else float(hist["ret"].std(ddof=1))
        for _, r in rec.iterrows():
            val_j, ret_j = float(r["val_tnd"]), float(r["ret"]) if pd.notna(r["ret"]) else 0.0
            rvol = round(val_j / vol_moy_hist, 2) if vol_moy_hist >= 5000 else 0.0
            z_ret = round(ret_j / std_ret, 2) if (std_ret and std_ret > 1e-6) else 0.0
            motifs = []
            if rvol >= 2.5 and val_j >= 25000: motifs.append(f"Pic volume x{rvol:.1f} ({val_j:,.0f} TND)")
            if abs(z_ret) >= 2.0 and val_j >= 10000: motifs.append(f"Variation inhabituelle {ret_j*100:+.2f}% (Z={z_ret:+.1f})")
            if pct_nul_hist >= 70.0 and val_j >= 15000: motifs.append(f"R\u00e9veil titre dormant ({pct_nul_hist:.0f}% s\u00e9ances nulles)")
            if motifs:
                alertes.append({"date": r["date"].strftime("%Y-%m-%d"), "ticker": tk, "nom": actions.loc[tk, "name"], "secteur": actions.loc[tk, "sector"], "cours": round(float(r["close"]), 3), "var_pct": round(ret_j * 100, 2), "volume_tnd": round(val_j, 0), "rvol": rvol, "z_score": z_ret, "signaux": " | ".join(motifs)})
    return sorted(alertes, key=lambda x: (x["date"], max(x["rvol"], abs(x["z_score"]))), reverse=True)
