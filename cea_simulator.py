from compliance_footer import render_pedagogical_notice as _render_ped_notice
import streamlit as st
import pandas as pd

def calculer_irpp_tunisie_2026(revenu_imposable: float) -> float:
    r = max(0.0, float(revenu_imposable))
    tranches = [
        (5000.0, 0.00), (5000.0, 0.15), (10000.0, 0.25), (10000.0, 0.30),
        (10000.0, 0.33), (10000.0, 0.36), (20000.0, 0.38), (float("inf"), 0.40),
    ]
    impot = 0.0
    reste = r
    for largeur, taux in tranches:
        if reste <= 0:
            break
        part = min(reste, largeur)
        impot += part * taux
        reste -= part
    return round(impot, 3)

def render_public_cea_simulator():
    if st.button("\u2b05\ufe0f Retour \u00e0 la vitrine BVMT", key="btn_back_cea"):
        st.session_state["public_view"] = "landing"
        st.rerun()

    st.markdown("""
    <div style="background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%); padding: 20px 24px; border-radius: 12px; color: white; margin-bottom: 16px;">
        <div style="font-size: 0.78rem; letter-spacing: 0.08em; text-transform: uppercase; color: #93c5fd; font-weight: 700;">Fiscalit\u00e9 Boursi\u00e8re Tunisienne \u2022 Loi de Finances 2026</div>
        <div style="margin: 4px 0 6px 0; color: #FFFFFF !important; font-size: 1.5rem; font-weight: 700;">\U0001f9ee Simulateur d'Avantages Fiscaux : CEA vs CTO</div>
        <p style="margin: 0; color: #e2e8f0; font-size: 0.9rem;">Calculez votre \u00e9conomie d'imp\u00f4t (IRPP) gr\u00e2ce au Compte \u00c9pargne en Actions (plafond 100 000 DT/an, minimum d'imp\u00f4t 45 %) pour un Salari\u00e9 ou une Profession Lib\u00e9rale.</p>
    </div>
    """, unsafe_allow_html=True)

    c1, c2 = st.columns([1.15, 1.35], gap="large")
    with c1:
        st.markdown("#### 1. Votre Profil & Revenus")
        profil = st.radio("Statut fiscal :", ["Salari\u00e9 (Secteur Priv\u00e9 / Public)", "Profession Lib\u00e9rale / Ind\u00e9pendant (BNC)"], horizontal=True, key="cea_profil")
        is_salarie = profil.startswith("Salari")

        if is_salarie:
            mode_saisie = st.radio("P\u00e9riodicit\u00e9 du salaire brut :", ["Mensuel (DT / mois)", "Annuel (DT / an)"], horizontal=True, key="cea_per")
            if mode_saisie.startswith("Mensuel"):
                sal_m = st.number_input("Salaire brut mensuel (DT)", min_value=500.0, max_value=100000.0, value=3500.0, step=100.0)
                revenu_brut = sal_m * 12.0
            else:
                revenu_brut = st.number_input("Salaire brut annuel (DT)", min_value=5000.0, max_value=1200000.0, value=42000.0, step=1000.0)
            cnss = round(revenu_brut * 0.0968, 3)
            base_apres_cnss = max(0.0, revenu_brut - cnss)
            frais_pro = min(2000.0, round(base_apres_cnss * 0.10, 3))
            revenu_net_avant_fam = max(0.0, base_apres_cnss - frais_pro)
        else:
            revenu_brut = st.number_input("B\u00e9n\u00e9fice / Revenu net annuel imposable (DT)", min_value=5000.0, max_value=1200000.0, value=60000.0, step=1000.0)
            cnss, frais_pro, revenu_net_avant_fam = 0.0, 0.0, revenu_brut

        col_f1, col_f2 = st.columns(2)
        with col_f1:
            chef_fam = st.checkbox("Chef de famille (+300 DT)", value=True)
        with col_f2:
            nb_enfants = st.selectbox("Enfants \u00e0 charge (100 DT/enf.)", [0, 1, 2, 3, 4], index=1)

        ded_fam = (300.0 if chef_fam else 0.0) + (nb_enfants * 100.0)
        assiette_initiale = max(0.0, revenu_net_avant_fam - ded_fam)

        st.markdown("#### 2. Versement \u00c9pargne Bourse")
        versement_cea = st.slider("Montant investi dans l'ann\u00e9e (DT)", min_value=1000, max_value=100000, value=min(15000, max(1000, int(assiette_initiale * 0.35))), step=500)

    irpp_sans_cea = calculer_irpp_tunisie_2026(assiette_initiale)
    plancher_impot_45 = round(irpp_sans_cea * 0.45, 3)
    gain_max_autorise = round(irpp_sans_cea - plancher_impot_45, 3)

    deduction_cea_retenue = min(float(versement_cea), 100000.0, assiette_initiale)
    assiette_avec_cea = max(0.0, assiette_initiale - deduction_cea_retenue)
    irpp_theorique = calculer_irpp_tunisie_2026(assiette_avec_cea)

    plancher_atteint = irpp_theorique < plancher_impot_45
    irpp_final_cea = max(irpp_theorique, plancher_impot_45)
    economie_impot = round(max(0.0, irpp_sans_cea - irpp_final_cea), 3)
    rendement_fiscal_pct = (economie_impot / versement_cea * 100.0) if versement_cea > 0 else 0.0

    versement_optimal = 0
    for v_test in range(500, 100500, 500):
        if calculer_irpp_tunisie_2026(max(0.0, assiette_initiale - v_test)) <= plancher_impot_45:
            versement_optimal = v_test
            break
    if versement_optimal == 0 and irpp_sans_cea > 0:
        versement_optimal = min(100000, int(assiette_initiale))

    with c2:
        st.markdown("#### R\u00e9sultats & Comparatif Fiscal (Loi Tunisienne 2026)")
        m1, m2, m3 = st.columns(3)
        m1.metric("\U0001f4b0 Gain Fiscal CEA", f"{economie_impot:,.2f} DT".replace(",", " "), f"+{rendement_fiscal_pct:.1f} % imm\u00e9diat")
        m2.metric("\U0001f3db\ufe0f Imp\u00f4t avec CEA", f"{irpp_final_cea:,.2f} DT".replace(",", " "), f"au lieu de {irpp_sans_cea:,.2f} DT".replace(",", " "))
        m3.metric("\U0001f3af Versement Optimal", f"{versement_optimal:,.0f} DT".replace(",", " "), f"Gain max : {gain_max_autorise:,.2f} DT".replace(",", " "))

        if plancher_atteint:
            st.warning(f"\u2696\ufe0f **Plafond l\u00e9gal du minimum d'imp\u00f4t (45 %) atteint :** Au-del\u00e0 de **{versement_optimal:,.0f} DT**, le surplus investi sur votre CEA ne g\u00e9n\u00e8re plus d'\u00e9conomie d'imp\u00f4t suppl\u00e9mentaire (gain maximal plafonn\u00e9 \u00e0 55 % de l'IRPP initial, soit **{gain_max_autorise:,.2f} DT**).".replace(",", " "))
        else:
            st.success(f"\u2705 **Marge fiscale disponible :** Investissez jusqu'\u00e0 **{versement_optimal:,.0f} DT** sur votre CEA cette ann\u00e9e pour atteindre le gain maximal l\u00e9gal de **{gain_max_autorise:,.2f} DT**.".replace(",", " "))

        df_comp = pd.DataFrame([
            {"Crit\u00e8re (Loi Tunisienne 2026)": "Assiette nette imposable", "CTO Classique": f"{assiette_initiale:,.2f} DT".replace(",", " "), "CEA (Compte \u00c9pargne Actions)": f"{assiette_avec_cea:,.2f} DT".replace(",", " ")},
            {"Crit\u00e8re (Loi Tunisienne 2026)": "IRPP annuel d\u00fb", "CTO Classique": f"{irpp_sans_cea:,.2f} DT".replace(",", " "), "CEA (Compte \u00c9pargne Actions)": f"{irpp_final_cea:,.2f} DT".replace(",", " ")},
            {"Crit\u00e8re (Loi Tunisienne 2026)": "\u00c9conomie d'imp\u00f4t imm\u00e9diate", "CTO Classique": "0,00 DT (0 %)", "CEA (Compte \u00c9pargne Actions)": f"{economie_impot:,.2f} DT (+{rendement_fiscal_pct:.1f} %)".replace(",", " ")},
            {"Crit\u00e8re (Loi Tunisienne 2026)": "Co\u00fbt r\u00e9el net de l'investissement", "CTO Classique": f"{versement_cea:,.2f} DT".replace(",", " "), "CEA (Compte \u00c9pargne Actions)": f"{(versement_cea - economie_impot):,.2f} DT".replace(",", " ")},
            {"Crit\u00e8re (Loi Tunisienne 2026)": "Disponibilit\u00e9 des fonds", "CTO Classique": "Libre \u00e0 tout moment", "CEA (Compte \u00c9pargne Actions)": "Blocage 5 ans (hors ann\u00e9e de versement)"},
            {"Crit\u00e8re (Loi Tunisienne 2026)": "Frais de courtage BVMT estim\u00e9s (0,60 %)", "CTO Classique": f"{versement_cea * 0.006:,.2f} DT".replace(",", " "), "CEA (Compte \u00c9pargne Actions)": f"{versement_cea * 0.006:,.2f} DT".replace(",", " ")},
        ])
        st.dataframe(df_comp, width='stretch', hide_index=True)

        if is_salarie:
            st.caption(f"D\u00e9tail salari\u00e9 : Brut {revenu_brut:,.0f} DT \u2212 CNSS (9,68 %) {cnss:,.2f} DT \u2212 Frais pro (10 %, max 2 000 DT) {frais_pro:,.2f} DT \u2212 Famille {ded_fam:,.0f} DT = Assiette {assiette_initiale:,.2f} DT.".replace(",", " "))
        else:
            st.caption(f"D\u00e9tail profession lib\u00e9rale : Revenu net {revenu_brut:,.0f} DT \u2212 Famille {ded_fam:,.0f} DT = Assiette {assiette_initiale:,.2f} DT.".replace(",", " "))


    try:
        import sqlite3 as _sq_cea
        _con = _sq_cea.connect("data/bvmt.db")
        _df_fcp = pd.read_sql_query("SELECT isin AS ISIN, name AS Fonds, manager AS Gestionnaire, vl AS 'VL (TND)', perf_1y AS 'Perf 1 an %', perf_3y AS 'Perf 3 ans %' FROM opcvm WHERE cea_eligible = 1 ORDER BY perf_1y DESC LIMIT 4", _con)
        _con.close()
        if not _df_fcp.empty and versement_cea > 0:
            st.markdown("---")
            st.markdown("#### 🎯 Allocation Recommandée sur les FCP CEA Éligibles (≥ 80 % Actions BVMT)")
            _w = [0.40, 0.30, 0.20, 0.10][:len(_df_fcp)]
            _df_fcp["Allocation (DT)"] = [round(versement_cea * w, 2) for w in _w]
            st.dataframe(_df_fcp, width="stretch", hide_index=True)
    except Exception:
        pass

    _render_ped_notice()
