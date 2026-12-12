import sqlite3
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st


@st.cache_data(ttl=900, show_spinner=False)
@st.cache_data(ttl=300)
def _compute_sector_metrics(db_path: str = "data/bvmt.db", lookback_days: int = 90):
    conn = sqlite3.connect(db_path)
    try:
        comp = pd.read_sql_query("SELECT ticker, name, COALESCE(sector, 'Autres') AS sector FROM companies", conn)
        prices = pd.read_sql_query("SELECT ticker, date, close, volume FROM prices ORDER BY date ASC", conn)
    finally:
        conn.close()

    if comp.empty or prices.empty:
        return pd.DataFrame(), pd.DataFrame(), 0.0

    from bvmt_ost_adjuster import apply_ost_adjustments_bulk
    prices = apply_ost_adjustments_bulk(prices, price_cols=("close",), db_path=db_path)
    prices["close"] = pd.to_numeric(prices["close"], errors="coerce")
    prices["volume"] = pd.to_numeric(prices["volume"], errors="coerce").fillna(0.0)
    prices = prices.dropna(subset=["close"])
    prices = prices[prices["close"] > 0]

    unique_dates = sorted(prices["date"].unique())
    if len(unique_dates) < 2:
        return pd.DataFrame(), pd.DataFrame(), 0.0

    cutoff_date = unique_dates[-min(lookback_days, len(unique_dates))]
    p_win = prices[prices["date"] >= cutoff_date].copy()

    tun_df = p_win[p_win["ticker"] == "TUNINDEX"].sort_values("date")
    tun_perf = 0.0
    if len(tun_df) >= 2:
        tun_perf = ((tun_df["close"].iloc[-1] / tun_df["close"].iloc[0]) - 1.0) * 100.0

    comp_stocks = comp[~comp["sector"].str.lower().isin(["indice", "indices"])].copy()

    stock_stats = []
    for _, row in comp_stocks.iterrows():
        tk = row["ticker"]
        sub = p_win[p_win["ticker"] == tk].sort_values("date")
        if len(sub) < 2:
            continue
        c_first = float(sub["close"].iloc[0])
        c_last = float(sub["close"].iloc[-1])
        c_prev = float(sub["close"].iloc[-2])

        perf_period = ((c_last / c_first) - 1.0) * 100.0
        var_day = ((c_last / c_prev) - 1.0) * 100.0
        rets = sub["close"].pct_change().dropna()
        vol_ann = float(rets.std() * np.sqrt(252) * 100.0) if len(rets) >= 2 else 0.0
        cap_period = float(sub["volume"].sum())
        cap_last = float(sub["volume"].iloc[-1])

        sub_short = sub.tail(min(10, len(sub)))
        mom_short = ((float(sub_short["close"].iloc[-1]) / float(sub_short["close"].iloc[0])) - 1.0) * 100.0

        stock_stats.append({
            "ticker": tk, "name": row["name"], "sector": row["sector"],
            "close": c_last, "var_day": var_day, "perf_period": perf_period,
            "volatility": vol_ann, "cap_period": cap_period,
            "cap_last": cap_last, "mom_short": mom_short
        })

    df_stocks = pd.DataFrame(stock_stats)
    if df_stocks.empty:
        return pd.DataFrame(), pd.DataFrame(), tun_perf

    sec_rows = []
    if abs(tun_perf) < 1e-6 and float(df_stocks["cap_period"].sum()) > 0:
        _w_mkt = df_stocks["cap_period"].clip(lower=0.0)
        _p_mkt = df_stocks["perf_period"].clip(lower=-60.0, upper=60.0)
        tun_perf = float((_p_mkt * _w_mkt).sum() / _w_mkt.sum())

    for sec, grp in df_stocks.groupby("sector"):
        leader_row = grp.sort_values("perf_period", ascending=False).iloc[0]
        cap_s = float(grp["cap_period"].sum())
        _w = grp["cap_period"].clip(lower=0.0)
        _p_clean = grp["perf_period"].clip(lower=-60.0, upper=60.0)
        if float(_w.sum()) > 0:
            perf_m = float((_p_clean * _w).sum() / _w.sum())
            vol_m = float((grp["volatility"] * _w).sum() / _w.sum())
            var_d = float((grp["var_day"] * _w).sum() / _w.sum())
            mom_s = float((grp["mom_short"].clip(lower=-40.0, upper=40.0) * _w).sum() / _w.sum())
        else:
            perf_m = float(_p_clean.mean())
            vol_m = float(grp["volatility"].mean())
            var_d = float(grp["var_day"].mean())
            mom_s = float(grp["mom_short"].mean())
        rs_vs_tun = perf_m - tun_perf

        sec_rows.append({
            "Secteur": sec,
            "Nb Valeurs": int(len(grp)),
            "Var. Séance (%)": round(var_d, 2),
            "Perf. Période (%)": round(perf_m, 2),
            "Force Relative vs TUNINDEX (%)": round(rs_vs_tun, 2),
            "Momentum Court Terme (%)": round(mom_s, 2),
            "Volatilité (%)": round(vol_m, 2),
            "Capitaux Période (TND)": round(cap_s, 0),
            "Capitaux Séance (TND)": round(float(grp["cap_last"].sum()), 0),
            "Valeur Leader": f"{leader_row['ticker']} ({leader_row['perf_period']:+.1f}%)"
        })

    df_sec = pd.DataFrame(sec_rows)

    def _norm(s, invert=False):
        mn, mx = s.min(), s.max()
        if mx == mn:
            return pd.Series([50.0] * len(s), index=s.index)
        n = (s - mn) / (mx - mn) * 100.0
        return (100.0 - n) if invert else n

    s_rent = _norm(df_sec["Perf. Période (%)"], invert=False)
    s_stab = _norm(df_sec["Volatilité (%)"], invert=True)
    s_liq = _norm(np.log1p(df_sec["Capitaux Période (TND)"]), invert=False)
    df_sec["Score Global (/100)"] = (0.40 * s_rent + 0.30 * s_stab + 0.30 * s_liq).round(1)
    df_sec = df_sec.sort_values("Score Global (/100)", ascending=False).reset_index(drop=True)

    return df_sec, df_stocks, tun_perf


