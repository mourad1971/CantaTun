import sqlite3
from datetime import datetime, timezone
CHARTERS_VERSION = "v2.0 - 2026"
import streamlit as st
from fpdf import FPDF

AVERTISSEMENT_COMPLET = (
    "**AVERTISSEMENT RÉGLEMENTAIRE IMPORTANT :** Cette plateforme est un outil technologique "
    "d'analyse quantitative, statistique et éducative. **L'éditeur n'est ni un intermédiaire en bourse, "
    "ni un gestionnaire de portefeuilles, ni un conseiller en investissement financier agréé par le "
    "Conseil du Marché Financier (CMF).** Les données, scores de risque, simulations et analyses générés "
    "(y compris par intelligence artificielle) sont fournis à titre purement informatif. Ils ne constituent "
    "en aucun cas une recommandation personnalisée, une sollicitation, ni une offre d'achat ou de vente "
    "d'instruments financiers. Tout investissement en bourse comporte un risque de perte en capital. "
    "**Dans le cadre d'une gestion libre de portefeuille, l'utilisateur agit en toute autonomie et assume "
    "l'entière et exclusive responsabilité de ses décisions d'investissement et de leurs conséquences financières.**\n\n"
    "*Remarque : Ces résultats sont fournis à titre purement indicatif et pédagogique et ne constituent "
    "en aucun cas un conseil en investissement personnalisé au sens de la réglementation du Conseil du Marché Financier (CMF).*"
)

AVERTISSEMENT_COURT = (
    "⚠️ **Gestion libre :** Outil d'analyse quantitative et éducative (non agréé CMF). "
    "Les scores et analyses IA sont purement informatifs. **L'utilisateur assume seul la totale "
    "responsabilité de ses décisions d'investissement et du risque de perte en capital.**"
)

def render_ai_disclaimer():
    st.caption(AVERTISSEMENT_COURT)

def render_footer_disclaimer():
    st.markdown("---")
    st.info(AVERTISSEMENT_COMPLET)

def render_signup_consent() -> dict:
    accepted = st.checkbox(
        "J'ai lu et j'accepte sans réserve les CGU ainsi que les 6 Chartes de Gouvernance βTAQ.AI (v2.0 - 2026) : "
        "(1) Non-Conseil & Gestion Libre, (2) Éthique & IA, (3) Confidentialité & Données, "
        "(4) Qualité & Traçabilité, (5) Sécurité & Continuité PCA, et (6) Usage & Conformité LBC-FT. "
        "Je reconnais agir en gestion libre et assumer l'entière responsabilité de mes décisions financières.",
        value=False,
        key="legal_consent_checkbox",
    )
    return {"accepted": accepted, "version": "v2.0 - 2026", "timestamp_utc": datetime.now(timezone.utc).isoformat() if accepted else None}

