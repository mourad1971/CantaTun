from bvmt_labels import fmt_tk as _fmt_tk
import sqlite3
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st


@st.cache_data(ttl=900, show_spinner=False)
def _load_returns_matrix(db_path: str, tickers: tuple):
    if not tickers:
        return pd.DataFrame(), {}
    conn = sqlite3.connect(db_path)
    try:
        ph = ",".join("?" for _ in tickers)
        df = pd.read_sql_query(
            f"SELECT ticker, date, close, COALESCE(volume, 0) AS volume FROM prices WHERE ticker IN ({ph}) ORDER BY date ASC",
            conn,
            params=list(tickers)
        )
    finally:
        conn.close()
    if df.empty:
        return pd.DataFrame(), {}
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df["volume"] = pd.to_numeric(df["volume"], errors="coerce").fillna(0.0)
    df = df.dropna(subset=["close"])
    df = df[df["close"] > 0]

    piv = df.pivot_table(index="date", columns="ticker", values="close").sort_index().ffill().dropna()
    rets = piv.pct_change().dropna()
    liq_scores = {}
    for tk in tickers:
        sub_v = df[df["ticker"] == tk]["volume"].tail(30)
        avg_v = float(sub_v.mean()) if not sub_v.empty else 0.0
        liq_scores[tk] = min(100, int(round(np.log1p(avg_v) * 8.5)))
    return rets, liq_scores


