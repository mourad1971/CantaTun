import streamlit as st

QA_TREE = {
    "Pourquoi choisir betaTAQ.AI ?": (
        "<b>\U0001f3db\ufe0f Bienvenue sur \u03b2TAQ.AI \u2014 L'excellence quantitative sur la BVMT :</b><br>\u2022 <b>Analyse de Risque &amp; IA :</b> Covariance liss\u00e9e (\u03bb = 0,4), filtrage de liquidit\u00e9 et diagnostics par valeur.<br>\u2022 <b>108 OPCVM &amp; Simulateur CTO/CEA :</b> VL en direct, filtre CEA (\u2265 80 %) et <b>10 000 TND virtuels</b> offerts.<br>\u2022 <b>Alertes &amp; Exports Pro :</b> Suivi PRU en TND/% et rapports PDF/Excel auto-dimensionn\u00e9s.",
        [("\u2728 Cr\u00e9er mon compte gratuit (10 000 TND)", "Comment m'inscrire gratuitement ?"), ("\U0001f680 Tarifs Pro & Pack Multi-Postes B2B", "Quels sont les tarifs Pro et Multi-Postes ?"), ("\U0001f3e6 Explorer les 108 OPCVM & filtre CEA", "Comment fonctionne le r\u00e9f\u00e9rentiel des 108 OPCVM ?"), ("\U0001f6e1\ufe0f Calcul du risque BVMT & IA", "Comment calculez-vous le risque BVMT ?")]
    ),
    "Comment m'inscrire gratuitement ?": (
        "<b>\u2728 Inscription gratuite en 30 secondes (Offre D\u00e9couverte) :</b><br>\u2022 <b>10 000 TND virtuels</b> cr\u00e9dit\u00e9s imm\u00e9diatement sur votre compte simulateur.<br>\u2022 Acc\u00e8s gratuit aux cotations TUNINDEX, aux 17 secteurs et aux fiches des 108 OPCVM.<br>\u2022 Cliquez sur le bouton dor\u00e9 ci-dessous pour activer votre acc\u00e8s.",
        [("\U0001f3ae Comment fonctionne le simulateur CTO / CEA ?", "Comment fonctionne le simulateur CTO / CEA ?"), ("\U0001f514 Comment configurer des alertes prix / VL ?", "Comment fonctionnent les alertes sur actions et FCP ?"), ("\U0001f4ca Que contient l'abonnement Pro ?", "Quels sont les tarifs Pro et Multi-Postes ?"), ("\U0001f3c6 Comment participer au Challenge Boursier ?", "Comment fonctionne le Challenge Boursier ?")]
    ),
    "Quels sont les tarifs Pro et Multi-Postes ?": (
        "<b>\U0001f680 Formules Individuelles &amp; Institutionnelles :</b><br>\u2022 <b>Compte D\u00e9couverte (0 TND) :</b> Cotations BVMT, 108 OPCVM et simulateur 10 000 TND.<br>\u2022 <b>Offre Pro Individuelle :</b> Agent IA complet, optimisation Markowitz/QAOA et rapports PDF/Excel.<br>\u2022 <b>Pack Multi-Postes B2B (149 TND HT/mois pour 5 si\u00e8ges) :</b> Remise jusqu'\u00e0 <b>-25 %</b>.",
        [("\U0001f3e2 Comment obtenir un essai Multi-Postes 7 jours ?", "Comment demander un essai Multi-Postes B2B ?"), ("\U0001f91d Tarifs des espaces publicitaires B2B", "Quels sont les tarifs des espaces publicitaires ?"), ("\U0001f4c4 Quels rapports PDF & Excel sont inclus ?", "Quels exports PDF et Excel proposez-vous ?"), ("\u2728 Cr\u00e9er mon compte gratuit maintenant", "Comment m'inscrire gratuitement ?")]
    ),
    "Comment fonctionne le r\u00e9f\u00e9rentiel des 108 OPCVM ?": (
        "<b>\U0001f3e6 Base exhaustive des 108 SICAV &amp; FCP Tunisiens :</b><br>\u2022 <b>Valeurs Liquidatives (VL)</b> actualis\u00e9es, performances 1 an / 3 ans et classification CMF.<br>\u2022 <b>Filtre CEA (\u2265 80 % actions) :</b> isole instantan\u00e9ment les 14 fonds \u00e9ligibles aux avantages fiscaux CEA.<br>\u2022 Export Excel multi-onglets (<b>CEA / Mixte / Libre</b>) en un clic.",
        [("\U0001f4b0 Comment souscrire un FCP dans mon portefeuille ?", "Comment souscrire un FCP sur la plateforme ?"), ("\U0001f4e5 Comment fonctionne l'export Excel CEA/Mixte/Libre ?", "Quels exports PDF et Excel proposez-vous ?"), ("\U0001f3ae Diff\u00e9rence entre compte CTO et compte CEA ?", "Comment fonctionne le simulateur CTO / CEA ?"), ("\U0001f680 D\u00e9couvrir le Pack Multi-Postes SGO", "Quels sont les tarifs Pro et Multi-Postes ?")]
    ),
    "Comment calculez-vous le risque BVMT ?": (
        "<b>\U0001f6e1\ufe0f M\u00e9thodologie quantitative calibr\u00e9e sur la BVMT :</b><br>\u2022 <b>Covariance \u00e0 lissage partiel (\u03bb = 0,4)</b> neutralisant le bruit statistique.<br>\u2022 <b>Filtre strict de liquidit\u00e9 :</b> exclusion des titres fig\u00e9s (\u2264 25 % s\u00e9ances sans volume, \u2265 5 000 TND/j).<br>\u2022 Contrainte d'ex\u00e9cution \u2264 20 % du volume moyen sur 20 s\u00e9ances.",
        [("\U0001f916 Que sait faire l'Agent IA Financier ?", "Que fait l'Agent IA Financier ?"), ("\U0001f4c8 Comment fonctionne la simulation Monte Carlo ?", "Comment fonctionne la simulation Monte Carlo ?"), ("\U0001f4c4 Exemple de Note de Synth\u00e8se PDF par action", "Quels exports PDF et Excel proposez-vous ?"), ("\u2728 Tester gratuitement avec 10 000 TND", "Comment m'inscrire gratuitement ?")]
    ),
}
EXTRA_NODES = {
    "Comment fonctionne le simulateur CTO / CEA ?": (
        "<b>\U0001f3ae Simulateur Boursier R\u00e9aliste (CTO &amp; CEA) :</b><br>\u2022 Frais de courtage BVMT r\u00e9alistes (0,80 % n\u00e9gociable) et valorisation en temps r\u00e9el (cours BVMT + VL OPCVM).<br>\u2022 Contr\u00f4le r\u00e9glementaire CMF automatique sur le compte <b>CEA</b> (seuls les actions tunisiennes et OPCVM \u2265 80 % sont autoris\u00e9s).",
        [("\U0001f3c6 Comment fonctionne le Challenge Boursier ?", "Comment fonctionne le Challenge Boursier ?"), ("\U0001f514 Suivi PRU et alertes sur mes lignes", "Comment fonctionnent les alertes sur actions et FCP ?"), ("\U0001f3e6 Voir les 14 fonds \u00e9ligibles CEA", "Comment fonctionne le r\u00e9f\u00e9rentiel des 108 OPCVM ?"), ("\u2728 Ouvrir mon simulateur 10 000 TND", "Comment m'inscrire gratuitement ?")]
    ),
    "Quels exports PDF et Excel proposez-vous ?": (
        "<b>\U0001f4c4 Reporting Professionnel Pr\u00eat \u00e0 Diffuser :</b><br>\u2022 <b>Notes de Synth\u00e8se PDF</b> par soci\u00e9t\u00e9 cot\u00e9e (ratio Sharpe, volatilit\u00e9, performances).<br>\u2022 <b>Classeurs Excel auto-dimensionn\u00e9s &amp; filtrables :</b> Cotations BVMT, 17 Secteurs et 108 OPCVM regroup\u00e9s en <b>CEA / Mixte / Libre</b>.",
        [("\U0001f514 Comment param\u00e9trer une alerte en TND ou % ?", "Comment fonctionnent les alertes sur actions et FCP ?"), ("\U0001f680 Tarifs Pro & Multi-Postes B2B", "Quels sont les tarifs Pro et Multi-Postes ?"), ("\U0001f6e1\ufe0f M\u00e9thode de calcul du risque BVMT", "Comment calculez-vous le risque BVMT ?"), ("\u2728 Cr\u00e9er mon compte gratuit", "Comment m'inscrire gratuitement ?")]
    ),
    "Quels sont les tarifs des espaces publicitaires ?": (
        "<b>\U0001f91d Visibilit\u00e9 B2B Cibl\u00e9e aupr\u00e8s des Investisseurs Tunisiens :</b><br>\u2022 <b>Banni\u00e8re Header Premium :</b> 950 TND HT/mois (2 420 TND/trim.).<br>\u2022 <b>Sponsoring Module 108 OPCVM / CEA :</b> 750 TND HT/mois | <b>Pav\u00e9 Lat\u00e9ral :</b> 550 TND HT/mois.<br>\u2022 <b>Pack Partenaire Int\u00e9gral :</b> 1 850 TND HT/mois (Header + OPCVM + Exports PDF/Excel).",
        [("\U0001f3e2 Demander un essai Multi-Postes 7 jours", "Comment demander un essai Multi-Postes B2B ?"), ("\u2696\ufe0f Consulter la Charte Publicitaire B2B", "Quelle est votre charte publicitaire et CMF ?"), ("\U0001f680 Tarifs abonnement Multi-Postes", "Quels sont les tarifs Pro et Multi-Postes ?"), ("\u2728 Cr\u00e9er un compte d\u00e9couverte", "Comment m'inscrire gratuitement ?")]
    ),
}
QA_TREE.update(EXTRA_NODES)
ALL_POOL = [item for _, (_, sug) in QA_TREE.items() for item in sug]