def render_legal_page():
    st.markdown("<div style='background:#0B192C;color:#FFFFFF;padding:14px 18px;border-radius:10px;border-left:4px solid #D4AF37;margin-bottom:12px;'><b style='color:#D4AF37;font-size:1.1rem;'>⚖️ GOUVERNANCE, CHARTES & MENTIONS RÉGLEMENTAIRES — βTAQ.AI</b></div>", unsafe_allow_html=True)
    st.warning(AVERTISSEMENT_COMPLET)
    t1, t2, t3, t4 = st.tabs(["1. Non-Conseil & Gestion Libre", "2. Éthique & Algorithmes", "3. Confidentialité & Sécurité", "4. Mentions Légales & B2B"])
    with t1:
        st.subheader("Statut juridique et gestion libre")
        st.markdown("- **Périmètre logiciel :** βTAQ.AI est une solution SaaS d'analyse quantitative et d'aide à la décision. L'éditeur n'exerce aucune activité d'intermédiation en bourse, de gestion sous mandat ou de conseil en investissement agréé (Loi n° 94-117 / CMF).\n- **Responsabilité exclusive du client :** En gestion libre, l'utilisateur agit en totale autonomie et assume l'entière responsabilité de ses ordres, allocations (CTO, CEA, OPCVM) et pertes éventuelles.\n- **Limites des modèles :** Les performances passées et simulations historiques ne préjugent pas des résultats futurs.")
    with t2:
        st.subheader("Neutralité des scores et transparence IA")
        st.markdown("- **Absence de conflits d'intérêts :** Aucun émetteur coté, banque ou société de gestion ne rémunère la plateforme pour modifier les scores de risque ou classements quantitatifs.\n- **Sources officielles :** Les données proviennent des publications officielles (BVMT, CMF, BCT) avec mention systématique de la date de référence.\n- **Abus de marché :** Tout usage visant à manipuler les cours ou exploiter des informations privilégiées entraîne la résiliation immédiate du compte.")
    with t3:
        st.subheader("Protection des portefeuilles (Loi n° 2004-63 & RGPD)")
        st.markdown("- **Cloisonnement strict :** Les portefeuilles, alertes et transactions saisis sont chiffrés et strictement isolés par compte et par organisation.\n- **Secret des affaires :** Aucune donnée de portefeuille n'est revendue, partagée ou exploitée à des fins de trading pour compte propre.\n- **Droits d'accès :** Conformément à la loi organique tunisienne n° 2004-63 et au RGPD, chaque utilisateur peut exporter ou supprimer intégralement ses données via `contact@btaq.tn`.")
    with t4:
        st.subheader("Éditeur & Partenariats Institutionnels B2B")
        st.markdown("- **Éditeur :** **βTAQ.AI** (`www.btaq.tn`) — 01 Rue 13 Août 1956, Carthage Byrsa, 2025 Tunis • Contact : `contact@btaq.tn`.\n- **Indépendance commerciale :** Les espaces sponsorisés B2B sont clairement identifiés et n'influencent jamais les algorithmes quantitatifs ni les réponses de l'Agent IA.")

def _build_legal_pdf_bytes() -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_fill_color(11, 25, 44)
    pdf.rect(0, 0, 210, 26, "F")
    pdf.set_text_color(212, 175, 55)
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_xy(14, 9)
    pdf.cell(0, 8, "BETAQ.AI - CHARTE DE NON-CONSEIL, ETHIQUE & CONFIDENTIALITE")
    pdf.set_y(34)
    pdf.set_text_color(30, 30, 30)
    pdf.set_font("Helvetica", "", 9.5)
    clean = AVERTISSEMENT_COMPLET.replace("**", "").replace("*", "").encode("latin-1", "replace").decode("latin-1")
    pdf.multi_cell(182, 5.2, clean)
    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(0, 7, "Editeur : bTAQ.AI (www.btaq.tn) | 01 Rue 13 Aout 1956, Carthage Byrsa, 2025 Tunis | contact@btaq.tn")
    return bytes(pdf.output())


