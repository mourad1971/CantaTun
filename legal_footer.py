from datetime import datetime, timezone
import sqlite3, streamlit as st
from fpdf import FPDF

CHARTERS_VERSION = "v3.0 - 2026"
AVERTISSEMENT_COMPLET = (
    "AVERTISSEMENT RÉGLEMENTAIRE (CMF - LOI N° 94-117) : βTAQ.AI est une plateforme SaaS d'analyse quantitative, "
    "de recherche financière et d'aide à la décision. βTAQ.AI n'est pas un intermédiaire en bourse agréé "
    "et ne fournit aucun conseil en investissement personnalisé, gestion sous mandat ou sollicitation d'ordres. "
    "L'utilisateur agit en gestion libre et assume l'entière responsabilité de ses décisions (actions BVMT, OPCVM, CTO, CEA)."
)
CHARTES_DETAILLEES = {
    "1. CGU / CGV & Licences SaaS": (
        "#### Charte 1 — Conditions Générales d'Utilisation et de Vente (CGU / CGV)\n"
        "**Art. 1.1 — Objet & Droit applicable :** Accès SaaS à βTAQ.AI (particuliers, étudiants, licences institutionnelles multi-sièges). Droit tunisien ; compétence exclusive des Tribunaux de Tunis.\n"
        "**Art. 1.2 — Propriété intellectuelle & Anti-Scraping :** Codes, algorithmes, matrices de covariance, modèles IA et bases retraitées sont la propriété exclusive de l'éditeur (01 Rue 13 Août 1956, Carthage Byrsa, 2025 Tunis). Extraction automatisée (scraping/bots), revente et partage d'identifiants strictement interdits.\n"
        "**Art. 1.3 — Abonnements & Facturation :** Tarifs en Dinars Tunisiens (TND). Licences multi-sièges nominatives. Suspension possible des modules avancés après notification en cas d'impayé.\n"
        "**Art. 1.4 — Limitation de responsabilité :** Gestion libre exclusive. Indemnisation plafonnée aux sommes versées sur les trois (3) derniers mois d'abonnement."
    ),
    "2. Non-Conseil & Conformité CMF": (
        "#### Charte 2 — Non-Conseil Financier & Conformité CMF (Loi n° 94-117)\n"
        "**Art. 2.1 — Statut logiciel :** Aucune activité d'intermédiation en bourse ni de gestion sous mandat au sens de la Loi n° 94-117.\n"
        "**Art. 2.2 — Absence de sollicitation :** Les scores IA, simulations Monte-Carlo, allocations CTO/CEA et alertes ne constituent ni une recommandation personnalisée ni un appel public à l'épargne.\n"
        "**Art. 2.3 — Risques de marché :** Risque de perte en capital sur la BVMT et les OPCVM ; les projections probabilistes ne préjugent pas des résultats futurs."
    ),
    "3. Qualité & Transparence des Données": (
        "#### Charte 3 — Qualité des Données & Transparence des Flux (BVMT, CMF, BCT, INS)\n"
        "**Art. 3.1 — Sources officielles :** Cours, volumes, indices, VL OPCVM et taux issus des publications officielles de la BVMT, du CMF, de la BCT et de l'INS.\n"
        "**Art. 3.2 — Filtrage & Horodatage :** Exclusion automatique des indices et titres à historique insuffisant (< 40 séances) ou illiquides. Mention systématique de la date de dernière séance intégrée.\n"
        "**Art. 3.3 — Flux différés :** Cotations de fin de séance destinées à l'analyse stratégique (non HFT) ; exonération en cas d'indisponibilité des sources externes."
    ),
    "4. Éthique IA & Gouvernance": (
        "#### Charte 4 — Éthique de l'IA & Gouvernance Quantitative\n"
        "**Art. 4.1 — Indépendance :** Aucun émetteur coté, banque ou société de gestion ne rémunère βTAQ.AI pour modifier les scores quantitatifs.\n"
        "**Art. 4.2 — Transparence & Supervision humaine :** Les formules (dérive amortie, contrainte BVMT ±6,09 %, intervalles de confiance) sont publiées et soumises à l'appréciation humaine.\n"
        "**Art. 4.3 — Intégrité du marché :** Tout usage visant à manipuler les cours entraîne la résiliation immédiate du compte."
    ),
    "5. Confidentialité & Cookies": (
        "#### Charte 5 — Confidentialité, Données Personnelles (Loi n° 2004-63) & Cookies\n"
        "**Art. 5.1 — INPDP / RGPD :** Traitement limité aux données nécessaires aux comptes et licences (Loi organique n° 2004-63).\n"
        "**Art. 5.2 — Secret des affaires :** Aucune revente de portefeuille ou requête. Droits d'accès/effacement via `contact@btaq.ai`.\n"
        "**Art. 5.3 — Cookies :** Journaux techniques obligatoires (sécurité/horodatage Africa/Tunis) et cookie analytique/commercial facultatif (`btaq_commercial_cookie`, 6 mois) révocable à tout moment."
    ),
    "6. Sécurité, Audit, PCA & LBC-FT": (
        "#### Charte 6 — Sécurité (Loi n° 2004-5), Piste d'Audit, PCA & LBC-FT (Loi n° 2015-26)\n"
        "**Art. 6.1 — Chiffrement & Cloisonnement :** HTTPS/TLS 1.3, hachage `PBKDF2-SHA256`, isolation multi-tenant.\n"
        "**Art. 6.2 — Piste d'audit :** Journalisation horodatée des connexions, sièges institutionnels, factures et alertes.\n"
        "**Art. 6.3 — Sauvegardes & PCA :** Sauvegardes chiffrées quotidiennes ; maintenances hors cotation BVMT (09h00–14h15).\n"
        "**Art. 6.4 — LBC-FT :** Vérification KYC des institutions (matricule fiscal, RNE) conformément à la Loi n° 2015-26 et GAFI/CTAF."
    ),
}