def _next_4_unique(q: str, sug_list: list):
    asked = set(st.session_state.get("vit_asked", []))
    out, seen = [], {q.lower()}
    for lbl, pr in sug_list + ALL_POOL:
        if pr.lower() not in seen and pr not in asked:
            out.append((lbl, pr)); seen.add(pr.lower())
        if len(out) == 4:
            return out
    for lbl, pr in ALL_POOL:
        if pr.lower() not in seen:
            out.append((lbl, pr)); seen.add(pr.lower())
        if len(out) == 4:
            break
    return out

def _vitrine_bot_engine(q: str):
    if q in QA_TREE:
        rep, sug = QA_TREE[q]
        return rep, _next_4_unique(q, sug)
    ql = (q or "").lower()
    for k, (rep, sug) in QA_TREE.items():
        if any(w in ql for w in ["inscri", "gratuit", "compte"]) and "inscrire" in k: return rep, _next_4_unique(q, sug)
        if any(w in ql for w in ["tarif", "poste", "abonnement", "pro", "essai"]) and "tarifs Pro" in k: return rep, _next_4_unique(q, sug)
        if any(w in ql for w in ["opcvm", "cea", "fcp", "sicav"]) and "OPCVM" in k: return rep, _next_4_unique(q, sug)
        if any(w in ql for w in ["risque", "covariance", "ia", "monte"]) and "risque" in k: return rep, _next_4_unique(q, sug)
        if any(w in ql for w in ["cto", "simulat", "challenge"]) and "CTO" in k: return rep, _next_4_unique(q, sug)
        if any(w in ql for w in ["pdf", "excel", "export", "alerte"]) and "exports" in k: return rep, _next_4_unique(q, sug)
        if any(w in ql for w in ["publicit", "sponsor", "partenaire", "charte"]) and "publicitaires" in k: return rep, _next_4_unique(q, sug)
    rep, sug = QA_TREE["Pourquoi choisir betaTAQ.AI ?"]
    return rep, _next_4_unique(q, sug)

