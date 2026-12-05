import streamlit as st
from fpdf import FPDF

CHARTES_COMPLETES = [
    ("1. CHARTE D'UTILISATION & AVERTISSEMENT REGLEMENTAIRE (CMF)", [
        ("Article 1.1 - Identification & Objet", "La plateforme betaTAQ.AI (www.btaq.tn), sise au 01 Rue 13 Aout 1956, Carthage Byrsa, 2025 Tunis, edite une solution logicielle d'analyse quantitative, de suivi statistique de la Bourse des Valeurs Mobilieres de Tunis (BVMT) et de referentiel consolide des 108 OPCVM tunisiens."),
        ("Article 1.2 - Absence de conseil en investissement (Loi n° 94-117)", "Les indicateurs de risque (matrice de covariance a lissage partiel lambda = 0,4, volatilite annualisee, filtres de liquidite), les simulations de portefeuilles (CTO / CEA) et les reponses de l'Agent IA Financier sont fournis a titre strictement informatif et analytique. betaTAQ.AI n'exerce ni l'activite d'Intermediaire en Bourse ni celle de gestionnaire de portefeuilles pour compte de tiers."),
        ("Article 1.3 - Responsabilite decisionnelle & Conformite CEA", "L'utilisateur professionnel demeure seul decisionnaire de ses ordres d'achat, de vente ou de souscription d'OPCVM. Il lui appartient de verifier aupres de son teneur de compte le respect des plafonds reglementaires, notamment le quota minimal de 80 % d'actions tunisiennes pour les Comptes Epargne en Actions (CEA)."),
        ("Article 1.4 - Disponibilite & Sources de donnees", "Les cotations BVMT et Valeurs Liquidatives (VL) des OPCVM sont consolidees quotidiennement apres cloture. Malgre les controles automatises d'integrite, l'editeur ne saurait etre tenu responsable des interruptions temporaires des flux externes."),
    ]),
    ("2. CONDITIONS GENERALES D'ABONNEMENT MULTI-POSTES B2B (CGV)", [
        ("Article 2.1 - Architecture tarifaire & Tranches de sieges", "L'abonnement institutionnel B2B s'articule autour d'un Pack Equipe de 5 postes a 149 TND HT/mois (49 TND de socle plateforme + 20 TND par poste actif). Il est extensible par tranches de 5 sieges supplementaires avec remise degressive pouvant atteindre -25 % selon le volume souscrit."),
        ("Article 2.2 - Licences nominatives & Audit de securite", "Chaque siege donne droit a un identifiant nominatif strictement personnel. Le partage simultane d'un meme compte entre plusieurs collaborateurs est interdit et entraine la coupure automatique de la session."),
        ("Article 2.3 - Propriete intellectuelle & Interdiction de scraping", "Les algorithmes quantitatifs (risque_bvmt.py), bases consolidees, exports automatises (.xlsx / .pdf) et charte graphique demeurent la propriete exclusive de betaTAQ.AI. Toute extraction automatisee massive ou rediffusion commerciale non autorisee est proscrite."),
        ("Article 2.4 - Duree, Facturation & Resiliation", "L'abonnement est souscrit sur base mensuelle ou annuelle (2 mois offerts sur la formule annuelle), payable sur facture par virement bancaire. Toute resiliation s'effectue avec un preavis de 15 jours avant l'echeance."),
    ]),
    ("3. CHARTE PUBLICITAIRE, REGIE & SPONSORING B2B", [
        ("Article 3.1 - Grille tarifaire des emplacements (HT)", "Banniere Header Premium (pleine largeur, 100 % des vues) : 950 TND/mois (2 420 TND/trim.) | Sponsoring Module 108 OPCVM & CEA : 750 TND/mois (1 910 TND/trim.) | Sponsoring Exports PDF & Excel : 650 TND/mois (1 655 TND/trim.) | Pave Lateral Navigation : 550 TND/mois (1 400 TND/trim.) | Pack Partenaire Integral : 1 850 TND/mois (4 715 TND/trim.)."),
        ("Article 3.2 - Independance absolue des algorithmes", "Le sponsoring ou l'achat d'espace publicitaire n'exerce aucune influence sur les classements quantitatifs, les scores de liquidite, les performances OPCVM ni les reponses de l'Agent IA. Tout emplacement partenaire comporte la mention explicite 'Partenaire' ou 'Sponsorise'."),
        ("Article 3.3 - Conformite reglementaire des visuels", "L'annonceur garantit que ses supports promotionnels respectent la reglementation du Conseil du Marche Financier (CMF) et s'abstiennent de toute allegation trompeuse ou promesse de rendement garanti."),
        ("Article 3.4 - Delai de mise en ligne & Statistiques", "La mise en ligne intervient sous 24 heures ouvrees apres validation du visuel et reglement de la facture. Un bilan mensuel d'affichage est adresse a l'annonceur."),
    ]),
    ("4. CHARTE DE CONFIDENTIALITE & PROTECTION DES DONNEES (LOI N° 2004-63)", [
        ("Article 4.1 - Cloisonnement strict des portefeuilles", "Les transactions reelles saisies par le client, ses alertes personnalisees (TND / %) et ses portefeuilles virtuels (CTO / CEA) sont strictement cloisonnes par identifiant utilisateur et ne sont jamais communiques ni revendus a des annonceurs ou tiers."),
        ("Article 4.2 - Mesures techniques de securite", "La plateforme met en oeuvre le hachage cryptographique SHA-256 des jetons de session, le controle d'integrite des bases de donnees et la journalisation des evenements critiques."),
        ("Article 4.3 - Conservation & Droit d'acces", "Conformement a la loi organique tunisienne n° 2004-63 du 27 juillet 2004 relative a la protection des donnees a caractere personnel, chaque utilisateur dispose d'un droit d'acces, de rectification et de suppression de ses donnees via contact@btaq.tn."),
        ("Article 4.4 - Droit applicable & Juridiction competente", "Les presentes chartes sont regies par le droit tunisien (Code des Obligations et des Contrats et reglementation CMF). Tout litige releve de la competence exclusive des tribunaux de Tunis."),
    ]),
]

