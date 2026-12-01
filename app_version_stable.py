import db_security
db_security.harden_database()
import os
import sqlite3

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import analytics as an
import import_data as imp
import portfolio as pf
import screening as sc

import sqlite3

def get_liquidity_metrics(ticker: str, db_path: str = "data/bvmt.db") -> dict:
    try:
        with db_manager.get_db_connection() as conn:
            df = pd.read_sql_query(
                "SELECT date AS seance, close AS cloture, volume AS quantite FROM prices WHERE UPPER(ticker) = ? ORDER BY date",
                conn, params=(ticker.upper(),)
            )
        if df.empty or len(df) < 5:
            return None
        df["quantite"] = pd.to_numeric(df["quantite"], errors="coerce").fillna(0)
        df["cloture"] = pd.to_numeric(df["cloture"], errors="coerce").fillna(0)
        df["capitaux_tnd"] = df["quantite"] * df["cloture"]

        total_seances = len(df)
        seances_actives = int((df["quantite"] > 0).sum())
        taux_presence = (seances_actives / total_seances) * 100
        vol_moy_titres = df["quantite"].mean()
        cap_moy_tnd = df["capitaux_tnd"].mean()

        score_presence = min(taux_presence, 100.0) * 0.60
        score_cap = min((cap_moy_tnd / 50000.0) * 100.0, 100.0) * 0.40
        score_global = round(score_presence + score_cap, 1)

        if score_global >= 70:
            statut = "🟢 Très liquide (Exécution facile)"
        elif score_global >= 40:
            statut = "🟡 Liquidité modérée (Ordres fractionnés conseillés)"
        else:
            statut = "🔴 Faible liquidité (Risque de blocage à la revente)"

        return {
            "score": score_global,
            "statut": statut,
            "taux_presence": round(taux_presence, 1),
            "seances_actives": seances_actives,
            "total_seances": total_seances,
            "vol_moy_titres": round(vol_moy_titres, 0),
            "cap_moy_tnd": round(cap_moy_tnd, 2)
        }
    except Exception:
        return None

def simulate_bvmt_trade(prix_achat: float, quantite: int, prix_vente_cible: float, dividende_brut: float = 0.0, taux_courtage: float = 0.008) -> dict:
    montant_brut_achat = prix_achat * quantite
    taux_total_frais = (taux_courtage + 0.0015) * 1.19
    frais_achat = montant_brut_achat * taux_total_frais
    cout_total_achat = montant_brut_achat + frais_achat

    montant_brut_vente = prix_vente_cible * quantite
    frais_vente = montant_brut_vente * taux_total_frais
    produit_net_vente = montant_brut_vente - frais_vente

    dividende_net_total = (dividende_brut * quantite) * 0.90

    gain_net_tnd = (produit_net_vente - cout_total_achat) + dividende_net_total
    rendement_net_pct = (gain_net_tnd / cout_total_achat) * 100 if cout_total_achat > 0 else 0.0
    prix_point_mort = (cout_total_achat / (1 - taux_total_frais)) / quantite if quantite > 0 else 0.0

    return {
        "montant_brut_achat": round(montant_brut_achat, 3),
        "frais_achat": round(frais_achat, 3),
        "cout_total_achat": round(cout_total_achat, 3),
        "frais_vente": round(frais_vente, 3),
        "dividende_net": round(dividende_net_total, 3),
        "gain_net_tnd": round(gain_net_tnd, 3),
        "rendement_net_pct": round(rendement_net_pct, 2),
        "prix_point_mort": round(prix_point_mort, 3)
    }

st.set_page_config(
    page_title="CantaTun",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="auto"
)
st.markdown("""<style>

:root, html, body, .stApp, [data-testid="stAppViewContainer"] {
    color-scheme: light !important;
    background-color: #ffffff !important;
}
/* 1. Badges Gratuit / Mensuel / Annuel (balises code) en vert menthe doux au lieu du cadre noir */
html body .stApp code {
    background-color: #e0f2fe !important;
    color: #0369a1 !important;
    -webkit-text-fill-color: #0369a1 !important;
    border: 1px solid #7dd3fc !important;
    border-radius: 6px !important;
    padding: 2px 8px !important;
    font-weight: 600 !important;
}
/* 2. Tous les libelles de formulaires, boutons radio et textes d'aide en noir ardoise (#0f172a) */
html body .stApp label,
html body .stApp label *,
html body .stApp [data-testid="stWidgetLabel"],
html body .stApp [data-testid="stWidgetLabel"] *,
html body .stApp [data-testid="stRadio"] label,
html body .stApp [data-testid="stRadio"] label *,
html body .stApp [data-testid="stForm"] label,
html body .stApp [data-testid="stForm"] label * {
    color: #0f172a !important;
    -webkit-text-fill-color: #0f172a !important;
    opacity: 1 !important;
}
/* 3. Champs de saisie blancs avec bordure nette et texte fonce */
html body .stApp input,
html body .stApp textarea,
html body .stApp select {
    background-color: #ffffff !important;
    color: #0f172a !important;
    -webkit-text-fill-color: #0f172a !important;
    border: 1.5px solid #64748b !important;
}
html body .stApp input::placeholder,
html body .stApp textarea::placeholder {
    color: #475569 !important;
    -webkit-text-fill-color: #475569 !important;
    opacity: 1 !important;
}
/* 4. Boutons principaux en texte blanc net */
html body .stApp div.stButton > button[kind="primary"],
html body .stApp div.stButton > button[kind="primary"] *,
html body .stApp [data-testid="stFormSubmitButton"] button,
html body .stApp [data-testid="stFormSubmitButton"] button * {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
}
@media (max-width: 768px) {
    .block-container { padding: 1.1rem 0.75rem !important; }
    [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; }
    [data-testid="stHorizontalBlock"] > div { min-width: 100% !important; flex: 1 1 100% !important; }
    div.stButton > button, [data-testid="stFormSubmitButton"] button { width: 100% !important; min-height: 44px !important; }
}

/* --- AMELIORATION LISIBILITE MOBILE & CHAMPS NOIRS --- */
html body .stApp input,
html body .stApp textarea,
html body .stApp select,
html body .stApp [data-baseweb="input"] input,
html body .stApp [data-baseweb="base-input"] input {
    color: #000000 !important;
    -webkit-text-fill-color: #000000 !important;
    background-color: #ffffff !important;
    font-size: 16px !important;
    font-weight: 500 !important;
    min-height: 46px !important;
    border: 1.5px solid #1e293b !important;
    opacity: 1 !important;
}

html body .stApp input::placeholder,
html body .stApp textarea::placeholder {
    color: #1e293b !important;
    -webkit-text-fill-color: #1e293b !important;
    font-size: 15px !important;
    opacity: 0.85 !important;
}

html body .stApp label,
html body .stApp label p,
html body .stApp [data-testid="stWidgetLabel"] p {
    color: #000000 !important;
    -webkit-text-fill-color: #000000 !important;
    font-size: 15px !important;
    font-weight: 600 !important;
}

@media (max-width: 768px) {
    html body .stApp input,
    html body .stApp textarea,
    html body .stApp select {
        font-size: 17px !important;
        min-height: 50px !important;
    }
    html body .stApp input::placeholder {
        font-size: 16px !important;
    }
    html body .stApp label p,
    html body .stApp [data-testid="stWidgetLabel"] p {
        font-size: 16px !important;
    }
    html body .stApp .stCaption,
    html body .stApp [data-testid="stCaptionContainer"] p {
        color: #0f172a !important;
        font-size: 14px !important;
    }
}


/* Correction vitrine : suppression espace vide haut, contraste carte hero et bandeau ticker */
[data-testid="stAppViewContainer"] > .main .block-container { padding-top: 0.75rem !important; }
div[style*="linear-gradient"] { background-color: #0f172a !important; background-image: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%) !important; }
div[style*="linear-gradient"] * { color: #ffffff !important; -webkit-text-fill-color: #ffffff !important; }
marquee, .ticker-wrap, div[style*="#0f172a"] span { color: #f8fafc !important; -webkit-text-fill-color: #f8fafc !important; }

[data-testid="stAppViewContainer"] > .main .block-container {
    padding-top: 0.8rem !important;
    padding-bottom: 5.5rem !important;
}



/* FORCER LE NOIR ET LA GRANDE TAILLE SUR MOBILE ET ORDINATEUR */
html body .stApp p,
html body .stApp label,
html body .stApp span,
html body [data-testid="stWidgetLabel"] p,
html body [data-testid="stRadio"] label p,
html body [data-testid="stRadio"] div {
    color: #000000 !important;
    -webkit-text-fill-color: #000000 !important;
    opacity: 1 !important;
}

html body .stApp input,
html body .stApp textarea,
html body [data-baseweb="input"],
html body [data-baseweb="input"] input,
html body [data-baseweb="base-input"],
html body [data-baseweb="base-input"] input {
    background-color: #FFFFFF !important;
    color: #000000 !important;
    -webkit-text-fill-color: #000000 !important;
    border: 1.5px solid #000000 !important;
    font-size: 16px !important;
    font-weight: 600 !important;
    min-height: 48px !important;
}

html body .stApp input::placeholder,
html body .stApp textarea::placeholder {
    color: #1E293B !important;
    -webkit-text-fill-color: #1E293B !important;
    font-size: 15px !important;
    opacity: 1 !important;
}

@media (max-width: 768px) {
    html body .stApp input,
    html body .stApp textarea {
        font-size: 18px !important;
        min-height: 52px !important;
    }
    html body [data-testid="stWidgetLabel"] p,
    html body [data-testid="stRadio"] label p {
        font-size: 17px !important;
        font-weight: 700 !important;
    }
}


/* Reduire la grande marge blanche en haut de la page */
.block-container {
    padding-top: 1.2rem !important;
    padding-bottom: 2rem !important;
}
header[data-testid="stHeader"] {
    height: 2.2rem !important;
    background: transparent !important;
}

/* Rendre le texte de la banniere bleue (et tout bloc fond sombre) bien BLANC et lisible */
div[style*="linear-gradient(135deg, #0f172a"] h1,
div[style*="linear-gradient(135deg, #0f172a"] h2,
div[style*="linear-gradient(135deg, #0f172a"] h3,
div[style*="linear-gradient(135deg, #0f172a"] p,
div[style*="linear-gradient(135deg, #0f172a"] span,
div[style*="linear-gradient(135deg, #0f172a"] div,
.main-header h1, .main-header p, .main-header span, .main-header div {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

/* Garder aussi le texte des boutons colores (vert/rouge) en blanc */
button[kind="primary"] p, button[kind="primary"] span {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}


div[style*="linear-gradient"] h1,
div[style*="linear-gradient"] h2,
div[style*="linear-gradient"] h3,
div[style*="linear-gradient"] p,
div[style*="linear-gradient"] span,
div[style*="linear-gradient"] div,
.main-header h1, .main-header h2, .main-header p, .main-header span, .main-header div {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}


[data-testid="stAppViewContainer"] .main-header *,
[data-testid="stAppViewContainer"] div[style*="linear-gradient"] * {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

div[data-testid="stFormSubmitButton"] button{background-color:#1d4ed8!important;color:#ffffff!important;border:none!important}div[data-testid="stFormSubmitButton"] button p,div[data-testid="stFormSubmitButton"] button span{color:#ffffff!important;-webkit-text-fill-color:#ffffff!important}html body .stApp [data-testid="stMultiSelect"] [data-baseweb="tag"], html body .stApp [data-baseweb="tag"]{background-color:#dbeafe!important;border:1px solid #7dd3fc!important}html body .stApp [data-baseweb="tag"] span, html body .stApp [data-baseweb="tag"] div, html body .stApp [data-baseweb="tag"] svg{color:#1e3a8a!important;-webkit-text-fill-color:#1e3a8a!important;fill:#1e3a8a!important}[data-testid="stAppDeployButton"],.stAppDeployButton{display:none!important}
[data-testid="stSidebar"],[data-testid="stSidebar"]>div:first-child{background-color:#f8fafc!important;border-right:1px solid #e2e8f0!important}.stApp{background-color:#ffffff!important}[data-testid="stMetric"]{background-color:#ffffff!important;border:1px solid #e2e8f0!important;border-radius:10px!important;padding:12px 14px!important;box-shadow:0 1px 2px rgba(15,23,42,0.04)!important}[data-testid="stAppDeployButton"],.stAppDeployButton{display:none!important}
</style>""", unsafe_allow_html=True)

# final_mobile_css_applied
st.markdown("""
<style>
:root, html, body, .stApp, [data-testid="stAppViewContainer"] {
    color-scheme: light !important;
    background-color: #ffffff !important;
}
/* 1. Badges Gratuit / Mensuel / Annuel (balises code) en vert menthe doux au lieu du cadre noir */
html body .stApp code {
    background-color: #e0f2fe !important;
    color: #0369a1 !important;
    -webkit-text-fill-color: #0369a1 !important;
    border: 1px solid #7dd3fc !important;
    border-radius: 6px !important;
    padding: 2px 8px !important;
    font-weight: 600 !important;
}
/* 2. Tous les libelles de formulaires, boutons radio et textes d'aide en noir ardoise (#0f172a) */
html body .stApp label,
html body .stApp label *,
html body .stApp [data-testid="stWidgetLabel"],
html body .stApp [data-testid="stWidgetLabel"] *,
html body .stApp [data-testid="stRadio"] label,
html body .stApp [data-testid="stRadio"] label *,
html body .stApp [data-testid="stForm"] label,
html body .stApp [data-testid="stForm"] label * {
    color: #0f172a !important;
    -webkit-text-fill-color: #0f172a !important;
    opacity: 1 !important;
}
/* 3. Champs de saisie blancs avec bordure nette et texte fonce */
html body .stApp input,
html body .stApp textarea,
html body .stApp select {
    background-color: #ffffff !important;
    color: #0f172a !important;
    -webkit-text-fill-color: #0f172a !important;
    border: 1.5px solid #64748b !important;
}
html body .stApp input::placeholder,
html body .stApp textarea::placeholder {
    color: #475569 !important;
    -webkit-text-fill-color: #475569 !important;
    opacity: 1 !important;
}
/* 4. Boutons principaux en texte blanc net */
html body .stApp div.stButton > button[kind="primary"],
html body .stApp div.stButton > button[kind="primary"] *,
html body .stApp [data-testid="stFormSubmitButton"] button,
html body .stApp [data-testid="stFormSubmitButton"] button * {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
}
@media (max-width: 768px) {
    .block-container { padding: 1.1rem 0.75rem !important; }
    [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; }
    [data-testid="stHorizontalBlock"] > div { min-width: 100% !important; flex: 1 1 100% !important; }
    div.stButton > button, [data-testid="stFormSubmitButton"] button { width: 100% !important; min-height: 44px !important; }
}

/* --- AMELIORATION LISIBILITE MOBILE & CHAMPS NOIRS --- */
html body .stApp input,
html body .stApp textarea,
html body .stApp select,
html body .stApp [data-baseweb="input"] input,
html body .stApp [data-baseweb="base-input"] input {
    color: #000000 !important;
    -webkit-text-fill-color: #000000 !important;
    background-color: #ffffff !important;
    font-size: 16px !important;
    font-weight: 500 !important;
    min-height: 46px !important;
    border: 1.5px solid #1e293b !important;
    opacity: 1 !important;
}

html body .stApp input::placeholder,
html body .stApp textarea::placeholder {
    color: #1e293b !important;
    -webkit-text-fill-color: #1e293b !important;
    font-size: 15px !important;
    opacity: 0.85 !important;
}

html body .stApp label,
html body .stApp label p,
html body .stApp [data-testid="stWidgetLabel"] p {
    color: #000000 !important;
    -webkit-text-fill-color: #000000 !important;
    font-size: 15px !important;
    font-weight: 600 !important;
}

@media (max-width: 768px) {
    html body .stApp input,
    html body .stApp textarea,
    html body .stApp select {
        font-size: 17px !important;
        min-height: 50px !important;
    }
    html body .stApp input::placeholder {
        font-size: 16px !important;
    }
    html body .stApp label p,
    html body .stApp [data-testid="stWidgetLabel"] p {
        font-size: 16px !important;
    }
    html body .stApp .stCaption,
    html body .stApp [data-testid="stCaptionContainer"] p {
        color: #0f172a !important;
        font-size: 14px !important;
    }
}


/* Correction vitrine : suppression espace vide haut, contraste carte hero et bandeau ticker */
[data-testid="stAppViewContainer"] > .main .block-container { padding-top: 0.75rem !important; }
div[style*="linear-gradient"] { background-color: #0f172a !important; background-image: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%) !important; }
div[style*="linear-gradient"] * { color: #ffffff !important; -webkit-text-fill-color: #ffffff !important; }
marquee, .ticker-wrap, div[style*="#0f172a"] span { color: #f8fafc !important; -webkit-text-fill-color: #f8fafc !important; }

[data-testid="stAppViewContainer"] > .main .block-container {
    padding-top: 0.8rem !important;
    padding-bottom: 5.5rem !important;
}

</style>


""", unsafe_allow_html=True)


