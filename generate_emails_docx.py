from docx import Document
from docx.shared import Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

MAILS = [
    ("SEGMENT A — Sociétés de Gestion d'OPCVM (SICAV / FCP)",
     "βTAQ.AI — Valorisez vos FCP/SICAV auprès des investisseurs BVMT & accédez à nos outils quantitatifs",
     """Madame, Monsieur,

Les épargnants et conseillers tunisiens recherchent une lecture claire et comparative des 108 OPCVM de la place (classification CMF, performances 1 an / 3 ans, valeurs liquidatives actualisées et éligibilité CEA >= 80 %).

Sur βTAQ.AI (https://streamlit.app), nous avons déployé un Référentiel Complet des 108 OPCVM doté de filtres réglementaires CEA, d'alertes sur VL et d'exports Excel structurés (CEA / Mixte / Libre).

Notre proposition double valeur pour votre société de gestion :
• Équipez vos analystes et gérants (Pack Multi-Postes dès 149 TND HT/mois pour 5 postes) : matrice de covariance à lissage partiel (λ = 0,4), filtrage strict de liquidité BVMT et simulateur CTO / CEA.
• Sponsorisez le Module OPCVM & CEA (750 TND HT/mois ou 1 910 TND/trimestre) : badge Partenaire Officiel et visibilité directe auprès des investisseurs qualifiés qui filtrent et souscrivent des FCP/SICAV.

Vous trouverez ci-joint notre plaquette B2B (PDF) et notre présentation vidéo (45 s). Nous serions ravis d'activer un accès d'essai 7 jours pour 5 postes.

Cordialement,
L'équipe βTAQ.AI
https://streamlit.app"""),
    ("SEGMENT B — Intermédiaires en Bourse (IB), Banques & Assurances",
     "βTAQ.AI — Station quantitative BVMT multi-postes & visibilité Header institutionnelle",
     """Madame, Monsieur,

Pour vos tables de négociation, vos équipes de gestion sous mandat et vos conseillers clientèle, βTAQ.AI (https://streamlit.app) apporte une approche quantitative calibrée sur les réalités de liquidité de la BVMT.

• Calcul de risque rigoureux : matrice de covariance lissée (λ = 0,4), exclusion des valeurs figées (<= 25 % séances sans volume, >= 5 000 TND/j) et contrainte d'exécution (<= 20 % du volume moyen 20 séances).
• Suivi unifié Actions BVMT + 108 OPCVM : alertes intelligentes en TND ou % sur lignes réelles et virtuelles (CTO / CEA), Notes de Synthèse PDF et exports Excel auto-dimensionnés.

Deux leviers de collaboration immédiats :
1. Abonnement Multi-Postes Institutionnel : 149 TND HT/mois pour 5 postes, extensible par tranches de 5 sièges avec remise dégressive jusqu'à -25 %.
2. Bannière Header Premium (950 TND HT/mois) ou Pack Partenaire Intégral (1 850 TND HT/mois) : visibilité pleine largeur sur 100 % des sessions et co-branding sur les rapports PDF/Excel exportés.

Ci-joint notre plaquette B2B et notre vidéo de démonstration (45 s). Contactez-nous pour ouvrir votre espace d'essai multi-postes de 7 jours.

Cordialement,
L'équipe βTAQ.AI
https://streamlit.app"""),
    ("SEGMENT C — Cabinets d'Audit, d'Expertise Comptable & Conseil Financier",
     "βTAQ.AI — Évaluation de portefeuilles BVMT/OPCVM & reporting automatisé pour vos missions",
     """Madame, Monsieur,

Dans le cadre de vos missions d'évaluation financière, de revue de portefeuilles institutionnels et de conseil patrimonial, βTAQ.AI (https://streamlit.app) fait gagner un temps précieux à vos collaborateurs :

• Valorisation instantanée des portefeuilles mixtes (Actions BVMT + 108 SICAV/FCP avec VL historiques et actuelles).
• Analyse de risque objective (volatilité annualisée, matrice de covariance lissée λ = 0,4, stress-tests de liquidité).
• Livrables prêts à intégrer : Notes de Synthèse PDF par société cotée et classeurs Excel multi-onglets (Cotations_BVMT, Statistiques_17_Secteurs, OPCVM CEA / Mixte / Libre).

Notre Pack Multi-Postes à 149 TND HT/mois (5 collaborateurs) est activable immédiatement avec essai gratuit de 7 jours (plaquette PDF ci-jointe). Nous proposons également un Pavé Latéral Navigation (550 TND HT/mois) pour promouvoir vos services auprès des dirigeants et investisseurs.

Cordialement,
L'équipe βTAQ.AI
https://streamlit.app"""),
]

def _box_cell(cell, fill_hex="F4F7FB"):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill_hex)
    tcPr.append(shd)

