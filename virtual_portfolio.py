from bvmt_labels import fmt_tk as _fmt_tk
from compliance_footer import render_pedagogical_notice as _render_ped_notice
import sqlite3
from datetime import datetime
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

DB_PATH = "data/bvmt.db"

def _init_virtual_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS virtual_accounts (user_id INTEGER PRIMARY KEY, account_type TEXT DEFAULT 'CTO', initial_cash REAL DEFAULT 50000.0, cash_balance REAL DEFAULT 50000.0, broker_fee_pct REAL DEFAULT 0.80, updated_at TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS virtual_transactions (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, exec_date TEXT NOT NULL, ticker TEXT NOT NULL, side TEXT NOT NULL, qty REAL NOT NULL, price REAL NOT NULL, gross_amount REAL NOT NULL, total_fees REAL NOT NULL, net_amount REAL NOT NULL)")
    conn.commit()
    conn.close()

def _get_or_create_account(user_id: int) -> dict:
    _init_virtual_db()
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute("SELECT account_type, initial_cash, cash_balance, broker_fee_pct FROM virtual_accounts WHERE user_id = ?", (user_id,)).fetchone()
    if not row:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute("INSERT INTO virtual_accounts (user_id, account_type, initial_cash, cash_balance, broker_fee_pct, updated_at) VALUES (?, 'CTO', 50000.0, 50000.0, 0.80, ?)", (user_id, now))
        conn.commit()
        row = ("CTO", 50000.0, 50000.0, 0.80)
    conn.close()
    vals = list(row)
    return {"account_type": vals[0], "initial_cash": float(vals[1]), "cash_balance": float(vals[2]), "broker_fee_pct": float(vals[3])}

def _get_market_snapshot() -> dict:
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT ticker, date, close FROM prices WHERE ticker NOT IN ('PX1', 'PX20', 'UNIM') AND close IS NOT NULL ORDER BY ticker, date ASC", conn)
    conn.close()
    snap = {}
    for tk, grp in df.groupby("ticker"):
        grp = grp.sort_values("date")
        c_last = float(grp.iloc[-1]["close"])
        c_prev = float(grp.iloc[-2]["close"]) if len(grp) >= 2 else c_last
        var_j = ((c_last / c_prev - 1.0) * 100.0) if c_prev > 0 else 0.0
        snap[str(tk).strip()] = {"close": c_last, "var_j": var_j}
    return snap

def compute_bvmt_fees(gross_amount: float, broker_pct: float) -> dict:
    broker_fee = gross_amount * (broker_pct / 100.0)
    bvmt_fee = gross_amount * 0.0015
    vat = (broker_fee + bvmt_fee) * 0.19
    return {"broker_fee": round(broker_fee, 3), "bvmt_fee": round(bvmt_fee, 3), "vat": round(vat, 3), "total_fees": round(broker_fee + bvmt_fee + vat, 3)}

def _build_valuation_history(tx_df: pd.DataFrame, initial_cash: float, current_wealth: float) -> pd.DataFrame:
    """Reconstitue l'historique quotidien du portefeuille virtuel compare au TUNINDEX."""
    conn = sqlite3.connect(DB_PATH)
    idx_df = pd.read_sql_query("SELECT date, close FROM prices WHERE ticker = 'PX1' AND close IS NOT NULL ORDER BY date ASC", conn)
    px_df = pd.read_sql_query("SELECT ticker, date, close FROM prices WHERE ticker NOT IN ('PX1', 'PX20', 'UNIM') AND close IS NOT NULL ORDER BY date ASC", conn)
    conn.close()

    if idx_df.empty or tx_df.empty:
        return pd.DataFrame()

    first_tx_day = str(tx_df["exec_date"].iloc[0])[:10]
    dates = sorted(d for d in idx_df["date"].unique() if str(d) >= first_tx_day)
    if not dates:
        dates = [str(idx_df["date"].iloc[-1])]

    px_piv = px_df.pivot_table(index="date", columns="ticker", values="close", aggfunc="last").ffill()
    idx_ser = idx_df.set_index("date")["close"]

    hist_rows = []
    for d in dates:
        sub_tx = tx_df[tx_df["exec_date"].str.slice(0, 10) <= str(d)]
        cash = initial_cash
        qty_map = {}
        for _, r in sub_tx.iterrows():
            tk, q, net = r["ticker"], float(r["qty"]), float(r["net_amount"])
            if r["side"] == "ACHAT":
                cash -= net
                qty_map[tk] = qty_map.get(tk, 0.0) + q
            else:
                cash += net
                qty_map[tk] = max(0.0, qty_map.get(tk, 0.0) - q)
        eq_val = 0.0
        for tk, q in qty_map.items():
            if q > 0:
                if tk in px_piv.columns and d in px_piv.index and pd.notna(px_piv.loc[d, tk]):
                    eq_val += q * float(px_piv.loc[d, tk])
                else:
                    last_tx_px = float(sub_tx[sub_tx["ticker"] == tk]["price"].iloc[-1])
                    eq_val += q * last_tx_px
        tot_val = cash + eq_val
        tun_val = float(idx_ser.loc[d]) if d in idx_ser.index else None
        hist_rows.append({"Date": str(d), "Valorisation": round(tot_val, 2), "Tunindex": tun_val})

    # S'assurer que la derniere ligne reflete exactement la valorisation actuelle
    if hist_rows:
        hist_rows[-1]["Valorisation"] = round(current_wealth, 2)

    hdf = pd.DataFrame(hist_rows)
    hdf["Perf_Jour_%"] = hdf["Valorisation"].pct_change().fillna(0.0) * 100.0
    hdf["Portefeuille_%"] = ((hdf["Valorisation"] / initial_cash) - 1.0) * 100.0
    if hdf["Tunindex"].notna().any():
        base_tun = float(hdf["Tunindex"].dropna().iloc[0])
        hdf["Tunindex_%"] = ((hdf["Tunindex"] / base_tun) - 1.0) * 100.0 if base_tun > 0 else 0.0
    else:
        hdf["Tunindex_%"] = 0.0
    return hdf
def render_virtual_account_page(user_id: int, tickers_list: list):
    try:
        with sqlite3.connect('data/bvmt.db') as _c:
            _op = [x[0] for x in _c.execute('SELECT DISTINCT code FROM opcvm WHERE vl IS NOT NULL').fetchall()]
            tickers_list = sorted(set(list(tickers_list) + _op))
    except Exception:
        pass
    st.subheader("\U0001f3ae Compte Virtuel BVMT \u2014 Simulation R\u00e9aliste (CTO & CEA)")

    with st.expander("\U0001f4d8 Guide P\u00e9dagogique : Diff\u00e9rence entre CTO et CEA en Tunisie", expanded=False):
        st.markdown("Les **frais de march\u00e9 sont identiques** (courtage **0,50 % \u00e0 0,80 %** HT + **BVMT 0,15 %** + **TVA 19 %** sur commissions + **retenue \u00e0 la source lib\u00e9ratoire de 10 % sur dividendes**), mais leurs r\u00e8gles fiscales diff\u00e8rent :")
        st.table(pd.DataFrame([
            {"Crit\u00e8re": "Disponibilit\u00e9", "CTO (Compte Titres Ordinaire)": "Totale et imm\u00e9diate.", "CEA (Compte \u00c9pargne en Actions)": "Blocage 5 ans (arbitrages internes libres)."},
            {"Crit\u00e8re": "Avantage fiscal", "CTO (Compte Titres Ordinaire)": "Aucun abattement \u00e0 l'entr\u00e9e.", "CEA (Compte \u00c9pargne en Actions)": "D\u00e9duction du revenu imposable jusqu'\u00e0 100 000 DT/an."},
            {"Crit\u00e8re": "Allocation", "CTO (Compte Titres Ordinaire)": "100 % libre.", "CEA (Compte \u00c9pargne en Actions)": "Minimum 60 % \u00e0 80 % en actions cot\u00e9es BVMT."},
            {"Crit\u00e8re": "Plus-values & Dividendes", "CTO (Compte Titres Ordinaire)": "Exon\u00e9r\u00e9es apr\u00e8s 1 an ; dividendes 10 % RAS.", "CEA (Compte \u00c9pargne en Actions)": "Exon\u00e9ration totale apr\u00e8s 5 ans ; dividendes 10 % RAS."},
        ]))

    acc = _get_or_create_account(user_id)
    conn = sqlite3.connect(DB_PATH)
    tx_df = pd.read_sql_query("SELECT id, exec_date, ticker, side, qty, price, gross_amount, total_fees, net_amount FROM virtual_transactions WHERE user_id = ? ORDER BY id ASC", conn, params=(user_id,))
    conn.close()

    _has_activity = not tx_df.empty
    _other_mode = "CEA" if acc["account_type"] == "CTO" else "CTO"
    p1, p2, p3 = st.columns([1.3, 1.4, 1])
    new_type = p1.selectbox("Type de compte simul\u00e9", ["CTO", "CEA"], index=0 if acc["account_type"] == "CTO" else 1, disabled=_has_activity, key="vp_acc_type")
    new_broker = p2.slider("Commission de courtage HT (%)", 0.50, 0.80, float(min(0.80, max(0.50, acc["broker_fee_pct"]))), 0.05, key="vp_broker_pct")
    with p3:
        st.write("")
        if st.button("\U0001f4be Appliquer", width='stretch', key="vp_save_cfg"):
            _ft = acc["account_type"] if _has_activity else new_type
            conn = sqlite3.connect(DB_PATH)
            conn.execute("UPDATE virtual_accounts SET account_type = ?, broker_fee_pct = ?, updated_at = ? WHERE user_id = ?", (_ft, new_broker, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), user_id))
            conn.commit(); conn.close(); st.rerun()

    if _has_activity:
        st.caption(f"\U0001f512 Enveloppe active : **{acc['account_type']}** (r\u00e9initialisez le compte en bas de page pour basculer vers **{_other_mode}**).")

    snap = _get_market_snapshot()
    holdings = {}
    for _, r in tx_df.iterrows():
        tk, q, net = r["ticker"], float(r["qty"]), float(r["net_amount"])
        holdings.setdefault(tk, {"qty": 0.0, "cost": 0.0})
        if r["side"] == "ACHAT":
            holdings[tk]["qty"] += q; holdings[tk]["cost"] += net
        elif holdings[tk]["qty"] > 0:
            pru = holdings[tk]["cost"] / holdings[tk]["qty"]
            holdings[tk]["qty"] = max(0.0, holdings[tk]["qty"] - q)
            holdings[tk]["cost"] = holdings[tk]["qty"] * pru

    pos_rows, tot_equity_val, tot_equity_cost = [], 0.0, 0.0
    for tk, h in sorted(holdings.items()):
        if h["qty"] > 0.0001:
            info = snap.get(tk, {"close": h["cost"] / h["qty"], "var_j": 0.0})
            cur_px, var_j = info["close"], info["var_j"]
            mkt_val, pru = h["qty"] * cur_px, h["cost"] / h["qty"]
            pnl_dt = mkt_val - h["cost"]
            pnl_pct = (pnl_dt / h["cost"] * 100.0) if h["cost"] > 0 else 0.0
            tot_equity_val += mkt_val
            tot_equity_cost += h["cost"]
            pos_rows.append({"Valeur": tk, "Qt\u00e9": int(round(h["qty"])), "PRU": round(pru, 2), "Cours": round(cur_px, 2), "Var. Jour": f"{var_j:+.2f}%", "Valorisation": round(mkt_val, 2), "+/- Value": round(pnl_dt, 2), "Perf. %": f"{pnl_pct:+.2f}%", "_val_raw": mkt_val})

    total_wealth = acc["cash_balance"] + tot_equity_val
    equity_ratio = (tot_equity_val / total_wealth * 100.0) if total_wealth > 0 else 0.0
    tot_pnl_dt, tot_pnl_pct = total_wealth - acc["initial_cash"], ((total_wealth - acc["initial_cash"]) / acc["initial_cash"]) * 100.0
    eq_pnl_dt, eq_pnl_pct = tot_equity_val - tot_equity_cost, ((tot_equity_val - tot_equity_cost) / tot_equity_cost * 100.0) if tot_equity_cost > 0 else 0.0
    for pr in pos_rows:
        pr["Poids"] = f"{(pr['_val_raw'] / total_wealth * 100.0):.2f}%" if total_wealth > 0 else "0.00%"

    if new_type == "CEA":
        if equity_ratio >= 60.0:
            st.success(f"\u2705 Conformit\u00e9 CEA respect\u00e9e : **{equity_ratio:.1f} %** en actions cot\u00e9es (seuil minimal : 60 %).")
        else:
            st.warning(f"\u26a0\ufe0f R\u00e8gle CEA : allocation actions actuelle de **{equity_ratio:.1f} %** (minimum 60 % requis en actions cot\u00e9es BVMT).")

    _opcvm_map = {}
    try:
        _co = sqlite3.connect(DB_PATH)
        for _oc, _on, _ovl, _ocat in _co.execute("SELECT COALESCE(NULLIF(TRIM(code),''), isin), name, vl, COALESCE(cmf_category,'OPCVM') FROM opcvm WHERE vl IS NOT NULL AND vl > 0 ORDER BY name").fetchall():
            if _oc:
                _k = f"OPCVM:{_oc}"
                _opcvm_map[_k] = f"{_on} ({_ocat})"
                snap[_k] = {"close": float(_ovl), "prev_close": float(_ovl), "pct_change": 0.0}
                snap[str(_oc)] = snap[_k]
        _co.close()
    except Exception:
        pass
    st.markdown("### \U0001f6d2 Passage d'Ordre (Achat / Vente / Souscription OPCVM)")
    _asset_cls = st.radio("Type d'actif :", ["📈 Action cotée BVMT", "🏦 OPCVM (SICAV / FCP)"], horizontal=True, key="vp_asset_cls")
    if "OPCVM" in _asset_cls and _opcvm_map:
        clean_tks = sorted(list(_opcvm_map.keys()), key=lambda k: _opcvm_map[k])
        _lbl_sel = "Fonds OPCVM (SICAV / FCP)"
    else:
        clean_tks = sorted([t for t in snap.keys() if t not in ("PX1", "PX20", "UNIM") and not t.startswith("OPCVM:")])
        _lbl_sel = "Soci\u00e9t\u00e9 cot\u00e9e (valeurs actives)"
    o1, o2, o3, o4 = st.columns([1.5, 0.9, 1, 1.1])
    sel_tk = o1.selectbox(_lbl_sel, clean_tks, key="vp_ord_tk", format_func=lambda x: f"🏦 {_opcvm_map[x]}" if x in _opcvm_map else _fmt_tk(x))
    sel_side = o2.selectbox("Sens", ["ACHAT", "VENTE"], key="vp_ord_side")
    _real_px = float(snap.get(sel_tk, {}).get("close", 10.0))
    if st.session_state.get("_vp_prev_tk") != sel_tk:
        st.session_state["_vp_prev_tk"] = sel_tk
        st.session_state["vp_px_input"] = _real_px
    ord_px = o3.number_input("Cours (DT)", min_value=0.001, step=0.010, format="%.3f", key="vp_px_input")
    ord_qty = o4.number_input("Quantit\u00e9", min_value=1, value=50, step=1, key="vp_ord_qty")

    gross = ord_qty * ord_px
    fees_d = {"broker_fee": 0.0, "bvmt_fee": 0.0, "vat": 0.0, "total_fees": 0.0} if str(sel_tk).startswith("OPCVM:") else compute_bvmt_fees(gross, new_broker)
    net_total = gross + fees_d["total_fees"] if sel_side == "ACHAT" else max(0.0, gross - fees_d["total_fees"])
    st.info(f"Brut : **{gross:,.2f} DT** | Courtage ({new_broker:.2f} %) : **{fees_d['broker_fee']:.3f} DT** + BVMT (0,15 %) : **{fees_d['bvmt_fee']:.3f} DT** + TVA (19 %) : **{fees_d['vat']:.3f} DT** = **Frais : {fees_d['total_fees']:.3f} DT** \u2192 **Net : {net_total:,.2f} DT**")

    if st.button(f"\u2705 Ex\u00e9cuter l'ordre ({sel_side} {ord_qty} {sel_tk})", type="primary", key="vp_exec_btn"):
        held_q = holdings.get(sel_tk, {}).get("qty", 0.0)
        if sel_side == "ACHAT" and net_total > acc["cash_balance"]:
            st.error(f"Liquidit\u00e9s insuffisantes ({acc['cash_balance']:,.2f} DT disponibles).")
        elif sel_side == "VENTE" and ord_qty > held_q:
            st.error(f"Quantit\u00e9 d\u00e9tenue insuffisante ({int(held_q)} action(s)).")
        else:
            new_cash = acc["cash_balance"] - net_total if sel_side == "ACHAT" else acc["cash_balance"] + net_total
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            conn = sqlite3.connect(DB_PATH)
            conn.execute("INSERT INTO virtual_transactions (user_id, exec_date, ticker, side, qty, price, gross_amount, total_fees, net_amount) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (user_id, now_str, sel_tk, sel_side, float(ord_qty), float(ord_px), round(gross, 3), fees_d["total_fees"], round(net_total, 3)))
            conn.execute("UPDATE virtual_accounts SET cash_balance = ?, updated_at = ? WHERE user_id = ?", (round(new_cash, 3), now_str, user_id))
            conn.commit(); conn.close(); st.rerun()
    st.markdown("---")
    if pos_rows:
        disp_cols = ["Valeur", "Qt\u00e9", "PRU", "Cours", "Var. Jour", "Valorisation", "+/- Value", "Perf. %", "Poids"]
        st.dataframe(pd.DataFrame(pos_rows)[disp_cols], width='stretch', hide_index=True)

        qv1, qv2, qv3 = st.columns([1.4, 1, 1.2])
        sell_tk = qv1.selectbox("Vendre rapidement une ligne d\u00e9tenue", [p["Valeur"] for p in pos_rows], key="vp_qs_tk", format_func=lambda x: f"🏦 {_opcvm_map[x]}" if x in _opcvm_map else _fmt_tk(x))
        max_q = int(round(holdings[sell_tk]["qty"]))
        sell_q = qv2.number_input("Qt\u00e9 \u00e0 vendre", min_value=1, max_value=max(1, max_q), value=max(1, max_q), key="vp_qs_q")
        with qv3:
            st.write("")
            if st.button(f"\U0001f534 VENDRE {sell_tk} ({snap[sell_tk]['close']:.2f} DT)", width='stretch', key="vp_qs_btn"):
                g_s = sell_q * snap[sell_tk]["close"]
                f_s = compute_bvmt_fees(g_s, new_broker)
                net_s = max(0.0, g_s - f_s["total_fees"])
                now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                conn = sqlite3.connect(DB_PATH)
                conn.execute("INSERT INTO virtual_transactions (user_id, exec_date, ticker, side, qty, price, gross_amount, total_fees, net_amount) VALUES (?, ?, ?, 'VENTE', ?, ?, ?, ?, ?)", (user_id, now_str, sell_tk, float(sell_q), float(snap[sell_tk]["close"]), round(g_s, 3), f_s["total_fees"], round(net_s, 3)))
                conn.execute("UPDATE virtual_accounts SET cash_balance = ?, updated_at = ? WHERE user_id = ?", (round(acc["cash_balance"] + net_s, 3), now_str, user_id))
                conn.commit(); conn.close(); st.rerun()
    else:
        st.info("Aucune position ouverte. Passez un premier ordre d'achat ci-dessus.")

    _, sum_col = st.columns([1.3, 1.2])
    with sum_col:
        st.table(pd.DataFrame([
            {"Rubrique": "Titres", "Montant (DT)": f"{tot_equity_val:,.2f}", "+/- Value": f"{eq_pnl_dt:+,.2f}", "Perf.": f"{eq_pnl_pct:+.2f}%"},
            {"Rubrique": "Liquidit\u00e9s", "Montant (DT)": f"{acc['cash_balance']:,.2f}", "+/- Value": "\u2014", "Perf.": "\u2014"},
            {"Rubrique": "Totaux", "Montant (DT)": f"{total_wealth:,.2f}", "+/- Value": f"{tot_pnl_dt:+,.2f}", "Perf.": f"{tot_pnl_pct:+.2f}%"},
        ]))

    st.markdown("---")
    g1, g2 = st.columns([1.3, 1])
    hist_df = _build_valuation_history(tx_df, acc["initial_cash"], total_wealth)

    with g1:
        st.markdown("#### \U0001f4c8 Performance compar\u00e9e au Tunindex")
        tun_perf = float(hist_df["Tunindex_%"].iloc[-1]) if not hist_df.empty else 0.0
        st.markdown(f"**Portefeuille : `{tot_pnl_pct:+.2f} %`** &nbsp;&nbsp;|&nbsp;&nbsp; **Tunindex : `{tun_perf:+.2f} %`**")
        if not hist_df.empty:
            fig_cmp = go.Figure()
            fig_cmp.add_trace(go.Scatter(x=hist_df["Date"], y=hist_df["Portefeuille_%"], mode="lines+markers", name="Portefeuille", line=dict(color="#059669", width=2.5), fill="tozeroy", fillcolor="rgba(5, 150, 105, 0.12)"))
            fig_cmp.add_trace(go.Scatter(x=hist_df["Date"], y=hist_df["Tunindex_%"], mode="lines+markers", name="Tunindex", line=dict(color="#ef4444", width=2)))
            fig_cmp.update_layout(height=300, margin=dict(l=10, r=10, t=15, b=10), yaxis_title="Perf (%)", legend=dict(orientation="h", y=1.12))
            st.plotly_chart(fig_cmp, width='stretch')
        else:
            st.caption("La courbe compar\u00e9e au Tunindex s'affichera d\u00e8s votre premier ordre.")

    with g2:
        st.markdown("#### \U0001f969 Contenu du portefeuille")
        labels = [p["Valeur"] for p in pos_rows] + ["Liquidit\u00e9s"]
        values = [p["_val_raw"] for p in pos_rows] + [acc["cash_balance"]]
        fig_donut = go.Figure(data=[go.Pie(labels=labels, values=values, hole=0.55, textinfo="label+percent")])
        fig_donut.update_layout(height=320, margin=dict(l=10, r=10, t=15, b=10), showlegend=True)
        st.plotly_chart(fig_donut, width='stretch')

    if not hist_df.empty:
        st.markdown("#### \U0001f4c5 Historique de valorisation")
        h_disp = hist_df[["Date", "Valorisation", "Perf_Jour_%"]].sort_values("Date", ascending=False).copy()
        h_disp["Perf_Jour_%"] = h_disp["Perf_Jour_%"].apply(lambda v: f"{v:+.2f}%")
        st.dataframe(h_disp, width='stretch', hide_index=True)
        st.download_button("\U0001f4e5 Exporter l'historique de valorisation (CSV)", data=h_disp.to_csv(index=False).encode("utf-8-sig"), file_name=f"valorisation_virtuelle_{acc['account_type']}.csv", mime="text/csv")

    with st.expander("\U0001f4b0 Simulateur de Dividendes Nets (Retenue \u00e0 la source 10 %)"):
        d1, d2 = st.columns(2)
        du = d1.number_input("Dividende brut / action (DT)", 0.0, value=1.500, step=0.100, format="%.3f", key="vp_du")
        dq = d2.number_input("Nombre d'actions", 1, value=100, step=10, key="vp_dq")
        st.write(f"Brut : **{du*dq:,.2f} DT** | RAS (10 %) : **-{du*dq*0.10:,.2f} DT** | **Net encaiss\u00e9 : {du*dq*0.90:,.2f} DT**")

    import importlib, bvmt_ost_adjuster as _ost_vp; importlib.reload(_ost_vp); _ost_vp.render_ost_calculator_ui("data/bvmt.db")

    if st.button("\U0001f504 R\u00e9initialiser mon compte virtuel (50 000 DT)", key="vp_reset_btn"):
        conn = sqlite3.connect(DB_PATH)
        conn.execute("DELETE FROM virtual_transactions WHERE user_id = ?", (user_id,))
        conn.execute("UPDATE virtual_accounts SET cash_balance = initial_cash, updated_at = ? WHERE user_id = ?", (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), user_id))
        conn.commit(); conn.close(); st.rerun()

    _render_ped_notice()
