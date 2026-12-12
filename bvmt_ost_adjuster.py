# -*- coding: utf-8 -*-
"""Formules officielles d'ajustement des cours BVMT (Dividendes, DA, DPS, Split)."""

def calc_dividend_adjustment(c_veille: float, dividende: float) -> dict:
    if c_veille <= 0 or dividende < 0 or dividende >= c_veille:
        raise ValueError("Parametres dividende invalides.")
    c_adj = round(c_veille - dividende, 3)
    k = round(c_adj / c_veille, 8)
    return {"type": "DIVIDENDE", "c_veille": c_veille, "c_ajuste": c_adj, "droit": round(dividende, 3), "facteur_k": k}

def calc_attribution_adjustment(c_veille: float, n_anc: float, m_nouv: float) -> dict:
    if c_veille <= 0 or n_anc <= 0 or m_nouv <= 0:
        raise ValueError("Parite d'attribution invalide.")
    k = round(n_anc / (n_anc + m_nouv), 8)
    c_adj = round(c_veille * k, 3)
    da = round(c_veille - c_adj, 3)
    return {"type": "ATTRIBUTION_DA", "c_veille": c_veille, "c_ajuste": c_adj, "droit": da, "facteur_k": k}

def calc_subscription_adjustment(c_veille: float, n_anc: float, m_nouv: float, prix_emission: float, jouissance: float = 0.0) -> dict:
    if c_veille <= 0 or n_anc <= 0 or m_nouv <= 0 or prix_emission < 0:
        raise ValueError("Parametres de souscription invalides.")
    c_adj = round((n_anc * c_veille + m_nouv * (prix_emission + jouissance)) / (n_anc + m_nouv), 3)
    dps = round(max(0.0, c_veille - c_adj), 3)
    k = round(c_adj / c_veille, 8)
    return {"type": "SOUSCRIPTION_DPS", "c_veille": c_veille, "c_ajuste": c_adj, "droit": dps, "facteur_k": k}

def calc_split_adjustment(c_veille: float, ratio: float) -> dict:
    if c_veille <= 0 or ratio <= 0:
        raise ValueError("Ratio de split invalide.")
    k = round(1.0 / ratio, 8)
    c_adj = round(c_veille * k, 3)
    return {"type": "SPLIT", "c_veille": c_veille, "c_ajuste": c_adj, "droit": 0.0, "facteur_k": k}
import sqlite3
import pandas as pd

def init_ost_table(db_path: str = "data/bvmt.db") -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS ost_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, ticker TEXT NOT NULL, ex_date TEXT NOT NULL,
            ost_type TEXT NOT NULL, c_veille REAL NOT NULL, c_ajuste REAL NOT NULL,
            droit REAL NOT NULL, facteur_k REAL NOT NULL, details TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")

def save_ost_event(ticker: str, ex_date: str, res: dict, details: str = "", db_path: str = "data/bvmt.db") -> None:
    init_ost_table(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "INSERT INTO ost_events (ticker, ex_date, ost_type, c_veille, c_ajuste, droit, facteur_k, details) VALUES (?,?,?,?,?,?,?,?)",
            (ticker.upper().strip(), ex_date, res["type"], res["c_veille"], res["c_ajuste"], res["droit"], res["facteur_k"], details),
        )

def apply_ost_adjustments(df: pd.DataFrame, ticker: str, date_col: str = "date", price_cols: tuple = ("open", "high", "low", "close"), db_path: str = "data/bvmt.db") -> pd.DataFrame:
    if df is None or df.empty:
        return df
    init_ost_table(db_path)
    with sqlite3.connect(db_path) as conn:
        events = conn.execute("SELECT ex_date, facteur_k FROM ost_events WHERE UPPER(ticker) = ? ORDER BY ex_date", (ticker.upper().strip(),)).fetchall()
    if not events:
        return df
    out = df.copy()
    dates = out[date_col].astype(str)
    for ex_date, k in events:
        mask = dates < str(ex_date)
        for col in price_cols:
            if col in out.columns:
                out.loc[mask, col] = (pd.to_numeric(out.loc[mask, col], errors="coerce") * float(k)).round(3)
    return out