def build_legal_markdown() -> str:
    return f"# CGU/CGV & 6 CHARTES RÉGLEMENTAIRES — βTAQ.AI ({CHARTERS_VERSION})\n\n{AVERTISSEMENT_COMPLET}\n\n---\n\n" + "\n\n---\n\n".join(CHARTES_DETAILLEES.values()) + "\n"

def build_legal_pdf() -> bytes:
    pdf = FPDF(); pdf.set_auto_page_break(auto=True, margin=15); pdf.add_page()
    pdf.set_fill_color(11, 25, 44); pdf.rect(0, 0, 210, 26, "F"); pdf.set_text_color(212, 175, 55); pdf.set_font("Helvetica", "B", 12); pdf.set_xy(14, 9)
    pdf.cell(0, 8, f"BETAQ.AI - CGU/CGV & 6 CHARTES DE GOUVERNANCE ({CHARTERS_VERSION})")
    pdf.set_y(32); pdf.set_text_color(30, 30, 30); pdf.set_font("Helvetica", "", 9.2)
    txt = build_legal_markdown().replace("β", "B").replace("—", "-").replace("°", " deg.").replace("±", "+/-").replace("**", "").replace("#### ", "").replace("# ", "")
    pdf.multi_cell(182, 5.0, txt.encode("latin-1", "replace").decode("latin-1"))
    return bytes(pdf.output())

def render_legal_consent_box() -> dict:
    st.markdown(f"**📜 Acceptation des CGU/CGV & des 6 Chartes Réglementaires βTAQ.AI ({CHARTERS_VERSION})**")
    with st.expander("Lire les 6 Chartes avant validation", expanded=False):
        for b in CHARTES_DETAILLEES.values(): st.markdown(b); st.markdown("---")
    ok = st.checkbox(f"J'ai lu et j'accepte sans réserve les CGU/CGV et les 6 Chartes βTAQ.AI ({CHARTERS_VERSION}) et reconnais agir en gestion libre.", value=False, key="legal_consent_checkbox")
    return {"accepted": ok, "version": CHARTERS_VERSION, "timestamp_utc": datetime.now(timezone.utc).isoformat() if ok else None}

def save_signup_consent_to_db(user_email: str, consent: dict, db_path: str = "data/bvmt.db") -> None:
    if not consent or not consent.get("accepted"): return
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS legal_consents (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT, version TEXT, accepted_at_utc TEXT)")
        conn.execute("INSERT INTO legal_consents (email, version, accepted_at_utc) VALUES (?, ?, ?)", (str(user_email).strip().lower(), str(consent.get("version", CHARTERS_VERSION)), str(consent.get("timestamp_utc", ""))))
        conn.commit()
    finally: conn.close()

def _render_charters_body(prefix: str):
    st.warning(AVERTISSEMENT_COMPLET)
    for tab_obj, ch_md in zip(st.tabs(list(CHARTES_DETAILLEES.keys())), CHARTES_DETAILLEES.values()):
        with tab_obj: st.markdown(ch_md)
    c1, c2 = st.columns(2)
    c1.download_button("📄 Télécharger les 6 Chartes Complètes (PDF)", data=build_legal_pdf(), file_name="Chartes_Completes_BTAQ_AI_2026.pdf", mime="application/pdf", key=f"{prefix}_pdf", width="stretch")
    c2.download_button("📝 Télécharger les 6 Chartes Complètes (Markdown)", data=build_legal_markdown().encode("utf-8"), file_name="Chartes_Completes_BTAQ_AI_2026.md", mime="text/markdown", key=f"{prefix}_md", width="stretch")

def render_legal_page():
    st.markdown(f"<div style='background:#0B192C;color:#D4AF37;padding:14px 18px;border-radius:10px;border-left:4px solid #D4AF37;margin-bottom:12px;'><b>⚖️ GOUVERNANCE, CGU/CGV & 6 CHARTES RÉGLEMENTAIRES — βTAQ.AI ({CHARTERS_VERSION})</b></div>", unsafe_allow_html=True)
    _render_charters_body("pg")

def render_legal_footer():
    st.markdown("---")
    _k = st.session_state.get("public_view", "main") + "_" + str(st.session_state.get("_last_qp_pg", "0"))
    with st.expander(f"⚖️ Gouvernance, CGU/CGV & 6 Chartes Légales Détaillées — βTAQ.AI ({CHARTERS_VERSION})", expanded=False):
        _render_charters_body(f"ft_{_k}")
        try:
            import visitor_analytics as _va_f
            b1, b2, _ = st.columns([2.2, 2.2, 3.6])
            if b1.button("✅ Accepter Cookie Commercial", key=f"ft_ck_ok_{_k}", width="stretch"): _va_f._save_cookie_choice("accepted"); st.rerun()
            if b2.button("🔒 Essentiels uniquement", key=f"ft_ck_no_{_k}", width="stretch"): _va_f._save_cookie_choice("essential_only"); st.rerun()
        except Exception: pass
