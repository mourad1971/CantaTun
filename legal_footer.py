import streamlit as st
from fpdf import FPDF

def _build_legal_pdf_bytes() -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_fill_color(11, 25, 44)
    pdf.rect(0, 0, 210, 32, "F")
    pdf.set_text_color(212, 175, 55)
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_xy(14, 8); pdf.cell(0, 8, "BETAQ.AI - CHARTES LEGALES & CONTRACTUELLES B2B")
    pdf.set_text_color(255, 255, 255); pdf.set_font("Helvetica", "", 9)
    pdf.set_xy(14, 18); pdf.cell(0, 7, "www.btaq.tn | 01 Rue 13 Aout 1956, Carthage Byrsa, 2025 Tunis")
    pdf.set_y(38); pdf.set_text_color(30, 30, 30); pdf.set_font("Helvetica", "", 9.5)
    blocs = [
        ("1. Utilisation & Avertissement CMF", "Outil quantitatif d'aide a la decision sur la BVMT et les 108 OPCVM. Ne constitue pas un conseil en investissement ni un intermediaire en bourse (Loi n° 94-117)."),
        ("2. Abonnement Multi-Postes B2B", "Pack Equipe 5 postes a 149 TND HT/mois (49 TND base + 20 TND/poste), extensible par tranches de 5 sieges (remise jusqu'a -25%). Licences nominatives incessibles."),
        ("3. Charte Publicitaire & Regie B2B", "Banniere Header (950 TND/mois), Sponsoring OPCVM (750 TND/mois), Exports PDF/Excel (650 TND/mois), Pave Lateral (550 TND/mois), Pack Integral (1 850 TND/mois). Independance stricte des algorithmes."),
        ("4. Confidentialite (Loi n° 2004-63)", "Cloisonnement strict des portefeuilles reels et simules CTO/CEA, chiffrement SHA-256 et non-divulgation aux tiers. Juridiction exclusive : Tribunaux de Tunis."),
    ]
    for t, b in blocs:
        pdf.set_font("Helvetica", "B", 10.5); pdf.set_text_color(11, 25, 44); pdf.cell(0, 7, t, ln=True)
        pdf.set_font("Helvetica", "", 9.5); pdf.set_text_color(40, 40, 40); pdf.multi_cell(182, 5.2, b); pdf.ln(2)
    return bytes(pdf.output())

def render_legal_footer():
    st.session_state['_lf_n'] = st.session_state.get('_lf_n', 0) + 1
    st.markdown("---")
    with st.expander("\u2696\ufe0f Mentions L\u00e9gales, Avertissement CMF & Chartes B2B \u2014 \u03b2TAQ.AI", expanded=False):
        c1, c2 = st.columns([2.2, 1.0])
        c1.caption("**\u03b2TAQ.AI** (`www.btaq.tn`) \u2022 01 Rue 13 Ao\u00fbt 1956, Carthage Byrsa, 2025 Tunis | Aide \u00e0 la d\u00e9cision quantitative BVMT & 108 OPCVM (hors conseil au sens de la loi n\u00b0 94-117). Donn\u00e9es portefeuilles cloisonn\u00e9es (Loi n\u00b0 2004-63). Ind\u00e9pendance totale des algorithmes vis-\u00e0-vis des espaces sponsoris\u00e9s.")
        c2.download_button("\U0001f4c4 T\u00e9l\u00e9charger les Chartes B2B (PDF)", data=_build_legal_pdf_bytes(), file_name="Chartes_Legales_B2B_BTAQ_AI_2026.pdf", mime="application/pdf", key=f"dl_legal_charters_pdf_{st.session_state.setdefault('_lf_n', 0) + 1}", width="stretch")
