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
        profil = st.radio("Statut fiscal :", ["Salari\u00e9 (Priv\u00e9 / Public)", "Profession Lib\u00e9rale (BNC)", "Retrait\u00e9 / Pensionn\u00e9"], horizontal=True, key="cea_profil")
        is_salarie = profil.startswith("Salari")

        if is_salarie:
            mode_saisie = st.radio("P\u00e9riodicit\u00e9 du salaire brut :", ["Mensuel (DT / mois)", "Annuel (DT / an)"], horizontal=True, key="cea_per")
            revenu_brut = st.number_input("Salaire brut mensuel (DT)", 500.0, 100000.0, 3500.0, 100.0) * 12.0 if mode_saisie.startswith("Mensuel") else st.number_input("Salaire brut annuel (DT)", 6000.0, 1200000.0, 42000.0, 1000.0)
            cnss = round(revenu_brut * 0.0968, 3)
            frais_pro = min(2000.0, round(max(0.0, revenu_brut - cnss) * 0.10, 3))
            revenu_net_avant_fam = max(0.0, revenu_brut - cnss - frais_pro)
        elif profil.startswith("Retrait"):
            revenu_brut = st.number_input("Pension brute annuelle (DT)", 5000.0, 1200000.0, 36000.0, 1000.0)
            cnss, frais_pro = 0.0, round(revenu_brut * 0.25, 3)
            revenu_net_avant_fam = max(0.0, revenu_brut - frais_pro)
        else:
            revenu_brut = st.number_input("B\u00e9n\u00e9fice / Revenu net annuel imposable (DT)", 5000.0, 1200000.0, 60000.0, 1000.0)
            cnss, frais_pro, revenu_net_avant_fam = 0.0, 0.0, revenu_brut
        chef_fam = st.checkbox("Mari\u00e9(e) / Chef de famille (+300 DT)", value=True, key="cea_cf")
        st.markdown("**Enfants \u00e0 charge (1er au 4e enfant) :**")
        ded_enf = 0.0
        for _idx, _lbl in enumerate(["1er enfant", "2e enfant", "3e enfant", "4e enfant"], 1):
            _ec1, _ec2 = st.columns([1.1, 1.4])
            _has_e = _ec1.checkbox(_lbl, value=(_idx == 1), key=f"cea_e_{_idx}")
            _typ_e = _ec2.selectbox("Statut", ["Mineur / Ordinaire (100 DT)", "\u00c9tudiant non boursier <25 ans (1 000 DT)", "Enfant infirme (2 000 DT)"], key=f"cea_et_{_idx}", label_visibility="collapsed", disabled=not _has_e)
            if _has_e: ded_enf += 1000.0 if "1 000" in _typ_e else (2000.0 if "2 000" in _typ_e else 100.0)
        nb_par = st.selectbox("Parents \u00e0 charge (450 DT/parent, plafond 5 % rev. net)", [0, 1, 2], index=0, key="cea_par")
        ded_par = min(revenu_net_avant_fam * 0.05, nb_par * 450.0)
        ded_fam = (300.0 if chef_fam else 0.0) + ded_enf + ded_par
        assiette_initiale = max(0.0, revenu_net_avant_fam - ded_fam)
        st.markdown("#### 2. Versement \u00c9pargne Bourse & Calcul Inverse")
        irpp_sans_cea = calculer_irpp_tunisie_2026(assiette_initiale)
        plancher_impot_45 = round(irpp_sans_cea * 0.45, 3)
        gain_max_autorise = round(irpp_sans_cea - plancher_impot_45, 3)
        _opt_pre = next((v for v in range(10, 100010, 10) if calculer_irpp_tunisie_2026(max(0.0, assiette_initiale - v)) <= plancher_impot_45), min(100000, int(assiette_initiale)) if irpp_sans_cea > 0 else 0)
        _mode_v = st.radio("Mode :", ["Direct (Montant)", "Inverse (Optimum / Cible IRPP)", "Plan 3 Versements"], horizontal=True, key="cea_mv")
        if _mode_v.startswith("Inverse"):
            _cible_g = st.number_input("Gain fiscal souhait\u00e9 (DT) \u2014 0 = Optimum automatique", 0.0, 45000.0, 0.0, 100.0, key="cea_cg")
            _v_inv = _opt_pre if _cible_g <= 0 else next((v for v in range(10, max(20, _opt_pre + 10), 10) if (irpp_sans_cea - max(calculer_irpp_tunisie_2026(max(0.0, assiette_initiale - v)), plancher_impot_45)) >= _cible_g), _opt_pre)
            versement_cea = st.number_input("Montant exact \u00e0 verser sur le CEA (DT)", 0, 100000, int(_v_inv), 10)
        elif _mode_v.startswith("Plan"):
            _tot_p = 0
            for _tr in (1, 2, 3):
                _tc1, _tc2 = st.columns([1, 1.5])
                _tc1.selectbox(f"Mois {_tr}", ["Jan", "F\u00e9v", "Mar", "Avr", "Mai", "Juin", "Juil", "Ao\u00fbt", "Sep", "Oct", "Nov", "D\u00e9c"], index=(_tr-1)*4, key=f"cea_m_{_tr}")
                _tot_p += _tc2.number_input(f"Montant {_tr} (DT)", 0, 100000, (5000 if _tr == 1 else 0), 500, key=f"cea_mt_{_tr}")
            versement_cea = min(100000, int(_tot_p))
        else:
            _b1, _b2 = st.columns([2.2, 1.3])
            if _b2.button(f"\U0001f3af Optimum ({_opt_pre:,} DT)".replace(",", " "), use_container_width=True, key="cea_btn_opt"): st.session_state["cea_sl_v"] = int(_opt_pre)
            versement_cea = _b1.slider("Montant investi (DT)", 0, 100000, min(15000, max(1000, int(assiette_initiale * 0.35))), 100, key="cea_sl_v")
        deduction_cea_retenue = min(float(versement_cea), 100000.0, assiette_initiale)
        assiette_avec_cea = max(0.0, assiette_initiale - deduction_cea_retenue)
        irpp_theorique = calculer_irpp_tunisie_2026(assiette_avec_cea)
        plancher_atteint = irpp_theorique < plancher_impot_45
        irpp_final_cea = max(irpp_theorique, plancher_impot_45)
        economie_impot = round(max(0.0, irpp_sans_cea - irpp_final_cea), 3)
        rendement_fiscal_pct = (economie_impot / versement_cea * 100.0) if versement_cea > 0 else 0.0

    versement_optimal = 0
    for v_test in range(10, 100010, 10):
        if calculer_irpp_tunisie_2026(max(0.0, assiette_initiale - v_test)) <= plancher_impot_45:
            versement_optimal = v_test
            break
    if versement_optimal == 0 and irpp_sans_cea > 0:
        versement_optimal = min(100000, int(assiette_initiale))

    with c2:
        st.markdown("#### R\u00e9sultats & Comparatif Fiscal (Loi Tunisienne 2026)")
        m1, m2, m3 = st.columns(3)
        m1.metric("\U0001f4b0 Gain Fiscal CEA", f"{economie_impot:,.2f} DT".replace(",", " "), f"+{rendement_fiscal_pct:.1f}% \u2022 {economie_impot/12.0:,.2f} DT/mois".replace(",", " "))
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
        st.markdown("<div style='background:#f8fafc;border-left:4px solid #0A192F;border-radius:8px;padding:12px 14px;margin-top:10px;color:#0A192F;font-size:13px;line-height:1.55;'><div style='font-weight:700;font-size:14.5px;margin-bottom:6px;'>\u2696\ufe0f Cadre Juridique &amp; R\u00e8gles du CEA</div><ul style='margin:0;padding-left:18px;'><li><b>Avantage fiscal &amp; plafond :</b> Code de l\u2019IRPP et de l\u2019IS (<b>article 39</b>) \u2014 d\u00e9duction jusqu\u2019\u00e0 <b>100 000 DT/an</b> dans la limite du minimum d\u2019imp\u00f4t l\u00e9gal (45 %).</li><li><b>Ouverture, gestion &amp; blocage 5 ans :</b> <b>D\u00e9cret n\u00b0 99-2773 du 13 d\u00e9cembre 1999</b>, modifi\u00e9 par les d\u00e9crets <b>n\u00b0 2002-1727 du 29 juillet 2002</b> et <b>n\u00b0 2005-1977 du 11 juillet 2005</b> (\u2265 80 % en actions cot\u00e9es BVMT / FCP CEA).</li><li><b>\u00c9v\u00e9nements impr\u00e9visibles (d\u00e9blocage anticip\u00e9) :</b> <b>Arr\u00eat\u00e9 du 31 ao\u00fbt 2002</b> des Ministres des Finances, de la Sant\u00e9 Publique et des Affaires Sociales.</li></ul></div>", unsafe_allow_html=True)


    try:
        import sqlite3 as _sq_cea
        _con = _sq_cea.connect("data/bvmt.db")
        _df_fcp = pd.read_sql_query("SELECT isin AS ISIN, name AS Fonds, manager AS Gestionnaire, vl AS 'VL (TND)', perf_1y AS 'Perf 1 an %', perf_3y AS 'Perf 3 ans %' FROM opcvm WHERE cea_eligible = 1 AND date = (SELECT MAX(date) FROM opcvm o2 WHERE o2.code = opcvm.code) GROUP BY code ORDER BY perf_1y DESC LIMIT 4", _con)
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