CHARTES_DETAILLEES = {'1. Non-Conseil & Gestion Libre': "#### Charte 1 — Non-Conseil en Investissement & Gestion Libre (Loi n° 94-117 / CMF)\n- **Art. 1.1 — Périmètre logiciel SaaS :** βTAQ.AI (`www.btaq.tn`) est une plateforme d'aide à la décision quantitative. L'éditeur n'est ni intermédiaire en bourse, ni société de gestion de portefeuilles au sens de la Loi n° 94-117.\n- **Art. 1.2 — Absence de recommandation personnalisée :** Les indicateurs (Markowitz, Sharpe, VaR/CVaR) et synthèses IA ont un caractère strictement informatif et ne constituent ni une sollicitation, ni une offre d'achat ou de vente.\n- **Art. 1.3 — Autonomie & Responsabilité du client :** L'utilisateur agit en gestion libre auprès de son intermédiaire agréé (CTO, CEA, OPCVM) et assume seul les risques de perte en capital.", '2. Éthique & IA Financière': "#### Charte 2 — Éthique, Transparence des Algorithmes & IA Financière (AI Act / CMF)\n- **Art. 2.1 — Neutralité absolue :** Aucun émetteur coté à la BVMT, banque ou société de gestion ne rémunère βTAQ.AI pour modifier un classement quantitatif ou une réponse de l'Agent IA.\n- **Art. 2.2 — Traçabilité des données :** Toute analyse affiche la date de référence des cours et le volume moyen quotidien (titres/jour) afin de signaler les valeurs faiblement liquides.\n- **Art. 2.3 — Supervision humaine & Abus de marché :** Les résultats de l'IA doivent être validés par l'utilisateur. Tout usage visant à manipuler les cours ou exploiter des informations privilégiées entraîne la suspension immédiate du compte.", '3. Confidentialité & INPDP': "#### Charte 3 — Confidentialité, Protection des Données & Secret des Portefeuilles (Loi n° 2004-63 / INPDP)\n- **Art. 3.1 — Cloisonnement strict :** Les portefeuilles réels, virtuels (CTO/CEA), transactions et rapports sont isolés par utilisateur et par organisation (`ORG`).\n- **Art. 3.2 — Secret des affaires :** Aucune donnée de portefeuille ou requête n'est revendue, louée ou partagée avec des tiers.\n- **Art. 3.3 — Droits d'accès et d'effacement :** Conformément à la Loi organique n° 2004-63 (INPDP) et au RGPD, chaque utilisateur peut accéder, exporter ou supprimer ses données via `contact@btaq.tn`.", '4. Qualité & Propriété Données': "#### Charte 4 — Qualité, Intégrité & Propriété Intellectuelle des Données (BVMT, CMF, BCT, INS)\n- **Art. 4.1 — Sources officielles :** Les cours, volumes, indicateurs macroéconomiques et VL d'OPCVM proviennent des publications officielles de la BVMT, du CMF, de la BCT et de l'INS.\n- **Art. 4.2 — Propriété intellectuelle :** Le code quantitatif (`risque_bvmt`, `bvmt_risk`), les modèles IA et les rapports sont la propriété exclusive de βTAQ.AI (`01 Rue 13 Août 1956, Carthage Byrsa, 2025 Tunis`).\n- **Art. 4.3 — Interdiction du scraping :** Toute extraction automatisée ou rediffusion commerciale sans licence écrite est strictement interdite.", '5. Sécurité & PCA': "#### Charte 5 — Sécurité des Systèmes d'Information, Chiffrement & Continuité (Loi n° 2004-5 / ANCS)\n- **Art. 5.1 — Chiffrement & Authentification :** Échanges chiffrés HTTPS/TLS 1.3, mots de passe hachés (`PBKDF2-SHA256`), contrôle d'accès RBAC et protection anti-brute force.\n- **Art. 5.2 — Gestion des sessions :** Jetons hachés en base avec expiration automatique et purge immédiate des données sensibles après inscription.\n- **Art. 5.3 — Sauvegardes & PCA :** Sauvegardes multi-supports (PC/Cloud/USB) garantissant l'intégrité des données et la reprise d'activité.", '6. Usage Acceptable & LBC-FT': "#### Charte 6 — Usage Acceptable, Conformité LBC-FT & Partenariats B2B (Loi n° 2015-26 / CTAF)\n- **Art. 6.1 — Conformité LBC-FT :** Conformément à la Loi n° 2015-26 et aux normes GAFI/CTAF, les comptes institutionnels sont soumis à une vérification KYC (raison sociale, matricule fiscal).\n- **Art. 6.2 — Usage nominatif :** Chaque siège souscrit est nominatif ; le partage d'identifiants est interdit.\n- **Art. 6.3 — Indépendance B2B :** Les espaces partenaires sont identifiés comme tels et n'influencent jamais les scores quantitatifs ni l'Agent IA.", '7. Cookies & Traçabilité': "#### Charte 7 — Politique des Cookies & Traçabilité Réglementaire (INPDP Tunisie / Loi n° 2004-63)\n- **Art. 7.1 — Journaux techniques obligatoires :** Pour la sécurité et la conformité légale, βTAQ.AI journalise l'adresse IP, le navigateur/OS (User-Agent), l'horodatage (Africa/Tunis), les pages visitées et l'identifiant de session.\n- **Art. 7.2 — Cookie facultatif à titre indicatif et commercial (`btaq_commercial_cookie`) :** Avec votre consentement explicite (durée 6 mois), ce cookie mesure l'audience des rubriques et adapte nos offres commerciales.\n- **Art. 7.3 — Gestion du consentement :** Vous pouvez accepter ou refuser le cookie commercial à tout moment sans restriction d'accès."}

