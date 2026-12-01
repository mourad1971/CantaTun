import streamlit as st


def _vitrine_bot_engine(q: str):
    ql = q.lower()
    if any(k in ql for k in ["inscri", "compte", "créer", "creer", "ouvrir", "comment faire", "démarrer", "demarrer"]):
        return (
            "**📝 Inscription Gratuite en 30 Secondes :**\n"
            "1. Cliquez sur le bouton vert **« ✨ Créer un compte gratuit (Free) »** juste en bas du ticket.\n"
            "2. Renseignez votre identifiant, votre e-mail et votre mot de passe.\n"
            "3. Accédez immédiatement au marché BVMT, aux 17 secteurs, au Point de Presse et à l'Académie CFA !",
            [
                ("🚀 Récap complet valeur ajoutée", "Récapitulatif complet de la valeur ajoutée"),
                ("🤖 Découvrir l'IA Prévisionnelle", "Comment fonctionne l'IA prévisionnelle ?"),
                ("🏛️ Simulateur CTO / CEA", "Comment fonctionne le simulateur CTO et CEA ?")
            ]
        )
    if any(k in ql for k in ["tarif", "prix", "gratuit", "free", "abonnement", "payer", "coût", "cout", "49", "450"]):
        return (
            "**💳 Formules Transparentes :**\n"
            "• **Compte Gratuit (`Free`) — 0 TND :** Vue marché, 17 secteurs BVMT, Point de Presse & Lois, et Académie Finance CFA.\n"
            "• **Investisseur Pro (`49 TND/mois` ou `450 TND/an`) :** Accès complet à toutes les sociétés cotées, IA Monte Carlo, Optimiseur UCITS, Simulateur CTO/CEA, Alertes & Exports PDF/Excel.",
            [
                ("📝 Comment faire pour m'inscrire ?", "Comment faire pour m'inscrire ?"),
                ("🏛️ Simulateur CTO / CEA (0,6 % frais)", "Comment fonctionne le simulateur CTO et CEA ?"),
                ("🤖 IA Prévisionnelle Monte Carlo", "Comment fonctionne l'IA prévisionnelle ?")
            ]
        )
    if any(k in ql for k in ["cea", "cto", "virtuel", "fiscal", "impôt", "impot", "frais", "commission", "simulat"]):
        return (
            "**🏛️ Simulateur Réaliste CTO & CEA :**\n"
            "Testez vos stratégies sans risque financier avec deux comptes séparés (**CTO** et **CEA**), intégrant automatiquement les frais de courtage (**0,6 %**), la **TVA (19 %)** et la fiscalité tunisienne.",
            [
                ("⚖️ Optimiseur UCITS & Markowitz", "Comment fonctionne la gestion de portefeuille UCITS ?"),
                ("🔔 Alertes & Fiches PDF / Excel", "Parle-moi des alertes et exports PDF Excel"),
                ("💳 Comparer Gratuit vs Offre Pro", "Quels sont les tarifs et le compte gratuit ?")
            ]
        )
    if any(k in ql for k in ["ucits", "portefeuille", "markowitz", "risque", "5/10/40", "diversif"]):
        return (
            "**⚖️ Gestion de Portefeuille UCITS :**\n"
            "Frontière Efficiente de Markowitz, matrice de corrélation, score de liquidité (/100) et contrôle automatique des plafonds prudentiels **UCITS (5/10/40)**.",
            [
                ("🤖 Découvrir l'IA Prévisionnelle", "Comment fonctionne l'IA prévisionnelle ?"),
                ("🎓 Académie Finance CFA (Gratuit)", "Parle-moi des cours CFA pour apprendre"),
                ("🚀 Récap complet de la valeur ajoutée", "Récapitulatif complet de la valeur ajoutée")
            ]
        )
    if any(k in ql for k in ["ia", "prévision", "prevision", "monte carlo", "agent", "intelligence"]):
        return (
            "**🤖 Double Intelligence Artificielle :**\n"
            "1. **IA Prévisionnelle :** 1 000 trajectoires Monte Carlo, cônes de confiance (68 % / 95 %) et détection d'anomalies.\n"
            "2. **Agent IA Financier :** Posez vos questions en direct (*« Analyse BIAT »*, *« Compare SFBT et DELICE »*).",
            [
                ("🏛️ Tester le Simulateur CTO / CEA", "Comment fonctionne le simulateur CTO et CEA ?"),
                ("🔔 Alertes temps réel & Fiches PDF", "Parle-moi des alertes et exports PDF Excel"),
                ("💳 Voir le Compte Gratuit (0 TND)", "Quels sont les tarifs et le compte gratuit ?")
            ]
        )
    if any(k in ql for k in ["alerte", "pdf", "excel", "export", "rapport"]):
        return (
            "**🔔 Alertes & 📥 Exports PDF / Excel :**\n"
            "• Surveillance automatique des cours cibles BVMT.\n"
            "• Téléchargement en 1 clic du classeur **Excel (.xlsx)** multi-onglets et des **Notes de Synthèse PDF** par société.",
            [
                ("🎓 Découvrir l'Académie CFA", "Parle-moi des cours CFA pour apprendre"),
                ("⚖️ Gestion de Portefeuille UCITS", "Comment fonctionne la gestion de portefeuille UCITS ?"),
                ("🚀 Récap complet de la valeur ajoutée", "Récapitulatif complet de la valeur ajoutée")
            ]
        )
    if any(k in ql for k in ["cfa", "cours", "apprendre", "débutant", "debutant", "formation"]):
        return (
            "**🎓 Académie Finance CFA (Inclus en Gratuit) :**\n"
            "6 modules pratiques appliqués à la BVMT (Gordon-Shapiro, Ratio de Sharpe, PER, ROE, obligations BTA) + simulateurs et Quiz d'évaluation.",
            [
                ("🤖 Comment l'IA applique ces modèles ?", "Comment fonctionne l'IA prévisionnelle ?"),
                ("🏛️ Pratiquer sur CTO / CEA", "Comment fonctionne le simulateur CTO et CEA ?"),
                ("🚀 Récap complet de la valeur ajoutée", "Récapitulatif complet de la valeur ajoutée")
            ]
        )
    return (
        "**🏛️ Récapitulatif — Pourquoi CantaTun :**\n"
        "• **📊 Marché 360° :** Toutes les sociétés BVMT, 17 secteurs, OPCVM & Point de Presse/Lois.\n"
        "• **🤖 IA & Agent Financier :** Simulations Monte Carlo & diagnostics par valeur.\n"
        "• **⚖️ Portefeuille UCITS & CTO/CEA :** Règle 5/10/40 & simulateur avec frais 0,6 %.\n"
        "• **🔔 Alertes, PDF/Excel & 🎓 Cours CFA** intégrés.",
        [
            ("📝 Comment faire pour m'inscrire ?", "Comment faire pour m'inscrire ?"),
            ("🤖 Explorer l'IA Prévisionnelle", "Comment fonctionne l'IA prévisionnelle ?"),
            ("🏛️ Découvrir le Simulateur CTO / CEA", "Comment fonctionne le simulateur CTO et CEA ?")
        ]
    )