def render_ucits_markowitz_tab(db_path: str = "data/bvmt.db", current_positions_df: pd.DataFrame = None):
    st.markdown("###### ⚖️ Optimisation Quantitative de Portefeuille — Frontière Efficiente de Markowitz & Normes UCITS (5 / 10 / 40)")
    st.caption("Allocation optimale ajustée du risque (taux sans risque BCT = 7,00 %), contrôle automatique des plafonds prudentiels UCITS et score de liquidité BVMT.")

    # Récupérer les lignes actuelles du portefeuille ou proposer une sélection libre
    default_tks = []
    current_weights = {}
    total_val = 50000.0
    if current_positions_df is not None and not current_positions_df.empty:
        col_tk = next((c for c in ["Valeur", "ticker", "Code"] if c in current_positions_df.columns), None)
        col_val = next((c for c in ["Valeur de marché", "val_marche", "value"] if c in current_positions_df.columns), None)
        if col_tk and col_val:
            sub_p = current_positions_df[[col_tk, col_val]].copy()
            sub_p[col_val] = pd.to_numeric(sub_p[col_val], errors="coerce").fillna(0.0)
            sub_p = sub_p[sub_p[col_val] > 0]
            if not sub_p.empty:
                total_val = float(sub_p[col_val].sum())
                default_tks = [str(x).strip() for x in sub_p[col_tk].tolist()]
                for _, r in sub_p.iterrows():
                    current_weights[str(r[col_tk]).strip()] = float(r[col_val]) / total_val

    conn = sqlite3.connect(db_path)
    try:
        all_tks = [str(r) if not isinstance(r, tuple) else str(r.__getitem__(0)) for r in conn.execute("SELECT DISTINCT ticker FROM prices WHERE ticker != 'TUNINDEX' ORDER BY ticker").fetchall()]
    finally:
        conn.close()

    if not default_tks:
        default_tks = [t for t in ["BIAT", "SFBT", "DELICE", "BT", "SAH", "SOTET", "TJARI", "TLNET", "AB", "AL", "ARTES", "ADWYA"] if t in all_tks][:5]

    c_sel1, c_sel2 = st.columns([2.6, 1.2])
    c_sel1.markdown("**Panier de valeurs BVMT à optimiser (minimum 3 titres) :**")
    _def_tks = [t for t in default_tks if t in all_tks]
    if hasattr(c_sel1, "pills"):
        sel_tks = c_sel1.pills("Panier de valeurs BVMT", options=all_tks, default=_def_tks, selection_mode="multi", label_visibility="collapsed", key="ucits_tks_pills")
    else:
        sel_tks = c_sel1.multiselect("Panier de valeurs BVMT", options=all_tks, default=_def_tks, label_visibility="collapsed", key="ucits_tks_sel", format_func=_fmt_tk)
    max_cap_pct = c_sel2.slider("Plafond max par ligne UCITS (%)", 5, 25, 10, 1, key="ucits_max_cap")

    if len(sel_tks) < 3:
        st.info("Sélectionnez au moins **3 valeurs cotées** pour lancer le calcul de la frontière efficiente et l'audit UCITS.")
        return

    rets, liq_scores = _load_returns_matrix(db_path, tuple(sorted(sel_tks)))
    if rets.empty or len(rets) < 20 or len(rets.columns) < 3:
        st.warning("Historique de cotation commun insuffisant pour certaines valeurs sélectionnées.")
        return

    valid_tks = list(rets.columns)
    n_assets = len(valid_tks)
    mu = rets.mean().values * 252.0
    cov = rets.cov().values * 252.0
    rf = 0.07

    # 1. Audit UCITS sur le portefeuille actuel
    if current_weights:
        w_cur = np.array([current_weights.get(t, 0.0) for t in valid_tks])
        if w_cur.sum() > 0:
            w_cur = w_cur / w_cur.sum()
        else:
            w_cur = np.ones(n_assets) / n_assets
    else:
        w_cur = np.ones(n_assets) / n_assets

    max_line_pct = float(w_cur.max() * 100.0)
    sum_over_5_pct = float(w_cur[w_cur > 0.05].sum() * 100.0)
    ucits_ok = (max_line_pct <= float(max_cap_pct) + 0.05) and (sum_over_5_pct <= 40.05)

    # 2. Simulation Monte Carlo vectorisee de 2 500 portefeuilles sous contrainte de plafond UCITS (< 15 ms)
    rng = np.random.default_rng(42)
    cap_dec = max_cap_pct / 100.0
    raw_w = rng.dirichlet(np.ones(n_assets), size=2500)
    # Projeter iterativement sur le plafond maximal par ligne
    for _ in range(8):
        over = raw_w > cap_dec
        if not over.any():
            break
        raw_w = np.minimum(raw_w, cap_dec)
        rem = 1.0 - raw_w.sum(axis=1, keepdims=True)
        under = (raw_w < cap_dec - 1e-6).astype(float)
        denom = np.maximum(under.sum(axis=1, keepdims=True), 1.0)
        raw_w += rem * (under / denom)
    raw_w = raw_w / raw_w.sum(axis=1, keepdims=True)

    port_rets = raw_w @ mu
    port_vols = np.sqrt(np.einsum("ij,jk,ik->i", raw_w, cov, raw_w))
    port_sharpes = (port_rets - rf) / np.maximum(port_vols, 1e-6)
    best_idx = int(np.argmax(port_sharpes))
    w_opt = raw_w[best_idx]

    cur_ret = float(w_cur @ mu)
    cur_vol = float(np.sqrt(w_cur @ cov @ w_cur))
    cur_sharpe = (cur_ret - rf) / max(cur_vol, 1e-6)
    avg_liq = int(round(sum(w_cur[i] * liq_scores.get(valid_tks[i], 50) for i in range(n_assets))))

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Conformité UCITS", "✅ CONFORME" if ucits_ok else "⚠️ DÉPASSEMENT", f"Max ligne : {max_line_pct:.1f} %")
    m2.metric("Ratio de Sharpe Actuel", f"{cur_sharpe:.2f}", f"Sharpe Optimal : {port_sharpes[best_idx]:.2f}")
    m3.metric("Rendement / Risque", f"{cur_ret*100:.1f} % / {cur_vol*100:.1f} %", f"Optimal : {port_rets[best_idx]*100:.1f} %")
    m4.metric("Liquidité BVMT", f"{avg_liq} / 100", f"Somme lignes >5% : {sum_over_5_pct:.1f} %")

    # Graphique Frontiere Efficiente de Markowitz
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=port_vols * 100.0, y=port_rets * 100.0, mode="markers",
        marker=dict(size=5, color=port_sharpes, colorscale="Blues", showscale=True, colorbar=dict(title="Sharpe", tickformat=".2f", len=0.75)),
        name="Portefeuilles Admissibles UCITS"
    ))
    fig.add_trace(go.Scatter(
        x=[cur_vol * 100.0], y=[cur_ret * 100.0], mode="markers+text",
        marker=dict(size=14, color="#f59e0b", symbol="diamond"),
        text=["Portefeuille Actuel"], textposition="top center", name="Allocation Actuelle"
    ))
    fig.add_trace(go.Scatter(
        x=[port_vols[best_idx] * 100.0], y=[port_rets[best_idx] * 100.0], mode="markers+text",
        marker=dict(size=15, color="#10b981", symbol="star"),
        text=["Optimal Sharpe (UCITS)"], textposition="top center", name="Optimal Markowitz UCITS"
    ))
    fig.update_layout(
        title="Frontière Efficiente de Markowitz sous Contrainte Prudentielle UCITS",
        xaxis_title="Volatilité Annualisée (%)", yaxis_title="Rendement Annualisé Espéré (%)",
        height=430, margin=dict(l=20, r=20, t=78, b=20), template="plotly_white", legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0)
    )
    st.plotly_chart(fig, width='stretch')

    # Tableau de Reequilibrage Actionnable en Dinars Tunisiens
    st.markdown("###### 📋 Plan de Rééquilibrage Recommandé (Allocation Actuelle vs Optimale UCITS)")
    rows_reb = []
    for i, tk in enumerate(valid_tks):
        p_act = w_cur[i] * 100.0
        p_opt = w_opt[i] * 100.0
        delta_dt = (w_opt[i] - w_cur[i]) * total_val
        action = "🟢 Renforcer" if delta_dt > 150 else ("🔴 Alléger" if delta_dt < -150 else "⚪ Conserver")
        rows_reb.append({
            "Valeur": tk,
            "Poids Actuel (%)": round(p_act, 2),
            "Poids Optimal UCITS (%)": round(p_opt, 2),
            "Écart (DT)": round(delta_dt, 0),
            "Action Suggérée": action,
            "Liquidité (/100)": liq_scores.get(tk, 50)
        })
    st.dataframe(pd.DataFrame(rows_reb).sort_values("Poids Optimal UCITS (%)", ascending=False), width='stretch', hide_index=True)