st.markdown('''
<style>
/* FORCER LE NOIR ET LA GRANDE TAILLE SUR MOBILE ET ORDINATEUR */
html body .stApp p,
html body .stApp label,
html body .stApp span,
html body [data-testid="stWidgetLabel"] p,
html body [data-testid="stRadio"] label p,
html body [data-testid="stRadio"] div {
    color: #000000 !important;
    -webkit-text-fill-color: #000000 !important;
    opacity: 1 !important;
}

html body .stApp input,
html body .stApp textarea,
html body [data-baseweb="input"],
html body [data-baseweb="input"] input,
html body [data-baseweb="base-input"],
html body [data-baseweb="base-input"] input {
    background-color: #FFFFFF !important;
    color: #000000 !important;
    -webkit-text-fill-color: #000000 !important;
    border: 1.5px solid #000000 !important;
    font-size: 16px !important;
    font-weight: 600 !important;
    min-height: 48px !important;
}

html body .stApp input::placeholder,
html body .stApp textarea::placeholder {
    color: #1E293B !important;
    -webkit-text-fill-color: #1E293B !important;
    font-size: 15px !important;
    opacity: 1 !important;
}

@media (max-width: 768px) {
    html body .stApp input,
    html body .stApp textarea {
        font-size: 18px !important;
        min-height: 52px !important;
    }
    html body [data-testid="stWidgetLabel"] p,
    html body [data-testid="stRadio"] label p {
        font-size: 17px !important;
        font-weight: 700 !important;
    }
}
</style>
''', unsafe_allow_html=True)


st.markdown('''
<style>
/* Reduire la grande marge blanche en haut de la page */
.block-container {
    padding-top: 1.2rem !important;
    padding-bottom: 2rem !important;
}
header[data-testid="stHeader"] {
    height: 2.2rem !important;
    background: transparent !important;
}

/* Rendre le texte de la banniere bleue (et tout bloc fond sombre) bien BLANC et lisible */
div[style*="linear-gradient(135deg, #0f172a"] h1,
div[style*="linear-gradient(135deg, #0f172a"] h2,
div[style*="linear-gradient(135deg, #0f172a"] h3,
div[style*="linear-gradient(135deg, #0f172a"] p,
div[style*="linear-gradient(135deg, #0f172a"] span,
div[style*="linear-gradient(135deg, #0f172a"] div,
.main-header h1, .main-header p, .main-header span, .main-header div {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

/* Garder aussi le texte des boutons colores (vert/rouge) en blanc */
button[kind="primary"] p, button[kind="primary"] span {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}
</style>
''', unsafe_allow_html=True)


st.markdown('''
<style>
div[style*="linear-gradient"] h1,
div[style*="linear-gradient"] h2,
div[style*="linear-gradient"] h3,
div[style*="linear-gradient"] p,
div[style*="linear-gradient"] span,
div[style*="linear-gradient"] div,
.main-header h1, .main-header h2, .main-header p, .main-header span, .main-header div {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}
</style>
''', unsafe_allow_html=True)


st.markdown('''
<style>
[data-testid="stAppViewContainer"] .main-header *,
[data-testid="stAppViewContainer"] div[style*="linear-gradient"] * {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}
</style>
''', unsafe_allow_html=True)


# --- CHARTE GRAPHIQUE & TYPOGRAPHIQUE UNIFORME (TOUTES PAGES) ---
st.markdown("""
<style>
    /* Hierarchie stricte des titres sur toutes les pages */
    [data-testid="stAppViewContainer"] h1 {
        font-size: 22px !important;
        font-weight: 700 !important;
        color: #0f172a !important;
        line-height: 1.3 !important;
        margin-top: 0.2rem !important;
        margin-bottom: 0.4rem !important;
    }
    [data-testid="stAppViewContainer"] h2 {
        font-size: 19px !important;
        font-weight: 700 !important;
        color: #0f172a !important;
        line-height: 1.3 !important;
        margin-top: 0.4rem !important;
        margin-bottom: 0.4rem !important;
    }
    [data-testid="stAppViewContainer"] h3 {
        font-size: 16px !important;
        font-weight: 600 !important;
        color: #1e293b !important;
        line-height: 1.35 !important;
        margin-top: 0.3rem !important;
        margin-bottom: 0.35rem !important;
    }
    [data-testid="stAppViewContainer"] h4,
    [data-testid="stAppViewContainer"] h5,
    [data-testid="stAppViewContainer"] h6 {
        font-size: 14.5px !important;
        font-weight: 600 !important;
        color: #334155 !important;
        line-height: 1.35 !important;
        margin-top: 0.25rem !important;
        margin-bottom: 0.3rem !important;
    }
    /* Cartes KPI st.metric epurees et lisibles sans troncature */
    [data-testid="stMetric"] {
        background-color: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        border-radius: 8px !important;
        padding: 10px 14px !important;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04) !important;
    }
    [data-testid="stMetricLabel"] {
        font-size: 12px !important;
        font-weight: 600 !important;
        color: #64748b !important;
    }
    [data-testid="stMetricValue"] {
        font-size: 19px !important;
        font-weight: 700 !important;
        color: #0f172a !important;
    }
    [data-testid="stMetricDelta"] {
        font-size: 12px !important;
    }
    /* Espacement harmonieux des blocs et onglets */
    .block-container {
        padding-top: 1.2rem !important;
        padding-bottom: 1.5rem !important;
    }
    button[data-baseweb="tab"] p {
        font-size: 13.5px !important;
        font-weight: 600 !important;
    }
[data-testid='stDownloadButton'] button, [data-testid='stDownloadButton'] button p, [data-testid='stDownloadButton'] button span, .stDownloadButton button, .stDownloadButton button * { color: #ffffff !important; font-weight: 600 !important; }
[data-testid='stAppViewContainer'] [data-testid='stDownloadButton'] button, [data-testid='stAppViewContainer'] [data-testid='stDownloadButton'] button p, [data-testid='stAppViewContainer'] [data-testid='stDownloadButton'] button span, [data-testid='stAppViewContainer'] [data-testid='stBaseButton-primary'], [data-testid='stAppViewContainer'] [data-testid='stBaseButton-primary'] p, [data-testid='stAppViewContainer'] [data-testid='stBaseButton-primary'] span { color: #ffffff !important; -webkit-text-fill-color: #ffffff !important; font-weight: 600 !important; }
</style>
""", unsafe_allow_html=True)

# --- PLANIFICATEUR AUTOMATIQUE TOUTES LES 15 MINUTES (ACTIONS + OPCVM + INDICES) ---
@st.cache_resource
def _start_15min_sync_scheduler():
    import threading, time
    from datetime import datetime
    import daily_sync

    def _worker():
        while True:
            try:
                now = datetime.now()
                # Lundi (0) a Vendredi (4), pendant la seance et post-cloture BVMT (09h00 - 15h00)
                if now.weekday() < 5 and (9 <= now.hour <= 15):
                    daily_sync.run_daily_bvmt_sync()
                    st.cache_data.clear()
            except Exception:
                pass
            time.sleep(900)  # 900 secondes = 15 minutes exactes

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return True

_start_15min_sync_scheduler()

st.markdown("""
<style>
[data-testid="stAppDeployButton"], .stDeployButton, #MainMenu {
    display: none !important;
    visibility: hidden !important;
}
.stApp, [data-testid="stAppViewContainer"] {
    background-color: #ffffff !important;
    color: #064e3b !important;
}
header[data-testid="stHeader"] {
    background-color: #ffffff !important;
}
section[data-testid="stSidebar"] {
    background-color: #ffffff !important;
    border-right: 1px solid #bbf7d0 !important;
}
section[data-testid="stSidebar"] * {
    color: #064e3b !important;
}
[data-testid="stMetric"] {
    background-color: #ffffff !important;
    border: 1px solid #a7f3d0 !important;
    border-left: 4px solid #059669 !important;
    padding: 12px !important;
    border-radius: 10px !important;
}
[data-testid="stMetricLabel"] {
    color: #047857 !important;
}
[data-testid="stMetricValue"] {
    color: #064e3b !important;
}
div.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #059669 0%, #047857 100%) !important;
    border: none !important;
    color: #ffffff !important;
    border-radius: 8px !important;
}
div.stButton > button[kind="primary"]:hover {
    background: linear-gradient(135deg, #064e3b 0%, #059669 100%) !important;
}
div.stButton > button[kind="secondary"] {
    background-color: #ffffff !important;
    color: #065f46 !important;
    border: 1px solid #6ee7b7 !important;
}

</style>""", unsafe_allow_html=True)

# --- CONFIGURATION MOBILE / PWA ---
st.markdown('''
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="BVMT Pro">
<meta name="mobile-web-app-capable" content="yes">
<meta name="theme-color" content="#0F172A">
<style>
@media (max-width: 768px) {
    .block-container { padding-top: 1rem !important; padding-left: 0.75rem !important; padding-right: 0.75rem !important; }
    [data-testid="stMetricValue"] { font-size: 1.35rem !important; }
    button, .stSelectbox, .stNumberInput { min-height: 42px !important; }
}
</style>
''', unsafe_allow_html=True)


st.markdown("""
<style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
    div[data-testid="stMetric"] { background-color: #FFFFFF; border: 1px solid #CBD5E1; border-top: 4px solid #1E3A8A; padding: 15px 20px; border-radius: 10px; box-shadow: 0 2px 6px rgba(15, 23, 42, 0.06); }
    div[data-testid="stMetricLabel"] { font-size: 0.9rem; color: #475569 !important; font-weight: 600; }
    div[data-testid="stMetricValue"] { font-size: 1.6rem; color: #0F172A !important; font-weight: 700; }
    .main-header { background: linear-gradient(90deg, #1E3A8A 0%, #0F172A 100%); padding: 1.2rem 1.5rem; border-radius: 12px; color: white !important; margin-bottom: 1.5rem; border-left: 5px solid #38BDF8; }
    .main-header h1 { margin: 0; font-size: 1.8rem; font-weight: 700; color: #FFFFFF !important; }
    .main-header p { margin: 0.3rem 0 0 0; font-size: 0.95rem; color: #CBD5E1 !important; }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="main-header">
    <div style="font-size:26px; font-weight:800; color:#ffffff !important; -webkit-text-fill-color:#ffffff !important; margin-bottom:6px;">📊 Plateforme d'Analyse Financière – BVMT</div>
    <p>Outil d'aide à la décision, gestion de portefeuille et analyse des valeurs cotées à la Bourse de Tunis</p>
</div>
""", unsafe_allow_html=True)

import importlib, auth_manager
importlib.reload(auth_manager)
auth_manager.init_auth_db()

def _init_session_store():
    import sqlite3 as _sq_s
    _c = _sq_s.connect('data/bvmt.db')
    _c.execute('CREATE TABLE IF NOT EXISTS user_sessions (token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, created_at REAL NOT NULL)')
    _c.commit(); _c.close()

def _create_persistent_session(user_dict):
    if not user_dict or 'id' not in user_dict: return
    try:
        import secrets as _sec, time as _tm, sqlite3 as _sq_s
        _init_session_store()
        tok = _sec.token_urlsafe(24)
        _c = _sq_s.connect('data/bvmt.db')
        _c.execute('DELETE FROM user_sessions WHERE created_at < ?', (_tm.time() - 86400,))
        _c.execute('INSERT INTO user_sessions (token, user_id, created_at) VALUES (?, ?, ?)', (tok, int(user_dict['id']), _tm.time()))
        _c.commit(); _c.close()
        st.query_params['sid'] = tok
    except Exception: pass

def _restore_persistent_session():
    if st.session_state.get('auth_user') is not None: return
    try:
        tok = st.query_params.get('sid')
        if not tok: return
        import time as _tm, sqlite3 as _sq_s
        _init_session_store()
        _c = _sq_s.connect('data/bvmt.db')
        _c.row_factory = _sq_s.Row
        srow = _c.execute('SELECT user_id, created_at FROM user_sessions WHERE token = ?', (str(tok),)).fetchone()
        if srow and (_tm.time() - float(srow['created_at'])) < 86400:
            urow = _c.execute('SELECT * FROM users WHERE id = ?', (int(srow['user_id']),)).fetchone()
            if urow:
                ud = dict(urow)
                ud.pop('password_hash', None); ud.pop('password', None)
                st.session_state['auth_user'] = ud
        _c.close()
    except Exception: pass

def _clear_persistent_session():
    try:
        tok = st.query_params.get('sid')
        if tok:
            import sqlite3 as _sq_s
            _c = _sq_s.connect('data/bvmt.db')
            _c.execute('DELETE FROM user_sessions WHERE token = ?', (str(tok),))
            _c.commit(); _c.close()
        if 'sid' in st.query_params: del st.query_params['sid']
    except Exception: pass

_restore_persistent_session()