def _safe_txt(s: str) -> str:
    return s.encode("latin-1", "replace").decode("latin-1")

def _build_legal_pdf_bytes() -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.add_page()
    pdf.set_fill_color(11, 25, 44)
    pdf.rect(0, 0, 210, 34, "F")
    pdf.set_text_color(212, 175, 55)
    pdf.set_font("Helvetica", "B", 14.5)
    pdf.set_xy(14, 9); pdf.cell(0, 8, _safe_txt("BETAQ.AI - RECUEIL DES CHARTES LEGALES & CONTRACTUELLES B2B"))
    pdf.set_text_color(255, 255, 255); pdf.set_font("Helvetica", "", 9.2)
    pdf.set_xy(14, 20); pdf.cell(0, 7, _safe_txt("Bourse, Technologie & Analyse Quantitative | www.btaq.tn | 01 Rue 13 Aout 1956, Carthage Byrsa, 2025 Tunis"))
    pdf.set_y(40)
    for title, articles in CHARTES_COMPLETES:
        pdf.set_text_color(11, 25, 44); pdf.set_font("Helvetica", "B", 11)
        pdf.set_x(14); pdf.cell(0, 7.5, _safe_txt(title), ln=True)
        pdf.set_draw_color(212, 175, 55); pdf.line(14, pdf.get_y(), 196, pdf.get_y()); pdf.ln(2)
        for art_t, art_b in articles:
            pdf.set_x(14); pdf.set_font("Helvetica", "B", 9.3); pdf.set_text_color(11, 25, 44)
            pdf.multi_cell(182, 5.0, _safe_txt(f"{art_t} :"), new_x="LMARGIN", new_y="NEXT")
            pdf.set_x(14); pdf.set_font("Helvetica", "", 9.0); pdf.set_text_color(40, 40, 40)
            pdf.multi_cell(182, 4.8, _safe_txt(art_b)); pdf.ln(1.5)
        pdf.ln(2)
    pdf.ln(3); pdf.set_font("Helvetica", "B", 9.5); pdf.set_text_color(11, 25, 44); pdf.set_x(14)
    pdf.cell(0, 7, _safe_txt("Fait a Tunis, le ____ / ____ / 2026   |   Cachet & Signature betaTAQ.AI   |   Cachet & Signature Partenaire"), ln=True)
    return bytes(pdf.output())

def render_legal_footer():
    st.session_state["_lf_n"] = st.session_state.get("_lf_n", 0) + 1
    st.markdown("---")
    with st.expander("\u2696\ufe0f Mentions L\u00e9gales, Avertissement CMF & Chartes B2B \u2014 \u03b2TAQ.AI", expanded=False):
        c1, c2 = st.columns([2.2, 1.0])
        c1.caption("**\u03b2TAQ.AI** (`www.btaq.tn`) \u2022 01 Rue 13 Ao\u00fbt 1956, Carthage Byrsa, 2025 Tunis | Aide \u00e0 la d\u00e9cision quantitative BVMT & 108 OPCVM (hors conseil au sens de la loi n\u00b0 94-117). Donn\u00e9es portefeuilles cloisonn\u00e9es (Loi n\u00b0 2004-63). Ind\u00e9pendance totale des algorithmes vis-\u00e0-vis des espaces sponsoris\u00e9s.")
        c2.download_button("\U0001f4c4 T\u00e9l\u00e9charger les Chartes B2B (PDF Complet)", data=_build_legal_pdf_bytes(), file_name="Chartes_Legales_B2B_BTAQ_AI_2026.pdf", mime="application/pdf", key=f"dl_legal_charters_pdf_{st.session_state['_lf_n']}", width="stretch")