def _set_bot_q(new_q: str):
    st.session_state.setdefault("vit_asked", []).append(new_q)
    st.session_state["vitrine_bot_q"] = new_q

def render_vitrine_assistant():
    st.markdown("""<style>
    div[data-testid="stPopover"] { position: fixed !important; bottom: 24px !important; right: 24px !important; left: auto !important; z-index: 99999 !important; }
    div[data-testid="stPopover"] > button { background: radial-gradient(circle at 30% 30%, #16335B, #0B192C) !important; color: #D4AF37 !important; border: 2px solid #D4AF37 !important; border-radius: 999px !important; padding: 12px 18px !important; font-weight: 800 !important; font-size: 13.5px !important; box-shadow: 0 10px 28px rgba(11,25,44,0.48) !important; }
    div[data-testid="stPopover"] > button:hover { background: #D4AF37 !important; color: #0B192C !important; transform: scale(1.03); }
    div[data-testid="stPopoverBody"] { width: 390px !important; max-width: 92vw !important; max-height: 76vh !important; overflow-y: auto !important; border: 1.5px solid #D4AF37 !important; border-radius: 16px !important; box-shadow: 0 18px 45px rgba(11,25,44,0.45) !important; background: #FFFFFF !important; }
    </style>""", unsafe_allow_html=True)
    with st.popover("\U0001f4ac \u03b2TAQ.AI"):
        st.markdown("<div style='background:linear-gradient(90deg,#0B192C,#16335B);color:#D4AF37;padding:9px 12px;border-radius:10px;font-weight:700;font-size:13px;border-left:4px solid #D4AF37;margin-bottom:8px;'>\U0001f3db\ufe0f Conseiller Virtuel \u03b2TAQ.AI</div>", unsafe_allow_html=True)
        st.session_state.setdefault("vitrine_bot_q", "Pourquoi choisir betaTAQ.AI ?")
        with st.form("vitrine_ticket_form", clear_on_submit=True):
            c_in, c_send = st.columns([3.3, 0.9])
            user_txt = c_in.text_input("Question", placeholder="Votre question (tarifs, OPCVM, risque...)", label_visibility="collapsed", key="vit_q_nocache")
            if c_send.form_submit_button("\u27a4", width="stretch") and user_txt and user_txt.strip():
                _set_bot_q(user_txt.strip())
        rep_txt, next_suggs = _vitrine_bot_engine(st.session_state["vitrine_bot_q"])
        st.markdown(f"<div style='background:#F8FAFC;border:1px solid #CBD5E1;border-left:4px solid #D4AF37;border-radius:10px;padding:10px 12px;font-size:12.3px;color:#0B192C;line-height:1.45;margin-bottom:8px;'>{rep_txt}</div>", unsafe_allow_html=True)
        st.markdown("<div style='font-size:11px;font-weight:700;color:#0B192C;margin:2px 0 4px 0;'>\U0001f4a1 Continuer la d\u00e9couverte (4 questions) :</div>", unsafe_allow_html=True)
        for idx_s, (s_lbl, s_prompt) in enumerate(next_suggs):
            st.button(s_lbl, key=f"tkt_sugg_{idx_s}_{abs(hash(s_prompt))}", on_click=_set_bot_q, args=(s_prompt,), width="stretch")
        st.markdown("<div style='height:4px;'></div>", unsafe_allow_html=True)
        if st.button("\u2728 Cr\u00e9er un compte gratuit (10 000 TND) \u2192", key="tkt_cta_reg", type="primary", width="stretch"):
            st.session_state["public_view"] = "register"
            st.rerun()
