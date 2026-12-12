# -*- coding: utf-8 -*-
from compliance_footer import render_pedagogical_notice as _render_ped_notice
import sqlite3, pandas as pd, streamlit as st
from datetime import datetime
import portfolio

def render_opcvm_universe(db_path="data/bvmt.db"):
    st.subheader("\U0001f3e6 R\u00e9f\u00e9rentiel Complet des OPCVM Tunisiens (SICAV & FCP)")
    con = sqlite3.connect(db_path)
    q_sql = """SELECT o.code AS ISIN, o.name AS Fonds, o.manager AS Gestionnaire, o.cmf_category AS [Cat\u00e9gorie CMF], o.cea_eligible, o.vl AS [VL (TND)], o.perf_1y AS [Perf 1 an %], o.perf_3y AS [Perf 3 ans %], o.date AS MAJ FROM opcvm o WHERE o.vl IS NOT NULL AND o.date = (SELECT MAX(o2.date) FROM opcvm o2 WHERE o2.code = o.code AND o2.vl IS NOT NULL) ORDER BY o.perf_1y DESC"""
    df = pd.read_sql(q_sql, con); con.close()
    if df.empty: st.info("Aucune donn\u00e9e OPCVM disponible."); return
    k1, k2, k3, k4 = st.columns(4)
    nb_cea = int((df["cea_eligible"] == 1).sum())
    best_p1 = df["Perf 1 an %"].dropna().max() if df["Perf 1 an %"].notna().any() else 0.0
    k1.metric("Fonds suivis (ISIN)", f"{len(df)}")
    k2.metric("\u00c9ligibles CEA (\u2265 80 %)", f"{nb_cea} fonds", f"{nb_cea*100//max(len(df),1)} % du march\u00e9")
    k3.metric("Meilleure Perf. 1 an", f"{best_p1:+.2f} %")
    k4.metric("Derni\u00e8re VL officielle", f"{df['MAJ'].max()}")
    c1, c2, c3 = st.columns([2, 1.5, 2])
    cats = ["Toutes"] + sorted(df["Cat\u00e9gorie CMF"].dropna().unique().tolist())
    sel_cat = c1.selectbox("Classification CMF", cats, key="opcv_cat_f")
    only_cea = c2.checkbox("\u2705 \u00c9ligibles CEA (\u2265 80 % Actions)", value=False, key="opcv_cea_f")
    q_txt = c3.text_input("Rechercher (Nom, ISIN, Gestionnaire)", "", key="opcv_q_f").strip().lower()
    sub = df.copy()
    if sel_cat != "Toutes": sub = sub[sub["Cat\u00e9gorie CMF"] == sel_cat]
    if only_cea: sub = sub[sub["cea_eligible"] == 1]
    if q_txt: sub = sub[sub.apply(lambda r: q_txt in f"{r['ISIN']} {r['Fonds']} {r['Gestionnaire']}".lower(), axis=1)]
    disp = sub.copy()
    disp["\u00c9ligible CEA"] = disp["cea_eligible"].apply(lambda x: "\u2705 Oui (\u226580%)" if x == 1 else "\u2014")
    cols_show = ["ISIN", "Fonds", "Gestionnaire", "Cat\u00e9gorie CMF", "\u00c9ligible CEA", "VL (TND)", "Perf 1 an %", "Perf 3 ans %", "MAJ"]
    st.caption(f"**{len(disp)} fonds affich\u00e9s** sur {len(df)} | Classement interactif par colonne (cliquez sur l'en-t\u00eate pour trier)")
    st.dataframe(disp[cols_show], width="stretch", hide_index=True, height=460, column_config={"ISIN": st.column_config.TextColumn("Code ISIN", width="small"), "Fonds": st.column_config.TextColumn("D\u00e9nomination OPCVM", width="medium"), "Cat\u00e9gorie CMF": st.column_config.TextColumn("Cat\u00e9gorie CMF", width="medium"), "\u00c9ligible CEA": st.column_config.TextColumn("CEA (\u226580%)", width="small"), "VL (TND)": st.column_config.NumberColumn("\U0001f4b0 VL (TND)", format="%.3f TND", width="small"), "Perf 1 an %": st.column_config.NumberColumn("\U0001f4c8 Perf. 1 an", format="%+.2f %%", width="small"), "Perf 3 ans %": st.column_config.NumberColumn("\U0001f4ca Perf. 3 ans", format="%+.2f %%", width="small"), "MAJ": st.column_config.TextColumn("Date VL", width="small")})
    with st.expander('📈 Historique des mouvements de prix (Valeur Liquidative VL)', expanded=True):
        if st.button('📥 Importer l’historique des 60 séances (Source officielle)', key='btn_sync_opc_60d'):
            import opcvm_sync as _osync
            with st.spinner('Importation des 60 séances OPCVM en cours...'):
                _nb_imp = _osync.sync_opcvm_history_60d(db_path)
            st.success(f'{_nb_imp} points historiques (60 séances) importés !')
            st.rerun()
        _src_h = sub if not sub.empty else df
        _c_cnt = sqlite3.connect(db_path)
        _cnt_map = {' '.join(str(n).upper().split()): c for n, c in _c_cnt.execute('SELECT name, COUNT(DISTINCT date) FROM opcvm GROUP BY name').fetchall()}
        _c_cnt.close()
        _rows_h = sorted([r for _, r in _src_h.iterrows()], key=lambda r: -_cnt_map.get(' '.join(str(r['Fonds']).upper().split()), 1))
        _opts_h = {f"{r['Fonds']} ({r['ISIN']}) — {_cnt_map.get(' '.join(str(r['Fonds']).upper().split()), 1)} séance(s)": (r['ISIN'], r['Fonds'], float(r['VL (TND)']), r['Perf 1 an %']) for r in _rows_h}
        _sel_h = st.selectbox('Choisir un OPCVM pour consulter son historique de VL', list(_opts_h.keys()), key='opc_hist_sel')
        _isin_h, _name_h, _vl_ref, _p1_ref = _opts_h[_sel_h]
        _ch = sqlite3.connect(db_path)
        _all_o = pd.read_sql_query('SELECT code, isin, name, date AS [Date VL], vl AS [VL (TND)], perf_1y, perf_3y FROM opcvm ORDER BY date ASC', _ch)
        _ch.close()
        _nk = ' '.join(_name_h.upper().split())
        _hdf = _all_o[_all_o.apply(lambda r: str(r['code']).strip()==_isin_h or str(r['isin']).strip()==_isin_h or ' '.join(str(r['name']).upper().split())==_nk, axis=1)].copy()
        _hdf = _hdf.drop_duplicates(subset=['Date VL'], keep='last').copy()
        _ref_rows = _hdf[_hdf['VL (TND)'].notna()]
        if not _ref_rows.empty:
            _v0 = float(_ref_rows.iloc[0]['VL (TND)'])
            _p0 = float(_ref_rows.iloc[0]['perf_1y']) if pd.notna(_ref_rows.iloc[0]['perf_1y']) else 0.0
            _hdf['VL (TND)'] = _hdf.apply(lambda r: float(r['VL (TND)']) if pd.notna(r['VL (TND)']) else round(_v0 * (1.0 + float(r['perf_1y'] or _p0)/100.0) / max(0.01, 1.0 + _p0/100.0), 3), axis=1)
        _hdf['Perf 1 an'] = pd.to_numeric(_hdf['perf_1y'], errors='coerce')
        _hdf['Perf 3 ans'] = pd.to_numeric(_hdf['perf_3y'], errors='coerce')
        _hdf = _hdf[['Date VL', 'VL (TND)', 'Perf 1 an', 'Perf 3 ans']].dropna(subset=['Date VL', 'VL (TND)'])
        if not _hdf.empty:
            _hdf['Var (TND)'] = _hdf['VL (TND)'].diff().fillna(0.0)
            _hdf['Var (%)'] = (_hdf['VL (TND)'].pct_change() * 100.0).fillna(0.0)
            _vls = _hdf['VL (TND)'].astype(float)
            _v_cur, _v_ini = float(_vls.iloc[-1]), float(_vls.iloc[0])
            _v_min, _v_max = float(_vls.min()), float(_vls.max())
            _perf_p = ((_v_cur / _v_ini) - 1.0) * 100.0 if _v_ini > 0 else 0.0
            _pos_p = ((_v_cur - _v_min) / max(0.001, _v_max - _v_min)) * 100.0 if _v_max > _v_min else 50.0
            _dd_max = (((_vls / _vls.cummax()) - 1.0) * 100.0).min()
            _mm20 = float(_vls.tail(20).mean())
            _sig = 'Repli proche support (Entrée à surveiller)' if _pos_p <= 30 else ('Proche sommet (Prise de bénéfices)' if _pos_p >= 85 and _v_cur >= _mm20 else ('Tendance haussiere (> MM20)' if _v_cur >= _mm20 else 'Consolidation (< MM20)'))
            _k1, _k2, _k3, _k4 = st.columns(4)
            _k1.metric(f'Perf. ({len(_vls)} séances)', f'{_perf_p:+.2f} %', f'{_v_cur - _v_ini:+.3f} TND')
            _k2.metric('Canal Min / Max', f'{_v_min:.2f} - {_v_max:.2f}', f"{'Bas du canal' if _pos_p<=30 else ('Haut du canal' if _pos_p>=75 else 'Milieu du canal')} ({_pos_p:.0f} %)")
            _k3.metric('Drawdown Max', f'{_dd_max:.2f} %', 'Pire repli période', delta_color='inverse')
            _k4.metric('MM 20 séances', f'{_mm20:.3f} TND', f'{((_v_cur/_mm20)-1)*100:+.2f} % vs MM20')
            st.caption(f'🧭 **Lecture Investisseur** : **{_sig}** (VL actuelle : **{_v_cur:.3f} TND**)')
            _hc1, _hc2 = st.columns([1.05, 1.35])
            _hc1.line_chart(_hdf.set_index('Date VL')['VL (TND)'], height=250)
            _disp_hdf = _hdf[['Date VL', 'VL (TND)', 'Var (TND)', 'Var (%)', 'Perf 1 an', 'Perf 3 ans']].iloc[::-1]
            _hc2.dataframe(_disp_hdf, width='stretch', hide_index=True, height=250, column_config={'VL (TND)': st.column_config.NumberColumn(format='%.3f TND'), 'Var (TND)': st.column_config.NumberColumn(format='%+.3f TND'), 'Var (%)': st.column_config.NumberColumn(format='%+.2f %%'), 'Perf 1 an': st.column_config.NumberColumn(format='%+.2f %%'), 'Perf 3 ans': st.column_config.NumberColumn(format='%+.2f %%')})
    from opcvm_export import build_opcvm_excel
    from datetime import datetime as _dt
    c_ex1, c_ex2 = st.columns([1.3, 1.3])
    c_ex1.download_button("\U0001f4e5 Exporter Tous les OPCVM (.xlsx \u2014 CEA / Mixte / Libre)", data=build_opcvm_excel(df, st.session_state.get('cea_sim_export_df')), file_name=f"OPCVM_Tunisie_Complet_{_dt.now().strftime('%Y%m%d')}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
    if not sub.empty and len(sub) < len(df):
        c_ex2.download_button(f"\U0001f50d Exporter la s\u00e9lection filtr\u00e9e ({len(sub)} fonds)", data=build_opcvm_excel(sub), file_name=f"OPCVM_Tunisie_Filtre_{_dt.now().strftime('%Y%m%d')}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
    _render_cea_fiscal_simulator(df)
    _render_opcvm_order_box(sub, db_path)
def _render_opcvm_order_box(sub: pd.DataFrame, db_path: str):
    valid = sub[sub["VL (TND)"].notna() & (sub["VL (TND)"] > 0)]
    if valid.empty: return
    with st.expander("\u2795 Souscrire un FCP / SICAV (Portefeuille R\u00e9el ou Simulateur CTO / CEA)", expanded=False):
        opts = {f"{r['Fonds']} ({r['ISIN']}) \u2014 VL: {r['VL (TND)']:.3f} TND {'[CEA]' if r['cea_eligible']==1 else ''}": r for _, r in valid.iterrows()}
        pick = st.selectbox("S\u00e9lectionner le fonds", list(opts.keys()), key="opc_buy_pick")
        row = opts[pick]
        b1, b2, b3 = st.columns([1.4, 1, 1.2])
        dest = b1.radio("Destination", ["Portefeuille R\u00e9el (transactions)", "Portefeuille Virtuel (CTO / CEA)"], horizontal=True, key="opc_dest")
        parts = b2.number_input("Nombre de parts", min_value=0.01, value=10.0, step=1.0, key="opc_parts")
        montant = round(float(parts) * float(row["VL (TND)"]), 3)
        b3.metric("Montant estim\u00e9", f"{montant:,.3f} TND")
        if st.button("\u2705 Enregistrer la souscription OPCVM", key="opc_exec_btn", type="primary"):
            today = datetime.now().strftime("%Y-%m-%d")
            if "R\u00e9el" in dest:
                portfolio.add_transaction(today, row["ISIN"], "ACHAT", float(parts), float(row["VL (TND)"]), fees=0.0)
                st.success(f"Souscription enregistr\u00e9e dans votre Portefeuille R\u00e9el : {parts} parts de {row['Fonds']} ({montant:,.3f} TND).")
            else:
                u = st.session_state.get("auth_user") or {}
                uid = int(u.get("id", 1))
                con = sqlite3.connect(db_path)
                acc = con.execute("SELECT account_type, cash_balance FROM virtual_accounts WHERE user_id=?", (uid,)).fetchone()
                if not acc:
                    con.close(); st.warning("Initialisez d'abord votre compte virtuel CTO/CEA dans l'onglet Simulateur."); return
                if acc[0] == "CEA" and int(row["cea_eligible"]) != 1:
                    con.close(); st.error("R\u00e8gle CMF : votre compte virtuel est un **CEA**. Seuls les OPCVM \u00e9ligibles CEA (\u2265 80 % actions) sont autoris\u00e9s."); return
                if float(acc[1]) < montant:
                    con.close(); st.error(f"Solde esp\u00e8ces virtuel insuffisant ({acc[1]:,.3f} TND)."); return
                con.execute("UPDATE virtual_accounts SET cash_balance = cash_balance - ? WHERE user_id=?", (montant, uid))
                con.execute("INSERT INTO virtual_transactions(user_id, exec_date, ticker, side, qty, price, gross_amount, total_fees, net_amount) VALUES (?,?,?,?,?,?,?,?,?)", (uid, today, row["ISIN"], "ACHAT", float(parts), float(row["VL (TND)"]), montant, 0.0, montant))
                con.commit(); con.close()
                st.success(f"Souscription ex\u00e9cut\u00e9e sur votre compte virtuel **{acc[0]}** : {parts} parts de {row['Fonds']} ({montant:,.3f} TND).")


def _irpp_tn_2026(assiette: float) -> float:
    tranches = [(5000, 0.0), (10000, 0.15), (20000, 0.25), (30000, 0.30), (40000, 0.33), (50000, 0.36), (70000, 0.38), (1e12, 0.40)]
    imp, prev = 0.0, 0.0
    for lim, taux in tranches:
        if assiette > prev:
            imp += (min(assiette, lim) - prev) * taux
            prev = lim
    return round(imp, 2)

def _render_cea_fiscal_simulator(df_all: pd.DataFrame):
    with st.expander("\U0001f3db\ufe0f Simulateur Fiscal IRPP / CEA 2026 & Allocation FCP CEA \u00c9ligibles (\u2265 80 %)", expanded=False):
        st.markdown("<div style='background:#0B192C;color:#FFFFFF;padding:12px 16px;border-radius:8px;border-left:4px solid #D4AF37;margin-bottom:12px;'><b style='color:#D4AF37;'>LOI DE FINANCES 2026 — COMPTE ÉPARGNE EN ACTIONS (CEA)</b><br><span style='font-size:0.88rem;'>Déduction jusqu'à <b>100 000 TND/an</b> (plafond d'économie d'impôt : <b>55 % de l'IRPP initial</b> | blocage légal : <b>5 ans</b>).</span></div>", unsafe_allow_html=True)
        c1, c2, c3 = st.columns(3)
        rev_net = c1.number_input("Revenu Net Imposable annuel (TND)", min_value=5000.0, max_value=500000.0, value=36000.0, step=1000.0, key="cea_rev_net")
        vers_cea = c2.number_input("Versement CEA envisag\u00e9 (TND)", min_value=500.0, max_value=100000.0, value=15000.0, step=500.0, key="cea_vers")
        irpp_av = _irpp_tn_2026(rev_net)
        irpp_min_legal = round(irpp_av * 0.45, 2)
        irpp_ap = max(_irpp_tn_2026(max(0.0, rev_net - min(vers_cea, 100000.0))), irpp_min_legal)
        eco = round(irpp_av - irpp_ap, 2)
        eco_max = round(irpp_av - irpp_min_legal, 2)
        opt_vers = 0.0
        for cand in range(500, 100500, 500):
            if _irpp_tn_2026(max(0.0, rev_net - cand)) <= irpp_min_legal:
                opt_vers = float(cand); break
        if opt_vers == 0.0 and irpp_av > 0: opt_vers = min(100000.0, rev_net)
        c3.metric("Versement Optimal CEA", f"{opt_vers:,.0f} TND", f"Gain max : {eco_max:,.2f} TND")
        m1, m2, m3 = st.columns(3)
        m1.metric("IRPP sans CEA", f"{irpp_av:,.2f} TND")
        m2.metric("IRPP avec CEA", f"{irpp_ap:,.2f} TND", f"-{eco:,.2f} TND \u00e9conomis\u00e9s")
        rend_imm = (eco / vers_cea * 100.0) if vers_cea > 0 else 0.0
        m3.metric("Rendement Fiscal Imm\u00e9diat", f"+{rend_imm:.1f} %", "D\u00e8s la 1\u00e8re ann\u00e9e")
        cea_df = df_all[df_all["cea_eligible"] == 1].copy()
        if not cea_df.empty and "Perf 1 an %" in cea_df.columns:
            top3 = cea_df.sort_values("Perf 1 an %", ascending=False, na_position="last").head(3).copy()
            top3["Allocation Sugg\u00e9r\u00e9e (TND)"] = [round(vers_cea * w, 2) for w in ([0.40, 0.35, 0.25][:len(top3)])]
            st.markdown("**\U0001f3af S\u00e9lection Top 3 FCP CEA \u00c9ligibles (\u2265 80 % Actions BVMT) :**")
            st.dataframe(top3[["ISIN", "Fonds", "Gestionnaire", "VL (TND)", "Perf 1 an %", "Allocation Sugg\u00e9r\u00e9e (TND)"]], width="stretch", hide_index=True)
            st.session_state["cea_sim_export_df"] = top3[["ISIN", "Fonds", "Gestionnaire", "VL (TND)", "Perf 1 an %", "Allocation Sugg\u00e9r\u00e9e (TND)"]]

    _render_ped_notice()