if "auth_user" not in st.session_state or st.session_state["auth_user"] is None:
    if "public_view" not in st.session_state:
        st.session_state["public_view"] = "landing"

    # Barre supérieure publique
    top_c1, top_c2, top_c3 = st.columns([3, 1, 1])
    with top_c1:
        st.markdown("### 📊 CantaTun")
    with top_c2:
        if st.button("🔐 Se connecter", use_container_width=True):
            st.session_state["public_view"] = "login"
            st.rerun()
    with top_c3:
        if st.button("🚀 S'inscrire", type="primary", use_container_width=True):
            st.session_state["public_view"] = "register"
            st.rerun()

    st.markdown("---")

    if st.session_state["public_view"] == "landing":
        # 1. Verification de l'age de la derniere synchronisation en base (cycle 10 min en seance)
        try:
            import sqlite3 as _sq_chk, subprocess as _sub_s, sys as _sys_s
            from datetime import datetime as _dt_s
            _now_s = _dt_s.now()
            _c_chk = _sq_chk.connect("data/bvmt.db")
            _row_ts = _c_chk.execute("SELECT value FROM app_settings WHERE key = 'last_sync_at'").fetchone()
            _c_chk.close()
            _need_sync = True
            if _row_ts:
                _last_dt = _dt_s.strptime(str(next(iter(_row_ts)))[:19], "%Y-%m-%d %H:%M:%S")
                if (_now_s - _last_dt).total_seconds() < 600:
                    _need_sync = False
            if _need_sync and (_now_s.weekday() < 5) and (9 <= _now_s.hour <= 15):
                _sub_s.run([_sys_s.executable, "daily_sync.py"], timeout=12, stdout=_sub_s.DEVNULL, stderr=_sub_s.DEVNULL)
        except Exception:
            pass

        # 2. Construction du ruban defilant des cours (Ticker Tape)
        _ticker_items_html = ""
        try:
            import sqlite3 as _sq_t
            _ct = _sq_t.connect("data/bvmt.db")
            _rl = _ct.execute("SELECT MAX(date) FROM prices").fetchone()
            _ld = next(iter(_rl)) if _rl else None
            _rp = _ct.execute("SELECT MAX(date) FROM prices WHERE date < ?", (_ld,)).fetchone() if _ld else None
            _pd = next(iter(_rp)) if _rp else None
            if _ld:
                _trows = _ct.execute("""
                    SELECT p1.ticker, p1.close, p2.close
                    FROM prices p1
                    LEFT JOIN prices p2 ON p1.ticker = p2.ticker AND p2.date = ?
                    WHERE p1.date = ? AND p1.close IS NOT NULL
                    ORDER BY p1.ticker ASC
                """, (_pd, _ld)).fetchall()
                _spans = []
                for _tk, _c1, _c2 in _trows:
                    _pct = ((_c1 - _c2) / _c2 * 100.0) if (_c2 and _c2 > 0) else 0.0
                    if _pct > 0.001:
                        _col, _arr = "#4ade80", "&#9650;"
                    elif _pct < -0.001:
                        _col, _arr = "#f87171", "&#9660;"
                    else:
                        _col, _arr = "#cbd5e1", "&#9644;"
                    _spans.append(
                        f'<span style="margin-right:28px; white-space:nowrap;">'
                        f'<b style="color:#ffffff !important; -webkit-text-fill-color:#ffffff !important;">{_tk}</b> '
                        f'<b style="color:#e2e8f0 !important; -webkit-text-fill-color:#e2e8f0 !important; font-weight:500;">{_c1:,.3f}</b> '
                        f'<b class="{"tk-up" if _pct > 0.001 else ("tk-dn" if _pct < -0.001 else "tk-eq")}">{_arr} ({_pct:+.2f}%)</b>'
                        f'</span>'
                    )
                if _spans:
                    _joined = "".join(_spans)
                    _ticker_items_html = _joined + _joined
            _ct.close()
        except Exception:
            _ticker_items_html = ""

        if _ticker_items_html:
            st.markdown(
                '<style>'
                '@keyframes bvmtScroll{0%{transform:translateX(0);}100%{transform:translateX(-50%);}}'
                '.bvmt-tk-box{width:100%;overflow:hidden;background-color:#0b132b !important;background:#0b132b !important;border-radius:8px;padding:9px 0;margin:4px 0 12px 0;border-bottom:2px solid #1d4ed8;font-size:13.5px;}'
                '.bvmt-tk-run{display:inline-block;white-space:nowrap;animation:bvmtScroll 160s linear infinite;}'
                '.bvmt-tk-box:hover .bvmt-tk-run{animation-play-state:paused;}html body .stApp .bvmt-tk-box b:nth-child(1){color:#ffffff !important;-webkit-text-fill-color:#ffffff !important;}html body .stApp .bvmt-tk-box b:nth-child(2){color:#e2e8f0 !important;-webkit-text-fill-color:#e2e8f0 !important;}html body .stApp .bvmt-tk-box b.tk-up{color:#4ade80 !important;-webkit-text-fill-color:#4ade80 !important;}html body .stApp .bvmt-tk-box b.tk-dn{color:#f87171 !important;-webkit-text-fill-color:#f87171 !important;}html body .stApp .bvmt-tk-box b.tk-eq{color:#cbd5e1 !important;-webkit-text-fill-color:#cbd5e1 !important;}'
                '</style>'
                '<div class="bvmt-tk-box" title="Survolez pour mettre en pause">'
                '<div class="bvmt-tk-run">' + _ticker_items_html + '</div>'
                '</div>',
                unsafe_allow_html=True
            )
        try:
            import sqlite3 as _sq_m
            _cm = _sq_m.connect("data/bvmt.db")
            _settings = dict(_cm.execute("SELECT key, value FROM app_settings").fetchall())
            _tun_val = _settings.get("last_tunindex", "20 021,56")
            _tun_var = _settings.get("last_tunindex_var", "+0,44 %")
            _sync_dt = _settings.get("last_sync_at", "")
            _r_last = _cm.execute("SELECT MAX(date) FROM prices").fetchone()
            _last_d = _r_last[0] if (_r_last and _r_last[0]) else None
            _r_prev = _cm.execute("SELECT MAX(date) FROM prices WHERE date < ?", (_last_d,)).fetchone() if _last_d else None
            _prev_d = _r_prev[0] if (_r_prev and _r_prev[0]) else None
            _vol_tot, _up_cnt, _dn_cnt, _tot_cnt = 0.0, 0, 0, 58
            if _last_d:
                _rows_m = _cm.execute("""
                    SELECT p1.ticker, p1.close, p1.volume, p2.close
                    FROM prices p1
                    LEFT JOIN prices p2 ON p1.ticker = p2.ticker AND p2.date = ?
                    WHERE p1.date = ?
                """, (_prev_d, _last_d)).fetchall()
                if _rows_m:
                    _tot_cnt = len(_rows_m)
                for _tk, _c1, _v1, _c2 in _rows_m:
                    if _v1 and _c1:
                        _vol_tot += float(_v1) * float(_c1)
                    if _c1 and _c2 and _c2 > 0:
                        if _c1 > _c2:
                            _up_cnt += 1
                        elif _c1 < _c2:
                            _dn_cnt += 1
            _cm.close()
        except Exception:
            _tun_val, _tun_var, _sync_dt = "20 021,56", "+0,44 %", ""
            _vol_tot, _up_cnt, _dn_cnt, _tot_cnt = 0.0, 0, 0, 58

        @st.cache_data(ttl=900, show_spinner=False)
        def _get_official_central_book():
            import importlib, market_sync
            importlib.reload(market_sync)
            return market_sync.fetch_bvmt_central_book()

        _off_book = _get_official_central_book()
        _actives_str = f"{_tot_cnt} / 75"
        if _off_book.get("ok"):
            if _off_book.get("capitaux"):
                _vol_tot = _off_book["capitaux"]
            if _off_book.get("hausses") is not None:
                _up_cnt = _off_book["hausses"]
            if _off_book.get("baisses") is not None:
                _dn_cnt = _off_book["baisses"]
            if _off_book.get("actives"):
                _actives_str = _off_book["actives"].replace("/", " / ")

        _mc1, _mc2, _mc3, _mc4, _mc5 = st.columns(5)
        _mc1.metric("\U0001f4c8 TUNINDEX", f"{_tun_val}", f"{_tun_var}")
        _mc2.metric("\U0001f4b0 Volume S\u00e9ance (TND)", f"{_vol_tot:,.0f}".replace(",", " ") if _vol_tot > 0 else "Cl\u00f4ture EOD")
        _mc3.metric("\U0001f7e2 Hausses", f"{_up_cnt}")
        _mc4.metric("\U0001f534 Baisses", f"{_dn_cnt}")
        _mc5.metric("\U0001f3db\ufe0f Valeurs Suivies / BVMT", _actives_str)
        if _sync_dt:
            st.caption(f"\u23f1\ufe0f Derni\u00e8re synchronisation : {_sync_dt}  \u2022  \u2139\ufe0f Cotations en synchronisation diff\u00e9r\u00e9e de 10 \u00e0 15 minutes")

        import importlib, landing_page
        importlib.reload(landing_page)
        landing_page.render_public_vitrine()
        st.stop()

    elif st.session_state["public_view"] == "register":
        import random
        if "captcha_a" not in st.session_state or "captcha_b" not in st.session_state:
            st.session_state["captcha_a"] = random.randint(4, 19)
            st.session_state["captcha_b"] = random.randint(3, 15)

        if st.button("⬅️ Retour à la page d'accueil"):
            st.session_state["public_view"] = "landing"
            st.rerun()
        col_r1, col_r2, col_r3 = st.columns([0.5, 2.0, 0.5])
        with col_r2:
            st.markdown("#### 📝 Créer un compte client (Particulier ou Société)")
            st.caption("Renseignez vos coordonnées pour activer votre accès Découverte gratuit et permettre l'édition de vos factures Pro.")
            acc_type = st.radio("Type de souscripteur", ["Particulier", "Société"], horizontal=True, key="reg_acc_type")
            with st.form("register_form"):
                rc1, rc2 = st.columns(2)
                reg_u = rc1.text_input("Identifiant souhaité *", placeholder="ex: karim_invest")
                reg_fn = rc2.text_input("Nom complet / Représentant *", placeholder="ex: Karim Ben Salem")
                reg_email = rc1.text_input("Adresse Email *", placeholder="ex: contact@domaine.tn")
                reg_phone = rc2.text_input("Numéro de téléphone *", placeholder="ex: +216 98 000 000")
                reg_addr = st.text_input("Adresse complète (Rue, Code postal, Ville) *", placeholder="ex: 14 Avenue Habib Bourguiba, 1001 Tunis")

                reg_comp, reg_tax, reg_hq = "", "", ""
                if acc_type == "Société":
                    st.markdown("##### 🏢 Informations légales de la Société")
                    sc1, sc2 = st.columns(2)
                    reg_comp = sc1.text_input("Raison sociale *", placeholder="ex: Carthage Investissement SA")
                    reg_tax = sc2.text_input("Immatriculation (Matricule Fiscal / RNE) *", placeholder="ex: 1234567/A/M/000")
                    reg_hq = st.text_input("Adresse du siège social *", placeholder="ex: Rue du Lac Léman, Les Berges du Lac 1, 1053 Tunis")

                st.markdown("##### 🔐 Sécurité du compte & Vérification Anti-Robot")
                pc1, pc2 = st.columns(2)
                reg_pw = pc1.text_input("Mot de passe haute sécurité *", type="password", help="Min. 10 caractères : 1 majuscule, 1 minuscule, 1 chiffre et 1 caractère spécial (@, #, !, $...)")
                reg_pw2 = pc2.text_input("Confirmer le mot de passe *", type="password")
                st.caption("🔒 Exigence de sécurité : minimum **10 caractères**, incluant **1 majuscule**, **1 minuscule**, **1 chiffre** et **1 caractère spécial** (ex: `@`, `#`, `!`, `$`).")

                ca, cb = st.session_state["captcha_a"], st.session_state["captcha_b"]
                cap_ans = st.text_input(f"🤖 Vérification anti-robot : Combien font {ca} + {cb} ? *", placeholder="Saisissez le résultat en chiffres")

                if st.form_submit_button("Créer mon compte sécurisé", type="primary", use_container_width=True):
                    if not cap_ans.strip().isdigit() or int(cap_ans.strip()) != (ca + cb):
                        st.session_state["captcha_a"] = random.randint(4, 19)
                        st.session_state["captcha_b"] = random.randint(3, 15)
                        st.error("🤖 Vérification anti-robot échouée : réponse incorrecte. Un nouveau calcul a été généré.")
                    elif reg_pw != reg_pw2:
                        st.error("Les deux mots de passe ne correspondent pas.")
                    else:
                        ok_r, msg_r = auth_manager.register_client_profile(
                            reg_u, reg_fn, reg_pw, acc_type, reg_email, reg_phone, reg_addr, reg_comp, reg_tax, reg_hq
                        )
                        if ok_r:
                            st.session_state.pop("captcha_a", None)
                            st.session_state.pop("captcha_b", None)
                            st.success("Compte sécurisé créé avec succès ! Connexion en cours...")
                            st.session_state["auth_user"] = auth_manager.authenticate_user(reg_u, reg_pw)
                            _create_persistent_session(st.session_state["auth_user"])
                            st.rerun()
                        else:
                            st.error(msg_r)
        st.stop()

    else:
        if st.button("⬅️ Retour à la page d'accueil"):
            st.session_state["public_view"] = "landing"
            st.rerun()
        col_l1, col_l2, col_l3 = st.columns([1, 1.4, 1])
        with col_l2:
            st.markdown("## 🔐 Connexion à votre espace")
            with st.form("login_form"):
                u_in = st.text_input("Identifiant", placeholder="ex: admin ou moderateur")
                p_in = st.text_input("Mot de passe", type="password")
                if st.form_submit_button("Se connecter", type="primary", use_container_width=True):
                    user_obj = auth_manager.authenticate_user(u_in, p_in)
                    if user_obj:
                        st.session_state["auth_user"] = user_obj
                        _create_persistent_session(user_obj)
                        db_security.log_security_event(str(user_obj.get("username", "user")), "LOGIN_SUCCESS", f"Role={user_obj.get('role')}")
                        st.rerun()
                    else:
                        st.error("Identifiant ou mot de passe incorrect (ou compte suspendu).")
        st.stop()

current_user = st.session_state["auth_user"]
user_role = current_user["role"]
ROLE_BADGES = {"admin": "🛡️ Administrateur", "moderator": "🛠️ Modérateur", "pro": "⭐ Abonné Pro", "free": "👤 Visiteur"}
st.sidebar.success(f"**{current_user['full_name']}**\n\nRôle : {ROLE_BADGES.get(user_role, user_role)}")
if st.sidebar.button("🚪 Déconnexion", use_container_width=True):
    _clear_persistent_session()
    st.session_state["auth_user"] = None
    st.rerun()
st.sidebar.markdown("---")
if user_role != "admin":
    with st.sidebar.expander("🔐 Changer mon mot de passe"):
        old_p = st.text_input("Mot de passe actuel", type="password", key="self_old_p")
        new_p = st.text_input("Nouveau mot de passe", type="password", key="self_new_p")
        if st.button("Valider le changement", key="btn_self_pwd", use_container_width=True):
            ok_auth, _ = auth_manager.authenticate_user(current_user["username"], old_p)
            if not ok_auth:
                st.error("Mot de passe actuel incorrect.")
            else:
                ok_c, msg_c = auth_manager.change_user_password(int(current_user["id"]), new_p)
                if ok_c:
                    st.success(msg_c)
                else:
                    st.error(msg_c)

with st.sidebar:
    st.markdown("### 🧭 Navigation")
    import importlib as _imp_m, messaging as _msg_mod
    _imp_m.reload(_msg_mod)
    _unread_msg = _msg_mod.get_unread_count(int(current_user["id"]), user_role)
    _msg_label = f"\U0001f4e9 Messagerie ({_unread_msg})" if _unread_msg > 0 else "\U0001f4e9 Messagerie"
    pages_map = {
        "🏠 Accueil & Vue d'ensemble": "Accueil",
        "📈 Marché & risque": "Marché & risque",
        "🏛️ Statistiques Sectorielles": "Statistiques Sectorielles",
        "📰 Point de Presse & Actualité": "Point de Presse & Actualité",
        "🔔 Alertes & Exports PDF/Excel": "Alertes & Exports PDF/Excel",
        "🤖 Agent IA Financier": "Agent IA Financier",
        "🎓 Académie Finance CFA": "Académie Finance CFA",
        "🕯️ Analyse technique": "Analyse technique",
        "⚖️ Comparaison": "Comparaison",
        "📑 Analyse fondamentale": "Analyse fondamentale",
        "🔍 Screening": "Screening",
        "💼 Portefeuille": "Portefeuille",
    "\U0001f3ae Compte Virtuel (CTO / CEA)": "Compte Virtuel",
    _msg_label: "Messagerie",
        "🤖 IA Analytique & Prévisionnelle": "IA Prévisionnelle",
        "💳 Abonnement & Paiement": "Abonnement", "⚙️ Administration des données": "Import des données", "👥 Gestion Équipe & Accès": "Gestion Utilisateurs"
    }
    _ROLE_ALLOWED = {
        'admin': None,
        'moderator': ['Accueil', 'Marché & risque', 'Statistiques Sectorielles', 'Point de Presse & Actualité', 'Alertes & Exports PDF/Excel', 'Agent IA Financier', 'Alertes & Exports PDF/Excel', 'Agent IA Financier', 'Académie Finance CFA', 'Analyse technique', 'Comparaison', 'Analyse fondamentale', 'Screening', 'Portefeuille', 'IA Prévisionnelle', 'Import des données', 'Compte Virtuel', 'Messagerie', 'Abonnement'],
        'pro': ['Accueil', 'Marché & risque', 'Statistiques Sectorielles', 'Point de Presse & Actualité', 'Alertes & Exports PDF/Excel', 'Agent IA Financier', 'Académie Finance CFA', 'Analyse technique', 'Comparaison', 'Analyse fondamentale', 'Screening', 'Portefeuille', 'IA Prévisionnelle', 'Compte Virtuel', 'Messagerie', 'Abonnement'],
        'free': ['Accueil', 'Marché & risque', 'Statistiques Sectorielles', 'Point de Presse & Actualité', 'Académie Finance CFA', 'Compte Virtuel', 'Messagerie', 'Abonnement']
    }
    _allow = _ROLE_ALLOWED.get(user_role)
    if _allow is not None:
        import importlib as _imp_m, messaging as _msg_mod
        _imp_m.reload(_msg_mod)
        _unread_msg = _msg_mod.get_unread_count(int(current_user["id"]), user_role)
        _msg_label = f"\U0001f4e9 Messagerie ({_unread_msg})" if _unread_msg > 0 else "\U0001f4e9 Messagerie"
        pages_map = {k: v for k, v in pages_map.items() if v in _allow}
    selected_label = st.radio("Choisir un module :", list(pages_map.keys()), label_visibility="collapsed")
    page = pages_map[selected_label]
    st.divider()