def _set_bot_q(new_q: str):
    st.session_state["vitrine_bot_q"] = new_q


def render_vitrine_assistant():
    st.markdown("""
    <style>
    div[data-testid="stPopover"] {
        position: fixed !important;
        bottom: 22px !important;
        right: 24px !important;
        left: auto !important;
        z-index: 9999 !important;
    }
    div[data-testid="stPopover"] > button {
        background: linear-gradient(135deg, #1e3a8a 0%, #2563eb 100%) !important;
        color: #ffffff !important;
        border: none !important;
        border-radius: 50px !important;
        padding: 12px 20px !important;
        font-weight: 700 !important;
        font-size: 13.5px !important;
        box-shadow: 0 8px 24px rgba(30, 58, 138, 0.35) !important;
    }
    div[data-testid="stPopover"] > button p,
    div[data-testid="stPopover"] > button span {
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
    }
    div[data-testid="stPopoverBody"] {
        width: 375px !important;
        max-width: 92vw !important;
        max-height: 78vh !important;
        overflow-y: auto !important;
        border-radius: 14px !important;
        border: 1px solid #cbd5e1 !important;
        box-shadow: 0 12px 32px rgba(15, 23, 42, 0.18) !important;
        padding: 12px !important;
    }
    
[data-testid="InputInstructions"] { display: none !important; }
div[data-testid="stPopover"] {
    position: fixed !important;
    bottom: 22px !important;
    right: 24px !important;
    left: auto !important;
    z-index: 9999 !important;
}
div[data-testid="stPopover"] > button {
    background: #1e3a8a !important;
    color: #ffffff !important;
    border-radius: 50px !important;
    border: none !important;
    box-shadow: 0 8px 24px rgba(30, 58, 138, 0.35) !important;
}
div[data-testid="stPopover"] > button p,
div[data-testid="stPopover"] > button span {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
}
</style>
    """, unsafe_allow_html=True)

    with st.popover("💬 Conseiller IA • Question ?"):
        st.markdown(
            "<div style='background:#1e3a8a; color:#ffffff; padding:9px 12px; border-radius:8px; margin-bottom:8px;'>"
            "<div style='font-size:13.5px; font-weight:700;'>🏛️ Conseiller Virtuel BVMT</div>"
            "<div style='font-size:11px; color:#dbeafe;'>🟢 En ligne • Guide interactif de la plateforme</div>"
            "</div>",
            unsafe_allow_html=True
        )

        if "vitrine_bot_q" not in st.session_state:
            st.session_state["vitrine_bot_q"] = "Récapitulatif complet de la valeur ajoutée"

        with st.form("vitrine_ticket_form", clear_on_submit=True):
            c_in, c_send = st.columns([3.2, 1])
            user_txt = c_in.text_input("Question", placeholder="Écrivez votre question...", label_visibility="collapsed", key="vit_q_nocache")
            st.components.v1.html("<script>const inputs = window.parent.document.querySelectorAll('input[aria-label=\"Question\"]'); inputs.forEach(i => { i.setAttribute('autocomplete', 'off'); i.setAttribute('name', 'vit_q_' + Math.random()); });</script>", height=0)
            submitted = c_send.form_submit_button("➤", use_container_width=True)
            if submitted and user_txt and user_txt.strip():
                st.session_state["vitrine_bot_q"] = user_txt.strip()

        rep_txt, next_suggs = _vitrine_bot_engine(st.session_state["vitrine_bot_q"])
        st.info(rep_txt)

        st.markdown("<div style='font-size:11.5px; font-weight:600; color:#475569; margin:2px 0 4px 0;'>💡 Explorer la suite :</div>", unsafe_allow_html=True)
        for idx_s, (s_lbl, s_prompt) in enumerate(next_suggs):
            st.button(
                s_lbl,
                key=f"tkt_sugg_{idx_s}_{abs(hash(s_prompt))}",
                on_click=_set_bot_q,
                args=(s_prompt,),
                use_container_width=True
            )

        st.markdown("<div style='height:4px;'></div>", unsafe_allow_html=True)
        if st.button("✨ Créer un compte gratuit (Free) →", key="tkt_cta_reg", type="primary", use_container_width=True):
            st.session_state["public_view"] = "register"
            st.rerun()

