import io
import sqlite3
from datetime import datetime
import pandas as pd
from fpdf import FPDF
import streamlit as st


def _init_alerts_table(db_path: str = "data/bvmt.db"):
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                ticker TEXT NOT NULL,
                condition_type TEXT NOT NULL,
                target_value REAL NOT NULL,
                note TEXT,
                created_at TEXT NOT NULL
            )
        """)
        conn.commit()
    finally:
        conn.close()


@st.cache_data(ttl=900, show_spinner=False)
def _get_latest_quotes(db_path: str = "data/bvmt.db") -> pd.DataFrame:
    conn = sqlite3.connect(db_path)
    try:
        df = pd.read_sql_query("""
            SELECT c.ticker, c.name, COALESCE(c.sector, 'Autres') AS sector,
                   p.date, p.close, p.volume
            FROM companies c
            JOIN prices p ON c.ticker = p.ticker
            WHERE p.date >= (SELECT date FROM prices GROUP BY date ORDER BY date DESC LIMIT 1 OFFSET 1)
            ORDER BY c.ticker, p.date ASC
        """, conn)
    finally:
        conn.close()

    if df.empty:
        return pd.DataFrame()

    rows = []
    for tk, grp in df.groupby("ticker"):
        grp = grp.sort_values("date")
        last_c = float(grp["close"].iloc[-1])
        prev_c = float(grp["close"].iloc[-2]) if len(grp) >= 2 else last_c
        var_pct = ((last_c / prev_c) - 1.0) * 100.0 if prev_c > 0 else 0.0
        rows.append({
            "Code": tk,
            "Société": grp["name"].iloc[-1],
            "Secteur": grp["sector"].iloc[-1],
            "Date": grp["date"].iloc[-1],
            "Cours (TND)": round(last_c, 3),
            "Var. Séance (%)": round(var_pct, 2),
            "Capitaux (TND)": round(float(grp["volume"].iloc[-1] or 0.0), 0)
        })
    return pd.DataFrame(rows).sort_values("Code").reset_index(drop=True)


def _build_excel_workbook(db_path: str) -> bytes:
    df_q = _get_latest_quotes(db_path)
    import sector_analytics
    df_sec, _, _ = sector_analytics._compute_sector_metrics(db_path, 65)

    conn = sqlite3.connect(db_path)
    try:
        df_opc = pd.read_sql_query('SELECT code AS ISIN, name AS Fonds, manager AS Gestionnaire, cmf_category AS [Catégorie CMF], IIF(cea_eligible=1, "Oui (>=80%)", "Non") AS [Éligible CEA], vl AS [VL (TND)], perf_1y AS [Perf 1 an (%)], perf_3y AS [Perf 3 ans (%)], date AS MAJ FROM opcvm WHERE date=(SELECT MAX(date) FROM opcvm) ORDER BY perf_1y DESC', conn)
    except Exception:
        df_opc = pd.DataFrame()
    finally:
        conn.close()

    buf = io.BytesIO()
    from opcvm_export import _style_and_autofit
    with pd.ExcelWriter(buf, engine='openpyxl') as writer:
        df_q_s = df_q.sort_values('Var. Séance (%)', ascending=False) if 'Var. Séance (%)' in df_q.columns else df_q
        df_q_s.to_excel(writer, sheet_name='Cotations_BVMT', index=False)
        _style_and_autofit(writer.sheets['Cotations_BVMT'], df_q_s)
        if not df_sec.empty:
            _scol = 'Perf. Période (%)' if 'Perf. Période (%)' in df_sec.columns else ('Var. Séance (%)' if 'Var. Séance (%)' in df_sec.columns else df_sec.columns[0])
            df_sec_s = df_sec.sort_values(_scol, ascending=False)
            df_sec_s.to_excel(writer, sheet_name='Statistiques_17_Secteurs', index=False)
            _style_and_autofit(writer.sheets['Statistiques_17_Secteurs'], df_sec_s)
        if not df_opc.empty:
            df_opc.to_excel(writer, sheet_name='Palmares_OPCVM', index=False)
            _style_and_autofit(writer.sheets['Palmares_OPCVM'], df_opc)
    return buf.getvalue()


def _build_stock_pdf(db_path: str, ticker: str) -> bytes:
    df_q = _get_latest_quotes(db_path)
    row = df_q[df_q["Code"] == ticker]
    if row.empty:
        return b""
    r = row.iloc[0]

    class BTAQPDF(FPDF):
        def header(self):
            self.set_fill_color(11, 25, 44)
            self.rect(0, 0, 210, 30, "F")
            self.set_fill_color(212, 175, 55)
            self.rect(0, 30, 210, 1.5, "F")
            self.set_xy(10, 6)
            self.set_text_color(212, 175, 55)
            self.set_font("Symbol", "", 17)
            self.cell(4.5, 10, "b", new_x="RIGHT", new_y="TOP")
            self.set_font("Helvetica", "B", 16)
            self.cell(23, 10, "TAQ.AI", new_x="RIGHT", new_y="TOP")
            self.set_text_color(255, 255, 255)
            self.set_font("Helvetica", "B", 12)
            self.cell(0, 10, f" | NOTE DE SYNTHESE BOURSIERE : {r['Code']}", new_x="LMARGIN", new_y="NEXT")
            self.set_x(10)
            self.set_font("Helvetica", "", 9)
            self.set_text_color(203, 213, 225)
            self.cell(0, 6, f"Bourse, Technologie & Analyse Quantitative | www.btaq.tn | Edition : {datetime.now().strftime('%d/%m/%Y %H:%M')}", new_x="LMARGIN", new_y="NEXT")
            self.ln(8)

        def footer(self):
            self.set_y(-16)
            self.set_draw_color(212, 175, 55)
            self.line(10, self.get_y(), 200, self.get_y())
            self.set_font("Helvetica", "I", 8)
            self.set_text_color(100, 116, 139)
            self.cell(165, 8, "2026 BETAQ.AI (bTAQ.AI) - 01 Rue 13 Aout 1956, Carthage Byrsa, 2025 Tunis | www.btaq.tn | contact@btaq.tn", align="L")
            self.cell(0, 8, f"Page {self.page_no()}/{{nb}}", align="R")

    pdf = BTAQPDF()
    pdf.alias_nb_pages()
    pdf.add_page()

    pdf.ln(10)
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 13)
    soc_clean = str(r["Société"]).encode("latin-1", "replace").decode("latin-1")
    sec_clean = str(r["Secteur"]).encode("latin-1", "replace").decode("latin-1")
    pdf.cell(0, 8, f"Societe : {soc_clean} ({r['Code']})", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 7, f"Secteur d'activite : {sec_clean}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, f"Derniere seance cotee : {r['Date']}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, f"Dernier cours de cloture : {r['Cours (TND)']:.3f} TND", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, f"Variation journaliere : {r['Var. Séance (%)']:+.2f} %", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, f"Capitaux echanges (seance) : {r['Capitaux (TND)']:,.0f} TND".replace(",", " "), new_x="LMARGIN", new_y="NEXT")

    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, "Contexte Macro-Economique de Reference (Tunisie) :", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(0, 6, "Taux Directeur BCT : 7,00 % | Inflation (IPC) : 5,6 % | Croissance PIB T3 : +1,9 % | Frais d'intermediation standard : 0,6 % | Fiscalite CEA applicable selon conditions legales.")

    pdf.ln(8)
    pdf.set_font("Helvetica", "I", 8.5)
    pdf.set_text_color(100, 116, 139)
    pdf.multi_cell(0, 5, "Avertissement reglementaire : Document genere automatiquement a titre purement informatif par BETAQ.AI - Bourse, Technologie & Analyse Quantitative (www.btaq.tn | contact@btaq.tn). Ne constitue pas un conseil en investissement personnalise.")
    return bytes(pdf.output())


def render_alerts_and_exports_page(db_path: str = "data/bvmt.db", username: str = "invité"):
    _init_alerts_table(db_path)

    st.markdown("<div style='font-size:22px; font-weight:700; color:#0f172a; margin-bottom:2px;'>🔔 Alertes Marché &amp; 📥 Rapports PDF / Excel</div>", unsafe_allow_html=True)
    st.caption("Surveillance automatique des seuils de prix BVMT et exportation instantanée des données de marché.")

    from portfolio_alerts_helper import load_opcvm_quotes, get_client_holdings
    df_bvmt = _get_latest_quotes(db_path)
    df_opc = load_opcvm_quotes(db_path)
    df_q = pd.concat([df_bvmt, df_opc[~df_opc['Code'].isin(df_bvmt['Code'])]], ignore_index=True) if not df_opc.empty else df_bvmt.copy()
    if df_q.empty:
        st.warning('Aucune donn\u00e9e de march\u00e9 disponible.')
        return
    price_map = dict(zip(df_q['Code'], df_q['Cours (TND)']))
    var_map = dict(zip(df_q['Code'], df_q['Var. S\u00e9ance (%)']))
    name_map = dict(zip(df_q['Code'], df_q['Soci\u00e9t\u00e9']))
    df_hold = get_client_holdings(db_path, price_map, name_map)
    hold_map = df_hold.set_index('Code / ISIN').to_dict(orient='index') if not df_hold.empty else {}

    _sel_ae = st.selectbox("Rubrique Alertes & Exports", ["🔔 Mes Alertes de Marché", "📥 Export Excel & Fiches PDF"], key="ae_mob_sel")

    if _sel_ae == "🔔 Mes Alertes de Marché":
        import alert_dispatcher as _ad_top
        _ad_top.render_notification_settings(username, db_path)
        conn = sqlite3.connect(db_path)
        alerts = conn.execute(
            "SELECT id, ticker, condition_type, target_value, note, created_at FROM user_alerts WHERE username = ? ORDER BY id DESC",
            (username,)
        ).fetchall()
        conn.close()

        # Verification ultra-rapide en memoire des alertes declenchees
        triggered = []
        for aid, tk, ctype, tval, note, dt in alerts:
            cur_p = price_map.get(tk)
            cur_v = var_map.get(tk, 0.0)
            if cur_p is None:
                continue
            hit = False
            if ctype == "Prix >= Cible (TND)" and cur_p >= tval:
                hit = True
            elif ctype == "Prix <= Cible (TND)" and cur_p <= tval:
                hit = True
            elif ctype == "Variation Séance >= (%)" and cur_v >= tval:
                hit = True
            elif ctype == "Variation Séance <= (%)" and cur_v <= tval:
                hit = True
            if hit:
                triggered.append((aid, tk, ctype, tval, cur_p, cur_v, note))

        if triggered:
            st.error(f"🚨 **{len(triggered)} alerte(s) déclenchée(s) sur les cours actuels !**")
            for aid, tk, ctype, tval, cur_p, cur_v, note in triggered:
                st.markdown(f"- **{tk}** : Cours actuel **{cur_p:.3f} TND** (`{cur_v:+.2f}%`) — Condition atteinte : *{ctype} {tval}* {f'({note})' if note else ''}")

        if not df_hold.empty:
            with st.expander(f'\U0001f4bc Mes lignes r\u00e9elles & virtuelles d\u00e9tenues ({len(df_hold)} positions)', expanded=True):
                st.dataframe(df_hold, width='stretch', hide_index=True)
            _sc1, _sc2, _sc3 = st.columns([1.1, 1.1, 1.8])
            _sl_thr = _sc1.number_input("Seuil Stop-Loss (%)", min_value=-50.0, max_value=-0.5, value=-5.0, step=0.5, key="al_sl_thr")
            _tp_thr = _sc2.number_input("Seuil Take-Profit (%)", min_value=0.5, max_value=100.0, value=10.0, step=0.5, key="al_tp_thr")
            if _sc3.button("\U0001f6e1\ufe0f G\u00e9n\u00e9rer alertes (-5% / +10%) sur mes positions", key="btn_auto_hold_al"):
                _con_a = sqlite3.connect(db_path)
                _exist = {(r[0], r[1]) for r in _con_a.execute("SELECT ticker, condition_type FROM user_alerts WHERE username = ?", (username,)).fetchall()}
                _added = 0
                for _, _hr in df_hold.iterrows():
                    _tk_h, _pru_h = str(_hr["Code / ISIN"]), float(_hr["PRU (TND)"])
                    if _pru_h <= 0: continue
                    for _ct, _tv, _nt in [("Prix <= Cible (TND)", round(_pru_h * (1 + _sl_thr / 100.0), 3), f"Stop-Loss {_sl_thr:+.1f}% (PRU {_pru_h:.3f})"), ("Prix >= Cible (TND)", round(_pru_h * (1 + _tp_thr / 100.0), 3), f"Take-Profit {_tp_thr:+.1f}% (PRU {_pru_h:.3f})")]:
                        if (_tk_h, _ct) not in _exist:
                            _con_a.execute("INSERT INTO user_alerts (username, ticker, condition_type, target_value, note, created_at) VALUES (?, ?, ?, ?, ?, datetime('now'))", (username, _tk_h, _ct, _tv, _nt))
                            _exist.add((_tk_h, _ct)); _added += 1
                _con_a.commit(); _con_a.close()
                st.success(f"{_added} alerte(s) cr\u00e9\u00e9e(s) sur vos positions d\u00e9tenues."); st.rerun()
            _auto_trig = []
            for _, _hr in df_hold.iterrows():
                _pnl = float(_hr["+/- Value (%)"])
                if _pnl <= _sl_thr: _auto_trig.append(f"\U0001f534 **{_hr['Code / ISIN']}** ({_hr['Classe']} - {_hr['Portefeuille']}) : Moins-value latente **{_pnl:+.2f}%** (\u2264 {_sl_thr:+.1f}%)")
                elif _pnl >= _tp_thr: _auto_trig.append(f"\U0001f7e2 **{_hr['Code / ISIN']}** ({_hr['Classe']} - {_hr['Portefeuille']}) : Plus-value latente **{_pnl:+.2f}%** (\u2265 {_tp_thr:+.1f}%)")
    _auto_trig = locals().get('_auto_trig', [])
    try:
        import risque_bvmt as _rb_al
        _held_set = set(df_hold["Code / ISIN"].astype(str).str.upper())
        for _an in _rb_al.radar_anomalies_bvmt(jours_recents=2):
            if _an["ticker"] in _held_set:
                _auto_trig.append(f"\U0001f4e1 **{_an['ticker']}** (Position d\u00e9tenue) : {_an['signaux']} ({_an['date']})")
    except Exception: pass
    for _msg_a in _auto_trig: st.warning(_msg_a)
    _opts_sc = (['\U0001f3af Mes lignes d\u00e9tenues'] if not df_hold.empty else []) + ['\U0001f4c8 Soci\u00e9t\u00e9s cot\u00e9es BVMT', '\U0001f3e6 OPCVM (SICAV / FCP)']
    scope_al = st.radio('Triage / Univers des titres \u00e0 surveiller', _opts_sc, horizontal=True, key='al_scope_rad')
    if 'Mes lignes' in scope_al and not df_hold.empty:
        choices_tk = df_hold['Code / ISIN'].unique().tolist()
    elif 'OPCVM' in scope_al and not df_opc.empty:
        choices_tk = df_opc.sort_values('Soci\u00e9t\u00e9')['Code'].tolist()
    else:
        choices_tk = df_bvmt['Code'].tolist()
        try:
            import alert_dispatcher
            alert_dispatcher.dispatch_triggered_alerts(df_bvmt, db_path)
            alert_dispatcher.dispatch_daily_recap_15h(df_bvmt, db_path)
            pass
        except Exception:
            pass
        st.markdown('###### \u2795 Cr\u00e9er une nouvelle alerte personnalis\u00e9e')
        st.markdown('<style>div[data-testid="stNumberInput"] button{display:none!important;} div[data-testid="stNumberInput"] input{padding:6px 10px!important;font-variant-numeric:tabular-nums;}</style>', unsafe_allow_html=True)
        a_tk = st.selectbox('Titre / Fonds OPCVM', choices_tk, key='al_tk_sel', format_func=lambda x: f"{x} \u2014 {name_map.get(x, x)}" + (f" [PRU {hold_map[x]['PRU (TND)']:.3f}]" if x in hold_map else ''))
        a_cond = st.radio('Condition de d\u00e9clenchement', ['Prix >= Cible (TND)', 'Prix <= Cible (TND)', 'Variation S\u00e9ance >= (%)', 'Variation S\u00e9ance <= (%)'], horizontal=True, key='al_cond_sel')
        _last_p = float(price_map.get(a_tk, 10.0))
        _is_pct = '(%)' in a_cond
        _def_val = (-2.0 if '<=' in a_cond else 2.0) if _is_pct else _last_p
        with st.form('form_new_alert', clear_on_submit=True):
            c3, c4 = st.columns([1.8, 1.5])
            _lbl = f"Seuil (%) \u2014 Cours actuel : {_last_p:,.3f} TND (ex: +2.00 % \u2192 {_last_p * 1.02:,.3f} TND)" if _is_pct else f"Seuil (TND) \u2014 Derni\u00e8re cote / VL : {_last_p:,.3f} TND"
            a_val = c3.number_input(_lbl, value=_def_val, min_value=-10000000.0, max_value=10000000.0, step=(0.25 if _is_pct else 0.1), format=('%.2f' if _is_pct else '%.3f'), key=f'al_val_{a_tk}_{a_cond}')
            a_note = c4.text_input('Note (optionnel)', placeholder='Ex: Objectif prise de b\u00e9n\u00e9fice')
            if st.form_submit_button('\U0001f514 Activer l\'alerte', type='primary'):
                c_in = sqlite3.connect(db_path)
                c_in.execute('INSERT INTO user_alerts (username, ticker, condition_type, target_value, note, created_at) VALUES (?, ?, ?, ?, ?, ?)', (username, a_tk, a_cond, float(a_val), a_note.strip(), datetime.now().strftime('%Y-%m-%d %H:%M')))
                c_in.commit()
                c_in.close()
                st.success(f'Alerte enregistr\u00e9e sur {a_tk} ({name_map.get(a_tk, a_tk)}) !')
                st.rerun()

        if alerts:
            st.markdown("###### 📋 Vos alertes actives")
            for aid, tk, ctype, tval, note, dt in alerts:
                cur_p = price_map.get(tk, 0.0)
                col_a1, col_a2 = st.columns([4.5, 1])
                pos_tag = f" | 💼 Qté: `{hold_map[tk]['Qté']}` • PRU: `{hold_map[tk]['PRU (TND)']:.3f}` (`{hold_map[tk]['+/- Value (%)']:+.2f}%`)" if tk in hold_map else ""
                col_a1.markdown(f"**{tk}** ({name_map.get(tk, tk)}) \u2022 Cours/VL : `{cur_p:.3f} TND`{pos_tag} \u2014 **{ctype} `{tval}`** {f'- *{note}*' if note else ''}")
                if col_a2.button("🗑️ Supprimer", key=f"del_al_{aid}"):
                    c_del = sqlite3.connect(db_path)
                    c_del.execute("DELETE FROM user_alerts WHERE id = ?", (aid,))
                    c_del.commit()
                    c_del.close()
                    st.rerun()

    if _sel_ae == "📥 Export Excel & Fiches PDF":
        st.markdown("###### 📊 Exportation du Classeur Excel Complet (Multi-Onglets)")
        st.write("Téléchargez en un clic l'ensemble des cotations BVMT, le classement des 17 secteurs et le baromètre OPCVM.")
        st.download_button(
            "📥 Télécharger BVMT_Analytics_Pro.xlsx (Direct)",
            data=_build_excel_workbook(db_path),
            file_name=f"BVMT_Analytics_Pro_{datetime.now().strftime('%Y%m%d')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary"
        )

        st.markdown("---")
        st.markdown("###### 📄 Génération de Note de Synthèse PDF par Société")
        col_p1, col_p2 = st.columns([2, 1.5])
        sel_pdf_tk = col_p1.selectbox("Choisir la soci\u00e9t\u00e9 cot\u00e9e BVMT :", df_bvmt["Code"].tolist(), format_func=lambda x: f"{x} \u2014 {name_map.get(x, x)}", key="pdf_tk_sel")
        col_p2.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
        col_p2.download_button(
            f"📄 Télécharger Note_{sel_pdf_tk}.pdf",
            data=_build_stock_pdf(db_path, sel_pdf_tk),
            file_name=f"Note_Synthese_{sel_pdf_tk}_{datetime.now().strftime('%Y%m%d')}.pdf",
            mime="application/pdf",
            type="primary",
            width='stretch'
        )


from compliance_footer import render_pedagogical_notice as _render_ped_notice, get_pedagogical_text as _get_ped_txt, append_pedagogical_sheet_row as _append_ped_row

def _compute_portfolio_quant_summary(db_path: str) -> dict:
    import numpy as np
    conn = sqlite3.connect(db_path)
    try:
        tx = pd.read_sql_query("SELECT ticker, side, quantity, price FROM transactions", conn)
        if tx.empty: return {"empty": True}
        tx["signed_qty"] = np.where(tx["side"].str.upper() == "BUY", tx["quantity"], -tx["quantity"])
        pos = tx.groupby("ticker", as_index=False)["signed_qty"].sum()
        pos = pos[pos["signed_qty"] > 0]
        if pos.empty: return {"empty": True}
        prices_df = pd.read_sql_query("SELECT ticker, date, close, volume FROM prices WHERE ticker IN ({}) ORDER BY date ASC".format(",".join("?"*len(pos))), conn, params=pos["ticker"].tolist())
    finally:
        conn.close()
    last_px = prices_df.groupby("ticker")["close"].last().to_dict()
    pos["last_price"] = pos["ticker"].map(last_px).fillna(0.0)
    pos["val_tnd"] = pos["signed_qty"] * pos["last_price"]
    tot_val = float(pos["val_tnd"].sum())
    if tot_val <= 0: return {"empty": True}
    pos["poids_pct"] = pos["val_tnd"] / tot_val * 100.0
    max_w = float(pos["poids_pct"].max())
    ucits_ok = max_w <= 10.0 and float(pos.loc[pos["poids_pct"] > 5.0, "poids_pct"].sum()) <= 40.0
    piv = prices_df.pivot(index="date", columns="ticker", values="close").ffill().dropna()
    rets = piv.pct_change().dropna()
    w_vec = np.array([float(pos.loc[pos["ticker"] == c, "val_tnd"].iloc[0]) / tot_val for c in rets.columns]) if not rets.empty else np.array([])
    if len(rets) >= 5 and len(w_vec) == len(rets.columns):
        p_ret = rets.values @ w_vec
        rf_d = 0.07 / 252.0
        vol_ann = float(np.std(p_ret) * np.sqrt(252) * 100.0)
        sharpe = float(((np.mean(p_ret) - rf_d) / np.std(p_ret)) * np.sqrt(252)) if np.std(p_ret) > 0 else 0.0
        down = p_ret[p_ret < rf_d]
        sortino = float(((np.mean(p_ret) - rf_d) / np.std(down)) * np.sqrt(252)) if len(down) > 1 and np.std(down) > 0 else sharpe
        var95_1d = float(-np.percentile(p_ret, 5) * tot_val)
        cum = np.cumprod(1.0 + p_ret)
        mdd = float(np.min(cum / np.maximum.accumulate(cum) - 1.0) * 100.0)
    else:
        vol_ann, sharpe, sortino, var95_1d, mdd = 0.0, 0.0, 0.0, 0.0, 0.0
    return {"empty": False, "nb_lignes": len(pos), "tot_val": tot_val, "max_w": max_w, "ucits_ok": ucits_ok, "vol_ann": vol_ann, "sharpe": sharpe, "sortino": sortino, "var95_1d": var95_1d, "mdd": mdd}

def _render_annexed_recap_report(db_path: str):
    q = _compute_portfolio_quant_summary(db_path)
    st.markdown("---")
    st.markdown("<div style='background:#0B192C;color:#FFFFFF;padding:12px 16px;border-radius:8px;border-left:4px solid #D4AF37;'><b style='color:#D4AF37;'>📑 RAPPORT RÉCAPITULATIF ANNEXÉ — DIAGNOSTIC RISQUE, PERFORMANCE & CONFORMITÉ BVMT</b></div>", unsafe_allow_html=True)
    if q.get("empty"):
        st.info("Aucune position ouverte détectée dans le portefeuille réel pour le calcul multi-actifs (Sharpe / Sortino / VaR 95 %).")
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Valorisation Portefeuille", f"{q['tot_val']:,.2f} TND", f"{q['nb_lignes']} lignes")
        c2.metric("Sharpe / Sortino (Ann.)", f"{q['sharpe']:.2f} / {q['sortino']:.2f}", f"Volatilité : {q['vol_ann']:.1f}%")
        c3.metric("VaR 95 % (1 séance)", f"-{q['var95_1d']:,.2f} TND", f"Max DD : {q['mdd']:.2f}%")
        c4.metric("Conformité UCITS 5/10/40", "Conforme" if q["ucits_ok"] else "Concentration > 10%", f"Ligne max : {q['max_w']:.1f}%")
    _render_ped_notice()

    _render_annexed_recap_report(db_path)
