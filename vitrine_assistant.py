import streamlit as st

SUGG_BASE = [
    ("\u2728 Cr\u00e9er mon compte gratuit (10 000 TND)", "Comment m'inscrire gratuitement ?"),
    ("\U0001f680 Tarifs Pro & Pack Multi-Postes B2B", "Quels sont les tarifs d'abonnement Pro et Multi-Postes ?"),
    ("\U0001f3e6 Explorer les 108 OPCVM & filtre CEA", "Comment fonctionne le r\u00e9f\u00e9rentiel des 108 OPCVM et le CEA ?"),
    ("\U0001f6e1\ufe0f Calcul du risque BVMT & IA Pr\u00e9visionnelle", "Comment calculez-vous le risque BVMT et l'IA pr\u00e9visionnelle ?"),
    ("\U0001f3ae Tester le Simulateur CTO / CEA", "Comment fonctionne le simulateur CTO et CEA ?"),
    ("\U0001f91d Espaces Publicitaires & Sponsoring", "Comment r\u00e9server un espace publicitaire B2B ?"),
]

def _pick_4(exclude_q: str):
    out = [s for s in SUGG_BASE if s[1].lower() != exclude_q.lower()]
    return out[:4]

def _vitrine_bot_engine(q: str):
    ql = (q or "").lower()
    if "inscri" in ql or "gratuit" in ql or "compte" in ql:
        rep = "<b>\u2728 D\u00e9marrez gratuitement en 30 secondes sur \u03b2TAQ.AI :</b><br>\u2022 <b>10 000 TND virtuels</b> offerts d\u00e8s l'inscription pour tester vos strat\u00e9gies BVMT &amp; OPCVM sans risque.<br>\u2022 Acc\u00e8s imm\u00e9diat aux cotations TUNINDEX, aux <b>108 SICAV/FCP</b> et aux alertes de march\u00e9.<br>\u2022 Cliquez sur le bouton dor\u00e9 ci-dessous pour ouvrir votre espace."
    elif "tarif" in ql or "abonnement" in ql or "poste" in ql or "pro" in ql:
        rep = "<b>\U0001f680 Des formules con\u00e7ues pour les investisseurs exigeants et les institutions :</b><br>\u2022 <b>Compte D\u00e9couverte (0 TND) :</b> Cotations BVMT, 108 OPCVM et simulateur 10 000 TND.<br>\u2022 <b>Offre Pro Individuelle :</b> Agent IA illimit\u00e9, optimisation Markowitz/QAOA et rapports PDF/Excel.<br>\u2022 <b>Pack Multi-Postes B2B (149 TND HT/mois pour 5 si\u00e8ges) :</b> Remise jusqu'\u00e0 <b>-25 %</b> pour IB, Banques, SGO et Cabinets."
    elif "opcvm" in ql or "cea" in ql or "fcp" in ql or "sicav" in ql:
        rep = "<b>\U0001f3e6 L'univers complet des 108 OPCVM Tunisiens en un clic :</b><br>\u2022 <b>Valeurs Liquidatives (VL)</b> actualis\u00e9es, performances 1 an / 3 ans et classification CMF.<br>\u2022 <b>Filtre r\u00e9glementaire CEA (\u2265 80 % actions) :</b> identifiez instantan\u00e9ment les 14 fonds \u00e9ligibles.<br>\u2022 Export Excel structur\u00e9 en 3 r\u00e9gimes (<b>CEA / Mixte / Libre</b>) et souscription directe."
    elif "risque" in ql or "ia" in ql or "pr\u00e9vision" in ql or "covariance" in ql:
        rep = "<b>\U0001f6e1\ufe0f Une ing\u00e9nierie quantitative calibr\u00e9e sur la r\u00e9alit\u00e9 de la BVMT :</b><br>\u2022 <b>Covariance \u00e0 lissage partiel (\u03bb = 0,4)</b> r\u00e9duisant le bruit statistique des titres peu corr\u00e9l\u00e9s.<br>\u2022 <b>Filtrage strict de liquidit\u00e9 :</b> exclusion des titres fig\u00e9s (\u2264 25 % s\u00e9ances sans volume, \u2265 5 000 TND/j).<br>\u2022 Agent IA Financier capable de b\u00e2tir un portefeuille diversifi\u00e9 selon votre profil."
    elif "publicit" in ql or "sponsor" in ql or "partenaire" in ql:
        rep = "<b>\U0001f91d Touchez directement les d\u00e9cideurs financiers tunisiens :</b><br>\u2022 <b>Banni\u00e8re Header Premium :</b> 950 TND HT/mois (visibilit\u00e9 100 % des sessions).<br>\u2022 <b>Sponsoring Module 108 OPCVM / CEA :</b> 750 TND HT/mois.<br>\u2022 <b>Pack Partenaire Int\u00e9gral :</b> 1 850 TND HT/mois (Header + OPCVM + Rapports PDF/Excel)."
    else:
        rep = "<b>\U0001f3db\ufe0f Bienvenue sur \u03b2TAQ.AI \u2014 L'excellence quantitative sur la BVMT :</b><br>\u2022 <b>Analyse de Risque &amp; IA :</b> Covariance liss\u00e9e (\u03bb = 0,4), filtrage de liquidit\u00e9 et diagnostics par valeur.<br>\u2022 <b>108 OPCVM &amp; Simulateur CTO/CEA :</b> VL en direct, filtre CEA (\u2265 80 %) et <b>10 000 TND virtuels</b> offerts.<br>\u2022 <b>Alertes &amp; Exports Pro :</b> Suivi PRU en TND/% et rapports PDF/Excel auto-dimensionn\u00e9s."
    return rep, _pick_4(q)