@st.cache_data(ttl=30)
def get_cached_tickers():
    base = set(an.load_tickers())
    try:
        import sqlite3 as _sq_tk
        _c_tk = _sq_tk.connect("data/bvmt.db")
        _db_tks = [str(next(iter(r))) for r in _c_tk.execute("SELECT ticker FROM companies WHERE ticker NOT IN ('PX1', 'PX20', 'UNIM')").fetchall()]
        _c_tk.close()
        base.update(_db_tks)
    except Exception:
        pass
    return sorted(base)

tickers = get_cached_tickers()
def style_financial_chart(fig: go.Figure, height: int = 450) -> go.Figure:
    fig.update_layout(
        template="plotly_white",
        height=height,
        hovermode="x unified",
        margin=dict(l=20, r=20, t=50, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        xaxis=dict(
            rangeselector=dict(
                buttons=list([
                    dict(count=1, label="1M", step="month", stepmode="backward"),
                    dict(count=3, label="3M", step="month", stepmode="backward"),
                    dict(count=6, label="6M", step="month", stepmode="backward"),
                    dict(count=1, label="1A", step="year", stepmode="backward"),
                    dict(step="all", label="Tout")
                ]),
                bgcolor="#F1F5F9",
                activecolor="#1E3A8A",
                font=dict(color="#0F172A")
            ),
            type="date"
        )
    )
    return fig


def pick_range(close: pd.Series) -> pd.Series:
    d0, d1 = close.index.min().date(), close.index.max().date()
    if d0 is None or d1 is None or str(d0) == 'NaT' or str(d1) == 'NaT' or d0 >= d1:
        return close
    _dr = st.sidebar.date_input("📅 Période d'analyse", (d0, d1), min_value=d0, max_value=d1); a = _dr[0] if isinstance(_dr, (tuple, list)) and len(_dr) > 0 else d0; b = _dr[1] if isinstance(_dr, (tuple, list)) and len(_dr) > 1 else a
    return close.loc[str(a):str(b)]


def pct(x): return "–" if pd.isna(x) else f"{x:.2%}"


# ---------------------------------------------------------------- Import

st.sidebar.markdown("---")
if user_role in ("admin", "moderator"):
    st.sidebar.markdown("### 🌐 Données de Marché")
    if st.sidebar.button("🔄 Actualiser les données", use_container_width=True, help="Met à jour les indices et les cotations de la base de données."):
        import importlib, market_sync
        importlib.reload(market_sync)
        with st.sidebar.status("Mise à jour en cours...", expanded=True) as status:
            res_sync = market_sync.sync_all_sources(tickers)
            st.session_state["last_sync_info"] = res_sync
            st.cache_data.clear()
            status.update(label=f"✅ {res_sync['updated_count']} valeurs mises à jour", state="complete")

    if "last_sync_info" in st.session_state:
        si = st.session_state["last_sync_info"]
        mac = si.get("macro", {})
        if mac.get("ok"):
            # st.sidebar.success(f"🇹🇳 **TUNINDEX :** {mac['tunindex']} ({mac['tunindex_var']})")
            _m_dict = (locals().get("sync_res") or locals().get("res") or {}).get("macro", {})
            if isinstance(_m_dict, dict) and _m_dict.get("tunindex20"):
                st.sidebar.info(f"TN **TUNINDEX20 : {_m_dict['tunindex20']}** ({_m_dict.get('tunindex20_var', 0)}%)")
        if si.get("updated_count", 0) > 0:
            st.sidebar.caption(f"📈 {si['updated_count']} cotations synchronisées")



st.sidebar.markdown("### 🇹🇳 Indices Phares BVMT")
import market_sync as _ms_idx
import db_manager

@st.cache_data(ttl=900, show_spinner=False)
def get_cached_market_indices():
    try:
        with db_manager.get_db_connection() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT)")
            conn.executemany(
                "INSERT OR IGNORE INTO app_settings (key, value) VALUES (?, ?)",
                [
                    ("last_tunindex", "19933,51"),
                    ("last_tunindex_var", "+0,85"),
                    ("last_tunindex20", "8842,15"),
                    ("last_tunindex20_var", "+0,92"),
                ],
            )
        _s_map = db_manager.get_app_settings()
    except Exception:
        _s_map = {}

    _t1_v = str(_s_map.get("last_tunindex", "19933,51")).replace("%", "")
    _t1_p = str(_s_map.get("last_tunindex_var", "+0,85")).replace("%", "")

    try:
        _t20_v, _t20_p = _ms_idx.fetch_tunindex20_live()
    except Exception:
        _t20_v, _t20_p = None, None

    if _t20_v:
        _v20_s = f"{_t20_v:.2f}".replace(".", ",")
        _p20_s = f"{_t20_p:+.2f}".replace(".", ",")
        try:
            db_manager.save_indices_cache(_v20_s, _p20_s)
        except Exception:
            pass
    else:
        _v20_s = str(_s_map.get("last_tunindex20", "8842,15")).replace("%", "")
        _p20_s = str(_s_map.get("last_tunindex20_var", "+0,92")).replace("%", "")

    return _t1_v, _t1_p, _v20_s, _p20_s

_t1_v, _t1_p, _v20_s, _p20_s = get_cached_market_indices()
st.sidebar.success(f"📈 **TUNINDEX : {_t1_v}** ({_t1_p}%)")
st.sidebar.info(f"📊 **TUNINDEX20 : {_v20_s}** ({_p20_s}%)")



if st.session_state.get("_prev_nav_page") != page:
    st.session_state["_prev_nav_page"] = page
    import streamlit.components.v1 as _stc_nav
    _stc_nav.html(
        f"<script>/* {page} */try{{const d=window.parent.document;const m=d.querySelector('section[data-testid=\"stMain\"]')||d.querySelector('section.main');if(m)m.scrollTo({{top:0,behavior:'instant'}});window.parent.scrollTo(0,0);}}catch(e){{}}</script>",
        height=0,
    )

if page == "Messagerie":
    _msg_mod.render_messaging_page(int(current_user["id"]), str(current_user.get("full_name") or current_user.get("username") or "Utilisateur"), user_role)

elif page == "Compte Virtuel":
    import importlib, virtual_portfolio as vp
    importlib.reload(vp)
    vp.render_virtual_account_page(int(current_user["id"]), tickers)

elif page == "Accueil":
    st.subheader("🏛️ Tableau de bord général – Bourse de Tunis (BVMT)")
    @st.cache_data(ttl=30)
    def get_market_summary(tickers_list):
        if not tickers_list:
            return pd.DataFrame()
        mat = an.load_close_matrix(sorted(tickers_list))
        perf_data = []
        for t in mat.columns:
            c = mat[t].dropna()
            if len(c) >= 2:
                last_p, prev_p, first_p = float(c.iloc[-1]), float(c.iloc[-2]), float(c.iloc[0])
                perf_data.append({
                    "Valeur": t,
                    "Dernier (TND)": round(last_p, 3),
                    "Var. 1J (%)": round(((last_p - prev_p) / prev_p) * 100, 2),
                    "Var. Période (%)": round(((last_p - first_p) / first_p) * 100, 2)
                })
        return pd.DataFrame(perf_data)

    exclure_us = {"NVDA", "KO", "JPM", "AAPL", "MSFT", "GOOGL", "AMZN", "TSLA", "META"}
    bvmt_only = st.toggle("🇹🇳 Afficher uniquement les valeurs cotées à la BVMT (Tunis)", value=True)
    active_tickers = [t for t in tickers if t.upper() not in exclure_us] if bvmt_only else tickers
    df_summary = get_market_summary(active_tickers)
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Valeurs suivies", f"{len([x for x in active_tickers if str(x) != "PX1"])} sociétés", "BVMT Tunis" if bvmt_only else "Base complète")
    if not df_summary.empty:
        top_g = df_summary.sort_values("Var. Période (%)", ascending=False).iloc[0]
        top_l = df_summary.sort_values("Var. Période (%)", ascending=True).iloc[0]
        hausses = len(df_summary[df_summary["Var. 1J (%)"] > 0])
        col2.metric("Top Performance", top_g["Valeur"], f"{top_g['Var. Période (%)']:+.2f}%")
        col3.metric("Plus forte baisse", top_l["Valeur"], f"{top_l['Var. Période (%)']:+.2f}%")
        col4.metric("Dernière séance", f"{hausses} / {len(df_summary)} (75)", "Hausses / Actives")

    st.markdown("---")
    if not df_summary.empty and len(df_summary) >= 5:
        st.markdown("### 📊 Palmarès de la base (Performance sur la période disponible)")
        c_g, c_l = st.columns(2)
        with c_g:
            top5 = df_summary.sort_values("Var. Période (%)", ascending=False).head(5)
            fig_g = go.Figure(go.Bar(x=top5["Var. Période (%)"], y=top5["Valeur"], orientation="h", marker_color="#10B981", text=top5["Var. Période (%)"].apply(lambda x: f"{x:+.2f}%"), textposition="auto"))
            fig_g.update_layout(title="🟢 Top 5 Meilleures Performances", yaxis=dict(autorange="reversed"), height=280, margin=dict(l=10, r=10, t=40, b=10), template="plotly_white")
            st.plotly_chart(fig_g, use_container_width=True, config={"displayModeBar": False})
        with c_l:
            flop5 = df_summary.sort_values("Var. Période (%)", ascending=True).head(5)
            fig_l = go.Figure(go.Bar(x=flop5["Var. Période (%)"], y=flop5["Valeur"], orientation="h", marker_color="#EF4444", text=flop5["Var. Période (%)"].apply(lambda x: f"{x:+.2f}%"), textposition="auto"))
            fig_l.update_layout(title="🔴 Top 5 Plus Fortes Baisses", yaxis=dict(autorange="reversed"), height=280, margin=dict(l=10, r=10, t=40, b=10), template="plotly_white")
            st.plotly_chart(fig_l, use_container_width=True, config={"displayModeBar": False})

    st.markdown("---")
    with st.expander(f"📋 Annuaire & Fiches Boursières des {len(tickers)} valeurs disponibles", expanded=True):
        if tickers:
            if "accueil_fiche_ticker" not in st.session_state:
                st.session_state["accueil_fiche_ticker"] = "BIAT" if "BIAT" in tickers else sorted(tickers)[0]

            clicked_btn = False
            cols = st.columns(6)
            for idx, tk in enumerate(sorted(tickers)):
                if cols[idx % 6].button(f"📈 {tk}", key=f"btn_tk_{tk}", use_container_width=True):
                    st.session_state["accueil_fiche_ticker"] = tk
                    clicked_btn = True

            st.markdown("---")
            st.markdown('<div id="fiche-resultat"></div>', unsafe_allow_html=True)
            st.markdown("#### 🔎 Fiche boursière détaillée de la valeur sélectionnée")
            if clicked_btn:
                import streamlit.components.v1 as components
                components.html(
                    "<script>window.parent.document.getElementById('fiche-resultat').scrollIntoView({behavior: 'smooth', block: 'start'});</script>",
                    height=0
                )
            fiche_ticker = st.selectbox(
                "Cliquez sur un bouton ci-dessus ou choisissez une action dans la liste :",
                options=sorted(tickers),
                key="accueil_fiche_ticker"
            )

            if fiche_ticker:
                conn_f = sqlite3.connect(os.path.join("data", "bvmt.db"))
                df_comp = pd.read_sql_query("SELECT * FROM companies WHERE UPPER(ticker) = ?", conn_f, params=(fiche_ticker.upper(),))
                df_px = pd.read_sql_query("SELECT date, open, high, low, close, volume FROM prices WHERE UPPER(ticker) = ? ORDER BY date", conn_f, params=(fiche_ticker.upper(),))
                df_fin = pd.read_sql_query("SELECT * FROM financials WHERE UPPER(ticker) = ?", conn_f, params=(fiche_ticker.upper(),))
                conn_f.close()

                # En-tête de la fiche société
                nom_soc = df_comp["name"].iloc[0] if (not df_comp.empty and "name" in df_comp.columns and pd.notna(df_comp["name"].iloc[0])) else fiche_ticker
                secteur_soc = df_comp["sector"].iloc[0] if (not df_comp.empty and "sector" in df_comp.columns and pd.notna(df_comp["sector"].iloc[0])) else "Cote officielle BVMT"
                st.info(f"🏢 **{fiche_ticker} — {nom_soc}** | Secteur : **{secteur_soc}**")

                # Indicateurs boursiers clés
                if not df_px.empty:
                    df_px["close"] = pd.to_numeric(df_px["close"], errors="coerce")
                    df_px["high"] = pd.to_numeric(df_px["high"], errors="coerce")
                    df_px["low"] = pd.to_numeric(df_px["low"], errors="coerce")
                    df_px = df_px.dropna(subset=["close"])

                    last_c = float(df_px["close"].iloc[-1])
                    prev_c = float(df_px["close"].iloc[-2]) if len(df_px) >= 2 else last_c
                    var_j = ((last_c - prev_c) / prev_c) * 100 if prev_c > 0 else 0.0
                    plus_haut = float(df_px["high"].max()) if df_px["high"].notna().any() else float(df_px["close"].max())
                    plus_bas = float(df_px["low"].min()) if df_px["low"].notna().any() else float(df_px["close"].min())
                    liq_info = get_liquidity_metrics(fiche_ticker)

                    fc1, fc2, fc3, fc4 = st.columns(4)
                    fc1.metric("Dernier cours", f"{last_c:.3f} TND", f"{var_j:+.2f}% (dernière séance)")
                    fc2.metric("Plus Haut / Plus Bas", f"{plus_haut:.3f} / {plus_bas:.3f}", "Sur la période")
                    fc3.metric("Séances cotées", f"{len(df_px)} séances", f"Jusqu'au {str(df_px['date'].iloc[-1])[:10]}")
                    fc4.metric("Score Liquidité BVMT", f"{liq_info['score']}/100" if liq_info else "N/A", f"{liq_info['taux_presence']}% présence" if liq_info else "")

                    # Mini graphique de cours
                    fig_mini = go.Figure(go.Scatter(
                        x=df_px["date"], y=df_px["close"], mode="lines",
                        line=dict(color="#1E3A8A", width=2.2), fill="tozeroy", fillcolor="rgba(30, 58, 138, 0.08)",
                        name=fiche_ticker
                    ))
                    fig_mini.update_layout(
                        title=f"Évolution du cours de {fiche_ticker} (TND)",
                        height=260, template="plotly_white", margin=dict(l=10, r=10, t=40, b=10),
                        hovermode="x unified"
                    )
                    st.plotly_chart(fig_mini, use_container_width=True, config=dict(displayModeBar=False))

                # Données financières fondamentales liées
                if not df_fin.empty:
                    st.markdown(f"**📑 Derniers états financiers enregistrés pour {fiche_ticker} :**")
                    st.dataframe(df_fin.drop(columns=["id"], errors="ignore").fillna("\u2014"), use_container_width=True, hide_index=True)
                else:
                    st.caption(f"Aucun état financier annuel enregistré pour {fiche_ticker} (importable via '⚙️ Administration des données').")

