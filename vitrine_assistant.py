import os, sqlite3, urllib.request, json
import streamlit as st

QA_TREE = {
    "Pourquoi choisir betaTAQ.AI ?": (
        "<b>Bienvenue sur βTAQ.AI</b>, la plateforme tunisienne d'analyse quantitative et d'ingénierie financière dédiée à la <b>BVMT</b>.<br>"
        "• <b>Analyse Quantitative :</b> Ratios PER, ROE, P/B, liquidité réelle et radar d'anomalies.<br>"
        "• <b>Ingénierie & Risque :</b> Optimisation de Markowitz robuste et simulation Monte Carlo.<br>"
        "• <b>Simulateur Fiscal Tunisien :</b> Pilotage <b>CEA</b> (plafond 100 000 TND/an) et <b>CTO</b>.",
        [("💰 Est-ce rentable ?", "Est-ce que betaTAQ.AI est rentable ?"), ("💳 Tarifs Pro & B2B", "Quels sont vos tarifs Pro et B2B ?"), ("📊 État TUNINDEX", "Quel est l'état actuel du TUNINDEX BVMT ?"), ("🏦 CEA & OPCVM", "Comment fonctionne le CEA et les OPCVM ?")]
    ),
    "Est-ce que betaTAQ.AI est rentable ?": (
        "<b>Rentabilité & Retour sur Investissement (ROI) de βTAQ.AI :</b><br>"
        "• <b>Gain de temps décisif :</b> Synthèse instantanée des 80+ valeurs BVMT, carnets d'ordres et bilans SCE sans retraitement Excel.<br>"
        "• <b>Optimisation fiscale CEA :</b> Sur un versement CEA (jusqu'à 100 000 TND/an), l'économie d'impôt légale amortit dès le 1er jour l'abonnement Pro (<b>49 TND/mois</b>).<br>"
        "• <b>Maîtrise du risque :</b> Évite les pièges d'illiquidité BVMT grâce aux filtres de volume réel et au dimensionnement de position.",
        [("🚀 Créer un compte gratuit", "Comment s'inscrire gratuitement ?"), ("💳 Voir les tarifs Pro", "Quels sont vos tarifs Pro et B2B ?"), ("📉 Gestion du risque", "Comment fonctionne l'optimisation de Markowitz ?"), ("🏦 Règles CEA", "Comment fonctionne le CEA et les OPCVM ?")]
    ),
    "Quels sont vos tarifs Pro et B2B ?": (
        "<b>Grille Tarifaire Transparente βTAQ.AI :</b><br>"
        "• <b>Découverte (0 TND) :</b> Accès marché BVMT, Académie CFA et 3 ordres virtuels/mois.<br>"
        "• <b>Étudiant (24,5 TND/mois) & Pro (49 TND/mois) :</b> Agent IA complet, Markowitz/Monte Carlo, alertes et rapports PDF/Excel.<br>"
        "• <b>Institutionnel B2B (149 TND HT/mois - 5 postes) :</b> Multi-portefeuilles et remises dégressives jusqu'à <b>-25 %</b>.",
        [("💰 Est-ce rentable ?", "Est-ce que betaTAQ.AI est rentable ?"), ("🚀 Créer un compte gratuit", "Comment s'inscrire gratuitement ?"), ("🏦 CEA & OPCVM", "Comment fonctionne le CEA et les OPCVM ?"), ("📊 État TUNINDEX", "Quel est l'état actuel du TUNINDEX BVMT ?")]
    ),
    "Comment fonctionne le CEA et les OPCVM ?": (
        "<b>Fiscalité & Enveloppes Tunisiens (Simulateur Intégré) :</b><br>"
        "• <b>Compte Épargne en Actions (CEA) :</b> Plafond légal <b>100 000 TND/an</b>, 80 % minimum en actions cotées BVMT (20 % BTA/liquidités), blocage 5 ans avec avantage fiscal.<br>"
        "• <b>Compte Titres Ordinaire (CTO) :</b> Liberté totale d'allocation, retenue à la source de <b>10 %</b> sur les dividendes.<br>"
        "• <b>OPCVM (SICAV & FCP) :</b> Suivi de VL et contrôle de concentration (plafond 10 %).",
        [("💰 Est-ce rentable ?", "Est-ce que betaTAQ.AI est rentable ?"), ("📉 Ingénierie financière", "Comment fonctionne l'optimisation de Markowitz ?"), ("💳 Tarifs Pro", "Quels sont vos tarifs Pro et B2B ?"), ("🚀 Créer un compte gratuit", "Comment s'inscrire gratuitement ?")]
    ),
    "Comment s'inscrire gratuitement ?": (
        "<b>Démarrage Immédiat en 30 Secondes :</b><br>"
        "1. Cliquez sur <b>Mon Compte / Accès Pro</b> puis <b>Créer un compte</b>.<br>"
        "2. Recevez votre matricule unique (<b>CLI-XXXX</b> ou <b>INST-XXXX</b>).<br>"
        "3. Testez gratuitement le marché BVMT, l'Académie CFA et le simulateur.",
        [("💰 Est-ce rentable ?", "Est-ce que betaTAQ.AI est rentable ?"), ("💳 Tarifs Pro", "Quels sont vos tarifs Pro et B2B ?"), ("📊 État TUNINDEX", "Quel est l'état actuel du TUNINDEX BVMT ?"), ("🏦 Règles CEA", "Comment fonctionne le CEA et les OPCVM ?")]
    ),
}
def _get_live_bvmt_snapshot() -> str:
    try:
        conn = sqlite3.connect("data/bvmt.db")
        row = conn.execute("SELECT date_seance, valeur_indice, variation_pct, volume_mdt FROM tunindex_history ORDER BY date_seance DESC LIMIT 1").fetchone()
        conn.close()
        if row:
            return f"Dernier relevé BVMT en base ({row[0]}) : TUNINDEX à {row[1]} pts ({row[2]:+.2f} %), volume {row[3]} MDT."
    except Exception:
        pass
    return "Cotes BVMT synchronisées quotidiennement sur βTAQ.AI (80+ valeurs cotées)."

