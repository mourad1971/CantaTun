import streamlit as st

PEDAGOGICAL_DISCLAIMER_TEXT = (
    "Remarque : Ces résultats sont fournis à titre purement indicatif et pédagogique "
    "et ne constituent en aucun cas un conseil en investissement personnalisé au sens de "
    "la réglementation du Conseil du Marché Financier (CMF)."
)

def get_pedagogical_text() -> str:
    return PEDAGOGICAL_DISCLAIMER_TEXT

def render_pedagogical_notice() -> None:
    st.markdown(
        f"<div style='margin-top:14px;padding:10px 14px;background:#F8FAFC;"
        f"border-left:4px solid #D4AF37;border-radius:6px;color:#0B192C;font-size:0.84rem;'>"
        f"<b>ℹ️ {PEDAGOGICAL_DISCLAIMER_TEXT}</b></div>",
        unsafe_allow_html=True,
    )

def append_pedagogical_sheet_row(ws) -> None:
    ws.append([])
    ws.append([PEDAGOGICAL_DISCLAIMER_TEXT])