elif page == "Marché & risque":
    t = st.sidebar.selectbox("Valeur", tickers)
    rf = st.sidebar.number_input("Taux sans risque annuel (%)", 0.0, 30.0, 7.0, 0.25) / 100
    close = pick_range(an.load_prices(t)["close"])
    s = an.risk_summary(close, rf)
    if s:
        cols = st.columns(len(s))
        for c, (k, v) in zip(cols, s.items()):
            c.metric(k, f"{v:.2f}" if k == "Ratio de Sharpe" else pct(v))
    st.plotly_chart(go.Figure(go.Scatter(x=close.index, y=close, name=t)).update_layout(
        title=f"Cours de clôture – {t}", height=380), use_container_width=True)
    dd = an.drawdown(close)
    st.plotly_chart(go.Figure(go.Scatter(x=dd.index, y=dd, fill="tozeroy", name="Drawdown")).update_layout(
        title="Drawdown", yaxis_tickformat=".0%", height=280), use_container_width=True)

    st.subheader("Synthèse de toutes les valeurs")
    rows = {tk: an.risk_summary(an.load_prices(tk)["close"], rf) for tk in tickers}
    _df_syn = pd.DataFrame(rows).T
    for _col in ['Rendement total', 'Rendement annualis\u00e9', 'Volatilit\u00e9 annualis\u00e9e', 'Drawdown max']:
        if _col in _df_syn.columns:
            _df_syn[_col] = _df_syn[_col].apply(lambda v: f'{v:.2%}' if isinstance(v, (int, float)) and pd.notna(v) else '\u2014')
    if 'Ratio de Sharpe' in _df_syn.columns:
        _df_syn['Ratio de Sharpe'] = _df_syn['Ratio de Sharpe'].apply(lambda v: f'{v:.2f}' if isinstance(v, (int, float)) and pd.notna(v) else '\u2014')
    st.dataframe(_df_syn.fillna('\u2014'), use_container_width=True)

# ---------------------------------------------------------------- Technique

    # ---------- Indicateurs proprietaires BVMT & OPCVM ----------
    st.divider()
    st.subheader("Indice de Peur & Avidite BVMT")
    from db import get_conn as _get_conn
    _conn = _get_conn()
    _all_prices = pd.read_sql("SELECT * FROM prices", _conn)
    _all_comp = pd.read_sql("SELECT * FROM companies", _conn)
    _opcvm_df = pd.read_sql("SELECT name AS Fonds, manager AS Gestionnaire, CASE WHEN risk IS NULL OR TRIM(CAST(risk AS TEXT)) IN ('', 'nan', 'NaN', 'None') THEN '\u2014' ELSE TRIM(CAST(risk AS TEXT)) END AS Risque, perf_1y AS 'Perf 1 an %', perf_3y AS 'Perf 3 ans %', MAX(date) AS Date FROM opcvm GROUP BY name ORDER BY perf_1y DESC", _conn)
    _conn.close()

    fg = an.bvmt_fear_greed_index(_all_prices)
    col_g, col_d = st.columns((1.2, 1))
    with col_g:
        fig_fg = go.Figure(go.Indicator(
            mode="gauge+number",
            value=fg.get("score", 50),
            title={"text": f"Sentiment BVMT : {fg.get('label', 'Neutre')} ({fg.get('date', '')})"},
            gauge={
                "axis": {"range": list((0, 100))},
                "bar": {"color": "#1f77b4"},
                "steps": list((
                    {"range": list((0, 25)), "color": "#ff4b4b"},
                    {"range": list((25, 45)), "color": "#ffa421"},
                    {"range": list((45, 55)), "color": "#e0e0e0"},
                    {"range": list((55, 75)), "color": "#7dd87d"},
                    {"range": list((75, 100)), "color": "#00b050"}
                )),
            }
        ))
        fig_fg.update_layout(height=280, margin=dict(l=20, r=20, t=50, b=10))
        st.plotly_chart(fig_fg, use_container_width=True)

    with col_d:
        st.markdown("**Composantes de l'indice (0 a 100)**")
        for k, v in fg.get("details", {}).items():
            st.progress(int(min(100, max(0, v))), text=f"{k} : {v}/100")

    st.divider()
    st.subheader("Radar d'anomalies & Activite inhabituelle (5 dernieres seances)")
    if user_role in ("pro", "moderator", "admin"):
        anom_df = an.detect_market_anomalies(_all_prices, _all_comp)
        if not anom_df.empty:
            opts = list(("Eleve", "Modere", "A surveiller"))
            niveaux = st.multiselect("Filtrer par niveau d'alerte :", options=opts, default=opts)
            filtered_anom = anom_df.loc[anom_df.Niveau.isin(niveaux)] if niveaux else anom_df
            st.dataframe(filtered_anom, use_container_width=True, hide_index=True)
        else:
            st.info("Aucune anomalie majeure detectee sur les 5 dernieres seances.")
    else:
        st.info("\U0001f512 **Fonctionnalit\u00e9 r\u00e9serv\u00e9e aux abonn\u00e9s Pro.** Passez \u00e0 l'offre Pro dans l'onglet **Abonnement & Paiement** pour d\u00e9bloquer le Radar d'anomalies et le R\u00e9capitulatif quotidien.")

    st.divider()
    st.subheader("Palmares des OPCVM Tunisiens (SICAV / FCP)")
    if not _opcvm_df.empty:
        st.dataframe(_opcvm_df, use_container_width=True, hide_index=True)
    else:
        st.info("Aucune donnee OPCVM disponible.")

    st.markdown("---")
    st.subheader("💧 Analyse de Liquidité BVMT (Carnet & Présence en séance)")
    liq = get_liquidity_metrics(t)
    if liq:
        st.info(f"**Diagnostic de liquidité ({t}) :** {liq['statut']} — **Score : {liq['score']}/100**")
        lc1, lc2, lc3, lc4 = st.columns(4)
        lc1.metric("Score Liquidité", f"{liq['score']} / 100", "Indice BVMT")
        lc2.metric("Taux de présence", f"{liq['taux_presence']}%", f"{liq['seances_actives']}/{liq['total_seances']} séances")
        lc3.metric("Volume moyen / jour", f"{liq['vol_moy_titres']:,.0f}", "Titres échangés")
        lc4.metric("Capitaux moyens / jour", f"{liq['cap_moy_tnd']:,.0f} TND", "Liquidité quotidienne")

        st.markdown('---')
        st.caption('🎯 **Indicateurs d’Exécution & Seuil Net de Frais (BVMT)**')
        _sc1, _sc2, _sc3 = st.columns(3)
        _pos_tnd = _sc1.number_input('Taille de la ligne (TND)', min_value=500.0, max_value=500000.0, value=4000.0, step=500.0, key=f'pos_{t}')
        _comm_pct = _sc2.number_input('Commission courtier (%)', min_value=0.0, max_value=3.0, value=0.60, step=0.05, format='%.2f', key=f'comm_{t}')
        _obj_pct = _sc3.number_input('Objectif gain net (%)', min_value=1.0, max_value=50.0, value=7.0, step=0.5, format='%.1f', key=f'obj_{t}')
        _cap_j = float(liq.get('cap_moy_tnd') or 0.0)
        _jours_sortie = (_pos_tnd / (0.20 * _cap_j)) if _cap_j > 0 else 999.0
        _px_ref = float(an.load_prices(t)['close'].dropna().iloc[-1]) if not an.load_prices(t).empty else 0.0
        _c = _comm_pct / 100.0
        _be_ratio = ((1.0 + _c) / max(1.0 - _c, 0.01) - 1.0) * 100.0
        _px_be = _px_ref * (1.0 + _c) / max(1.0 - _c, 0.01)
        _px_net_obj = _px_ref * (1.0 + _obj_pct / 100.0) * (1.0 + _c) / max(1.0 - _c, 0.01)
        _em1, _em2, _em3 = st.columns(3)
        _em1.metric('Délai de sortie (20% vol.)', f'{_jours_sortie:.1f} séances' if _jours_sortie < 100 else 'Illiquide', 'Liquide (≤1j)' if _jours_sortie <= 1.0 else ('Modéré' if _jours_sortie <= 5.0 else 'Risque blocage'))
        _em2.metric('Cours Break-Even (0% net)', f'{_px_be:.3f} TND', f'+{_be_ratio:.2f}% frais A/R')
        _em3.metric(f'Cible Prise de Profit (+{_obj_pct:.1f}% net)', f'{_px_net_obj:.3f} TND', f'+{((_px_net_obj/_px_ref - 1)*100 if _px_ref>0 else 0):.2f}% brut')

elif page == "Statistiques Sectorielles":
    import importlib, sector_analytics
    importlib.reload(sector_analytics)
    sector_analytics.render_sector_analytics_page("data/bvmt.db")

elif page == "Point de Presse & Actualité":
    import importlib, press_and_news
    importlib.reload(press_and_news)
    press_and_news.render_press_and_news_page("data/bvmt.db", is_admin=(user_role == "admin"))

elif page == "Alertes & Exports PDF/Excel":
    import importlib, alerts_and_exports; importlib.reload(alerts_and_exports)
    alerts_and_exports.render_alerts_and_exports_page("data/bvmt.db", username=st.session_state.get("username", "invité"))

elif page == "Agent IA Financier":
    import importlib, ai_financial_agent; importlib.reload(ai_financial_agent)
    ai_financial_agent.render_ai_agent_page("data/bvmt.db")

elif page == "Académie Finance CFA":
    import cfa_academy
    import importlib; importlib.reload(cfa_academy); cfa_academy.render_cfa_academy_page(username=st.session_state.get('username', 'etudiant'))

elif page == "Analyse technique":
    t = st.sidebar.selectbox("Valeur", tickers)
    df = an.load_prices(t)
    close = pick_range(df["close"])
    df = df.loc[close.index]
    full = an.load_prices(t)["close"]  # indicateurs calculés sur tout l'historique
    bb, m, r = an.bollinger(full).loc[close.index], an.macd(full).loc[close.index], an.rsi(full).loc[close.index]

    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, row_heights=[0.55, 0.2, 0.25], vertical_spacing=0.03)
    if df[["open", "high", "low"]].notna().all().all():
        fig.add_trace(go.Candlestick(x=df.index, open=df.open, high=df.high, low=df.low, close=df.close,
                                     name=t), row=1, col=1)
    else:
        fig.add_trace(go.Scatter(x=close.index, y=close, name="Clôture"), row=1, col=1)
    for n in (20, 50):
        fig.add_trace(go.Scatter(x=close.index, y=an.sma(full, n).loc[close.index], name=f"SMA{n}",
                                 line=dict(width=1)), row=1, col=1)
    fig.add_trace(go.Scatter(x=bb.index, y=bb.upper, name="Boll. haut", line=dict(width=1, dash="dot")), row=1, col=1)
    fig.add_trace(go.Scatter(x=bb.index, y=bb.lower, name="Boll. bas", line=dict(width=1, dash="dot")), row=1, col=1)
    fig.add_trace(go.Scatter(x=r.index, y=r, name="RSI(14)"), row=2, col=1)
    fig.add_hline(y=70, line_dash="dash", row=2, col=1)
    fig.add_hline(y=30, line_dash="dash", row=2, col=1)
    fig.add_trace(go.Bar(x=m.index, y=m["hist"], name="Histogramme"), row=3, col=1)
    fig.add_trace(go.Scatter(x=m.index, y=m["macd"], name="MACD"), row=3, col=1)
    fig.add_trace(go.Scatter(x=m.index, y=m["signal"], name="Signal"), row=3, col=1)
    fig.update_layout(height=780, xaxis_rangeslider_visible=False, title=f"{t} – analyse technique")
    _full_df = an.load_prices(t)
    _w52 = _full_df['close'].dropna().tail(252)
    _cur_px = float(_w52.iloc[-1]) if not _w52.empty else 0.0
    _hi52 = float(_w52.max()) if not _w52.empty else _cur_px
    _lo52 = float(_w52.min()) if not _w52.empty else _cur_px
    _dist_hi = ((_cur_px / _hi52) - 1.0) * 100.0 if _hi52 > 0 else 0.0
    _pos_52 = ((_cur_px - _lo52) / max(_hi52 - _lo52, 1e-6)) * 100.0
    _tr_df = _full_df.tail(60).copy()
    if {'high', 'low', 'close'}.issubset(_tr_df.columns) and _tr_df[['high', 'low', 'close']].notna().any().any():
        _prev_c = _tr_df['close'].shift(1)
        _tr = pd.concat([(_tr_df['high'] - _tr_df['low']).abs(), (_tr_df['high'] - _prev_c).abs(), (_tr_df['low'] - _prev_c).abs()], axis=1).max(axis=1)
        _atr14 = float(_tr.rolling(14, min_periods=1).mean().iloc[-1])
    else:
        _atr14 = float(_w52.diff().abs().tail(14).mean() or 0.0)
    _sl_atr = max(_cur_px - 2.0 * _atr14, 0.0)
    _sl_pct = ((_sl_atr / _cur_px) - 1.0) * 100.0 if _cur_px > 0 else 0.0
    if _sl_atr > 0:
        fig.add_hline(y=_sl_atr, line_dash='dash', line_color='#EF4444', annotation_text=f'Stop ATR ({_sl_atr:.3f})', annotation_position='top left', row=1, col=1)
    _tm1, _tm2, _tm3, _tm4 = st.columns(4)
    _tm1.metric('Cours actuel', f'{_cur_px:.3f} TND', f'Bas 52s : {_lo52:.3f}')
    _tm2.metric('Plus Haut 52 sem.', f'{_hi52:.3f} TND', f'{_dist_hi:.2f}% vs sommet')
    _tm3.metric('Couloir 52 semaines', f'{_pos_52:.0f}%', 'Zone haute' if _pos_52 >= 75 else ('Zone basse' if _pos_52 <= 25 else 'Zone médiane'))
    _tm4.metric('Stop-Loss ATR(14)', f'{_sl_atr:.3f} TND', f'{_sl_pct:.2f}% (ATR={_atr14:.3f})')
    st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------- Comparaison
elif page == "Comparaison":
    _cmp_tks = [t for t in tickers if not an.load_prices(t).empty]
    _cmp_def = [t for t in ['BIAT', 'AB', 'SFBT', 'DH'] if t in _cmp_tks] or _cmp_tks[:4]
    sel = st.sidebar.multiselect("Valeurs", _cmp_tks, default=_cmp_def)
    if len(sel) < 2:
        st.info("Sélectionnez au moins deux valeurs.")
        st.stop()
    px = an.load_close_matrix(sel).dropna(how="all")
    px = pick_range(px.dropna(how="all"))  # période commune
    if px is None or px.empty:
        st.info("Donn\u00e9es historiques insuffisantes pour comparer ces valeurs sur une p\u00e9riode commune.")
    else:
        base100 = px / px.iloc[0] * 100
        st.plotly_chart(go.Figure([go.Scatter(x=base100.index, y=base100[c], name=c) for c in base100]).update_layout(
            title="Performance relative (base 100)", height=420), use_container_width=True)
        corr = px.pct_change().dropna().corr()
        st.plotly_chart(go.Figure(go.Heatmap(z=corr.values, x=corr.columns, y=corr.index, zmin=-1, zmax=1,
                                             colorscale="RdBu", text=corr.round(2).values, texttemplate="%{text}"))
                        .update_layout(title="Corrélation des rendements quotidiens", height=450), use_container_width=True)