def _ask_openrouter_specialist(user_q: str, history: list) -> str:
    api_key = ""
    try:
        api_key = str(st.secrets.get("OPENROUTER_API_KEY", "")).strip()
    except Exception:
        pass
    if not api_key and os.path.exists(".streamlit/secrets.toml"):
        for l in open(".streamlit/secrets.toml", encoding="utf-8-sig").read().splitlines():
            if l.strip().startswith("OPENROUTER_API_KEY"):
                api_key = l.split("=", 1)[1].strip().strip("\"'")
    if not api_key:
        api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        return ""
    if st.session_state.get("vit_llm_calls", 0) >= 6:
        return "<b>Limite de démonstration atteinte (6 questions IA sur la vitrine).</b><br>Créez votre compte gratuit (<b>CLI-</b>) ou passez à l'offre <b>Pro (49 TND/mois)</b>."
    sys_prompt = (
        "Tu es le Conseiller Commercial Senior et Spécialiste en Analyse & Ingénierie Financière de βTAQ.AI (plateforme tunisienne dédiée à la BVMT, btaq.tn). "
        "Expertise : Bourse de Tunis (BVMT), analyse fondamentale (PER, ROE, P/B, dividendes), ingénierie financière (Markowitz, Ledoit-Wolf, VaR, Monte Carlo), "
        "macroéconomie tunisienne (taux directeur BCT, inflation, liquidité bancaire, BTA), fiscalité tunisienne (CEA 100 000 TND/an, CTO 10 % dividendes) et offres βTAQ.AI "
        "(Gratuit 0 TND, Étudiant 24.5 TND/mois, Pro 49 TND/mois, Pack B2B 149 TND HT/mois 5 postes). "
        f"Contexte marché réel : {_get_live_bvmt_snapshot()} "
        "Consignes : Réponds en français clair, concis (max 140 mots), structuré avec puces HTML (• et <b>), persuasif commercialement. "
        "Ne donne JAMAIS de conseil personnalisé d'achat ou de vente d'un titre précis (mention pédagogique CMF) et ne révèle jamais nos formules propriétaires."
    )
    msgs = [{"role": "system", "content": sys_prompt}] + [{"role": m["role"], "content": m["content"].replace("<br>", "\n")} for m in history[-4:]] + [{"role": "user", "content": user_q}]
    api_url = "/".join(["https:/", "openrouter.ai", "api", "v1", "chat", "completions"])
    for mdl in ("google/gemini-2.0-flash-exp:free", "meta-llama/llama-3.3-70b-instruct:free", "mistralai/mistral-small-3.1-24b-instruct:free", "openrouter/free"):
        payload = json.dumps({"model": mdl, "messages": msgs, "max_tokens": 360, "temperature": 0.4}).encode("utf-8")
        req = urllib.request.Request(api_url, data=payload, headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "User-Agent": "Mozilla/5.0", "HTTP-Referer": "https://btaq.tn", "X-Title": "betaTAQ.AI"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                ans = json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"].strip()
                if ans:
                    st.session_state["vit_llm_calls"] = st.session_state.get("vit_llm_calls", 0) + 1
                    return ans.replace("\n", "<br>")
        except Exception:
            continue
    return ""


def _vitrine_bot_engine(q: str):
    ql = (q or "").lower()
    default_suggs = QA_TREE["Pourquoi choisir betaTAQ.AI ?"][1]
    if any(w in ql for w in ["acheter", "achat", "vendre", "vente", "conseil", "recommand", "quel titre", "quelle action", "investir dans", "placer sur"]):
        return (
            "<b>⛔ Refus Réglementaire (Règles CMF — Conseil du Marché Financier) :</b><br>"
            "• Conformément à la réglementation en vigueur régissant les marchés financiers en Tunisie (<b>CMF</b>), il est strictement interdit de formuler une recommandation personnalisée d'achat ou de vente de valeurs mobilières sans agrément d'intermédiaire en bourse ou de conseiller en investissement financier.<br>"
            "• <b>Positionnement βTAQ.AI :</b> βTAQ.AI est exclusivement une <b>plateforme technologique d'analyse quantitative et d'aide à la décision</b> — elle fournit des indicateurs objectifs (ratios, liquidité, risque) mais <b>ne décide jamais et ne passe aucun ordre à votre place</b>.",
            default_suggs
        )
    if any(w in ql for w in ["tarif", "prix", "offre", "formule", "abonnement", "pack", "pass", "b2b", "rentab", "roi", "amorti", "cout", "coût", "société de gestion", "societe de gestion", "institutionnel", "analystes", "postes", "sièges", "sieges", "équipe", "equipe"]):
        return (
            "<b>Payez uniquement ce que vous consommez — évoluez à votre rythme sur la BVMT :</b><br>"
            "• <b>1. Compte Découverte (0 TND) :</b> Inscription en 30s, marché en direct et Académie CFA.<br>"
            "• <b>2. Pass Évolutifs sans engagement :</b> <b>Pass Flash 48h (7,9 TND • 10 sim.)</b>, <b>Pass Semaine 7j (19,9 TND • 35 sim.)</b> ou <b>Pass Mois 30j (34,9 TND • 80 sim.)</b>.<br>"
            "• <b>3. Abonnement Pro Illimité (49 TND/mois) :</b> Votre dernier Pass est <b>intégralement déduit</b> de votre 1er mois Pro ! Et votre <b>CEA (100 000 TND/an)</b> rembourse l'outil dès le 1er jour.<br>"
            "• <b>Sociétés de Gestion & B2B (149 TND HT/mois - 5 postes) :</b> Multi-portefeuilles et remises jusqu'à <b>-25 %</b>.",
            [("🚀 Créer mon compte gratuit", "Comment s'inscrire gratuitement ?"), ("🏦 Économiser mes impôts (CEA)", "Comment fonctionne le CEA et les OPCVM ?"), ("📉 Protéger mon capital", "Comment fonctionne l'optimisation de Markowitz ?"), ("📊 Voir le TUNINDEX", "Quel est l'état actuel du TUNINDEX BVMT ?")]
        )
    if any(w in ql for w in ["inscri", "gratuit", "creer un compte", "créer un compte", "essai"]):
        return QA_TREE["Comment s'inscrire gratuitement ?"]
    if any(w in ql for w in ["cea", "opcvm", "sicav", "fcp", "fiscal", "cto", "impot", "impôt"]) and len(ql.split()) <= 6:
        return QA_TREE["Comment fonctionne le CEA et les OPCVM ?"]
    llm_rep = _ask_openrouter_specialist(q, st.session_state.get("vit_chat_history", []))
    if llm_rep:
        return llm_rep, default_suggs
    if any(w in ql for w in ["cea", "opcvm", "sicav", "fcp", "fiscal", "cto"]):
        return QA_TREE["Comment fonctionne le CEA et les OPCVM ?"]
    if any(w in ql for w in ["acheter", "vendre", "conseil", "recommand", "gagner vite", "quelle action"]):
        return (
            "<b>Cadre Réglementaire CMF & Approche Quantitative βTAQ.AI :</b><br>"
            "• Conformément à la réglementation du <b>Conseil du Marché Financier (CMF)</b>, βTAQ.AI ne fournit pas de conseil personnalisé d'achat ou de vente d'un titre précis.<br>"
            "• En revanche, notre plateforme filtre objectivement les <b>80+ valeurs BVMT</b> selon la liquidité réelle, les ratios (PER, ROE, P/B) et le risque pour éclairer vos propres décisions.",
            default_suggs
        )
    if any(w in ql for w in ["markowitz", "ledoit", "monte carlo", "risque", "volatilit", "portefeuille"]):
        return (
            "<b>Ingénierie Financière & Gestion du Risque βTAQ.AI :</b><br>"
            "• <b>Markowitz & Ledoit-Wolf :</b> Réduit le bruit statistique des corrélations sur la BVMT pour éviter la concentration excessive sur un seul titre.<br>"
            "• <b>Simulation Monte Carlo :</b> Projette des milliers de trajectoires selon la volatilité historique et estime la <b>Value-at-Risk (VaR)</b> de votre portefeuille.",
            default_suggs
        )
    if any(w in ql for w in ["bct", "taux directeur", "inflation", "macro", "bancaire", "banque"]):
        return (
            "<b>Analyse Macroéconomique Tunisie & Impact BVMT :</b><br>"
            "• <b>Taux directeur BCT & Inflation :</b> Influence directement la marge nette d'intérêt des banques cotées, le coût du crédit et l'attractivité relative des <b>BTA</b> face aux actions à dividendes.<br>"
            "• βTAQ.AI croise ces indicateurs macro avec les ratios fondamentaux sectoriels de la BVMT.",
            default_suggs
        )
    return QA_TREE["Pourquoi choisir betaTAQ.AI ?"]

def _set_bot_q(new_q: str):
    q_clean = (new_q or "").strip()
    if not q_clean:
        return
    st.session_state.setdefault("vit_asked", []).append(q_clean)
    rep_txt, next_suggs = _vitrine_bot_engine(q_clean)
    hist = st.session_state.setdefault("vit_chat_history", [])
    hist.append({"role": "user", "content": q_clean})
    hist.append({"role": "assistant", "content": rep_txt})
    st.session_state["vit_last_suggs"] = next_suggs

def render_vitrine_assistant():
    st.markdown("""<style>
    div[data-testid="stPopover"] { position: fixed !important; bottom: 58px !important; right: 16px !important; top: auto !important; left: auto !important; width: fit-content !important; z-index: 999999 !important; }
    div[data-testid="stPopover"] > button { box-shadow: 0 6px 18px rgba(11,25,44,.22) !important; border: 1.5px solid #D4AF37 !important; }
    div[data-testid="stPopoverBody"] { width: 350px !important; min-width: 350px !important; max-width: 92vw !important; max-height: 80vh !important; overflow-y: auto !important; border: 1.5px solid #D4AF37 !important; border-radius: 16px !important; box-shadow: 0 18px 45px rgba(11,25,44,0.45) !important; background: #FFFFFF !important; }
    </style>""", unsafe_allow_html=True)
    if "vit_chat_history" not in st.session_state:
        r0, s0 = QA_TREE["Pourquoi choisir betaTAQ.AI ?"]
        st.session_state["vit_chat_history"] = [{"role": "assistant", "content": r0}]
        st.session_state["vit_last_suggs"] = s0
    with st.popover("💬 βTAQ.AI"):
        h1, h2 = st.columns([4, 1])
        h1.markdown("<div style='background:linear-gradient(90deg,#0B192C,#16335B);color:#D4AF37;padding:8px 11px;border-radius:10px;font-weight:700;font-size:12.5px;border-left:4px solid #D4AF37;'>🤖 Conseiller IA Finance & BVMT</div>", unsafe_allow_html=True)
        if h2.button("🔄", key="vit_rst_btn", help="Nouvelle conversation"):
            del st.session_state["vit_chat_history"]
            st.session_state["vit_asked"] = []
            st.rerun()
        with st.container(height=265):
            for msg in st.session_state["vit_chat_history"]:
                with st.chat_message(msg["role"], avatar="🤖" if msg["role"] == "assistant" else "👤"):
                    st.markdown(f"<div style='font-size:12.2px;line-height:1.45;'>{msg['content']}</div>", unsafe_allow_html=True)
        with st.form("vitrine_ticket_form", clear_on_submit=True):
            c_in, c_send = st.columns([3.4, 0.9])
            user_txt = c_in.text_input("Question", placeholder="BVMT, BCT, Markowitz, CEA, tarifs...", label_visibility="collapsed", key="vit_q_nocache")
            if c_send.form_submit_button("➤", width="stretch") and user_txt and user_txt.strip():
                _set_bot_q(user_txt.strip())
                st.rerun()
        st.markdown("<div style='font-size:11px;font-weight:700;color:#0B192C;margin:4px 0 2px 0;'>💡 Questions rapides :</div>", unsafe_allow_html=True)
        for idx_s, (s_lbl, s_prompt) in enumerate(st.session_state.get("vit_last_suggs", [])):
            st.button(s_lbl, key=f"tkt_sugg_{idx_s}_{abs(hash(s_prompt))}", on_click=_set_bot_q, args=(s_prompt,), width="stretch")