def build_legal_markdown() -> str:
    return f"# GOUVERNANCE & 6 CHARTES RÉGLEMENTAIRES — βTAQ.AI ({CHARTERS_VERSION})\n\n{AVERTISSEMENT_COMPLET}\n\n" + "\n".join([
        "- **Charte 1 (Non-Conseil & Gestion Libre) :** Loi n° 94-117 / CMF — Autonomie et responsabilité exclusive de l'utilisateur.",
        "- **Charte 2 (Éthique & IA) :** Indépendance des scores, supervision humaine (AI Act) et prévention des abus de marché.",
        "- **Charte 3 (Confidentialité) :** Loi organique n° 2004-63 (INPDP) & RGPD — Cloisonnement strict des portefeuilles.",
        "- **Charte 4 (Qualité & Propriété des Données) :** Sources BVMT, CMF, BCT, INS — Interdiction d'extraction/rediffusion.",
        "- **Charte 5 (Sécurité & PCA) :** Loi n° 2004-5 (ANCS) & ISO/IEC 27001 — TLS 1.3, isolation multi-tenant et sauvegardes.",
        "- **Charte 6 (Usage Acceptable & LBC-FT) :** Loi organique n° 2015-26 & GAFI/CTAF — KYC institutionnel et anti-scraping.",
    ])

def build_legal_pdf() -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_fill_color(11, 25, 44)
    pdf.rect(0, 0, 210, 26, "F")
    pdf.set_text_color(212, 175, 55)
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_xy(14, 9)
    pdf.cell(0, 8, f"BETAQ.AI - 6 CHARTES DE GOUVERNANCE ({CHARTERS_VERSION})")
    pdf.set_y(32)
    pdf.set_text_color(30, 30, 30)
    pdf.set_font("Helvetica", "", 9.2)
    clean_md = build_legal_markdown().replace("β", "B").replace("—", "-").replace("**", "").replace("*", "").replace("# ", "").encode("latin-1", "replace").decode("latin-1")
    pdf.multi_cell(182, 5.0, clean_md)
    return bytes(pdf.output())

def save_signup_consent_to_db(user_email: str, consent: dict, db_path: str = "data/bvmt.db") -> None:
    if not consent or not consent.get("accepted"):
        return
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS legal_consents (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT, version TEXT, accepted_at_utc TEXT)")
        conn.execute("INSERT INTO legal_consents (email, version, accepted_at_utc) VALUES (?, ?, ?)", (user_email.strip().lower(), consent.get("version"), consent.get("timestamp_utc")))
        conn.commit()
    finally:
        conn.close()

def render_legal_footer():
    st.session_state["_lf_cnt"] = st.session_state.get("_lf_cnt", 0) + 1
    _k = st.session_state["_lf_cnt"]
    st.markdown("---")
    with st.expander(f"⚖️ Gouvernance, 6 Chartes Légales, Éthique IA, Sécurité & Conformité LBC-FT — βTAQ.AI ({CHARTERS_VERSION})", expanded=False):
        render_legal_page()
        c_pdf, c_md = st.columns(2)
        c_pdf.download_button("📄 Télécharger les 6 Chartes (PDF)", data=build_legal_pdf(), file_name="Chartes_BTAQ_AI_v2_2026.pdf", mime="application/pdf", key=f"dl_ch_pdf_{_k}", width="stretch")
        c_md.download_button("📝 Télécharger les 6 Chartes (Markdown)", data=build_legal_markdown().encode("utf-8"), file_name="Chartes_BTAQ_AI_v2_2026.md", mime="text/markdown", key=f"dl_ch_md_{_k}", width="stretch")

    st.markdown('<div style="height: 75px;"></div>', unsafe_allow_html=True)

def build_legal_markdown() -> str:
    header = "# GOUVERNANCE, 6 CHARTES LÉGALES & POLITIQUE DES COOKIES — βTAQ.AI (v2.0 - 2026)\n\nÉditeur : βTAQ.AI (www.btaq.tn) — 01 Rue 13 Août 1956, Carthage Byrsa, 2025 Tunis | Contact : contact@btaq.tn\n\n---\n\n"
    return header + "\n\n---\n\n".join(CHARTES_DETAILLEES.values())

