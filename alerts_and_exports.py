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
        df_opc = pd.read_sql_query(
            "SELECT name AS Fonds, date AS Date, vl AS VL, perf_1y AS Perf_1An, perf_3y AS Perf_3Ans FROM opcvm WHERE date = (SELECT MAX(date) FROM opcvm)",
            conn
        )
    except Exception:
        df_opc = pd.DataFrame()
    finally:
        conn.close()

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df_q.to_excel(writer, sheet_name="Cotations_BVMT", index=False)
        if not df_sec.empty:
            df_sec.to_excel(writer, sheet_name="Statistiques_17_Secteurs", index=False)
        if not df_opc.empty:
            df_opc.to_excel(writer, sheet_name="Palmares_OPCVM", index=False)
    return buf.getvalue()


def _build_stock_pdf(db_path: str, ticker: str) -> bytes:
    df_q = _get_latest_quotes(db_path)
    row = df_q[df_q["Code"] == ticker]
    if row.empty:
        return b""
    r = row.iloc[0]

    pdf = FPDF()
    pdf.add_page()
    pdf.set_fill_color(30, 58, 138)
    pdf.rect(0, 0, 210, 28, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 12, f"BVMT ANALYTICS PRO - NOTE DE SYNTHESE : {r['Code']}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, f"Date d'edition : {datetime.now().strftime('%d/%m/%Y %H:%M')} | Place Financiere de Tunis", new_x="LMARGIN", new_y="NEXT")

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
    pdf.multi_cell(0, 5, "Avertissement reglementaire : Document genere automatiquement a titre purement informatif par CantaTun. Ne constitue pas un conseil en investissement personnalise.")
    return bytes(pdf.output())


def render_alerts_and_exports_page(db_path: str = "data/bvmt.db", username: str = "invité"):
    _init_alerts_table(db_path)

    st.markdown("<div style='font-size:22px; font-weight:700; color:#0f172a; margin-bottom:2px;'>🔔 Alertes Marché &amp; 📥 Rapports PDF / Excel</div>", unsafe_allow_html=True)
    st.caption("Surveillance automatique des seuils de prix BVMT et exportation instantanée des données de marché.")

    df_q = _get_latest_quotes(db_path)
    if df_q.empty:
        st.warning("Aucune donnée de marché disponible.")
        return

    price_map = dict(zip(df_q["Code"], df_q["Cours (TND)"]))
    var_map = dict(zip(df_q["Code"], df_q["Var. Séance (%)"]))
    try:
        import market_sync as _ms
        for _it in _ms.fetch_optiq_market_snapshot():
            _ref = _it.get("referentiel") or {}
            _tk = (_ref.get("ticker") or "").strip()
            _px = float(_it.get("last") or _it.get("close") or 0.0)
            if _tk and _px > 0:
                price_map[_tk] = round(_px, 3)
                var_map[_tk] = round(float(_it.get("change") or 0.0), 2)
    except Exception:
        pass
    st.markdown("""<style>
    div[data-testid="stDownloadButton"] > a,
    div[data-testid="stDownloadButton"] > button {
        background: #1e3a8a !important;
        background-color: #1e3a8a !important;
        color: #ffffff !important;
        border: none !important;
        border-radius: 8px !important;
        font-weight: 600 !important;
        padding: 0.5rem 1.1rem !important;
        text-decoration: none !important;
    }
    div[data-testid="stDownloadButton"] > a *,
    div[data-testid="stDownloadButton"] > button * {
        background: transparent !important;
        background-color: transparent !important;
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
    }
    div[data-testid="stDownloadButton"] > a:hover,
    div[data-testid="stDownloadButton"] > button:hover {
        background: #172554 !important;
        background-color: #172554 !important;
    }
    </style>""", unsafe_allow_html=True)

    t_al, t_exp = st.tabs(["🔔 Mes Alertes de Marché", "📥 Export Excel & Fiches PDF"])

    with t_al:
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

        with st.container(border=True):
            st.markdown("###### ➕ Créer une nouvelle alerte personnalisée")
            c1, c2, c3, c4 = st.columns([1.2, 1.5, 1, 1.5])
            a_tk = c1.selectbox("Valeur BVMT", df_q["Code"].tolist())
            a_cond = c2.selectbox("Condition", ["Prix >= Cible (TND)", "Prix <= Cible (TND)", "Variation Séance >= (%)", "Variation Séance <= (%)"])
            _is_pct = "(%)" in str(a_cond)
            _def_val = 0.0 if _is_pct else float(price_map.get(a_tk, 10.0))
            a_val = c3.number_input("Seuil", value=_def_val, step=0.01 if not _is_pct else 0.1, format="%.3f" if not _is_pct else "%.2f", key=f"seuil_{a_tk}_{_is_pct}")
            a_note = c4.text_input("Note (optionnel)", placeholder="Ex: Objectif prise de bénéfice")
            if st.button("🔔 Activer l'alerte", type="primary"):
                c_in = sqlite3.connect(db_path)
                c_in.execute(
                    "INSERT INTO user_alerts (username, ticker, condition_type, target_value, note, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (username, a_tk, a_cond, float(a_val), a_note.strip(), datetime.now().strftime("%Y-%m-%d %H:%M"))
                )
                c_in.commit()
                c_in.close()
                st.success(f"Alerte enregistrée sur {a_tk} !")
                st.rerun()

        if alerts:
            st.markdown("###### 📋 Vos alertes actives")
            for aid, tk, ctype, tval, note, dt in alerts:
                cur_p = price_map.get(tk, 0.0)
                col_a1, col_a2 = st.columns([4.5, 1])
                col_a1.markdown(f"**{tk}** (Cours : `{cur_p:.3f} TND`) — **{ctype} `{tval}`** {f'— *{note}*' if note else ''}")
                if col_a2.button("🗑️ Supprimer", key=f"del_al_{aid}"):
                    c_del = sqlite3.connect(db_path)
                    c_del.execute("DELETE FROM user_alerts WHERE id = ?", (aid,))
                    c_del.commit()
                    c_del.close()
                    st.rerun()

    with t_exp:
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
        sel_pdf_tk = col_p1.selectbox("Choisir la société cotée :", df_q["Code"].tolist(), key="pdf_tk_sel")
        col_p2.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
        col_p2.download_button(
            f"📄 Télécharger Note_{sel_pdf_tk}.pdf",
            data=_build_stock_pdf(db_path, sel_pdf_tk),
            file_name=f"Note_Synthese_{sel_pdf_tk}_{datetime.now().strftime('%Y%m%d')}.pdf",
            mime="application/pdf",
            type="primary",
            width='stretch'
        )

