import bvmt_guardrails as _bg
import os, sqlite3
import numpy as np, pandas as pd, plotly.express as px, streamlit as st, market_sync

@st.cache_data(ttl=45, show_spinner=False)
def _load_live_optiq_df() -> pd.DataFrame:
    rows = []
    for it in market_sync.fetch_optiq_market_snapshot():
        ref = it.get("referentiel") or {}
        grp = str(ref.get("valGroup") or "")
        last = float(it.get("last") or it.get("close") or 0.0)
        bid = float(it.get("bid") or 0.0)
        ask = float(it.get("ask") or 0.0)
        bids_q, asks_q = int(it.get("bidsQty") or 0), int(it.get("asksQty") or 0)
        tot_ob = bids_q + asks_q
        imb = ((bids_q - asks_q) / tot_ob * 100.0) if tot_ob > 0 else 0.0
        rows.append({
            "Ticker": ref.get("ticker") or "",
            "Societe": ref.get("stockName") or "",
            "Groupe": "Continu (11)" if grp == "11" else ("Fixing (12)" if grp == "12" else f"Groupe {grp}"),
            "Dernier": round(last, 3),
            "Var_%": round(float(it.get("change") or 0.0), 2),
            "Capitaux_TND": round(float(it.get("caps") or 0.0), 2),
            "Volume": int(it.get("quantity") or 0),
            "Transactions": int(it.get("tradeCount") or 0),
            "Achat": 0.0 if bid > 10000 else round(bid, 3),
            "Vente": 0.0 if ask > 10000 else round(ask, 3),
            "Pression_Achat_%": round(imb, 1),
        })
    df = pd.DataFrame(rows)
    return df.sort_values(by=["Capitaux_TND", "Ticker"], ascending=[False, True]).reset_index(drop=True) if not df.empty else df

def render_bvm_analytics_pro():
    st.markdown("""<div style="background:linear-gradient(135deg,#0f294a,#1a4b84);padding:1.2rem 1.5rem;border-radius:12px;color:white;margin-bottom:1rem;">
    <h2 style="margin:0;color:white;">?? BVM Analytics Pro</h2>
    <div style="opacity:0.9;font-size:0.9rem;">Carnet d'ordres Optiq en direct, pression Bid/Ask, screener et matrice de corr?lation BVMT.</div></div>""", unsafe_allow_html=True)

    if st.button("?? Rafra?chir le flux Optiq", key="pro_ref"):
        if hasattr(_load_live_optiq_df, "clear"): _load_live_optiq_df.clear()
        st.rerun()

    df = _load_live_optiq_df()
    if df.empty:
        st.warning("Flux Optiq temporairement indisponible.")
        return

    k1, k2, k3 = st.columns(3)
    k1.metric("?? Capitaux S?ance", f"{df['Capitaux_TND'].sum()/1e6:.2f} MDT", f"{int((df['Volume']>0).sum())} / {len(df)} actives")
    k2.metric("?? Transactions", f"{int(df['Transactions'].sum()):,}".replace(",", " "))
    top = df.iloc[0]
    k3.metric("?? Leader Capitaux", top["Ticker"], f"{top['Capitaux_TND']:,.0f} TND ({top['Var_%']:+.2f}%)".replace(",", " "))

    t1, t2, t3 = st.tabs(["?? Carnet d'Ordres Live", "?? Screener & Pression Bid/Ask", "?? Corr?lation & Risque/Rendement"])
    with t1:
        q = st.text_input("Rechercher (Ticker ou Soci?t?)", placeholder="Ex: BIAT, SFBT, TPR...", key="pro_q")
        only_act = st.checkbox("Uniquement valeurs ?chang?es", value=True, key="pro_act")
        v = df[df["Volume"] > 0] if only_act else df.copy()
        if q.strip():
            s = q.strip().upper()
            v = v[v["Ticker"].str.upper().str.contains(s) | v["Societe"].str.upper().str.contains(s)]
        st.dataframe(v, width="stretch", hide_index=True)

    with t2:
        min_cap = st.number_input("Capitaux min. (TND)", 0, 5000000, 5000, 5000, key="pro_mc")
        min_imb = st.slider("D?s?quilibre acheteur min. (%)", -100, 100, 10, key="pro_imb")
        scr = df[(df["Capitaux_TND"] >= min_cap) & (df["Pression_Achat_%"] >= min_imb)]
        if not scr.empty:
            fig = px.bar(scr.head(15), x="Ticker", y="Pression_Achat_%", color="Var_%", color_continuous_scale=["#d93025", "#f1f3f4", "#188038"], color_continuous_midpoint=0, title="Top 15 : D?s?quilibre Carnet Bid/Ask (%)")
            st.plotly_chart(fig, width="stretch")
            st.dataframe(scr, width="stretch", hide_index=True)
        else:
            st.info("Aucune valeur ne correspond ? ces crit?res.")

    with t3:
        db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")
        if os.path.exists(db_path):
            conn = sqlite3.connect(db_path)
            dh = pd.read_sql_query("SELECT ticker, date, close FROM prices WHERE close > 0 ORDER BY date", conn)
            if not dh.empty:
                dh["close"] = dh.groupby("ticker")["close"].transform(lambda s: _bg.sanitize_close_series(s, ticker=str(dh.loc[s.index[0], "ticker"])))
            conn.close()
            tks = sorted(dh["ticker"].unique())
            defs = [t for t in ["BIAT", "SFBT", "PGH", "TJARI", "BT", "AB", "TPR", "DH"] if t in tks]
            sel = st.multiselect("Valeurs ? comparer", tks, default=defs[:6], key="pro_ms")
            if len(sel) >= 2:
                piv = dh[dh["ticker"].isin(sel)].pivot_table(index="date", columns="ticker", values="close").ffill()
                rets = piv.pct_change().dropna()
                if len(rets) >= 5:
                    c1, c2 = st.columns(2)
                    c1.plotly_chart(px.imshow(rets.corr(), text_auto=".2f", color_continuous_scale="RdBu_r", zmin=-1, zmax=1, title="Matrice de Corr?lation"), width="stretch")
                    rr = pd.DataFrame({"Ticker": rets.columns, "Rendement_%": rets.mean()*25200, "Volatilite_%": rets.std()*np.sqrt(252)*100})
                    fig2 = px.scatter(rr, x="Volatilite_%", y="Rendement_%", text="Ticker", title="Risque / Rendement Annualis?")
                    fig2.update_traces(textposition="top center")
                    c2.plotly_chart(fig2, width="stretch")