def render_ost_calculator_ui(db_path: str = "data/bvmt.db") -> None:
    import streamlit as st
    st.markdown("<style>[data-testid='stExpander'] summary{background:#F0F6FF!important;border-left:4px solid #1D4ED8!important;border-radius:6px!important;font-weight:600!important;}</style>", unsafe_allow_html=True)
    with st.expander("📐 Ajustement Officiel des Cours BVMT (Dividendes, DA, DPS, Split)", expanded=False):
        c1, c2, c3 = st.columns([1.1, 1.4, 1.1])
        px_map = {}
        try:
            with sqlite3.connect(db_path) as _c:
                rows = _c.execute("SELECT p.ticker, p.close FROM prices p JOIN (SELECT ticker, MAX(date) md FROM prices GROUP BY ticker) m ON p.ticker=m.ticker AND p.date=m.md WHERE p.close > 0 ORDER BY p.ticker").fetchall()
                px_map = {str(r[0]).upper(): round(float(r[1]), 3) for r in rows}
        except Exception:
            px_map = {}
        tks = sorted(px_map.keys()) or ["BIAT"]
        def_idx = tks.index("BIAT") if "BIAT" in tks else 0
        tk = c1.selectbox("Valeur (Ticker BVMT)", tks, index=def_idx, key="ost_tk")
        real_px = px_map.get(tk, 95.000)
        if st.session_state.get("ost_last_tk") != tk:
            st.session_state["ost_last_tk"] = tk
            st.session_state["ost_cv"] = float(real_px)
        op = c2.selectbox("Type d'op\u00e9ration (OST)", ["D\u00e9tachement Dividende", "Attribution Gratuite (DA)", "Souscription Num\u00e9raire (DPS)", "Division Nominal (Split)"], key="ost_op")
        cv = c3.number_input("Cours veille C (TND)", min_value=0.001, value=float(real_px), step=0.010, format="%.3f", key="ost_cv")
        if op == "Détachement Dividende":
            d = st.number_input("Dividende brut D (TND)", min_value=0.001, value=5.500, step=0.010, format="%.3f", key="ost_div")
            res = calc_dividend_adjustment(cv, d) if d < cv else None
        elif op == "Attribution Gratuite (DA)":
            na, mn = st.columns(2)
            n = na.number_input("Actions anciennes (n)", min_value=1.0, value=5.0, step=1.0, key="ost_da_n")
            m = mn.number_input("Actions nouvelles gratuites (m)", min_value=1.0, value=1.0, step=1.0, key="ost_da_m")
            res = calc_attribution_adjustment(cv, n, m)
        elif op == "Souscription Numéraire (DPS)":
            s1, s2, s3, s4 = st.columns(4)
            n = s1.number_input("Anciennes (n)", min_value=1.0, value=4.0, step=1.0, key="ost_dps_n")
            m = s2.number_input("Nouvelles (m)", min_value=1.0, value=1.0, step=1.0, key="ost_dps_m")
            pe = s3.number_input("Prix émission Pe", min_value=0.0, value=60.000, step=0.100, format="%.3f", key="ost_dps_pe")
            j = s4.number_input("Diff. jouissance J", min_value=0.0, value=0.000, step=0.010, format="%.3f", key="ost_dps_j")
            res = calc_subscription_adjustment(cv, n, m, pe, j)
        else:
            sp1, sp2 = st.columns(2)
            n = sp1.number_input("Actions anciennes (n)", min_value=1.0, value=1.0, step=1.0, key="ost_sp_n")
            m = sp2.number_input("Actions nouvelles (m)", min_value=1.0, value=3.0, step=1.0, key="ost_sp_m")
            res = calc_split_adjustment(cv, m / n)
        if st.button("Calculer l'ajustement BVMT", key="btn_calc_ost", type="primary"):
            st.session_state["ost_calc_done"] = True
        if res and st.session_state.get("ost_calc_done", True):
            m1, m2, m3 = st.columns(3)
            m1.metric("Cours th\u00e9orique ajust\u00e9", f"{res['c_ajuste']:.3f} TND")
            m2.metric("Valeur th\u00e9orique Droit / Div.", f"{res['droit']:.3f} TND")
            m3.metric("Facteur historique k", f"{res['facteur_k']:.6f}")
            q_det = st.number_input("Vos titres d\u00e9tenus (impact position & rompus)", min_value=0, value=0, step=1, key="ost_q_det")
            if q_det > 0:
                if op == "D\u00e9tachement Dividende":
                    st.info(f"Position ({q_det} titres) : Dividende brut total = **{q_det * res['droit']:.3f} TND** (Net 90% = **{q_det * res['droit'] * 0.9:.3f} TND**).")
                elif op == "Division Nominal (Split)":
                    st.info(f"Position ({q_det} titres) : Nouveau nombre de titres = **{q_det * (m / n):g}** action(s) au cours ajust\u00e9 de **{res['c_ajuste']:.3f} TND**.")
                else:
                    act_ent, rompus = int((q_det * m) // n), int(q_det % n)
                    manq = int(n - rompus) if rompus > 0 else 0
                    st.info(f"Position ({q_det} titres) : **{act_ent}** action(s) enti\u00e8re(s) + **{rompus}** droit(s) en rompus (vente : **{rompus * res['droit']:.3f} TND** ou achat de **{manq}** droit(s) pour **{manq * res['droit']:.3f} TND**).")
            ex_d = st.date_input("Date de détachement (Ex-Date)", key="ost_ex_date")
            if st.button("💾 Enregistrer l'ajustement OST dans la base BVMT", key="btn_save_ost"):
                save_ost_event(tk, str(ex_d), res, op, db_path)
                st.success(f"OST {op} enregistrée pour {tk} (facteur k = {res['facteur_k']:.6f}).")

def apply_ost_adjustments_bulk(df: pd.DataFrame, ticker_col: str = "ticker", date_col: str = "date", price_cols: tuple = ("open", "high", "low", "close"), db_path: str = "data/bvmt.db") -> pd.DataFrame:
    if df is None or df.empty or ticker_col not in df.columns:
        return df
    out = df.copy()
    for tk in out[ticker_col].dropna().unique():
        mask = out[ticker_col] == tk
        out.loc[mask] = apply_ost_adjustments(out.loc[mask], str(tk), date_col=date_col, price_cols=price_cols, db_path=db_path)
    return out
