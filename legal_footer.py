from datetime import datetime, timezone
import sqlite3, streamlit as st
from fpdf import FPDF

CHARTERS_VERSION = "v3.0 - 2026"
AVERTISSEMENT_COMPLET = (
    "AVERTISSEMENT R\u00c9GLEMENTAIRE (CMF - LOI N\u00b0 94-117) : \u03b2TAQ.AI est une plateforme SaaS d'analyse quantitative, "
    "de recherche financi\u00e8re et d'aide \u00e0 la d\u00e9cision. \u03b2TAQ.AI n'est pas un interm\u00e9diaire en bourse agr\u00e9\u00e9 "
    "et ne fournit aucun conseil en investissement personnalis\u00e9, gestion sous mandat ou sollicitation d'ordres. "
    "L'utilisateur agit en gestion libre et assume l'enti\u00e8re responsabilit\u00e9 de ses d\u00e9cisions (actions BVMT, OPCVM, CTO, CEA)."
)
CHARTES_DETAILLEES = {
    "1. CGU / CGV & Licences SaaS": (
        "#### Charte 1 \u2014 Conditions G\u00e9n\u00e9rales d'Utilisation et de Vente (CGU / CGV)\n"
        "**Art. 1.1 \u2014 Objet & Droit applicable :** Acc\u00e8s SaaS \u00e0 \u03b2TAQ.AI (particuliers, \u00e9tudiants, licences institutionnelles multi-si\u00e8ges). Droit tunisien ; comp\u00e9tence exclusive des Tribunaux de Tunis.\n"
        "**Art. 1.2 \u2014 Propri\u00e9t\u00e9 intellectuelle & Anti-Scraping :** Codes, algorithmes, matrices de covariance, mod\u00e8les IA et bases retrait\u00e9es sont la propri\u00e9t\u00e9 exclusive de l'\u00e9diteur (01 Rue 13 Ao\u00fbt 1956, Carthage Byrsa, 2025 Tunis). Extraction automatis\u00e9e (scraping/bots), revente et partage d'identifiants strictement interdits.\n"
        "**Art. 1.3 \u2014 Abonnements & Facturation :** Tarifs en Dinars Tunisiens (TND). Licences multi-si\u00e8ges nominatives. Suspension possible des modules avanc\u00e9s apr\u00e8s notification en cas d'impay\u00e9.\n"
        "**Art. 1.4 \u2014 Limitation de responsabilit\u00e9 :** Gestion libre exclusive. Indemnisation plafonn\u00e9e aux sommes vers\u00e9es sur les trois (3) derniers mois d'abonnement."
    ),
    "2. Non-Conseil & Conformit\u00e9 CMF": (
        "#### Charte 2 \u2014 Non-Conseil Financier & Conformit\u00e9 CMF (Loi n\u00b0 94-117)\n"
        "**Art. 2.1 \u2014 Statut logiciel :** Aucune activit\u00e9 d'interm\u00e9diation en bourse ni de gestion sous mandat au sens de la Loi n\u00b0 94-117.\n"
        "**Art. 2.2 \u2014 Absence de sollicitation :** Les scores IA, simulations Monte-Carlo, allocations CTO/CEA et alertes ne constituent ni une recommandation personnalis\u00e9e ni un appel public \u00e0 l'\u00e9pargne.\n"
        "**Art. 2.3 \u2014 Risques de march\u00e9 :** Risque de perte en capital sur la BVMT et les OPCVM ; les projections probabilistes ne pr\u00e9jugent pas des r\u00e9sultats futurs."
    ),
    "3. Qualit\u00e9 & Transparence des Donn\u00e9es": (
        "#### Charte 3 \u2014 Qualit\u00e9 des Donn\u00e9es & Transparence des Flux (BVMT, CMF, BCT, INS)\n"
        "**Art. 3.1 \u2014 Sources officielles :** Cours, volumes, indices, VL OPCVM et taux issus des publications officielles de la BVMT, du CMF, de la BCT et de l'INS.\n"
        "**Art. 3.2 \u2014 Filtrage & Horodatage :** Exclusion automatique des indices et titres \u00e0 historique insuffisant (< 40 s\u00e9ances) ou illiquides. Mention syst\u00e9matique de la date de derni\u00e8re s\u00e9ance int\u00e9gr\u00e9e.\n"
        "**Art. 3.3 \u2014 Flux diff\u00e9r\u00e9s :** Cotations de fin de s\u00e9ance destin\u00e9es \u00e0 l'analyse strat\u00e9gique (non HFT) ; exon\u00e9ration en cas d'indisponibilit\u00e9 des sources externes."
    ),
    "4. \u00c9thique IA & Gouvernance": (
        "#### Charte 4 \u2014 \u00c9thique de l'IA & Gouvernance Quantitative\n"
        "**Art. 4.1 \u2014 Ind\u00e9pendance :** Aucun \u00e9metteur cot\u00e9, banque ou soci\u00e9t\u00e9 de gestion ne r\u00e9mun\u00e8re \u03b2TAQ.AI pour modifier les scores quantitatifs.\n"
        "**Art. 4.2 \u2014 Transparence & Supervision humaine :** Les formules (d\u00e9rive amortie, contrainte BVMT \u00b16,09 %, intervalles de confiance) sont publi\u00e9es et soumises \u00e0 l'appr\u00e9ciation humaine.\n"
        "**Art. 4.3 \u2014 Int\u00e9grit\u00e9 du march\u00e9 :** Tout usage visant \u00e0 manipuler les cours entra\u00eene la r\u00e9siliation imm\u00e9diate du compte."
    ),
    "5. Confidentialit\u00e9 & Cookies": (
        "#### Charte 5 \u2014 Confidentialit\u00e9, Donn\u00e9es Personnelles (Loi n\u00b0 2004-63) & Cookies\n"
        "**Art. 5.1 \u2014 INPDP / RGPD :** Traitement limit\u00e9 aux donn\u00e9es n\u00e9cessaires aux comptes et licences (Loi organique n\u00b0 2004-63).\n"
        "**Art. 5.2 \u2014 Secret des affaires :** Aucune revente de portefeuille ou requ\u00eate. Droits d'acc\u00e8s/effacement via `contact@btaq.tn`.\n"
        "**Art. 5.3 \u2014 Cookies :** Journaux techniques obligatoires (s\u00e9curit\u00e9/horodatage Africa/Tunis) et cookie analytique/commercial facultatif (`btaq_commercial_cookie`, 6 mois) r\u00e9vocable \u00e0 tout moment."
    ),
    "6. S\u00e9curit\u00e9, Audit, PCA & LBC-FT": (
        "#### Charte 6 \u2014 S\u00e9curit\u00e9 (Loi n\u00b0 2004-5), Piste d'Audit, PCA & LBC-FT (Loi n\u00b0 2015-26)\n"
        "**Art. 6.1 \u2014 Chiffrement & Cloisonnement :** HTTPS/TLS 1.3, hachage `PBKDF2-SHA256`, isolation multi-tenant.\n"
        "**Art. 6.2 \u2014 Piste d'audit :** Journalisation horodat\u00e9e des connexions, si\u00e8ges institutionnels, factures et alertes.\n"
        "**Art. 6.3 \u2014 Sauvegardes & PCA :** Sauvegardes chiffr\u00e9es quotidiennes ; maintenances hors cotation BVMT (09h00\u201314h15).\n"
        "**Art. 6.4 \u2014 LBC-FT :** V\u00e9rification KYC des institutions (matricule fiscal, RNE) conform\u00e9ment \u00e0 la Loi n\u00b0 2015-26 et GAFI/CTAF."
    ),
}