# ---------------------------------------------------------------- Fondamental
elif page == "Analyse fondamentale":
    fin = an.load_financials()
    if fin.empty:
        st.warning("Aucun état financier. Importez-les d'abord.")
        st.stop()
    last = {tk: float(_dfp["close"].iloc[-1]) for tk in tickers for _dfp in [an.load_prices(tk)] if not _dfp.empty and "close" in _dfp.columns}
    ratios = an.fundamental_ratios(fin, last)
    latest = ratios.sort_values("year").groupby("ticker").tail(1).set_index("ticker")
    show = ["year", "EPS", "PER", "PBR", "Rendement div. %", "ROE %", "ROA %", "Marge nette %",
            "Dette/Fonds propres", "Croissance CA %", "Croissance RN %"]
    st.subheader("📊 Derniers ratios fondamentaux par valeur")
    st.caption("PER, PBR et rendement calculés sur la base du dernier cours enregistré.")
    _df_disp = latest[show].round(2).astype(object).where(latest[show].notna(), "—")
    st.dataframe(_df_disp, use_container_width=True)

    t = st.sidebar.selectbox("Valeur", sorted(ratios.ticker.unique()))
    d = ratios[ratios.ticker == t].set_index("year")

    if user_role in ("admin", "moderator"):
        with st.expander(f"✏️ Compléter / Modifier les données du bilan ({t})", expanded=False):
            _yrs_avail = sorted(list(set(d.index.tolist() + [2023, 2024, 2025])), reverse=True)
            _b_col1, _b_col2, _b_col3, _b_col4, _b_col5 = st.columns([1, 1.5, 1.5, 1.5, 1.5])
            _sel_yr = _b_col1.selectbox("Exercice", _yrs_avail, key=f"yr_{t}")
            _cur_row = fin[(fin["ticker"].str.upper() == t.upper()) & (fin["year"] == _sel_yr)]
            _def_eq = float(_cur_row["equity"].iloc[0]) if (not _cur_row.empty and _cur_row["equity"].notna().iloc[0]) else 0.0
            _def_as = float(_cur_row["total_assets"].iloc[0]) if (not _cur_row.empty and _cur_row["total_assets"].notna().iloc[0]) else 0.0
            _def_dt = float(_cur_row["total_debt"].iloc[0]) if (not _cur_row.empty and _cur_row["total_debt"].notna().iloc[0]) else 0.0
            _def_sh = float(_cur_row["shares"].iloc[0]) if (not _cur_row.empty and "shares" in _cur_row.columns and _cur_row["shares"].notna().iloc[0]) else 0.0

            _in_eq = _b_col2.number_input("Capitaux propres (TND)", min_value=0.0, value=_def_eq, step=100000.0, format="%.0f", key=f"eq_{t}_{_sel_yr}")
            _in_as = _b_col3.number_input("Total Actif (TND)", min_value=0.0, value=_def_as, step=100000.0, format="%.0f", key=f"as_{t}_{_sel_yr}")
            _in_dt = _b_col4.number_input("Dette totale (TND)", min_value=0.0, value=_def_dt, step=100000.0, format="%.0f", key=f"dt_{t}_{_sel_yr}")
            _in_sh = _b_col5.number_input("Nombre d'actions", min_value=0.0, value=_def_sh, step=10000.0, format="%.0f", key=f"sh_{t}_{_sel_yr}")

            if st.button("💾 Enregistrer le bilan", key=f"save_bilan_{t}_{_sel_yr}"):
                with db_manager.get_db_connection() as _cb:
                    _exists = _cb.execute("SELECT 1 FROM financials WHERE UPPER(ticker) = ? AND year = ?", (t.upper(), int(_sel_yr))).fetchone()
                    _eq_v = _in_eq if _in_eq > 0 else None
                    _as_v = _in_as if _in_as > 0 else None
                    _dt_v = _in_dt if _in_dt >= 0 else None
                    _sh_v = _in_sh if _in_sh > 0 else None
                    if _exists:
                        _cb.execute("UPDATE financials SET equity = ?, total_assets = ?, total_debt = ?, shares = COALESCE(?, shares) WHERE UPPER(ticker) = ? AND year = ?", (_eq_v, _as_v, _dt_v, _sh_v, t.upper(), int(_sel_yr)))
                    else:
                        _cb.execute("INSERT INTO financials (ticker, year, equity, total_assets, total_debt, shares) VALUES (?, ?, ?, ?, ?, ?)", (t.upper(), int(_sel_yr), _eq_v, _as_v, _dt_v, _sh_v))
                st.cache_data.clear()
                st.success(f"Bilan {_sel_yr} de {t} enregistré ! Les ratios ont été recalculés.")
                st.rerun()
    c1, c2 = st.columns(2)
    c1.plotly_chart(go.Figure([go.Bar(x=d.index, y=d.revenue, name="CA"),
                               go.Bar(x=d.index, y=d.net_income, name="Résultat net")])
                    .update_layout(barmode="group", title=f"{t} – CA et résultat net", height=350),
                    use_container_width=True)
    c2.plotly_chart(go.Figure([go.Scatter(x=d.index, y=d["ROE %"], name="ROE %"),
                               go.Scatter(x=d.index, y=d["Marge nette %"], name="Marge nette %")])
                    .update_layout(title=f"{t} – rentabilité", height=350), use_container_width=True)

# ---------------------------------------------------------------- Screening

elif page == "Screening":
    import importlib; importlib.reload(sc)
    uni = sc.build_universe()
    st.caption("Cochez les critères à appliquer. Une valeur dont l'indicateur est manquant est exclue du résultat.")
    active, cols = [], st.columns(3)
    for i, (col, op, default, label) in enumerate(sc.CRITERIA):
        with cols[i % 3]:
            on = st.checkbox(label, key=f"on_{col}")
            val = st.number_input(label, value=default, key=f"v_{col}", label_visibility="collapsed")
            if on:
                active.append((col, op, val))
    res = sc.apply_filters(uni, active)
    sort_col = st.selectbox("Trier par", [c for c in uni.columns if c != "Exercice"], index=0)
    asc = st.checkbox("Ordre croissant", value=True)
    try:
        import sqlite3 as _sq_sc
        _csc = _sq_sc.connect("data/bvmt.db")
        _sec_map = dict(_csc.execute("SELECT ticker, COALESCE(NULLIF(TRIM(sector), ''), 'Autre') FROM companies").fetchall())
        _csc.close()
        if not res.empty:
            _tk_col = "Valeur" if "Valeur" in res.columns else ("ticker" if "ticker" in res.columns else None)
            if _tk_col:
                res["Secteur"] = res[_tk_col].map(_sec_map).fillna("Autre")
                _sectors = ["Tous les secteurs"] + sorted(res["Secteur"].unique().tolist())
                _sel_sec = st.selectbox("Filtrer par secteur d'activit\u00e9", _sectors, key="scr_sec_filter")
                if _sel_sec != "Tous les secteurs":
                    res = res[res["Secteur"] == _sel_sec]
    except Exception:
        pass

    st.subheader(f"{len(res)} valeur(s) filtr\u00e9e(s) sur {len(uni)} sociétés cot\u00e9es")
    _res_sorted = res.sort_values(sort_col, ascending=asc).round(2) if not res.empty else res
    st.dataframe(_res_sorted.fillna("\u2014"), use_container_width=True)
    if not _res_sorted.empty:
        st.download_button(
            "\U0001f4e5 Exporter les r\u00e9sultats du Screening (CSV)",
            data=_res_sorted.to_csv(index=False).encode("utf-8-sig"),
            file_name="bvmt_screening_export.csv",
            mime="text/csv",
            key="scr_dl_csv",
        )

# ---------------------------------------------------------------- Portefeuille
elif page == "Portefeuille":
    tx = pf.load_transactions()
    tab_pos, tab_perf, tab_tx, tab_ucits = st.tabs(["Positions & allocation", "Performance", "Transactions", "⚖️ Optimiseur UCITS & Markowitz"])
    with tab_ucits:
        import importlib, ucits_markowitz_optimizer; importlib.reload(ucits_markowitz_optimizer); ucits_markowitz_optimizer.render_ucits_markowitz_tab("data/bvmt.db", locals().get("df_pos"))

    with tab_tx:
        st.subheader("Ajouter une transaction")
        with st.form("tx_form", clear_on_submit=True):
            c = st.columns(6)
            d = c[0].date_input("Date")
            tk = c[1].selectbox("Valeur", tickers)
            side = c[2].selectbox("Sens", ["ACHAT", "VENTE"])
            q = c[3].number_input("Quantité", min_value=0.0, step=1.0)
            px = c[4].number_input("Prix", min_value=0.0, step=0.001, format="%.3f")
            fees = next(reversed(c)).number_input("Frais (auto 0,6%)", min_value=0.0, step=0.001, format="%.3f")
            if st.form_submit_button("Enregistrer"):
                if q <= 0 or px <= 0:
                    st.error("Quantité et prix doivent être positifs.")
                elif side == "VENTE" and q > pf.holding_qty(tx, tk):
                    st.error(f"Vente supérieure à la quantité détenue ({pf.holding_qty(tx, tk):g}).")
                else:
                    final_fees = round(q * px * 0.006, 3) if fees == 0.0 else fees
                    pf.add_transaction(d, tk, side, q, px, final_fees)
                    st.rerun()
        f = st.file_uploader("Ou importer un fichier (date, valeur, sens, quantité, prix, frais)",
                             type=["csv", "xlsx", "xls"], key="tx_file")
        if f and st.button("Importer les transactions"):
            try:
                st.success(f"{imp.import_transactions(f)} transactions importées.")
                st.rerun()
            except Exception as e:
                st.error(e)
        st.dataframe(tx, use_container_width=True)
        if not tx.empty:
            rid = st.selectbox("Supprimer la transaction n°", tx["id"])
            if st.button("Supprimer"):
                pf.delete_transaction(rid)
                st.rerun()

    if tx.empty:
        with tab_pos:
            st.info("Aucune transaction. Ajoutez-en dans l'onglet « Transactions ».")

        st.markdown("---")
        with st.expander("Simulateur d'ordre d'Achat / Vente avant execution (Frais 0,6 % & Cible +7 %)", expanded=True):
            _sc1, _sc2, _sc3, _sc4 = st.columns([1.2, 1, 1.2, 1.2])
            _sim_tk = _sc1.selectbox("Titre BVMT", sorted(tickers), key="sim_ord_tk")
            _sim_side = _sc2.radio("Sens de l'ordre", ["ACHAT", "VENTE"], horizontal=True, key="sim_ord_side")

            _cur_row = pos_strat[pos_strat["Valeur"] == _sim_tk] if not pos_strat.empty else None
            _cur_qty = float(_cur_row["Quantit?"].iloc[0]) if (_cur_row is not None and not _cur_row.empty) else 0.0
            _cur_pru = float(_cur_row["PRU"].iloc[0]) if (_cur_row is not None and not _cur_row.empty and pd.notna(_cur_row["PRU"].iloc[0])) else 0.0
            _def_px = float(_cur_row["Dernier cours"].iloc[0]) if (_cur_row is not None and not _cur_row.empty and pd.notna(_cur_row["Dernier cours"].iloc[0]) and _cur_row["Dernier cours"].iloc[0] > 0) else 10.0

            _sim_px = _sc3.number_input("Cours limite envisage (DT)", min_value=0.001, value=round(_def_px, 3), step=0.010, format="%.3f", key="sim_ord_px")
            _def_qty = float(max(1, round(1000.0 / _sim_px))) if _sim_side == "ACHAT" else max(1.0, _cur_qty)
            _sim_qty = _sc4.number_input("Quantite d'actions", min_value=1.0, value=_def_qty, step=1.0, format="%.0f", key="sim_ord_qty")

            _brut = _sim_qty * _sim_px
            _frais = round(_brut * 0.006, 3)

            if _sim_side == "ACHAT":
                _total_debit = _brut + _frais
                _new_qty = _cur_qty + _sim_qty
                _new_cost = (_cur_qty * _cur_pru) + _total_debit
                _new_pru = _new_cost / _new_qty if _new_qty > 0 else 0.0
                _target_sell_px = (_new_pru * 1.07) / 0.994

                _m1, _m2, _m3, _m4 = st.columns(4)
                _m1.metric("Montant brut (DT)", f"{_brut:,.2f}")
                _m2.metric("Frais courtage 0,6 %", f"{_frais:,.3f} DT")
                _m3.metric("Nouveau PRU net", f"{_new_pru:,.3f} DT", f"Actuel : {_cur_pru:,.3f}" if _cur_qty > 0 else "Nouvelle ligne")
                _m4.metric("Objectif vente (+7 % net)", f"{_target_sell_px:,.3f} DT", f"+{((_target_sell_px/_sim_px)-1)*100:.2f} % vs cours")

                _warns = []
                if _total_debit > 1050:
                    _warns.append(f"Montant engage ({_total_debit:,.0f} DT) superieur a votre ordre type de 1 000 DT.")
                if _new_cost > 4500:
                    _warns.append(f"La ligne {_sim_tk} atteindra {_new_cost:,.0f} DT (plafond conseille : 4 500 DT).")
                if (val_tot + _total_debit) > 50000:
                    _warns.append(f"Le portefeuille total depassera le budget de 50 000 DT ({val_tot + _total_debit:,.0f} DT).")
                for _w in _warns:
                    st.warning(_w)
                if not _warns:
                    st.success(f"Ordre conforme a vos regles (Cout total : {_total_debit:,.2f} DT | Ligne totale : {_new_cost:,.0f} DT).")
            else:
                _net_credit = _brut - _frais
                _cout_cede = _sim_qty * _cur_pru
                _pnl_net = _net_credit - _cout_cede if _cur_qty > 0 else 0.0
                _pnl_pct = (_pnl_net / _cout_cede) * 100 if _cout_cede > 0 else 0.0

                _m1, _m2, _m3, _m4 = st.columns(4)
                _m1.metric("Frais de vente (0,6 %)", f"{_frais:,.3f} DT")
                _m2.metric("Liquidite nette recuperee", f"{_net_credit:,.2f} DT")
                _m3.metric("Gain / Perte net(te)", f"{_pnl_net:+,.2f} DT", f"{_pnl_pct:+.2f} %")
                _m4.metric("Capacite reinvestissement", f"{int(_net_credit // 1000)} ordre(s) de 1 000 DT", f"Reliquat : {_net_credit % 1000:,.0f} DT")

                if _cur_qty <= 0:
                    st.info("Vous ne detenez actuellement aucune action de ce titre en portefeuille.")
                elif _sim_qty > _cur_qty:
                    st.error(f"Quantite superieure a votre position detenue ({_cur_qty:.0f} actions).")
                elif _pnl_pct >= 7.0:
                    st.success(f"Objectif atteint ({_pnl_pct:+.2f} % net >= +7 %) : prise de benefices optimale !")
                else:
                    st.warning(f"Rendement net actuel de {_pnl_pct:+.2f} % (inferieur a votre seuil de +7 % net).")

        with tab_perf:
            st.info("Aucune transaction.")
    else:
        last = {t: float(df_p["close"].iloc[-1]) for t in tickers for df_p in [an.load_prices(t)] if not df_p.empty and "close" in df_p.columns}
        pos = pf.positions(tx, last)
        with tab_pos:
            held = pos.loc[pos["Quantité"] > 0].copy()
            pos_strat = pos.copy()
            pos_strat["Cible +7% net"] = np.where(pos_strat["Quantité"] > 0, pos_strat["PRU"] * 1.07 / 0.994, np.nan)
            pos_strat["Gain net %"] = np.where(pos_strat["Quantité"] > 0, ((pos_strat["Dernier cours"] * 0.994) - pos_strat["PRU"]) / pos_strat["PRU"], np.nan)
            def _sig(r):
                if r["Quantité"] <= 0: return "Cloturee"
                g = r["Gain net %"]
                tags = list()
                if pd.notna(g) and g >= 0.07: tags.append("OBJECTIF +7% ATTEINT (Vendre)")
                elif pd.notna(g): tags.append(f"En cours ({g*100:+.1f}% net)")
                if r["Valeur de marché"] > 4500: tags.append("Ligne > 4 500 DT")
                return " | ".join(tags)
            pos_strat["Signal Strategie"] = pos_strat.apply(_sig, axis=1)
            m = st.columns(5)
            val_tot = held["Valeur de marché"].sum()
            m.__getitem__(0).metric("Valeur de marche (DT)", f"{val_tot:,.0f}")
            m.__getitem__(1).metric("Cout de revient (DT)", f"{held['Coût de revient'].sum():,.0f}")
            m.__getitem__(2).metric("+/- value latente (DT)", f"{held['+/- value latente'].sum():,.0f}")
            m.__getitem__(3).metric("+/- value realisee (DT)", f"{pos['+/- value réalisée'].sum():,.0f}")
            m.__getitem__(4).metric("Budget 50k restant (DT)", f"{max(0.0, 50000.0 - val_tot):,.0f}")
            to_sell = pos_strat.loc[(pos_strat["Quantité"] > 0) & (pos_strat["Gain net %"] >= 0.07)]
            if not to_sell.empty:
                cash_freed = (to_sell["Valeur de marché"] * 0.994).sum()
                st.success(f"{len(to_sell)} ligne(s) ont atteint +7% net : {', '.join(to_sell['Valeur'])}. Vente = {cash_freed:,.0f} DT nets ({int(cash_freed//1000)} ordres de 1 000 DT).")
            _num_cols = ["Dernier cours", "Valeur de march\u00e9", "+/- value latente", "+/- value latente %", "Gain net %", "Poids"]
            _disp_pos = pos_strat.copy()
            for _c in _num_cols:
                if _c in _disp_pos.columns:
                    _disp_pos[_c] = pd.to_numeric(_disp_pos[_c], errors="coerce")
            st.dataframe(_disp_pos.fillna("\u2014").style.format({"Quantit\u00e9": lambda v: f"{v:,.0f}" if isinstance(v, (int, float)) and pd.notna(v) else "\u2014", "PRU": lambda v: f"{v:,.3f}" if isinstance(v, (int, float)) and pd.notna(v) else "\u2014", "Cible +7% net": lambda v: f"{v:,.3f}" if isinstance(v, (int, float)) and pd.notna(v) else "\u2014", "Co\u00fbt de revient": lambda v: f"{v:,.0f}" if isinstance(v, (int, float)) and pd.notna(v) else "\u2014", "Dernier cours": lambda v: f"{v:,.3f}" if isinstance(v, (int, float)) and pd.notna(v) else "\u2014", "Valeur de march\u00e9": lambda v: f"{v:,.0f}" if isinstance(v, (int, float)) and pd.notna(v) else "\u2014", "+/- value latente": lambda v: f"{v:+,.0f}" if isinstance(v, (int, float)) and pd.notna(v) else "\u2014", "+/- value latente %": lambda v: f"{v:+.2%}" if isinstance(v, (int, float)) and pd.notna(v) else "\u2014", "Gain net %": lambda v: f"{v:+.2%}" if isinstance(v, (int, float)) and pd.notna(v) else "\u2014", "+/- value r\u00e9alis\u00e9e": lambda v: f"{v:,.0f}" if isinstance(v, (int, float)) and pd.notna(v) else "\u2014", "Poids": lambda v: f"{v:.1%}" if isinstance(v, (int, float)) and pd.notna(v) else "\u2014"}), use_container_width=True)
            if not held.empty:
                st.plotly_chart(go.Figure(go.Pie(labels=held["Valeur"], values=held["Valeur de marché"], hole=.45))
                                .update_layout(title="Allocation (valeur de marché)", height=380),
                                use_container_width=True)
        with tab_perf:
            perf = pf.performance(tx, an.load_close_matrix(sorted(tx.ticker.unique())))
            if perf.empty:
                st.info("Pas de cours disponibles pour les valeurs du portefeuille.")
            else:
                rf = st.number_input("Taux sans risque annuel (%)", 0.0, 30.0, 7.0, 0.25, key="rf_pf") / 100
                s = an.risk_summary(perf["indice"], rf)
                if s:
                    for c, (k, v) in zip(st.columns(len(s)), s.items()):
                        c.metric(k, f"{v:.2f}" if k == "Ratio de Sharpe" else pct(v))
                st.plotly_chart(go.Figure(go.Scatter(x=perf.index, y=perf["indice"])).update_layout(
                    title="Indice de performance du portefeuille (base 100, hors flux)", height=380),
                    use_container_width=True)
                st.plotly_chart(go.Figure(go.Scatter(x=perf.index, y=perf["valeur"], fill="tozeroy")).update_layout(
                    title="Valeur du portefeuille", height=300), use_container_width=True)

    with st.expander("🇹🇳 Simulateur d'Ordre & Fiscalité Réelle BVMT (Frais IB, TVA & Retenue 10%)", expanded=False):
        sc1, sc2, sc3, sc4 = st.columns(4)
        p_achat = sc1.number_input("Prix d'achat (TND)", min_value=0.100, value=15.000, step=0.050, format="%.3f", key="sim_pa")
        qte_ordre = sc2.number_input("Quantité de titres", min_value=1, value=200, step=10, key="sim_qte")
        p_vente = sc3.number_input("Prix de vente cible (TND)", min_value=0.100, value=16.500, step=0.050, format="%.3f", key="sim_pv")
        div_unit = sc4.number_input("Dividende brut / action (TND)", min_value=0.000, value=1.000, step=0.050, format="%.3f", key="sim_div")

        res_sim = simulate_bvmt_trade(p_achat, qte_ordre, p_vente, div_unit)
        r1, r2, r3, r4 = st.columns(4)
        r1.metric("Coût total d'achat", f"{res_sim['cout_total_achat']:,.3f} TND", f"dont {res_sim['frais_achat']:.3f} TND frais")
        r2.metric("Prix point mort (Seuil)", f"{res_sim['prix_point_mort']:.3f} TND", "Prix min. sans perte")
        r3.metric("Dividende net (après 10%)", f"{res_sim['dividende_net']:,.3f} TND", "Retenue à la source déduite")
        r4.metric("Gain / Perte Net(te)", f"{res_sim['gain_net_tnd']:+,.3f} TND", f"{res_sim['rendement_net_pct']:+.2f}% net")