def build_docx(out="Courriers_Prospection_B2B_BTAQ_AI_2026.docx"):
    doc = Document()
    h = doc.add_heading("βTAQ.AI — Modèles de Courriers B2B par Segment Cible", level=1)
    h.runs[0].font.color.rgb = RGBColor(15, 41, 66)
    for seg, obj, body in MAILS:
        p_seg = doc.add_heading(seg, level=2)
        p_seg.runs[0].font.color.rgb = RGBColor(0, 119, 182)
        tbl = doc.add_table(rows=1, cols=1)
        tbl.style = "Table Grid"
        cell = tbl.cell(0, 0)
        _box_cell(cell)
        p0 = cell.paragraphs[0]
        r_lbl = p0.add_run("Objet : ")
        r_lbl.bold = True
        r_obj = p0.add_run(obj)
        r_obj.bold = True
        p1 = cell.add_paragraph(body)
        p1.paragraph_format.space_before = Pt(6)
        doc.add_paragraph()
    doc.save(out)
    print("FICHIER WORD GENERE :", out)

if __name__ == "__main__":
    build_docx()
    ("SEGMENT B — Intermédiaires en Bourse (IB), Banques & Assurances",
     "βTAQ.AI — Station quantitative BVMT multi-postes & visibilité Header institutionnelle",
     """Madame, Monsieur,

Pour vos tables de négociation, vos équipes de gestion sous mandat et vos conseillers clientèle, βTAQ.AI (https://streamlit.app) apporte une approche quantitative calibrée sur les réalités de liquidité de la BVMT.

• Calcul de risque rigoureux : matrice de covariance lissée (λ = 0,4), exclusion des valeurs figées (<= 25 % séances sans volume, >= 5 000 TND/j) et contrainte d'exécution (<= 20 % du volume moyen 20 séances).
• Suivi unifié Actions BVMT + 108 OPCVM : alertes intelligentes en TND ou % sur lignes réelles et virtuelles (CTO / CEA), Notes de Synthèse PDF et exports Excel auto-dimensionnés.

Deux leviers de collaboration immédiats :
1. Abonnement Multi-Postes Institutionnel : 149 TND HT/mois pour 5 postes, extensible par tranches de 5 sièges avec remise dégressive jusqu'à -25 %.
2. Bannière Header Premium (950 TND HT/mois) ou Pack Partenaire Intégral (1 850 TND HT/mois) : visibilité pleine largeur sur 100 % des sessions et co-branding sur les rapports PDF/Excel exportés.

Ci-joint notre plaquette B2B et notre vidéo de démonstration (45 s). Contactez-nous pour ouvrir votre espace d'essai multi-postes de 7 jours.

Cordialement,
L'équipe βTAQ.AI
https://streamlit.app"""),
    ("SEGMENT C — Cabinets d'Audit, d'Expertise Comptable & Conseil Financier",
     "βTAQ.AI — Évaluation de portefeuilles BVMT/OPCVM & reporting automatisé pour vos missions",
     """Madame, Monsieur,

Dans le cadre de vos missions d'évaluation financière, de revue de portefeuilles institutionnels et de conseil patrimonial, βTAQ.AI (https://streamlit.app) fait gagner un temps précieux à vos collaborateurs :

• Valorisation instantanée des portefeuilles mixtes (Actions BVMT + 108 SICAV/FCP avec VL historiques et actuelles).
• Analyse de risque objective (volatilité annualisée, matrice de covariance lissée λ = 0,4, stress-tests de liquidité).
• Livrables prêts à intégrer : Notes de Synthèse PDF par société cotée et classeurs Excel multi-onglets (Cotations_BVMT, Statistiques_17_Secteurs, OPCVM CEA / Mixte / Libre).

Notre Pack Multi-Postes à 149 TND HT/mois (5 collaborateurs) est activable immédiatement avec essai gratuit de 7 jours (plaquette PDF ci-jointe). Nous proposons également un Pavé Latéral Navigation (550 TND HT/mois) pour promouvoir vos services auprès des dirigeants et investisseurs.

Cordialement,
L'équipe βTAQ.AI
https://streamlit.app"""),
]

def _box_cell(cell, fill_hex="F4F7FB"):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill_hex)
    tcPr.append(shd)

def build_docx(out="Courriers_Prospection_B2B_BTAQ_AI_2026.docx"):
    doc = Document()
    h = doc.add_heading("βTAQ.AI — Modèles de Courriers B2B par Segment Cible", level=1)
    h.runs[0].font.color.rgb = RGBColor(15, 41, 66)
    for seg, obj, body in MAILS:
        p_seg = doc.add_heading(seg, level=2)
        p_seg.runs[0].font.color.rgb = RGBColor(0, 119, 182)
        tbl = doc.add_table(rows=1, cols=1)
        tbl.style = "Table Grid"
        cell = tbl.cell(0, 0)
        _box_cell(cell)
        p0 = cell.paragraphs[0]
        r_lbl = p0.add_run("Objet : ")
        r_lbl.bold = True
        r_obj = p0.add_run(obj)
        r_obj.bold = True
        p1 = cell.add_paragraph(body)
        p1.paragraph_format.space_before = Pt(6)
        doc.add_paragraph()
    doc.save(out)
    print("FICHIER WORD GENERE :", out)

if __name__ == "__main__":
    build_docx()