def build_legal_markdown() -> str:
    return f"# CGU/CGV & 6 CHARTES R\u00c9GLEMENTAIRES \u2014 \u03b2TAQ.AI ({CHARTERS_VERSION})\n\n{AVERTISSEMENT_COMPLET}\n\n---\n\n" + "\n\n---\n\n".join(CHARTES_DETAILLEES.values()) + "\n"

def build_legal_pdf() -> bytes:
    pdf = FPDF(); pdf.set_auto_page_break(auto=True, margin=15); pdf.add_page()
    pdf.set_fill_color(11, 25, 44); pdf.rect(0, 0, 210, 26, "F"); pdf.set_text_color(212, 175, 55); pdf.set_font("Helvetica", "B", 12); pdf.set_xy(14, 9)
    pdf.cell(0, 8, f"BETAQ.AI - CGU/CGV & 6 CHARTES DE GOUVERNANCE ({CHARTERS_VERSION})")
    pdf.set_y(32); pdf.set_text_color(30, 30, 30); pdf.set_font("Helvetica", "", 9.2)
    txt = build_legal_markdown().replace("\u03b2", "B").replace("\u2014", "-").replace("\u00b0", " deg.").replace("\u00b1", "+/-").replace("**", "").replace("#### ", "").replace("# ", "")
    pdf.multi_cell(182, 5.0, txt.encode("latin-1", "replace").decode("latin-1"))
    return bytes(pdf.output())

