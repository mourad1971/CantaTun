from docx import Document
from docx.shared import Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

SECTIONS = [
    ("1. CHARTE D'UTILISATION & AVERTISSEMENT REGLEMENTAIRE (CMF)", [
        ("Article 1.1 - Objet de la plateforme", "La plateforme betaTAQ.AI (www.btaq.tn, sise au 01 Rue 13 Aout 1956, Carthage Byrsa, 2025 Tunis) edite une solution logicielle d'analyse quantitative, de suivi statistique de la Bourse des Valeurs Mobilieres de Tunis (BVMT) et de référentiel des OPCVM tunisiens."),
        ("Article 1.2 - Absence de conseil en investissement", "Les indicateurs de risque (covariance lissee lambda = 0,4, volatilite, filtres de liquidite), les simulations de portefeuilles (CTO / CEA) et les reponses de l'Agent IA Financier sont fournis a titre strictement informatif et analytique. betaTAQ.AI n'exerce pas l'activite d'Intermediaire en Bourse ni de gestionnaire de portefeuilles pour compte de tiers au sens de la loi n° 94-117."),
        ("Article 1.3 - Responsabilite de l'utilisateur", "L'utilisateur professionnel demeure seul decisionnaire de ses ordres d'achat, de vente ou de souscription d'OPCVM et s'engage a verifier la conformite reglementaire (notamment les seuils CEA >= 80 % d'actions tunisiennes) aupres de son teneur de compte."),
    ]),
    ("2. CONDITIONS GENERALES D'ABONNEMENT MULTI-POSTES B2B", [
        ("Article 2.1 - Tarification et tranches de postes", "L'abonnement institutionnel est propose sur la base d'un Pack Equipe de 5 postes a 149 TND HT/mois (49 TND de socle plateforme + 20 TND par poste actif), extensible par tranches de 5 sieges avec remise degressive pouvant atteindre -25 % selon le volume souscrit."),
        ("Article 2.2 - Licences nominatives et securite", "Chaque poste donne droit a un acces nominatif strictement personnel. Le partage d'identifiants entre collaborateurs non declares entraine la suspension de la session conformement aux controles d'audit de securite de la plateforme."),
        ("Article 2.3 - Propriete intellectuelle", "L'ensemble des codes sources, modeles quantitatifs, bases consolidees, exports automatises (.xlsx / .pdf) et charte graphique betaTAQ.AI demeurent la propriete exclusive de l'editeur. Toute extraction massive (scraping) ou revente de donnees est interdite."),
    ]),
    ("3. CHARTE PUBLICITAIRE, REGIE & SPONSORING B2B", [
        ("Article 3.1 - Espaces et tarifs HT", "Les emplacements partenaires sont alloues sur base mensuelle ou trimestrielle (-15 %) : Banniere Header Premium (950 TND HT/mois), Sponsoring Module 108 OPCVM/CEA (750 TND HT/mois), Sponsoring Exports PDF/Excel (650 TND HT/mois), Pave Lateral Navigation (550 TND HT/mois) et Pack Partenaire Integral (1 850 TND HT/mois)."),
        ("Article 3.2 - Independance des algorithmes", "L'insertion d'un encart publicitaire ou d'un co-branding n'exerce aucune influence sur les classements quantitatifs, les calculs de volatilite, ni les recommandations de l'Agent IA Financier. Tout espace sponsorise porte la mention explicite 'Partenaire' ou 'Sponsorise'."),
        ("Article 3.3 - Conformite des visuels", "L'annonceur garantit que ses contenus promotionnels respectent la reglementation du Conseil du Marche Financier (CMF), la loi sur la concurrence et les prix, et s'abstiennent de toute promesse de rendement garanti."),
    ]),
    ("4. CHARTE DE CONFIDENTIALITE & PROTECTION DES DONNEES (LOI N° 2004-63)", [
        ("Article 4.1 - Cloisonnement des portefeuilles", "Les transactions reelles saisies par le client, ses alertes de prix/VL et ses simulations CTO/CEA sont strictement cloisonnees par identifiant utilisateur et ne sont jamais communiquees ni revendues a des tiers ou annonceurs."),
        ("Article 4.2 - Mesures techniques de securite", "La plateforme applique le hachage cryptographique SHA-256 des jetons de session, la journalisation des evenements critiques et le controle d'integrite des bases de donnees."),
        ("Article 4.3 - Droit applicable et juridiction", "Les presentes chartes sont regies par le droit tunisien (Code des Obligations et des Contrats et loi organique n° 2004-63). Tout litige relatif a leur interpretation ou execution releve de la competence exclusive des tribunaux de Tunis."),
    ]),
]

def _shade(cell, color="0B192C"):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), color)
    tcPr.append(shd)

def build_legal_docx(out="Chartes_Legales_et_Contrats_B2B_BTAQ_AI_2026.docx"):
    doc = Document()
    tbl = doc.add_table(rows=1, cols=1)
    c = tbl.cell(0, 0)
    _shade(c, "0B192C")
    p = c.paragraphs[0]
    r1 = p.add_run("BETAQ.AI — RECUEIL DES CHARTES LEGALES & CONTRACTUELLES B2B\n")
    r1.bold = True; r1.font.size = Pt(15); r1.font.color.rgb = RGBColor(212, 175, 55)
    r2 = p.add_run("Bourse, Technologie & Analyse Quantitative | www.btaq.tn | 01 Rue 13 Aout 1956, Carthage Byrsa, 2025 Tunis")
    r2.font.size = Pt(9.5); r2.font.color.rgb = RGBColor(255, 255, 255)
    doc.add_paragraph()
    for title, articles in SECTIONS:
        h = doc.add_heading(title, level=1)
        h.runs[0].font.color.rgb = RGBColor(11, 25, 44)
        for art_t, art_b in articles:
            p_a = doc.add_paragraph()
            ra = p_a.add_run(art_t + " : ")
            ra.bold = True; ra.font.color.rgb = RGBColor(11, 25, 44)
            p_a.add_run(art_b)
    doc.add_paragraph("\nFait a Tunis, le ____ / ____ / 2026 — Signatures & Cachets (Pour betaTAQ.AI / Pour le Partenaire) :")
    doc.save(out)
    print("RECUEIL JURIDIQUE WORD GENERE :", out)

if __name__ == "__main__":
    build_legal_docx()