elif page == "IA Prévisionnelle":
    st.subheader("🤖 Intelligence Artificielle Analytique & Prévisionnelle")
    st.caption("Modélisation hybride calibrée BVMT (1 500 trajectoires contraintes par les seuils de réservation ±6,09 %, filtrage des séances sans volume, frais réels et TMM BCT).")
    c1, c2 = st.columns(2)
    ai_tk = c1.selectbox("Valeur BVMT", sorted(tickers), index=sorted(tickers).index("BIAT") if "BIAT" in tickers else 0, key="ai_tk")
    ai_hor = c2.slider("Horizon de prévision (séances)", 5, 30, 15, 5, key="ai_hor")
    import importlib, ai_engine; importlib.reload(ai_engine)
    r = ai_engine.run_ai_analysis(ai_tk, ai_hor)
    if r:
        sig = r.get("signal_action", "ANALYSE")
        if "ACHAT" in sig:
            st.success(f"**Signal IA ({r['ticker']}) : {sig}** — {r['synthese']}")
        elif "PRUDENCE" in sig or "Illiquide" in sig:
            st.warning(f"**Signal IA ({r['ticker']}) : {sig}** — {r['synthese']}")
        else:
            st.info(f"**Signal IA ({r['ticker']}) : {sig}** — {r['synthese']}")
        k1, k2, k3 = st.columns(3)
        k1.metric("Score IA BVMT", f"{r['score_ia']} / 100", f"Liquidité : {r.get('liq_grade', 'N/A')}")
        k2.metric(f"Cible Médiane J+{ai_hor}", f"{r['target_median']:.3f} TND", f"{r.get('net_move_pct', r['expected_move_pct']):+.2f}% net de frais")
        k3.metric("Prob. Gain Net (>Frais)", f"{r.get('prob_net_profit', r['prob_up']):.1f}%", f"Brut : {r['prob_up']:.1f}%")
        m1, m2, m3 = st.columns(3)
        m1.metric("Cible Prise Profit (+7% Net)", f"{r.get('take_profit_7_price', r['target_median']):.3f} TND", "Seuil net frais BVMT inclus")
        m2.metric("RSI (14 séances) & Volatilité", f"{r.get('rsi_14', 50):.0f} / 100", f"Vol. annuelle : {r['ann_vol_pct']:.1f}%")
        m3.metric("Cotations Actives (60j)", f"{r.get('active_ratio_pct', 100):.0f} %", f"Moy. : {r.get('avg_vol_dt', 0):,.0f} DT/j")
        g1, g2 = st.columns(2)
        g1.success(f"**Régime BVMT :** {r['regime']}")
        g2.warning(f"**Radar d'anomalies :** {r['anomalie']}")
        hl = min(60, len(r['closes'])); hx = list(range(-hl+1, 1)); fx = list(range(0, ai_hor+1)); lp = r['last_price']
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=fx, y=[lp]+list(r['p95_path']), mode="lines", line=dict(width=0), showlegend=False))
        fig.add_trace(go.Scatter(x=fx, y=[lp]+list(r['p05_path']), mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(16, 185, 129, 0.12)", name="Confiance 95%"))
        fig.add_trace(go.Scatter(x=fx, y=[lp]+list(r['p84_Path'] if 'p84_Path' in r else r['p84_path']), mode="lines", line=dict(width=0), showlegend=False))
        fig.add_trace(go.Scatter(x=fx, y=[lp]+list(r['p16_path']), mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(16, 185, 129, 0.28)", name="Probable 68%"))
        fig.add_trace(go.Scatter(x=hx, y=r['closes'][-hl:], mode="lines", line=dict(color="#1E3A8A", width=2.5), name="Historique (60 séances)"))
        fig.add_trace(go.Scatter(x=fx, y=[lp]+list(r['median_path']), mode="lines+markers", line=dict(color="#059669", width=2.5, dash="dash"), name="Projection Médiane IA"))
        fig.update_layout(title=dict(text=f"Projection Prévisionnelle IA - {r['ticker']} (J+{ai_hor}) séances)", y=0.97), xaxis_title="Séances (0 = Dernière clôture)", yaxis_title="Cours (TND)", height=430, template="plotly_white", margin=dict(l=20, r=20, t=105, b=30), legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0))
        st.plotly_chart(fig, use_container_width=True, config=dict(displayModeBar=False))
        bt = ai_engine.run_bvmt_backtest(ai_tk, ai_hor)
        if bt:
            with st.expander(f"Audit de Fiabilité & Backtest Historique IA sur {r['ticker']} ({bt['samples']} fenêtres testées) — {bt['verdict']}", expanded=True):
                b1, b2, b3, b4 = st.columns(4)
                b1.metric("Précision Direction", f"{bt['dir_accuracy']:.1f} %", f"Sur {bt['samples']} tests passés")
                b2.metric("Réussite Achats", f"{bt['buy_accuracy']:.1f} %", f"{bt['buy_signals_count']} signaux déclenchés")
                b3.metric("Corridor (95 %)", f"{bt['band_coverage']:.1f} %", "Cours dans la zone IA")
                b4.metric("Erreur Moyenne", f"{bt['mape']:.2f} %", f"Écart moyen à J+{ai_hor}")
    else:
        st.warning("Historique insuffisant pour la modélisation prévisionnelle sur ce titre.")


    st.markdown("---")
    st.markdown(f"### 🏆 Palmarès IA Automatique : Top 10 des Opportunités BVMT (Horizon J+{ai_hor})")
    st.caption("Classement quantitatif calculé automatiquement sur l'ensemble des valeurs cotées de la base selon leur Score IA multi-facteurs.")

    @st.cache_data(ttl=30)
    def _cached_ai_scan(tks_tuple, hor):
        import ai_engine
        return ai_engine.scan_bvmt_opportunities(list(tks_tuple), horizon_days=hor)

    df_scan = _cached_ai_scan(tuple(sorted(t for t in tickers if t.upper() not in ('PX1', 'PX2', 'TUNINDEX', 'TUNINDEX20'))), ai_hor)
    if not df_scan.empty:
        st.markdown("#### 🟢 Top 10 Meilleurs Scores IA")
        st.dataframe(df_scan.head(10), use_container_width=True, hide_index=True)
        st.markdown("#### 🔴 Top 5 Sous Pression")
        st.dataframe(
            df_scan.tail(5).sort_values("Score IA (/100)", ascending=True),
            use_container_width=True,
            hide_index=True
        )



elif page == "Abonnement":
    auth_manager.init_billing_db()
    st.subheader("💳 Abonnement Investisseur Pro & Facturation (TND)")
    real_role, exp_date = auth_manager.get_user_subscription_info(current_user["id"])
    st.session_state["auth_user"]["role"] = real_role

    if real_role == "pro":
        st.success(f"⭐ **Statut actif : Abonné Investisseur Pro** — Valide jusqu'au **{exp_date or 'Illimité'}**")
    elif real_role == "free":
        st.info("👤 **Statut actuel : Compte Découverte (Gratuit)** — Passez à l'offre Pro pour débloquer l'IA Prévisionnelle, le Palmarès Top 10 et l'Optimiseur UCITS.")

    if real_role in ("free", "pro"):
        c_p1, c_p2 = st.columns(2)
        with c_p1:
            st.markdown("### 📅 Formule Mensuelle — `49 TND / mois`")
            st.markdown("""- Accès complet aux 75 valeurs BVMT
- IA Prévisionnelle & Palmarès Top 10
- Solveur de Portefeuille UCITS
- Valable **30 jours**""")
        with c_p2:
            st.markdown("### 🏆 Formule Annuelle — `450 TND / an`")
            st.markdown("""- Tous les avantages Investisseur Pro
- **Économie de 138 TND** (2 mois offerts)
- Valable **365 jours**""")

        st.markdown("---")
        pay_info = auth_manager.get_payment_details()
        st.markdown("#### 🏦 Coordonnées de règlement (D17 & Virement Bancaire)")
        b1, b2 = st.columns(2)
        with b1:
            st.info(f"""**📱 Paiement Instantané D17 / Flouci**
- **Numéro D17 :** `{pay_info['d17_number']}`
- **Bénéficiaire :** {pay_info['beneficiary']}
- **Motif à indiquer :** `PRO-{current_user['username']}`""")
        with b2:
            st.success(f"""**🏛️ Virement Bancaire (RIB)**
- **Banque :** {pay_info['bank_name']}
- **RIB :** `{pay_info['rib_number']}`
- **Titulaire :** {pay_info['beneficiary']}""")

        st.markdown("#### 🧾 Souscrire ou renouveler mon abonnement")
        with st.form("payment_sub_form"):
            sel_plan = st.selectbox("Formule choisie", ["Mensuel Pro (49 TND / 30 jours)", "Annuel Pro (450 TND / 365 jours)"])
            sel_method = st.selectbox("Moyen de règlement", ["D17 (La Poste Tunisienne)", "Virement Bancaire (RIB)", "Carte CIB / e-Dinar (Konnect / Paymee)"])
            ref_in = st.text_input("Référence de transaction / N° de reçu", placeholder="ex: D17-849201 ou VIR-2026-441")
            if st.form_submit_button("Confirmer ma demande d'activation", type="primary", use_container_width=True):
                amt = 450.0 if "Annuel" in sel_plan else 49.0
                ok_p, msg_p = auth_manager.submit_payment_request(current_user["id"], current_user["username"], sel_plan, amt, sel_method, ref_in)
                if ok_p:
                    st.success(msg_p)
                else:
                    st.error(msg_p)

        st.markdown("#### 📜 Historique de mes paiements")
        df_my_pay = auth_manager.list_payments(username=current_user["username"])
        if not df_my_pay.empty:
            st.dataframe(df_my_pay, use_container_width=True, hide_index=True)
        else:
            st.caption("Aucune transaction enregistrée sur ce compte.")

    if real_role in ("admin", "moderator"):
        st.markdown("---")
        st.markdown("### 🛡️ Espace Équipe : Validation des Paiements Clients")
        st.caption("Vérifiez la référence D17 ou le virement reçu puis validez en un clic pour activer automatiquement l'accès Pro du client.")
        df_all_pay = auth_manager.list_payments()
        if not df_all_pay.empty:
            st.dataframe(df_all_pay, use_container_width=True, hide_index=True)
            pending_df = df_all_pay[df_all_pay["Statut"] == "pending"]
            if not pending_df.empty:
                cp1, cp2, cp3 = st.columns([2, 1, 1])
                sel_pid = cp1.selectbox(
                    "Demande en attente à traiter",
                    options=pending_df["id"].tolist(),
                    format_func=lambda x: f"#{x} - {pending_df.loc[pending_df['id']==x, 'Utilisateur'].iloc} | {pending_df.loc[pending_df['id']==x, 'Offre'].iloc} ({pending_df.loc[pending_df['id']==x, 'Reference'].iloc})"
                )
                if cp2.button("✅ Valider & Activer Pro", type="primary", use_container_width=True):
                    auth_manager.approve_payment(int(sel_pid), current_user["username"])
                    st.success("Paiement validé et abonnement Pro activé !")
                    st.rerun()
                if cp3.button("❌ Refuser", use_container_width=True):
                    auth_manager.reject_payment(int(sel_pid), current_user["username"])
                    st.warning("Demande refusée.")
                    st.rerun()
            else:
                st.info("Aucune demande de paiement en attente de validation.")
        else:
            st.caption("Aucun paiement client enregistré pour le moment.")

elif page == "Gestion Utilisateurs":
    if user_role != "admin":
        st.error("Accès réservé uniquement à l'Administrateur.")
        st.stop()
    st.subheader("👥 Administration des Utilisateurs (Équipe & Clients)")
    dfu = auth_manager.list_users()
    df_equipe = dfu[dfu["Role"].isin(["admin", "moderator"])].copy()
    df_clients = dfu[~dfu["Role"].isin(["admin", "moderator"])].copy()
    
    # Compteurs globaux en haut
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("🏢 Dirigeants & Employés", len(df_equipe))
    m2.metric("💎 Clients Abonnés (Pro)", int((df_clients["Role"] == "pro").sum()))
    m3.metric("🆓 Clients Gratuits (Free)", int((df_clients["Role"] == "free").sum()))
    m4.metric("🚫 Comptes Bloqués", int((dfu["Actif"] == 0).sum()))
    
    tab_clients, tab_equipe, tab_new = st.tabs(["👥 Clients & Abonnés (Recherche 10k+)", "🏢 Direction & Employés", "➕ Créer un compte"])
    
    def render_user_action_card(target_df, prefix_key, allow_roles):
        if target_df.empty:
            st.info("Aucun compte trouvé pour ce filtre.")
            return
        # Pagination rapide (25 par page pour supporter 10 000+ comptes)
        page_size = 25
        total_pages = max(1, (len(target_df) - 1) // page_size + 1)
        pg = st.number_input(f"Page (1 à {total_pages} — {len(target_df)} comptes)", min_value=1, max_value=total_pages, value=1, step=1, key=f"{prefix_key}_pg")
        start_idx = (pg - 1) * page_size
        page_df = target_df.iloc[start_idx:start_idx + page_size]
        st.dataframe(page_df, use_container_width=True, hide_index=True)
        
        st.markdown("#### 🛠️ Action sur un compte de cette page")
        labels = {int(r["id"]): f"#{int(r['id'])} — {r['Identifiant']} | {r['Nom_Contact']} | {r['Role'].upper()} | {'✅ Actif' if r['Actif'] else '🚫 Bloqué'}" for _, r in page_df.iterrows()}
        uid = st.selectbox("Sélectionner le compte :", options=list(labels.keys()), format_func=lambda x: labels[x], key=f"{prefix_key}_sel")
        row = page_df[page_df["id"] == uid].iloc[0]
        is_main_admin = (str(row["Identifiant"]).lower() == "admin")
        
        c1, c2, c3 = st.columns([1, 1, 1.2])
        ur = c1.selectbox("Rôle", allow_roles, index=allow_roles.index(row["Role"]) if row["Role"] in allow_roles else 0, disabled=is_main_admin, key=f"{prefix_key}_role")
        ua = c2.checkbox("Compte Actif (décocher = Bloquer)", value=bool(row["Actif"]), disabled=is_main_admin, key=f"{prefix_key}_act")
        new_pw = c3.text_input("Nouveau mot de passe (optionnel)", type="password", key=f"{prefix_key}_pwd")
        
        b1, b2 = st.columns(2)
        if b1.button("💾 Enregistrer (Rôle / Blocage / Mot de passe)", type="primary", use_container_width=True, key=f"{prefix_key}_save"):
            if not is_main_admin:
                auth_manager.update_user_role_status(int(uid), ur, 1 if ua else 0)
            if new_pw and new_pw.strip():
                ok_p, msg_p = auth_manager.change_user_password(int(uid), new_pw.strip())
                if not ok_p:
                    st.error(msg_p)
                    st.stop()
            st.success(f"Compte '{row['Identifiant']}' mis à jour.")
            st.rerun()
        if not is_main_admin:
            conf = b2.checkbox(f"Confirmer suppression de '{row['Identifiant']}'", key=f"{prefix_key}_conf")
            if b2.button("🗑️ Supprimer définitivement", disabled=not conf, use_container_width=True, key=f"{prefix_key}_del"):
                ok_d, msg_d = auth_manager.delete_user_account(int(uid))
                if ok_d:
                    st.success(msg_d)
                    st.rerun()
                else:
                    st.error(msg_d)
    
    with tab_clients:
        f1, f2 = st.columns([2, 1])
        q_cli = f1.text_input("🔍 Rechercher un client (Identifiant, Nom, Société, Email, MF...)", placeholder="Ex: karim, BIAT, 1234567A...", key="search_cli")
        filtre_cli = f2.selectbox("Filtrer par statut", ["Tous les clients", "Abonnés Pro uniquement", "Comptes Gratuits (Free)", "Comptes Bloqués"], key="filt_cli")
        res_cli = df_clients.copy()
        if filtre_cli == "Abonnés Pro uniquement":
            res_cli = res_cli[res_cli["Role"] == "pro"]
        elif filtre_cli == "Comptes Gratuits (Free)":
            res_cli = res_cli[res_cli["Role"] == "free"]
        elif filtre_cli == "Comptes Bloqués":
            res_cli = res_cli[res_cli["Actif"] == 0]
        if q_cli and q_cli.strip():
            mask = res_cli.astype(str).apply(lambda col: col.str.contains(q_cli.strip(), case=False, na=False)).any(axis=1)
            res_cli = res_cli[mask]
        render_user_action_card(res_cli, "cli", ["pro", "free"])
    
    with tab_equipe:
        st.caption("Membres internes : Dirigeants (admin) et Employés / Analystes (moderator).")
        render_user_action_card(df_equipe, "eqp", ["admin", "moderator"])
    
    with tab_new:
        c_n1, c_n2 = st.columns(2)
        nu_id = c_n1.text_input("Identifiant", key="new_u_id")
        nu_name = c_n2.text_input("Nom complet / Société", key="new_u_name")
        c_n3, c_n4 = st.columns(2)
        nu_cat = c_n3.selectbox("Catégorie", ["Client Abonné (Pro)", "Client Découverte (Free)", "Employé / Analyste (moderator)", "Dirigeant (admin)"], key="new_u_cat")
        nu_pwd = c_n4.text_input("Mot de passe initial", type="password", key="new_u_pwd")
        role_map = {"Client Abonné (Pro)": "pro", "Client Découverte (Free)": "free", "Employé / Analyste (moderator)": "moderator", "Dirigeant (admin)": "admin"}
        if st.button("➕ Créer le compte", type="primary", use_container_width=True, key="btn_create_u"):
            ok_c, msg_c = auth_manager.create_user(nu_id, nu_name, role_map[nu_cat], nu_pwd)
            if ok_c:
                st.success(msg_c)
                st.rerun()
            else:
                st.error(msg_c)
    st.markdown("---")
    st.markdown("#### 🏦 Paramètres des Coordonnées Bancaires & D17 (Encaissements)")
    p_det = auth_manager.get_payment_details()
    with st.form("edit_bank_details_form"):
        eb1, eb2 = st.columns(2)
        in_ben = eb1.text_input("Nom du bénéficiaire / Société", value=p_det["beneficiary"])
        in_d17 = eb1.text_input("Numéro D17 / Mobile Money", value=p_det["d17_number"])
        in_bnk = eb2.text_input("Nom de la Banque", value=p_det["bank_name"])
        in_rib = eb2.text_input("RIB Bancaire (20 chiffres)", value=p_det["rib_number"])
        if st.form_submit_button("💾 Enregistrer les coordonnées de paiement", use_container_width=True):
            auth_manager.update_payment_details({
                "beneficiary": in_ben,
                "d17_number": in_d17,
                "bank_name": in_bnk,
                "rib_number": in_rib
            })
            st.success("Coordonnées bancaires et D17 mises à jour avec succès !")
            st.rerun()


elif page == "Import des données":
    if user_role == "admin":
        with st.expander("🛡️ Sécurité de la Base de Données, Sauvegardes & Journal d'Audit", expanded=True):
            st.subheader("\U0001f6e1\ufe0f S\u00e9curit\u00e9 de la Base de Donn\u00e9es & Journal d'Audit")
            sc1, sc2 = st.columns([1.2, 2])
            with sc1:
                if st.button("\U0001f512 Ex\u00e9cuter Sauvegarde S\u00e9curis\u00e9e (SQLite Backup)", type="primary", key="adm_sec_bkp_end"):
                    b_path = db_security.create_secure_backup(str(current_user.get("username", "admin")))
                    st.success("Sauvegarde SQLite sécurisée effectuée avec succès hors du serveur web.")
            with sc2:
                st.info("Protections actives : **Journalisation WAL**, **Verrouillage anti-suppression des 75 soci\u00e9t\u00e9s BVMT & du compte Admin**, **Audit automatique des transactions et r\u00f4les**.")
            try:
                import sqlite3 as _sq_aud, pandas as _pd_aud
                _ca = _sq_aud.connect("data/bvmt.db")
                _aud_df = _pd_aud.read_sql_query("SELECT event_time AS Horodatage, actor AS Acteur, action AS Action, details AS D\u00e9tails FROM security_audit_log ORDER BY id DESC LIMIT 25", _ca)
                _ca.close()
                if not _aud_df.empty:
                    st.dataframe(_aud_df, use_container_width=True, hide_index=True)
            except Exception:
                pass
    st.markdown("---")
    st.subheader("⚙️ Administration & Importation des données")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### 📈 Cours historiques")
        st.caption("Colonnes attendues : `ticker, date, close` (+ `open, high, low, volume` optionnels)")
        f_prices = st.file_uploader("Fichier cours (CSV / Excel)", type=["csv", "xlsx", "xls"], key="up_prices")
        if f_prices and st.button("Importer les cours", key="btn_prices"):
            n = imp.import_prices(f_prices)
            st.cache_data.clear()
            st.success(f"{n} ligne(s) de cours importée(s) avec succès.")

    with c2:
        st.markdown("#### 📑 États financiers annuels")
        st.caption("Colonnes attendues : `ticker, annee` (+ `chiffre_affaires, resultat_net, capitaux_propres...`)")
        f_fin = st.file_uploader("Fichier états financiers (CSV / Excel)", type=["csv", "xlsx", "xls"], key="up_fin")
        if f_fin and st.button("Importer les états financiers", key="btn_fin"):
            n = imp.import_financials(f_fin)
            st.cache_data.clear()
            st.success(f"{n} ligne(s) d'états financiers importée(s) avec succès.")

    st.markdown("---")
    st.markdown("#### 💼 Transactions du portefeuille")
    f_tx = st.file_uploader("Fichier transactions (CSV / Excel)", type=["csv", "xlsx", "xls"], key="up_tx")
    if f_tx and st.button("Importer les transactions", key="btn_tx"):
        n = imp.import_transactions(f_tx)
        st.cache_data.clear()
        st.success(f"{n} transaction(s) importée(s) avec succès.")

    st.markdown("---")
    st.info(f"📊 **Valeurs actives en base :** {len([x for x in tickers if x != "PX1"])} sociétés BVMT")

    st.markdown("---")
    st.markdown("### 🕒 Historique des Synchronisations Automatiques (Robot 15h30)")
    st.caption("Journal des exécutions planifiées (Lundi au Vendredi à 15h30) et manuelles.")
    try:
            with db_manager.get_db_connection() as _c_log:
                _df_logs = pd.read_sql_query(
                    "SELECT run_at AS Date_Execution, status AS Statut, updated_count AS Valeurs_MAJ, total_tickers AS Total_Valeurs, tunindex_val AS TUNINDEX, details AS Details FROM sync_logs ORDER BY id DESC LIMIT 15",
                    _c_log
                )
            if not _df_logs.empty:
                st.dataframe(_df_logs, use_container_width=True, hide_index=True)
            else:
                st.info("Aucune exécution enregistrée pour le moment.")
    except Exception as _e_log:
        st.caption(f"Journal en attente de première exécution ({_e_log}).")







import streamlit.components.v1 as _stc_light
_stc_light.html("""
<script>
try {
    const doc = window.top.document;
    let m = doc.querySelector('meta[name="color-scheme"]');
    if (!m) { m = doc.createElement('meta'); m.name = 'color-scheme'; doc.head.appendChild(m); }
    m.content = 'only light';
    doc.documentElement.style.colorScheme = 'only light';
} catch(e) {}
</script>
""", height=0)
st.markdown("""
<style>
[data-testid="stMetric"] {
    background-color: #ffffff !important;
    border: 1px solid #e2e8f0 !important;
    border-left: 3px solid #1e3a8a !important;
    border-radius: 10px !important;
    padding: 12px 16px !important;
    box-shadow: 0 1px 3px rgba(15,23,42,0.04) !important;
}

</style>
""", unsafe_allow_html=True)

st.markdown("""<style></style>""", unsafe_allow_html=True)
st.markdown("""
<style>
div[data-testid="stMarkdownContainer"] .bvmt-ticker-wrap .tk-sym {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    font-weight: 700 !important;
}
div[data-testid="stMarkdownContainer"] .bvmt-ticker-wrap .tk-pr {
    color: #e2e8f0 !important;
    -webkit-text-fill-color: #e2e8f0 !important;
    font-weight: 500 !important;
}
div[data-testid="stMarkdownContainer"] .bvmt-ticker-wrap .tk-up {
    color: #4ade80 !important;
    -webkit-text-fill-color: #4ade80 !important;
    font-weight: 700 !important;
}
div[data-testid="stMarkdownContainer"] .bvmt-ticker-wrap .tk-dn {
    color: #f87171 !important;
    -webkit-text-fill-color: #f87171 !important;
    font-weight: 700 !important;
}
div[data-testid="stMarkdownContainer"] .bvmt-ticker-wrap .tk-eq {
    color: #cbd5e1 !important;
    -webkit-text-fill-color: #cbd5e1 !important;
    font-weight: 600 !important;
}
</style>
""", unsafe_allow_html=True)



st.markdown("""<style>iframe[title='st.iframe'], [data-testid='stIFrame'], [data-testid='stIFrame'] iframe { display: block !important; visibility: visible !important; opacity: 1 !important; width: 100% !important; }</style>""", unsafe_allow_html=True)




