from fpdf import FPDF

def build_brochure(out="Plaquette_B2B_BTAQ_AI_2026.pdf"):
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_fill_color(15, 41, 66)
    pdf.rect(0, 0, 210, 38, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_xy(14, 10)
    pdf.cell(0, 10, "BETAQ.AI - ANALYSE QUANTITATIVE BVMT & 108 OPCVM")
    pdf.set_font("Helvetica", "", 11)
    pdf.set_xy(14, 22)
    pdf.cell(0, 8, "Plateforme B2B d'aide a la decision financiere | https://streamlit.app")

    pdf.set_text_color(15, 41, 66)
    pdf.set_xy(14, 46)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, "1. Methodes Quantitatives & Gestion du Risque BVMT", ln=True)
    pdf.set_text_color(40, 40, 40)
    pdf.set_font("Helvetica", "", 10)
    pts1 = [
        "- Covariance a lissage partiel (lambda = 0.4) : reduction du bruit statistique tout en preservant le risque specifique.",
        "- Filtre strict de liquidite : exclusion des indices et titres figes (<= 25% seances sans volume, >= 5 000 TND/j).",
        "- Contrainte d'execution realiste : plafonnement a 20% du volume moyen quotidien sur 20 seances.",
        "- Agent IA Financier : diagnostics instantanes par valeur, secteur et construction de portefeuilles diversifies.",
    ]
    for p in pts1:
        pdf.set_x(14); pdf.multi_cell(182, 6, p)

    pdf.ln(4)
    pdf.set_text_color(15, 41, 66)
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_x(14); pdf.cell(0, 8, "2. Referentiel Complet des 108 OPCVM, Alertes & Reporting", ln=True)
    pdf.set_text_color(40, 40, 40)
    pdf.set_font("Helvetica", "", 10)
    pts2 = [
        "- Base exhaustive de 108 SICAV & FCP : Valeurs Liquidatives (VL), codes ISIN, classification CMF et filtre CEA (>= 80%).",
        "- Simulateur CTO & CEA : controle reglementaire CMF automatique et valorisation sur cours BVMT et VL OPCVM.",
        "- Alertes intelligentes (TND ou %) : suivi du PRU et de la +/- value latente sur vos lignes reelles et virtuelles.",
        "- Exports instantanes : Notes de Synthese PDF et classeurs Excel auto-dimensionnes (CEA / Mixte / Libre).",
    ]
    for p in pts2:
        pdf.set_x(14); pdf.multi_cell(182, 6, p)
    pdf.ln(5)
    pdf.set_text_color(15, 41, 66)
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_x(14); pdf.cell(0, 8, "3. Offre Abonnement Multi-Postes Institutionnel", ln=True)
    pdf.set_text_color(40, 40, 40)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_x(14)
    pdf.multi_cell(182, 6, "Pack Equipe 5 postes : 149 TND HT/mois (49 TND base + 20 TND/poste). Extension par tranches de 5 sieges avec remise degressive jusqu'a -25%, gestion centralisee des roles et facturation unique.")

    pdf.ln(5)
    pdf.set_text_color(15, 41, 66)
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_x(14); pdf.cell(0, 8, "4. Espaces Publicitaires & Sponsoring B2B (Tarifs HT)", ln=True)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_fill_color(230, 238, 246)
    pdf.set_x(14)
    pdf.cell(72, 7, "Emplacement", 1, 0, "L", True)
    pdf.cell(62, 7, "Visibilite", 1, 0, "L", True)
    pdf.cell(24, 7, "Mensuel", 1, 0, "C", True)
    pdf.cell(24, 7, "Trimestriel", 1, 1, "C", True)
    pdf.set_font("Helvetica", "", 9.5)
    rows = [
        ("Banniere Header Premium", "Tete de page (100% des vues)", "950 TND", "2 420 TND"),
        ("Pave Lateral Navigation", "Barre laterale fixe permanente", "550 TND", "1 400 TND"),
        ("Sponsoring Module OPCVM", "Onglet 108 OPCVM & filtre CEA", "750 TND", "1 910 TND"),
        ("Sponsoring Exports PDF/XLSX", "Pied de page rapports & Excel", "650 TND", "1 655 TND"),
        ("Pack Partenaire Integral", "Header + OPCVM + Exports", "1 850 TND", "4 715 TND"),
    ]
    for emp, vis, m_p, t_p in rows:
        pdf.set_x(14)
        pdf.cell(72, 7, emp, 1)
        pdf.cell(62, 7, vis, 1)
        pdf.cell(24, 7, m_p, 1, 0, "C")
        pdf.cell(24, 7, t_p, 1, 1, "C")

    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(15, 41, 66)
    pdf.set_x(14); pdf.cell(0, 7, "Contact & Essai Multi-Postes 7 jours : https://streamlit.app", ln=True)
    pdf.output(out)
    print("PLAQUETTE PDF GENEREE :", out)

if __name__ == "__main__":
    build_brochure()