def _build_legal_pdf_bytes() -> bytes:
    lines = [l.strip() for l in build_legal_markdown().replace("β", "B").replace("—", "-").replace("**", "").replace("#### ", "").replace("# ", "").splitlines() if l.strip()]
    clean = [l.encode("latin-1", "replace").decode("latin-1").replace("(", "\\(").replace(")", "\\)") for l in lines]
    pages, cur = [], []
    for l in clean:
        while len(l) > 92:
            cur.append(l[:92]); l = l[92:]
        cur.append(l)
        if len(cur) >= 48:
            pages.append(cur); cur = []
    if cur: pages.append(cur)
    objs = [b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj", b"", b"3 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj"]
    kids = []
    for p_lines in pages:
        p_id = len(objs) + 1; c_id = p_id + 1
        kids.append(f"{p_id} 0 R")
        stream = "BT /F1 9 Tf 42 790 Td 13 TL " + " ".join(f"({ln}) Tj T*" for ln in p_lines) + " ET"
        sb = stream.encode("latin-1", "replace")
        objs.append(f"{p_id} 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {c_id} 0 R >> endobj".encode())
        objs.append(f"{c_id} 0 obj << /Length {len(sb)} >> stream\n".encode() + sb + b"\nendstream endobj")
    objs[1] = f"2 0 obj << /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >> endobj".encode()
    pdf = b"%PDF-1.4\n"; offs = []
    for o in objs:
        offs.append(len(pdf)); pdf += o + b"\n"
    xref = len(pdf)
    pdf += f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode() + b"".join(f"{o:010d} 00000 n \n".encode() for o in offs)
    pdf += f"trailer << /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return pdf

def build_legal_pdf() -> bytes:
    return _build_legal_pdf_bytes()

def save_signup_consent_to_db(user_email: str, consent: dict, db_path: str = "data/bvmt.db") -> None:
    try:
        conn = sqlite3.connect(db_path, timeout=5)
        conn.execute("CREATE TABLE IF NOT EXISTS legal_consents (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, user_email TEXT, version TEXT, payload TEXT)")
        conn.execute("INSERT INTO legal_consents (ts, user_email, version, payload) VALUES (datetime('now'), ?, ?, ?)", (user_email, CHARTERS_VERSION, json.dumps(consent, ensure_ascii=False)))
        conn.commit(); conn.close()
    except Exception:
        pass

def render_legal_footer():
    st.markdown("---")
    _k = st.session_state.get("public_view", "main") + "_" + str(st.session_state.get("_last_qp_pg", "0"))
    with st.expander(f"⚖️ Gouvernance, 6 Chartes Légales Détaillées & Politique des Cookies — βTAQ.AI ({CHARTERS_VERSION})", expanded=False):
        st.markdown("<div style='background:#0B192C;color:#FFFFFF;padding:12px 16px;border-radius:10px;border-left:4px solid #D4AF37;margin-bottom:10px;'><b style='color:#D4AF37;'>⚖️ GOUVERNANCE, 6 CHARTES LÉGALES & POLITIQUE DES COOKIES — βTAQ.AI</b></div>", unsafe_allow_html=True)
        st.warning(AVERTISSEMENT_COMPLET)
        tabs = st.tabs(list(CHARTES_DETAILLEES.keys()))
        for tab_obj, ch_md in zip(tabs, CHARTES_DETAILLEES.values()):
            with tab_obj:
                st.markdown(ch_md)
        try:
            import visitor_analytics as _va_f
            c_ck1, c_ck2, _ = st.columns([2.2, 2.2, 3.6])
            if c_ck1.button("✅ Accepter Cookie Commercial", key=f"ft_ck_ok_{_k}", use_container_width=True):
                _va_f._save_cookie_choice("accepted"); st.rerun()
            if c_ck2.button("🔒 Essentiels uniquement", key=f"ft_ck_no_{_k}", use_container_width=True):
                _va_f._save_cookie_choice("essential_only"); st.rerun()
        except Exception:
            pass
        c_pdf, c_md = st.columns(2)
        c_pdf.download_button("📄 Télécharger les 6 Chartes Complètes (PDF)", data=build_legal_pdf(), file_name="Chartes_Completes_BTAQ_AI_2026.pdf", mime="application/pdf", key=f"dl_ch_pdf_{_k}", use_container_width=True)
        c_md.download_button("📝 Télécharger les 6 Chartes Complètes (Markdown)", data=build_legal_markdown().encode("utf-8"), file_name="Chartes_Completes_BTAQ_AI_2026.md", mime="text/markdown", key=f"dl_ch_md_{_k}", use_container_width=True)
    st.markdown('<div style="height: 75px;"></div>', unsafe_allow_html=True)