def render_legal_consent_box() -> dict:
    st.markdown(f"**\U0001f4dc Acceptation des CGU/CGV & des 6 Chartes R\u00e9glementaires \u03b2TAQ.AI ({CHARTERS_VERSION})**")
    with st.expander("Lire les 6 Chartes avant validation", expanded=False):
        for b in CHARTES_DETAILLEES.values(): st.markdown(b); st.markdown("---")
    ok = st.checkbox(f"J'ai lu et j'accepte sans r\u00e9serve les CGU/CGV et les 6 Chartes \u03b2TAQ.AI ({CHARTERS_VERSION}) et reconnais agir en gestion libre.", value=False, key="legal_consent_checkbox")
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
    c1.download_button("\U0001f4c4 T\u00e9l\u00e9charger les 6 Chartes Compl\u00e8tes (PDF)", data=build_legal_pdf(), file_name="Chartes_Completes_BTAQ_AI_2026.pdf", mime="application/pdf", key=f"{prefix}_pdf", width="stretch")
    c2.download_button("\U0001f4dd T\u00e9l\u00e9charger les 6 Chartes Compl\u00e8tes (Markdown)", data=build_legal_markdown().encode("utf-8"), file_name="Chartes_Completes_BTAQ_AI_2026.md", mime="text/markdown", key=f"{prefix}_md", width="stretch")

def render_legal_page():
    st.markdown(f"<div style='background:#0B192C;color:#D4AF37;padding:14px 18px;border-radius:10px;border-left:4px solid #D4AF37;margin-bottom:12px;'><b>\u2696\ufe0f GOUVERNANCE, CGU/CGV & 6 CHARTES R\u00c9GLEMENTAIRES \u2014 \u03b2TAQ.AI ({CHARTERS_VERSION})</b></div>", unsafe_allow_html=True)
    _render_charters_body("pg")

def render_legal_footer():
    st.markdown("---")
    _k = st.session_state.get("public_view", "main") + "_" + str(st.session_state.get("_last_qp_pg", "0"))
    with st.expander(f"\u2696\ufe0f Gouvernance, CGU/CGV & 6 Chartes L\u00e9gales D\u00e9taill\u00e9es \u2014 \u03b2TAQ.AI ({CHARTERS_VERSION})", expanded=False):
        _render_charters_body(f"ft_{_k}")
        try:
            import visitor_analytics as _va_f
            b1, b2, _ = st.columns([2.2, 2.2, 3.6])
            if b1.button("\u2705 Accepter Cookie Commercial", key=f"ft_ck_ok_{_k}", width="stretch"): _va_f._save_cookie_choice("accepted"); st.rerun()
            if b2.button("\U0001f512 Essentiels uniquement", key=f"ft_ck_no_{_k}", width="stretch"): _va_f._save_cookie_choice("essential_only"); st.rerun()
        except Exception: pass
