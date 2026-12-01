import sqlite3
from datetime import datetime
import numpy as np
import pandas as pd
from fpdf import FPDF
import streamlit as st
import cfa_question_bank


CFA_CURRICULUM = {
    1: {
        "badge": "CFA LEVEL I",
        "titre": "Level I — Fondamentaux Quantitatifs, Comptables & Marché BVMT",
        "objectif": "Maîtriser la valeur temps de l'argent, l'analyse des états financiers, les obligations BTA et la microstructure de la BVMT.",
        "modules": [
            ("1.1 Valeur Temps de l'Argent (Quantitative Methods)", "VA = Flux / (1 + r)^t   |   VAN = Σ [Flux_t / (1 + r)^t] - I0", "Avec un taux sans risque BCT de 7,00 %, un flux de 1 000 TND dans 3 ans vaut 816,30 TND aujourd'hui."),
            ("1.2 États Financiers & Ratios Clés (Financial Statement Analysis)", "PER = Cours / BPA   |   PBR = Cours / Actif Net   |   ROE = Résultat Net / Capitaux Propres", "Sur la BVMT, les banques s'évaluent via ROE et PBR ; l'industrie et l'agroalimentaire via PER et EBITDA."),
            ("1.3 Obligations Souveraines & BTA (Fixed Income)", "Variation Prix (%) ≈ - Duration Modifiée × Δ Taux (%)", "Une baisse du taux directeur BCT valorise mécaniquement les OPCVM obligataires investis en BTA."),
            ("1.4 Microstructure & Coûts de Transaction BVMT", "Rendement Net = Rendement Brut - Frais (0,6 % + TVA) - Fiscalité", "Intégrer systématiquement le Spread Bid-Ask et les frais d'intermédiation avant toute décision.")
        ]
    },
    2: {
        "badge": "CFA LEVEL II",
        "titre": "Level II — Évaluation d'Actifs, DCF, MEDAF & Produits Dérivés",
        "objectif": "Calculer la valeur intrinsèque d'une société cotée, déterminer son coût du capital (WACC) et maîtriser les couvertures de change.",
        "modules": [
            ("2.1 Modèle de Gordon-Shapiro & DCF (Equity Valuation)", "P0 = D1 / (k - g)   avec D1 = D0 × (1 + g) et k > g", "Toujours actualiser le dividende futur attendu D1 et vérifier la sensibilité de la valeur terminale à g."),
            ("2.2 Modèle MEDAF / CAPM & WACC (Corporate Issuers)", "E(Ri) = Rf + βi × [E(Rm) - Rf]   |   CMPC = (E/V)Ke + (D/V)Kd(1-IS)", "Le Bêta mesure le risque systématique par rapport au TUNINDEX ; la dette bénéficie de l'économie d'impôt."),
            ("2.3 Multiples Sectoriels & Comparables BVMT", "VE / EBITDA   |   P / B   |   Rendement Dividende = D1 / P0", "Comparer chaque valeur aux moyennes de son propre secteur (17 secteurs suivis dans CantaTun)."),
            ("2.4 Produits Dérivés & Couverture de Change (Derivatives)", "Forward = Spot × (1 + r_TND) / (1 + r_EUR)", "Protéger les marges des sociétés cotées exportatrices/importatrices contre les fluctuations EUR/TND et USD/TND.")
        ]
    },
    3: {
        "badge": "CFA LEVEL III",
        "titre": "Level III — Gestion de Portefeuille UCITS, Fiscalité & Risque",
        "objectif": "Construire une allocation optimale sous contraintes UCITS (5/10/40), piloter la fiscalité CTO/CEA et maîtriser les risques extrêmes.",
        "modules": [
            ("3.1 Frontière Efficiente & Ratio de Sharpe (Portfolio Mgmt)", "Ratio de Sharpe = (Rp - Rf) / σp", "Combiner des valeurs faiblement corrélées pour maximiser le rendement ajusté du risque."),
            ("3.2 Contraintes Réglementaires UCITS (5 / 10 / 40)", "Max 10 % par ligne   |   Somme des lignes > 5 % limitée à 40 %", "Norme prudentielle appliquée directement dans l'Optimiseur de Portefeuille de CantaTun."),
            ("3.3 Ingénierie Fiscale : CTO vs CEA (Wealth Planning)", "Avantage fiscal CEA sous conditions légales de détention", "Optimiser la fiscalité nette en arbitrant entre Compte Titres Ordinaire (CTO) et Compte Épargne en Actions (CEA)."),
            ("3.4 Finance Comportementale & VaR (Risk Management)", "VaR 95 % ≈ μ - 1,65 × σ   |   Drawdown Maximal", "Neutraliser l'aversion aux pertes et l'effet moutonnier grâce à des règles quantitatives et des alertes automatiques.")
        ]
    }
}