def _set_bot_q(new_q: str):
    st.session_state["vitrine_bot_q"] = new_q

def render_vitrine_assistant():
    st.markdown("""<style>
    div[data-testid="stPopover"] { position: fixed !important; bottom: 22px !important; right: 24px !important; left: auto !important; z-index: 9999 !important; }
    div[data-testid="stPopover"] > button { background: linear-gradient(135deg, #0B192C 0%, #152C4E 100%) !important; color: #D4AF37 !important; border: 1.5px solid #D4AF37 !important; border-radius: 50px !important; padding: 11px 20px !important; font-weight: 700 !important; box-shadow: 0 8px 24px rgba(11,25,44,0.35) !important; }
    div[data-testid="stPopover"] > button:hover { background: #D4AF37 !important; color: #0B192C !important; }
    </style>""", unsafe_allow_html=True)
    with st.popover("\U0001f4ac Conseiller \u03b2TAQ.AI \u2022 D\u00e9couvrir & S'abonner"):
        st.markdown("<div style='background:#0B192C;color:#D4AF37;padding:8px 12px;border-radius:8px;font-weight:700;font-size:13px;border-left:4px solid #D4AF37;margin-bottom:8px;'>\U0001f3db\ufe0f Concierge Financier \u03b2TAQ.AI</div>", unsafe_allow_html=True)
        if "vitrine_bot_q" not in st.session_state:
            st.session_state["vitrine_bot_q"] = "Pourquoi choisir betaTAQ.AI ?"
        with st.form("vitrine_ticket_form", clear_on_submit=True):
            c_in, c_send = st.columns([3.3, 0.9])
            user_txt = c_in.text_input("Question", placeholder="Posez votre question (tarifs, OPCVM, risque...)", label_visibility="collapsed", key="vit_q_nocache")
            if c_send.form_submit_button("\u27a4", width="stretch") and user_txt and user_txt.strip():
                st.session_state["vitrine_bot_q"] = user_txt.strip()
        rep_txt, next_suggs = _vitrine_bot_engine(st.session_state["vitrine_bot_q"])
        st.markdown(f"<div style='background:#F8FAFC;border:1px solid #CBD5E1;border-left:4px solid #D4AF37;border-radius:8px;padding:10px 12px;font-size:12.5px;color:#0B192C;line-height:1.45;margin-bottom:8px;'>{rep_txt}</div>", unsafe_allow_html=True)
        st.markdown("<div style='font-size:11.5px;font-weight:700;color:#0B192C;margin:2px 0 4px 0;'>\U0001f4a1 Pour aller plus loin (4 questions sugg\u00e9r\u00e9es) :</div>", unsafe_allow_html=True)
        for idx_s, (s_lbl, s_prompt) in enumerate(next_suggs):
            st.button(s_lbl, key=f"tkt_sugg_{idx_s}_{abs(hash(s_prompt))}", on_click=_set_bot_q, args=(s_prompt,), width="stretch")
        st.markdown("<div style='height:4px;'></div>", unsafe_allow_html=True)
        if st.button("\u2728 Cr\u00e9er un compte gratuit (10 000 TND virtuels) \u2192", key="tkt_cta_reg", type="primary", width="stretch"):
            st.session_state["public_view"] = "register"
            st.rerun()