def render_sector_analytics_page(db_path: str = "data/bvmt.db"):
    st.markdown("### 🏛️ Intelligence & Statistiques Sectorielles BVMT")
    st.caption("Analyse comparative des 17 secteurs cotés : Rentabilité, Stabilité, Liquidité et Rotation vs TUNINDEX.")

    col_p1, col_p2 = st.columns([1.2, 2.8])
    periode_lbl = col_p1.selectbox(
        "Horizon d'analyse sectorielle",
        ["1 Mois (22 séances)", "3 Mois (65 séances)", "6 Mois (130 séances)", "1 An (250 séances)"],
        index=1, key="sec_horizon"
    )
    days_map = {"1 Mois (22 séances)": 22, "3 Mois (65 séances)": 65, "6 Mois (130 séances)": 130, "1 An (250 séances)": 250}
    df_sec, df_stocks, tun_perf = _compute_sector_metrics(db_path, days_map[periode_lbl])

    if df_sec.empty:
        st.warning("Données insuffisantes pour calculer les statistiques sectorielles.")
        return

    col_p2.info(f"📌 **Référentiel TUNINDEX sur la période :** `{tun_perf:+.2f}%` — **{len(df_sec)} secteurs** et **{len(df_stocks)} valeurs actives** analysés.")

    best_rent = df_sec.sort_values("Perf. Période (%)", ascending=False).iloc[0]
    best_stab = df_sec[df_sec["Volatilité (%)"] > 0].sort_values("Volatilité (%)", ascending=True).iloc[0] if (df_sec["Volatilité (%)"] > 0).any() else df_sec.iloc[0]
    best_liq = df_sec.sort_values("Capitaux Période (TND)", ascending=False).iloc[0]
    best_score = df_sec.iloc[0]

    def _kpi_card(col, badge, titre_val, sous_val, accent="#1e3a8a"):
        col.markdown(f"""
        <div style="background:#ffffff; border:1px solid #e2e8f0; border-left:4px solid {accent}; border-radius:8px; padding:12px 14px; min-height:92px;">
            <div style="font-size:12px; color:#64748b; font-weight:600; margin-bottom:4px;">{badge}</div>
            <div style="font-size:17px; color:#0f172a; font-weight:700; line-height:1.25; margin-bottom:4px;">{titre_val}</div>
            <div style="font-size:13px; color:{accent}; font-weight:600;">{sous_val}</div>
        </div>
        """, unsafe_allow_html=True)

    c1, c2, c3, c4 = st.columns(4)
    _kpi_card(c1, "🏆 Secteur le Plus Rentable", best_rent["Secteur"], f"{best_rent['Perf. Période (%)']:+.2f}%", "#16a34a")
    _kpi_card(c2, "🛡️ Plus Stable (Risque min)", best_stab["Secteur"], f"Volatilité : {best_stab['Volatilité (%)']:.1f}%", "#2563eb")
    _kpi_card(c3, "🔥 Plus Actif (Capitaux)", best_liq["Secteur"], f"{best_liq['Capitaux Période (TND)']:,.0f} TND".replace(",", " "), "#d97706")
    _kpi_card(c4, "⭐ Meilleur Équilibre Global", best_score["Secteur"], f"Score : {best_score['Score Global (/100)']} / 100", "#7c3aed")

    st.markdown("---")

    _opts_sector_analytics_py = [
        "🗺️ Carte Thermique des Flux (Treemap)",
        "🔄 Matrice de Rotation vs TUNINDEX",
        "📊 Classement Complet (17 Secteurs)",
        "🔍 Explorateur par Secteur"
    ]
    _sel_sector_analytics_py = st.selectbox("Vue Sectorielle", _opts_sector_analytics_py, key="mob_sector_analytics_py")

    if _opts_sector_analytics_py.index(_sel_sector_analytics_py) == 0:
        st.markdown("#### Répartition des Capitaux Échangés (Taille) et Performance (Couleur)")
        df_tree = df_sec.copy()
        df_tree["Taille_Flux"] = df_tree["Capitaux Période (TND)"].clip(lower=1000)
        fig_tree = px.treemap(
            df_tree, path=["Secteur"], values="Taille_Flux", color="Perf. Période (%)",
            color_continuous_scale=["#dc2626", "#f8fafc", "#16a34a"], color_continuous_midpoint=0.0,
            hover_data={"Perf. Période (%)": ":.2f", "Volatilité (%)": ":.2f", "Capitaux Période (TND)": ":,.0f", "Valeur Leader": True, "Taille_Flux": False}
        )
        fig_tree.update_layout(margin=dict(t=10, l=10, r=10, b=10), height=460, paper_bgcolor="white")
        st.plotly_chart(fig_tree, width='stretch')

    if _opts_sector_analytics_py.index(_sel_sector_analytics_py) == 1:
        st.markdown("#### Matrice de Rotation Sectorielle (Force Relative vs TUNINDEX & Momentum)")
        fig_rrg = px.scatter(
            df_sec, x="Force Relative vs TUNINDEX (%)", y="Momentum Court Terme (%)",
            size="Nb Valeurs", color="Score Global (/100)", text="Secteur",
            color_continuous_scale="Viridis", hover_data=["Perf. Période (%)", "Volatilité (%)", "Valeur Leader"]
        )
        fig_rrg.add_hline(y=0, line_dash="dash", line_color="#64748b")
        fig_rrg.add_vline(x=0, line_dash="dash", line_color="#64748b")
        fig_rrg.update_traces(textposition="top center")
        fig_rrg.update_layout(height=470, paper_bgcolor="white", plot_bgcolor="#f8fafc")
        st.plotly_chart(fig_rrg, width='stretch')
        st.caption("Lecture : **En haut à droite** = Secteurs Leaders | **En haut à gauche** = En amélioration (rattrapage) | **En bas à droite** = En affaiblissement | **En bas à gauche** = Retardataires.")

    if _opts_sector_analytics_py.index(_sel_sector_analytics_py) == 2:
        st.markdown("#### Comparatif Détaillé des 17 Secteurs de la Bourse de Tunis")
        st.dataframe(df_sec, width='stretch', hide_index=True)

    if _opts_sector_analytics_py.index(_sel_sector_analytics_py) == 3:
        sel_sec = st.selectbox("Choisir un secteur pour inspecter ses sociétés :", df_sec["Secteur"].tolist(), key="zoom_sec_sel")
        sub_s = df_stocks[df_stocks["sector"] == sel_sec].sort_values("perf_period", ascending=False).copy()
        sub_display = sub_s[["ticker", "name", "close", "var_day", "perf_period", "volatility", "cap_period"]].rename(columns={
            "ticker": "Code", "name": "Société", "close": "Dernier Cours (TND)",
            "var_day": "Var. Séance (%)", "perf_period": "Perf. Période (%)",
            "volatility": "Volatilité (%)", "cap_period": "Capitaux Période (TND)"
        })
        st.dataframe(sub_display, width='stretch', hide_index=True)