def _init_cfa_db(db_path: str = "data/bvmt.db"):
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS cfa_progress_v2 (
                username TEXT PRIMARY KEY,
                unlocked_level INTEGER NOT NULL DEFAULT 1,
                score_l1 INTEGER DEFAULT 0,
                score_l2 INTEGER DEFAULT 0,
                score_l3 INTEGER DEFAULT 0,
                updated_at TEXT
            )
        """)
        conn.commit()
    finally:
        conn.close()


def _get_cfa_progress(db_path: str, username: str) -> dict:
    _init_cfa_db(db_path)
    conn = sqlite3.connect(db_path)
    try:
        row = conn.execute(
            "SELECT unlocked_level, score_l1, score_l2, score_l3 FROM cfa_progress_v2 WHERE username = ?",
            (username,)
        ).fetchone()
        if not row:
            conn.execute(
                "INSERT INTO cfa_progress_v2 (username, unlocked_level, score_l1, score_l2, score_l3, updated_at) VALUES (?, 1, 0, 0, 0, ?)",
                (username, datetime.now().strftime("%Y-%m-%d %H:%M"))
            )
            conn.commit()
            return {"unlocked_level": 1, "score_l1": 0, "score_l2": 0, "score_l3": 0}
        return dict(zip(['unlocked_level','score_l1','score_l2','score_l3'], [int(x) for x in row]))
    finally:
        conn.close()


def _record_cfa_exam(db_path: str, username: str, level: int, score: int):
    prog = _get_cfa_progress(db_path, username)
    passed = score >= 50
    new_unlocked = prog["unlocked_level"]
    if passed and level >= new_unlocked and level < 3:
        new_unlocked = level + 1
    col = f"score_l{level}"
    best = max(prog[col], score)
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            f"UPDATE cfa_progress_v2 SET unlocked_level = ?, {col} = ?, updated_at = ? WHERE username = ?",
            (new_unlocked, best, datetime.now().strftime("%Y-%m-%d %H:%M"), username)
        )
        conn.commit()
    finally:
        conn.close()


@st.cache_data(ttl=900, show_spinner=False)
def _get_bvmt_student_lab(db_path: str = "data/bvmt.db") -> pd.DataFrame:
    conn = sqlite3.connect(db_path)
    try:
        comp = pd.read_sql_query("SELECT ticker, name, COALESCE(sector, 'Autres') AS sector FROM companies", conn)
        prices = pd.read_sql_query("SELECT ticker, date, close FROM prices ORDER BY date ASC", conn)
    finally:
        conn.close()
    if comp.empty or prices.empty:
        return pd.DataFrame()
    prices["close"] = pd.to_numeric(prices["close"], errors="coerce")
    prices = prices.dropna(subset=["close"])
    prices = prices[prices["close"] > 0]
    idx_sub = prices[prices["ticker"] == "TUNINDEX"].sort_values("date").set_index("date")["close"].pct_change().dropna()

    rows = []
    for _, r in comp.iterrows():
        tk = r["ticker"]
        if tk == "TUNINDEX":
            continue
        sub = prices[prices["ticker"] == tk].sort_values("date")
        if len(sub) < 20:
            continue
        rets = sub.set_index("date")["close"].pct_change().dropna()
        ann_ret = float(rets.mean() * 252 * 100.0)
        ann_vol = float(rets.std() * np.sqrt(252) * 100.0)
        sharpe = (ann_ret - 7.0) / ann_vol if ann_vol > 0 else 0.0
        common = rets.index.intersection(idx_sub.index)
        beta = float(np.cov(rets.loc[common], idx_sub.loc[common]) / np.var(idx_sub.loc[common])) if len(common) >= 15 and np.var(idx_sub.loc[common]) > 0 else 1.0
        rows.append({
            "Code": tk, "Société": r["name"], "Secteur": r["sector"],
            "Dernier Cours (TND)": round(float(sub["close"].iloc[-1]), 3),
            "Rdt Annualisé (%)": round(ann_ret, 2),
            "Volatilité (%)": round(ann_vol, 2),
            "Sharpe (Rf=7%)": round(sharpe, 2),
            "Bêta vs TUNINDEX": round(beta, 2)
        })
    return pd.DataFrame(rows).sort_values("Code").reset_index(drop=True)


def _build_cfa_diploma_pdf(student_name: str, school: str, level: int, score: int) -> bytes:
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.add_page()
    pdf.set_draw_color(30, 58, 138)
    pdf.set_line_width(1.6)
    pdf.rect(10, 10, 277, 190)
    pdf.set_fill_color(30, 58, 138)
    pdf.rect(14, 14, 269, 28, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 17)
    pdf.set_y(21)
    pdf.cell(0, 12, f"BVMT ANALYTICS PRO - ACADEMIE FINANCE & BOURSE (CFA LEVEL {level})", align="C")

    pdf.set_text_color(15, 23, 42)
    pdf.set_y(54)
    pdf.set_font("Helvetica", "B", 23)
    pdf.cell(0, 12, f"CERTIFICAT D'ADMISSION - CFA LEVEL {level}", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)
    pdf.set_font("Helvetica", "", 13)
    pdf.cell(0, 8, "Delivre officiellement a :", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(30, 58, 138)
    s_clean = student_name.encode("latin-1", "replace").decode("latin-1")
    u_clean = school.encode("latin-1", "replace").decode("latin-1")
    pdf.cell(0, 11, s_clean.upper(), align="C", new_x="LMARGIN", new_y="NEXT")
    if u_clean.strip():
        pdf.set_font("Helvetica", "I", 12)
        pdf.set_text_color(71, 85, 105)
        pdf.cell(0, 8, f"Institution / Filiere : {u_clean}", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "", 12)
    pdf.multi_cell(0, 7, f"Pour avoir valide l'examen progressif de 60 questions du CFA Level {level} applique a la BVMT avec un score certifie de {score} / 60 (Seuil d'admission : 50 / 60).", align="C")
    pdf.set_y(168)
    pdf.set_font("Helvetica", "I", 10)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(0, 6, f"Date : {datetime.now().strftime('%d/%m/%Y')} - Terminal CantaTun", align="C")
    return bytes(pdf.output())


def render_cfa_academy_page(db_path: str = "data/bvmt.db", username: str = "etudiant"):
    prog = _get_cfa_progress(db_path, username)
    unlocked = prog["unlocked_level"]

    st.markdown("<div style='font-size:22px; font-weight:700; color:#0f172a; margin-bottom:2px;'>🎓 Académie Finance &amp; Bourse — Cursus Complet CFA (Levels I, II &amp; III)</div>", unsafe_allow_html=True)
    st.caption("Parcours universitaire et professionnel progressif. Validez chaque niveau avec au moins 50 / 60 points (6 paliers × 10 questions) pour débloquer le niveau suivant.")

    c_l1, c_l2, c_l3 = st.columns(3)
    c_l1.info(f"🔓 **CFA Level I** — Score : **{prog['score_l1']} / 60** {'✅ Validé' if prog['score_l1'] >= 50 else '⏳ En cours'}")
    if unlocked >= 2:
        c_l2.info(f"🔓 **CFA Level II** — Score : **{prog['score_l2']} / 60** {'✅ Validé' if prog['score_l2'] >= 50 else '⏳ Débloqué'}")
    else:
        c_l2.warning("🔒 **CFA Level II** — Verrouillé (Requiert ≥ 50/60 au Level I)")
    if unlocked >= 3:
        c_l3.info(f"🔓 **CFA Level III** — Score : **{prog['score_l3']} / 60** {'🏆 Certifié' if prog['score_l3'] >= 50 else '⏳ Débloqué'}")
    else:
        c_l3.warning("🔒 **CFA Level III** — Verrouillé (Requiert ≥ 50/60 au Level II)")

    t_cours, t_lib, t_exam, t_lab, t_sim = st.tabs([
        "📚 Cours CFA (Levels I, II & III)",
        "📖 Bibliothèque & Références", "📝 Examen Progressif (60 Questions — Seuil 50/60)",
        "📊 Laboratoire Réel BVMT (Données PFE / TD)",
        "🧮 Simulateurs Financiers CFA"
    ])

    with t_cours:
        sel_lvl_c = st.radio('Sélectionnez le niveau du programme :', [1, 2, 3], format_func=lambda x: f'CFA Level {x}', horizontal=True)
        if sel_lvl_c > unlocked:
            st.error(f"🔒 **Accès verrouillé :** Obtenez au moins **50 / 60** à l'examen du **CFA Level {sel_lvl_c - 1}** pour débloquer le Level {sel_lvl_c}.")
        else:
            cur = CFA_CURRICULUM[sel_lvl_c]
            st.markdown(f"##### {cur['titre']}")
            st.write(cur["objectif"])
            for mod_t, mod_f, mod_ex in cur["modules"]:
                with st.expander(f"📘 {mod_t}", expanded=True):
                    st.info(f"**Formule de référence :** `{mod_f}`")
                    st.markdown(f"**Application BVMT :** {mod_ex}")

    with t_lib:
        import importlib, cfa_library
        importlib.reload(cfa_library)
        cfa_library.render_cfa_library_tab(unlocked)

    with t_exam:
        avail_levels = [lvl for lvl in range(1,4) if lvl <= unlocked]
        ex_lvl = st.selectbox("Choisissez l'examen à passer :", avail_levels, format_func=lambda x: f"Examen Officiel CFA Level {x} (60 questions progressives • Seuil : 50/60)")
        exam_key = f"cfa_exam_paper_L{ex_lvl}"
        col_ex1, col_ex2 = st.columns([3, 1.3])
        col_ex1.caption("Chaque passage génère un sujet inédit (exercices chiffrés renouvelés + ordre aléatoire des questions et réponses).")
        if col_ex2.button("🔄 Générer un nouveau sujet", key=f"regen_ex_{ex_lvl}", use_container_width=True):
            st.session_state[exam_key] = cfa_question_bank.generate_dynamic_exam(ex_lvl)
            st.rerun()

        if exam_key not in st.session_state:
            st.session_state[exam_key] = cfa_question_bank.generate_dynamic_exam(ex_lvl)

        paper = st.session_state[exam_key]
        with st.form(f"form_cfa_exam_60_L{ex_lvl}"):
            all_user_choices = []
            q_counter = 0
            for pal in paper:
                with st.expander(f"🎯 {pal['palier_label']} (10 questions)", expanded=(pal["palier_num"] == 1)):
                    for q_txt, opts, good in pal["questions"]:
                        q_counter += 1
                        choice = st.radio(f"**Q{q_counter}.** {q_txt}", opts, key=f"ex60_L{ex_lvl}_q{q_counter}", index=None)
                        all_user_choices.append((q_counter, q_txt, choice, good))
            submitted_ex = st.form_submit_button(f"✅ Soumettre ma copie CFA Level {ex_lvl} (60 questions)", type="primary")

        if submitted_ex:
            score_60 = sum(1 for _, _, ch, gd in all_user_choices if ch == gd)
            _record_cfa_exam(db_path, username, ex_lvl, score_60)
            st.session_state[exam_key] = cfa_question_bank.generate_dynamic_exam(ex_lvl)
            if score_60 >= 50:
                st.success(f"🎉 **ADMIS AU CFA LEVEL {ex_lvl} ! Score certifié : {score_60} / 60** (Seuil requis : 50/60).")
                if ex_lvl < 3:
                    st.balloons()
                    st.info(f"🔓 **Le CFA Level {ex_lvl + 1} est désormais débloqué !**")
            else:
                st.error(f"📊 **Score obtenu : {score_60} / 60** — Le seuil d'admission est de **50 / 60**. Révisez et retentez avec un nouveau sujet inédit !")
            with st.expander("📋 Corrigé détaillé de votre copie", expanded=(score_60 < 50)):
                for qn, qt, ch, gd in all_user_choices:
                    st.markdown(f"✅ **Q{qn}.** {qt} → *{gd}*" if ch == gd else f"❌ **Q{qn}.** {qt} → Votre réponse : *{ch or 'Non répondu'}* | Attendu : **{gd}**")

        best_for_lvl = prog[f"score_l{ex_lvl}"]
        if best_for_lvl >= 50:
            st.markdown("---")
            st.markdown(f"###### 🏅 Télécharger votre Certificat Officiel PDF — CFA Level {ex_lvl} (Score : {best_for_lvl}/60)")
            cp1, cp2, cp3 = st.columns([1.5, 1.5, 1.2])
            st_fullname = cp1.text_input("Nom et Prénom :", value=username, key=f"cert_name_{ex_lvl}")
            st_univ = cp2.text_input("Université / École :", placeholder="Ex: IHEC, ISG, ESSEC...", key=f"cert_univ_{ex_lvl}")
            cp3.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
            cp3.download_button(f"📄 Certificat PDF Level {ex_lvl}", data=_build_cfa_diploma_pdf(st_fullname or username, st_univ, ex_lvl, best_for_lvl), file_name=f"Certificat_CFA_Level_{ex_lvl}_{username}.pdf", mime="application/pdf", type="primary", use_container_width=True)

    with t_lab:
        st.markdown("###### 📊 Laboratoire Empirique BVMT — Données Réelles pour vos TD, Stages & Mémoires (PFE)")
        df_lab = _get_bvmt_student_lab(db_path)
        if not df_lab.empty:
            st.dataframe(df_lab, use_container_width=True, hide_index=True)

    with t_sim:
        c1, c2 = st.columns(2)
        with c1:
            with st.container(border=True):
                st.markdown("###### 📐 Valorisation Intrinsèque (Gordon-Shapiro)")
                d1 = st.number_input("Dividende attendu D1 (TND)", value=5.500, step=0.1, format="%.3f")
                k_pct = st.slider("Taux exigé k (%)", 8.0, 20.0, 12.5, 0.5)
                g_pct = st.slider("Croissance perpétuelle g (%)", 0.0, 10.0, 4.0, 0.5)
                if k_pct > g_pct:
                    st.success(f"**Valeur Intrinsèque P0 : `{d1 / ((k_pct - g_pct) / 100.0):.3f} TND`**")
                else:
                    st.error("k doit être strictement supérieur à g.")
        with c2:
            with st.container(border=True):
                st.markdown("###### ⚖️ Modèle MEDAF (CAPM)")
                beta_s = st.number_input("Bêta de l'action (β)", value=1.05, step=0.05)
                erp_s = st.number_input("Prime de risque marché BVMT (%)", value=5.5, step=0.25)
                st.info(f"**Coût des Fonds Propres (MEDAF, Rf=7%) : `{7.0 + beta_s * erp_s:.2f} %`**")

