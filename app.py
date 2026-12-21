import importlib as _imp_bl, bvmt_labels as _bl; _imp_bl.reload(_bl); _fmt_tk=_bl.fmt_tk; _render_recap=_bl.render_ticker_recap
import threading
import db_security
import hashlib as _hl_sec, re as _re_sec
import os
import sqlite3

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
st.components.v1.html('<script>window.parent.document.documentElement.setAttribute("translate", "no"); window.parent.document.documentElement.classList.add("notranslate");</script>', height=0)
from plotly.subplots import make_subplots

import importlib

class _LazyModule:
    def __init__(self, mod_name):
        self._mod_name = mod_name
        self._mod = None
    def _load(self):
        if self._mod is None:
            self._mod = importlib.import_module(self._mod_name)
        return self._mod
    def __getattr__(self, item):
        return getattr(self._load(), item)

an = _LazyModule("analytics")
imp = _LazyModule("import_data")
pf = _LazyModule("portfolio")
sc = _LazyModule("screening")

import db_manager

import sqlite3

@st.cache_data(ttl=300)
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

st.markdown('''<style>
.block-container hr, [data-testid="stMarkdownContainer"] hr { margin: 0.35rem 0 !important; border: none !important; border-top: 1px solid #E2E8F0 !important; }
.block-container [data-testid="stVerticalBlock"] { gap: 0.65rem !important; }
</style>''', unsafe_allow_html=True)
import streamlit.components.v1 as _stc_kpi
_stc_kpi.html("<script>(function(){const d=window.parent.document;function syncKpi(){d.querySelectorAll('[data-testid=\"stHorizontalBlock\"]').forEach(b=>{const m=b.querySelector('[data-testid=\"stMetricLabel\"]');if(m&&!b.dataset.btaqKpiTitle){b.dataset.btaqKpiTitle=m.innerText.trim();}});}syncKpi();new MutationObserver(syncKpi).observe(d.body,{childList:true,subtree:true});if(!d._btaqKpiBound){d._btaqKpiBound=true;d.addEventListener('click',function(e){if(window.parent.innerWidth>768)return;const bn=e.target.closest('.btaq-mob-banner');if(bn&&!e.target.closest('a')){bn.classList.toggle('btaq-banner-open');return;}const b=e.target.closest('[data-testid=\"stHorizontalBlock\"]');if(b&&b.querySelector('[data-testid=\"stMetric\"]')){b.classList.toggle('btaq-kpi-open');}},true);}})();</script>", height=0)
st.markdown("""<meta name="google" content="notranslate"><link rel="manifest" href="/app/static/manifest.json"><link rel="apple-touch-icon" href="/app/static/apple-touch-icon.png"><meta name="theme-color" content="#1e3a8a"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="BTAQ.AI"><style>@media (max-width:768px){.block-container{padding:.6rem .5rem 2.5rem .5rem!important;}section[data-testid="stSidebar"]{width:80vw!important;max-width:300px!important;}h1{font-size:1.35rem!important;}h2,h3{font-size:1.12rem!important;}[data-testid="stMetricValue"]{font-size:1.3rem!important;}div[data-testid="stRadio"]>div{flex-wrap:wrap!important;gap:6px!important;}div[data-testid="stTabs"] [role="tablist"]{overflow-x:auto!important;flex-wrap:nowrap!important;}button[kind="secondary"],button[kind="primary"]{padding:0.35rem 0.5rem!important;font-size:0.82rem!important;}}</style><script>document.documentElement.setAttribute("translate","no");if("serviceWorker" in navigator){navigator.serviceWorker.register("/app/static/sw.js").catch(()=>{});}</script>""", unsafe_allow_html=True)
st.markdown("<style>[data-testid=\"InputInstructions\"]{display:none !important;}</style>", unsafe_allow_html=True)
import streamlit.components.v1 as _stc_af
_stc_af.html("""<script>(function(){const d=window.parent.document;function cl(){d.querySelectorAll('form').forEach(f=>f.setAttribute('autocomplete','off'));d.querySelectorAll('input').forEach(i=>{if(!i.dataset.noaf){i.dataset.noaf='1';i.setAttribute('autocomplete','new-password');i.setAttribute('autocorrect','off');i.setAttribute('spellcheck','false');}});}cl();new MutationObserver(cl).observe(d.body,{childList:true,subtree:true});})();</script>""", height=0, width=0)
@st.cache_resource
def _start_btaq_scheduler():
    import threading, time, order_engine as _oe
    def _loop():
        while True:
            try: _oe.process_due_scheduled_orders("data/bvmt.db")
            except Exception: pass
            time.sleep(20)
    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    return True
_start_btaq_scheduler()

st.set_page_config(
    page_title="βTAQ.AI — Bourse de Tunis (BVMT), Simulateur CEA & OPCVM",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed"
)
_vdoc = st.query_params.get("verify_doc", "")
if _vdoc:
    import importlib, company_accounting as _ca_v
    importlib.reload(_ca_v)
    _vsig = st.query_params.get("sig", "")
    _vr = _ca_v.verify_document_authenticity(str(_vdoc).strip().upper(), str(_vsig).strip().upper(), "data/bvmt.db")
    st.markdown("### 🛡️ Vérification Officielle de Document Signé QR — βTAQ.AI")
    if _vr.get("valid"):
        st.success(f"✅ {_vr['reason']} | Pièce : **{_vr['doc_code']}** ({_vr['doc_type']}) | Client : {_vr['client']} | Montant TTC : **{_vr['ttc']:.3f} TND** | Empreinte : `{_vr['expected_sig']}`")
    else:
        st.error(f"❌ {_vr.get('reason', 'Document non valide')}")
    if st.button("← Accéder à la plateforme βTAQ.AI"):
        del st.query_params["verify_doc"]
        if "sig" in st.query_params: del st.query_params["sig"]
        st.rerun()
    st.stop()

st.markdown("""<style>
div[data-testid="stRadio"] label p,
div[data-testid="stRadio"] > label p,
div[data-testid="stCheckbox"] label p,
div[data-testid="stWidgetLabel"] p,
div[data-testid="stButton"] button[kind="secondary"] p,
div[data-testid="stFormSubmitButton"] button[kind="secondary"] p,
div[data-testid="stDownloadButton"] button p {
    color: #0B192C !important;
    font-weight: 700 !important;
}
div[data-testid="stButton"] button[kind="secondary"],
div[data-testid="stFormSubmitButton"] button[kind="secondary"],
div[data-testid="stDownloadButton"] button {
    border: 1.5px solid #0B192C !important;
    color: #0B192C !important;
    font-weight: 700 !important;
}
table th, thead th, [data-testid='stTable'] th, .stTable th { color: #FFFFFF !important; font-weight: 800 !important; background-color: #0A192F !important; border-bottom: 2px solid #D4AF37 !important; }
</style>""", unsafe_allow_html=True)
import streamlit.components.v1 as _seo_comp
_seo_comp.html("""<script>
(function(){
  try {
    var d = window.parent.document;
    var head = d.head || d.getElementsByTagName("head")[0];
    function setMeta(attr, key, val) {
      var el = d.querySelector("meta[" + attr + "='" + key + "']");
      if (!el) { el = d.createElement("meta"); el.setAttribute(attr, key); head.appendChild(el); }
      el.setAttribute("content", val);
    }
    setMeta("name", "google-site-verification", "havUoLAYHHBUVvWbrQ3zUWf-UxPjU0ste6T1rRbhNig");
    setMeta("name", "description", "Plateforme tunisienne d'analyse quantitative de la Bourse de Tunis (BVMT) : cotations TUNINDEX en direct, simulateur fiscal CEA Tunisie, classement des 108 OPCVM et optimisation de portefeuille Markowitz.");
    setMeta("name", "keywords", "Bourse de Tunis, BVMT, TUNINDEX, TUNINDEX20, Simulateur CEA Tunisie, Compte Epargne en Actions, OPCVM Tunisie, SICAV, FCP, Markowitz, finance quantitative Tunisie, βTAQ.AI, btaq.tn");
    setMeta("name", "robots", "index, follow, max-snippet:-1, max-image-preview:large");
    setMeta("property", "og:type", "website");
    setMeta("property", "og:site_name", "βTAQ.AI");
    setMeta("property", "og:locale", "fr_TN");
    setMeta("property", "og:url", "https://btaq.tn");
    setMeta("property", "og:title", "βTAQ.AI — Bourse de Tunis (BVMT), Simulateur CEA & OPCVM");
    setMeta("property", "og:description", "83 actions BVMT & 108 OPCVM : cotations en direct, simulateur fiscal CEA Tunisie, prévisions IA et gestion de portefeuille Markowitz.");
    setMeta("property", "og:image", "https://btaq.tn");
    setMeta("name", "twitter:card", "summary_large_image");
    setMeta("name", "twitter:title", "βTAQ.AI — Bourse de Tunis (BVMT), Simulateur CEA & OPCVM");
    setMeta("name", "twitter:description", "Analyse quantitative des marchés tunisiens (BVMT, TUNINDEX, OPCVM, Simulateur CEA).");
    setMeta("name", "twitter:image", "https://btaq.tn");
    if (!d.querySelector("link[rel='canonical']")) { var ln = d.createElement("link"); ln.rel = "canonical"; ln.href = "https://btaq.tn"; head.appendChild(ln); }
    if (!d.querySelector("link[rel='canonical']")) {
      var lnk = d.createElement("link"); lnk.setAttribute("rel", "canonical"); lnk.setAttribute("href", "https://btaq.tn"); head.appendChild(lnk);
    }
    if (!d.getElementById("btaq-jsonld")) {
      var sc = d.createElement("script"); sc.id = "btaq-jsonld"; sc.type = "application/ld+json";
      sc.text = JSON.stringify({
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "βTAQ.AI",
        "url": "https://btaq.tn",
        "applicationCategory": "FinanceApplication",
        "operatingSystem": "Web",
        "inLanguage": "fr-TN",
        "areaServed": {"@type": "Country", "name": "Tunisia"},
        "description": "Plateforme tunisienne d'analyse quantitative de la Bourse de Tunis (BVMT), classement des OPCVM, simulateur fiscal Compte Épargne en Actions (CEA) et optimisation de portefeuille Markowitz."
      });
      head.appendChild(sc);
    }
  } catch(e) {}
})();
</script>""", height=0, width=0)
st.markdown('<style>[data-testid="stHeader"] { background: transparent !important; }[data-testid="stAppViewContainer"] > .main { padding-top: 0 !important; }[data-testid="stDownloadButton"] button { background-color: #0B192C !important; color: #FFFFFF !important; border: 1.5px solid #D4AF37 !important; opacity: 1 !important; } [data-testid="stDownloadButton"] button * { color: #FFFFFF !important; opacity: 1 !important; font-weight: 700 !important; } [data-testid="stMainBlockContainer"], .block-container { padding-top: 1.85rem !important; margin-top: 0 !important; max-width: 100% !important; }[data-testid="stHorizontalBlock"] > [data-testid="stColumn"] [data-testid="stVerticalBlockBorderWrapper"] { min-height: 365px !important; height: 100% !important; display: flex !important; flex-direction: column !important; justify-content: space-between !important; }</style>', unsafe_allow_html=True)

st.markdown('''
<style>
/* Masquer bouton Deploy et barres parasites */
[data-testid="stToolbar"], .stDeployButton, #MainMenu, footer {
    visibility: hidden !important;
    display: none !important;
}

/* Mode Application Mobile Native sur ecran smartphone (< 768px) */
@media (max-width: 768px) {
    div[data-testid="stPlotlyChart"] .js-plotly-plot, div[data-testid="stPlotlyChart"] .plot-container { pointer-events: none !important; touch-action: pan-y !important; }
    .block-container {
        padding-top: 0.6rem !important;
        padding-left: 0.65rem !important;
        padding-right: 0.65rem !important;
        padding-bottom: 5.2rem !important;
    }
    /* Barre de navigation fixe en bas type App Mobile */
.bvmt-mobile-tabbar {
    position: fixed; bottom: 2px; left: 0.75rem; right: 0.75rem; height: 58px;
    padding: 4px 6px calc(4px + env(safe-area-inset-bottom, 0px));
    background: linear-gradient(180deg, rgba(248, 250, 252, 0.97) 0%, #E2E8F0 100%);
    backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
    border: 1.5px solid #CBD5E1; border-radius: 16px;
    display: flex; justify-content: space-around; align-items: stretch; gap: 4px;
    z-index: 999999; box-shadow: 0 6px 20px rgba(15, 23, 42, 0.14);
}
.bvmt-mobile-tabbar a {
    position: relative; flex: 1 1 0; min-width: 0; white-space: nowrap; color: #475569; text-decoration: none;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    font-size: 11px; font-weight: 600; letter-spacing: 0.2px; gap: 3px; padding: 4px;
    border-radius: 12px; transition: all 0.2s ease;
}
.bvmt-mobile-tabbar a svg, .bvmt-mobile-tabbar span svg { width: 20px; height: 20px; stroke: currentColor; transition: transform 0.18s ease; }
.bvmt-mobile-tabbar a.active {
    color: #D4AF37; font-weight: 700;
    background: linear-gradient(180deg, rgba(212, 175, 55, 0.20) 0%, rgba(212, 175, 55, 0.08) 100%);
    box-shadow: inset 0 0 0 1px rgba(212, 175, 55, 0.35);
}
.bvmt-mobile-tabbar a:active { color: #1D4ED8; transform: scale(0.95); }
@media (max-width: 768px) { div:has(.ct-menu-anchor) + div div[data-testid="stPopover"] { position: fixed !important; bottom: 10px !important; right: 10px !important; top: auto !important; left: auto !important; width: 24vw !important; height: 64px !important; z-index: 1000002 !important; opacity: 1 !important; } div[data-testid="stVerticalBlock"] > div:has(.ct-menu-anchor) + div div[data-testid="stPopover"] button { height: 64px !important; padding-top: 24px !important; width: 100% !important; height: 64px !important; } }
@media (max-width: 768px) {
  [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) {
    display: grid !important; grid-template-columns: repeat(2, 1fr) !important;
    gap: 8px !important; margin-bottom: 8px !important;
  }
  [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) > [data-testid="stColumn"] {
    width: 100% !important; min-width: 0 !important;
  }
  [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) > [data-testid="stColumn"]:nth-child(5) {
    display: none !important;
  }
  [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) [data-testid="stMetric"] {
    padding: 8px 10px !important;
  }
  [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) [data-testid="stMetricValue"] {
    font-size: 1.15rem !important;
  }
  .btaq-mob-banner { display: block !important; padding: 10px 14px !important; }
  .btaq-mob-banner-body { display: none; }
  .btaq-mob-banner.btaq-banner-open .btaq-mob-banner-body { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between; margin-top: 8px; }
  .btaq-mob-banner-hdr { display: flex !important; justify-content: space-between; align-items: center; font-size: 12px; font-weight: 700; color: #0F172A; cursor: pointer; }
}
@media (min-width: 769px) { .btaq-mob-banner-hdr { display: none !important; } }
@media (min-width: 769px) { .bvmt-mobile-tabbar { display: none !important; } }
@media (max-width: 768px) {
    div[data-testid="stPopover"] { display: none !important; }
    .block-container { padding-top: 0.35rem !important; padding-bottom: 125px !important; }
    div[data-testid="stPlotlyChart"], div[data-testid="stPlotlyChart"] * { pointer-events: none !important; touch-action: pan-y !important; }
    div[data-testid="stElementContainer"]:has(iframe[height="0"]) { display: none !important; margin: 0 !important; }
    div[data-testid="stVerticalBlock"] > div:has(.ct-menu-anchor) ~ div:empty { display: none !important; }
}
</style>
''', unsafe_allow_html=True)

# early_sidebar_css_applied
st.markdown("""
<style>
/* Menu lateral stable sans clignotement */
section[data-testid="stSidebar"] div[role="radiogroup"] label p {
    font-weight: 600 !important;
    font-size: 0.92rem !important;
    color: #1e293b !important;
}

/* CHARTE UNIFIEE DE TOUS LES BOUTONS (Secondaires, Exports CSV/PDF/Excel, Liens, Formulaires) */
[data-testid="stAppViewContainer"] [data-testid="stDownloadButton"] button,
[data-testid="stAppViewContainer"] [data-testid="stDownloadButton"] button *,
[data-testid="stAppViewContainer"] button[kind="secondary"],
[data-testid="stAppViewContainer"] button[kind="secondary"] *,
[data-testid="stAppViewContainer"] [data-testid="stBaseButton-secondary"],
[data-testid="stAppViewContainer"] [data-testid="stBaseButton-secondary"] *,
[data-testid="stAppViewContainer"] a[data-testid="stLinkButton"],
[data-testid="stAppViewContainer"] a[data-testid="stLinkButton"] *,
section[data-testid="stSidebar"] button[kind="secondary"],
section[data-testid="stSidebar"] button[kind="secondary"] * {
    background-color: #ffffff !important;
    color: #1e3a8a !important;
    -webkit-text-fill-color: #1e3a8a !important;
    border-color: #1e3a8a !important;
    font-weight: 700 !important;
}

[data-testid="stAppViewContainer"] [data-testid="stDownloadButton"] button,
[data-testid="stAppViewContainer"] button[kind="secondary"],
[data-testid="stAppViewContainer"] [data-testid="stBaseButton-secondary"],
[data-testid="stAppViewContainer"] a[data-testid="stLinkButton"],
section[data-testid="stSidebar"] button[kind="secondary"] {
    border: 1.5px solid #1e3a8a !important;
    border-radius: 8px !important;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06) !important;
}

[data-testid="stAppViewContainer"] [data-testid="stDownloadButton"] button:hover,
[data-testid="stAppViewContainer"] button[kind="secondary"]:hover,
[data-testid="stAppViewContainer"] [data-testid="stBaseButton-secondary"]:hover,
[data-testid="stAppViewContainer"] a[data-testid="stLinkButton"]:hover,
section[data-testid="stSidebar"] button[kind="secondary"]:hover {
    background-color: #eff6ff !important;
}

/* CHARTE UNIFIEE DES BOUTONS PRIMAIRES */
[data-testid="stAppViewContainer"] button[kind="primary"],
[data-testid="stAppViewContainer"] [data-testid="stBaseButton-primary"] {
    background: linear-gradient(135deg, #1e3a8a 0%, #1d4ed8 100%) !important;
    border: none !important;
    border-radius: 8px !important;
}
[data-testid="stAppViewContainer"] button[kind="primary"] *,
[data-testid="stAppViewContainer"] [data-testid="stBaseButton-primary"] * {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    font-weight: 700 !important;
}
</style>
""", unsafe_allow_html=True)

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
</style>
""", unsafe_allow_html=True)

# --- PLANIFICATEUR AUTOMATIQUE TOUTES LES 15 MINUTES (ACTIONS + OPCVM + INDICES) ---
@st.cache_resource
@st.cache_resource
def _run_db_hardening_once():
    try:
        db_security.harden_database()
    except Exception:
        pass
    return True

_run_db_hardening_once()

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
    background-color: #f0fdf4 !important;
    border-right: 1px solid #bbf7d0 !important;
}
section[data-testid="stSidebar"] * {
    color: #064e3b !important;
}
[data-testid="stMetric"] {
    background-color: #f0fdf4 !important;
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

</style>
</style>""", unsafe_allow_html=True)

# --- CONFIGURATION MOBILE / PWA ---
st.markdown('''
<meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=yes">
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
    .main-header { background: linear-gradient(90deg, #1E3A8A 0%, #0F172A 100%); padding: 0.85rem 1.3rem; border-radius: 12px; color: white !important; margin-bottom: 0.85rem; border-left: 5px solid #38BDF8; }
    .main-header h1 { margin: 0; font-size: 1.5rem; font-weight: 700; color: #FFFFFF !important; }
    .main-header p { margin: 0.3rem 0 0 0; font-size: 0.95rem; color: #CBD5E1 !important; }
</style>
""", unsafe_allow_html=True)


st.markdown("""
<style>
/* === IDENTITE VISUELLE HAUT STANDING - BVMT ANALYTICS PRO === */
.stApp {
    background-color: #f8fafc !important;
    color: #0f172a !important;
}
h1, h2, h3 {
    color: #1e3a8a !important;
    letter-spacing: -0.01em !important;
}
/* Cartes KPI (st.metric) style Banque Privee */
div[data-testid="stMetric"] {
    background: #ffffff !important;
    border: 1px solid #cbd5e1 !important;
    border-top: 3px solid #1e3a8a !important;
    border-radius: 10px !important;
    padding: 14px 16px !important;
    box-shadow: 0 3px 10px rgba(15, 23, 42, 0.04) !important;
}
div[data-testid="stMetricLabel"] {
    color: #475569 !important;
    font-weight: 600 !important;
    font-size: 0.85rem !important;
}
div[data-testid="stMetricValue"] {
    color: #0f172a !important;
    font-weight: 700 !important;
    font-variant-numeric: tabular-nums !important;
}
/* Conteneurs encadres & Expanders */
div[data-testid="stVerticalBlockBorderWrapper"], div[data-testid="stExpander"] {
    background-color: #ffffff !important;
    border: 1px solid #cbd5e1 !important;
    border-radius: 10px !important;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.03) !important;
}
/* Onglets (Tabs) */
button[data-baseweb="tab"] {
    font-weight: 600 !important;
    color: #334155 !important;
}
button[data-baseweb="tab"][aria-selected="true"] {
    color: #1e3a8a !important;
    border-bottom-color: #1e3a8a !important;
}
/* Boutons primaires */
button[kind="primary"] {
    background: linear-gradient(135deg, #1e3a8a 0%, #1d4ed8 100%) !important;
    border: none !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
    box-shadow: 0 2px 6px rgba(30, 58, 138, 0.25) !important;
}

/* Contraste garanti sur TOUS les boutons (Download, Secondary, Primary, Link) */
div[data-testid="stDownloadButton"] > button,
button[kind="secondary"],
a[data-testid="stLinkButton"] {
    background-color: #ffffff !important;
    color: #1e3a8a !important;
    border: 1.5px solid #1e3a8a !important;
    border-radius: 8px !important;
    font-weight: 700 !important;
}
div[data-testid="stDownloadButton"] > button *,
button[kind="secondary"] *,
a[data-testid="stLinkButton"] * {
    color: #1e3a8a !important;
    font-weight: 700 !important;
}
div[data-testid="stDownloadButton"] > button:hover,
button[kind="secondary"]:hover,
a[data-testid="stLinkButton"]:hover {
    background-color: #eff6ff !important;
    color: #172554 !important;
    border-color: #172554 !important;
}
button[kind="primary"] * {
    color: #ffffff !important;
    font-weight: 700 !important;
}

/* Tableaux DataFrame */
div[data-testid="stDataFrame"] {
    border: 1px solid #cbd5e1 !important;
    border-radius: 10px !important;
    overflow: hidden !important;
}
</style>
""", unsafe_allow_html=True)

def _render_btaq_rotating_banner():
    st.markdown('<style>[data-testid="stElementContainer"]:has(style), [data-testid="stElementContainer"]:has(iframe[height="0"]) { display: none !important; margin: 0 !important; padding: 0 !important; } .block-container { padding-top: 0.35rem !important; padding-bottom: 5.5rem !important; }</style>', unsafe_allow_html=True)
    _slides = [
        ("🌐", "VISION<br>2026", "SOUVERAINETÉ ANALYTIQUE & INTELLIGENCE COLLECTIVE", "Décentralisez la décision économique avec <span style='color:#D4AF37;'>&#946;</span>TAQ<span style='color:#10B981;'>.AI</span>", "Donnez à chaque épargnant, PME et institutionnel tunisien les mêmes outils quantitatifs que les salles de marchés : 83 actions BVMT & 108 OPCVM.", "Explorer &#946;TAQ.AI"),
        ("⚖️", "ACCÈS<br>PRO", "INCLUSION FINANCIÈRE & PÉDAGOGIE QUANTITATIVE", "Démocratisez le monde de la finance en Tunisie", "Analyse quantitative, Académie CFA et simulation de portefeuille accessibles à tous sans barrière technique sur www.btaq.tn.", "Démarrer Gratuitement"),
        ("📈", "MONTE<br>CARLO", "IA PRÉVISIONNELLE CALIBRÉE SUR LA BVMT", "Modélisez l'incertitude avec 1 500 scénarios stochastiques", "Projections J+10 bornées aux seuils de réservation BVMT (&plusmn;6,09 %), amortissement bayésien et calcul du point mort net après frais.", "Tester l'IA Prévisionnelle"),
        ("📐", "MARKO<br>WITZ", "INGÉNIERIE DE PORTEFEUILLE & GESTION DU RISQUE", "Optimisez le couple Rendement / Risque sous contrainte UCITS", "Matrice de covariance à lissage partiel (&lambda; = 0,4), ratios Sharpe & Sortino, VaR 95 % et filtrage strict de liquidité BVMT.", "Optimiser mon Portefeuille"),
        ("🏛️", "LOI FIN.<br>2026", "OPTIMISATION FISCALE IRPP & COMPTE ÉPARGNE ACTIONS", "Transformez votre impôt en capital productif avec le CEA", "Calculateur instantané du versement optimal (économie IRPP jusqu'à 55 %) et sélection des meilleurs FCP CEA éligibles (&ge; 80 % BVMT).", "Simuler mon Gain CEA"),
        ("🛡️", "CMF<br>RISQUE", "CONFORMITÉ RÉGLEMENTAIRE & PROTECTION DE L'ÉPARGNANT", "Investissez avec la discipline des gérants institutionnels", "Contrôle automatique de la règle 5/10/40, alertes de concentration (&gt; 10 %) et diagnostic de profondeur d'historique (&ge; 40 séances).", "Auditer mon Portefeuille"),
        ("🎓", "CAMPUS<br>2026", "COMPÉTITION NATIONALE DE GESTION DE PORTEFEUILLE", "Challenge Boursier <span style='color:#D4AF37;'>&#946;</span>TAQ<span style='color:#10B981;'>.AI</span> &mdash; 10 000 TND Virtuels", "Spécial Étudiants Finance, Gestion, Commerce & Économie &bull; Cotations BVMT & 108 OPCVM en temps réel &bull; Certificat PFE.", "Inscription Gratuite"),
    ]
    _qp_page = str(st.query_params.get("page", "")) if hasattr(st, "query_params") else ""
    _sig = f"{_qp_page}_{st.session_state.get('public_view','')}_{st.session_state.get('user_role','')}"
    if st.session_state.get("_btaq_last_sig") != _sig:
        st.session_state["_btaq_last_sig"] = _sig
        st.session_state["_btaq_slide_idx"] = (int(st.session_state.get("_btaq_slide_idx", -1)) + 1) % len(_slides)
    if "Portefeuille" in _qp_page:
        _ico, _badge, _sup, _tit, _sub, _cta = (
            "💼",
            "PORTEFEUILLE<br>BVMT",
            "PILOTAGE PATRIMONIAL &amp; ANALYSE QUANTITATIVE",
            "Pilotez chaque dinar sur la BVMT avec une précision institutionnelle",
            "Suivi multi-comptes CTO &amp; CEA, valorisation temps réel des 83 actions BVMT &amp; 108 OPCVM.",
            "Explorer &beta;TAQ.AI &bull; www.btaq.tn",
        )
    else:
        _ico, _badge, _sup, _tit, _sub, _cta = _slides[int(st.session_state.get("_btaq_slide_idx", 0)) % len(_slides)]
    st.markdown(f'<div class="btaq-mob-banner" style="background:linear-gradient(135deg, #F8FAFC 0%, #E2E8F0 100%); border:1px solid #CBD5E1; border-left:5px solid #1E40AF; padding-left:118px !important; border-radius:14px; padding:26px 32px; display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:18px; box-shadow:0 8px 24px rgba(11,25,44,0.22); margin-bottom:14px;"><div class="btaq-mob-banner-hdr" style="display:none;"><span>&#9656; {_sup} (Cliquer pour d&eacute;plier / replier)</span><span>&#9662;</span></div><div class="btaq-mob-banner-body"><div style="display:flex; align-items:center; gap:20px; flex:1; min-width:300px;"><div style="background:rgba(212,175,55,0.18); border:2px solid #D4AF37; color:#D4AF37; font-size:13px; font-weight:900; padding:12px 16px; border-radius:10px; letter-spacing:1px; text-transform:uppercase; text-align:center;">{_ico}<br>{_badge}</div><div><div style="color:#1E40AF; font-size:12px; font-weight:800; letter-spacing:1px; text-transform:uppercase; margin-bottom:5px;">{_sup}</div><div style="color:#0F172A; font-size:22px; font-weight:900; letter-spacing:0.3px; line-height:1.25; margin-bottom:6px;">{_tit}</div><div style="color:#334155; font-size:14px; line-height:1.45;">{_sub}</div></div></div><div style="background:#10B981; color:#FFFFFF; font-size:14px; font-weight:800; padding:13px 22px; border-radius:10px; letter-spacing:0.4px; white-space:nowrap; box-shadow:0 4px 12px rgba(16,185,129,0.35);">{_cta} &bull; www.btaq.tn</div></div></div>', unsafe_allow_html=True)

_is_pf_pg = "Portefeuille" in str(st.query_params.get("page") or st.session_state.get("main_mod_radio") or "")
_render_btaq_rotating_banner()
import re as _re_pg
def _clean_pg_title(s):
    s = _re_pg.sub(r"^[^A-Za-z0-9\u00C0-\u017F]+", "", str(s or "")).strip()
    return _re_pg.sub(r"\s*\(\d+\)$", "", s).strip() or "Accueil"
_pv_map = {"landing": "Accueil", "login": "Connexion", "register": "Inscription"}
_cur_pg_title = _clean_pg_title(st.query_params.get("page") or st.session_state.get("main_mod_radio")) if st.session_state.get("auth_user") else _pv_map.get(st.session_state.get("public_view", "landing"), "Accueil")
if not st.session_state.get("auth_user") and not st.query_params.get("sid"):
    st.markdown("""<style>
        
        div[data-testid="stAppViewContainer"] div.block-container{padding-top:1.2rem!important}div:has(> .ct-menu-anchor) ~ div:has(div[data-testid="stPopover"]) div[data-testid="stPopover"], div:has(.ct-menu-anchor) + div div[data-testid="stPopover"]{position:fixed!important;top:12px!important;left:14px!important;right:auto!important;bottom:auto!important;z-index:999999!important;width:fit-content!important}
        div[data-testid="stPopover"] button,
        div[data-testid="stPopover"] button > div{
            background:rgba(255,255,255,0.15)!important;
            background-color:rgba(255,255,255,0.15)!important;
            backdrop-filter:blur(8px)!important;
            -webkit-backdrop-filter:blur(8px)!important;
        }
        div[data-testid="stPopoverBody"],
        div[data-testid="stPopoverBody"] > div{
            background:rgba(255,255,255,0.45)!important;
            background-color:rgba(255,255,255,0.45)!important;
            backdrop-filter:blur(10px)!important;
            -webkit-backdrop-filter:blur(10px)!important;
        }
        div[data-testid="stPopover"] > button,
        div[data-testid="stPopover"] > button[data-testid="stPopoverButton"]{
            background:rgba(255,255,255,0.12)!important;
            backdrop-filter:blur(6px)!important;
            -webkit-backdrop-filter:blur(6px)!important;
            border:1.5px solid rgba(212,175,55,0.65)!important;
            border-radius:10px!important;
            font-weight:700!important;
            padding:5px 12px!important;
            box-shadow:0 2px 10px rgba(11,25,44,0.12)!important;
        }
        div[data-testid="stPopover"] > button:hover{
            background:rgba(255,255,255,0.28)!important;
            border-color:#D4AF37!important;
        }
        div:has(.ct-menu-anchor) + div div[data-testid="stPopover"] > button:hover{
            border-color:#F5D061!important;color:#F5D061!important;
        }
        div[data-testid="stPopoverBody"]:not(:has(input)){
            width:230px!important;min-width:230px!important;max-width:230px!important;
        }
        </style><div class="ct-menu-anchor" style="display:none;"></div>""", unsafe_allow_html=True)
    _curr_pv = st.session_state.get("public_view") or st.query_params.get("view") or "landing"
    if _curr_pv != "landing":
        with st.popover("☰ Menu"):
            if st.button("📊 Vitrine BVMT", key="vm_vitrine", use_container_width=True):
                st.session_state["public_view"] = "landing"
                st.rerun()
            if st.button("🧮 Simulateur CEA", key="vm_cea", use_container_width=True):
                st.session_state["public_view"] = "sim_cea"
                st.rerun()
            if st.button("✨ Créer un compte", key="vm_reg", type="primary", use_container_width=True):
                st.session_state["public_view"] = "register"
                st.rerun()
            if st.button("🔐 Se connecter", key="vm_log", use_container_width=True):
                st.session_state["public_view"] = "login"
                st.rerun()
elif False:
    import time as _t_sb
    st.components.v1.html(
        f"<!-- {_t_sb.time_ns()} -->" + """
        <script>
        (function() {
            const doc = window.parent.document;
            const selectors = [
                '[data-testid="stExpandSidebarButton"]',
                '[data-testid="stSidebarCollapsedControl"] button',
                '[data-testid="collapsedControl"] button',
                '[data-testid="stSidebarCollapseButton"] button',
                'button[data-testid="stBaseButton-headerNoPadding"]',
                'header[data-testid="stHeader"] button'
            ];
            for (const sel of selectors) {
                const btn = doc.querySelector(sel);
                if (btn) { btn.click(); return; }
            }
            const sb = doc.querySelector('section[data-testid="stSidebar"]');
            if (sb) {
                const isClosed = sb.getAttribute('aria-expanded') === 'false';
                sb.setAttribute('aria-expanded', isClosed ? 'true' : 'false');
                sb.style.transform = isClosed ? 'none' : '';
                sb.style.marginLeft = isClosed ? '0px' : '';
            }
        })();
        </script>
        """,
        height=0,
    )
st.markdown("""<style>header[data-testid='stHeader']{background:transparent !important;}.block-container,.stMainBlockContainer{padding-top:0.2rem !important;}.main-header{display:none !important;}div[data-testid='stElementContainer']:has(.main-header),div[data-testid='stElementContainer']:has(.ct-menu-anchor),div[data-testid='stElementContainer']:has(> div[data-testid='stMarkdownContainer'] > style:only-child),div[data-testid='stElementContainer']:has(iframe[height='0']),div[data-testid='stElementContainer']:has([data-testid='stPopover']),div[data-testid='stElementContainer']:has(iframe),div[data-testid='stElementContainer']:has(.stEmpty),div[data-testid='stElementContainer']:empty{display:none !important;margin:0 !important;padding:0 !important;height:0 !important;min-height:0 !important;}@media(min-width:769px){.bvmt-mobile-tabbar{display:none !important;}}div[data-testid='stElementContainer']:has(iframe[height='0']){display:none !important;margin:0 !important;padding:0 !important;}section[data-testid='stMain'] > div.block-container,[data-testid='stMainBlockContainer'],.block-container,.stMainBlockContainer{max-width:100% !important;width:100% !important;padding-left:1.25rem !important;padding-right:1.25rem !important;padding-top:0.25rem !important;margin-top:0 !important;margin-left:0 !important;}div[class*='viewerBadge'],a[class*='viewerBadge'],[data-testid='manage-app-button'],footer{display:none !important;width:0 !important;height:0 !important;visibility:hidden !important;pointer-events:none !important;}.bvmt-mobile-tabbar{z-index:2147483647 !important;bottom:58px !important;}@media(max-width:768px){[data-testid='stPopover']{display:none !important;}section[data-testid='stMain'] > div.block-container{padding-bottom:135px !important;}}</style>""", unsafe_allow_html=True)
st.markdown("""
<div class="main-header" style="background:linear-gradient(135deg, #0B192C 0%, #162E4D 100%); border-left:5px solid #D4AF37; padding:18px 24px; border-radius:12px;">
    <div style="display:flex; align-items:center; gap:14px; margin-bottom:6px;"><svg width="46" height="46" viewBox="0 0 64 64" xmlns="http://w3.org"><rect width="64" height="64" rx="14" fill="#0B192C" stroke="#D4AF37" stroke-width="2.5"/><text x="11" y="47" font-family="Georgia, serif" font-size="44" font-weight="bold" fill="#D4AF37">&#946;</text><line x1="39" y1="15" x2="39" y2="31" stroke="#10B981" stroke-width="2"/><rect x="36.5" y="19" width="5" height="8" fill="#10B981" rx="1"/><line x1="47" y1="21" x2="47" y2="43" stroke="#D4AF37" stroke-width="2"/><rect x="44.5" y="26" width="5" height="11" fill="#D4AF37" rx="1"/></svg><div><div style="font-size:28px; font-weight:900; letter-spacing:0.8px; line-height:1.1;"><span style="color:#D4AF37;">&#946;</span><span style="color:#FFFFFF;">TAQ</span><span style="color:#10B981;">.AI</span></div><div style="font-size:12.5px; font-weight:600; color:#CBD5E1; letter-spacing:0.4px;">Bourse, Technologie &amp; Analyse Quantitative &bull; Tunisie &bull; MENA &bull; Afrique</div></div></div>
    <p style="margin:6px 0 0 0; color:#E2E8F0; font-size:13.5px;">Plateforme d'aide &agrave; la d&eacute;cision, gestion de portefeuille Markowitz et analyse quantitative des march&eacute;s (BVMT, OPCVM, MENA &amp; Afrique)</p>
</div>
""", unsafe_allow_html=True)

import importlib, auth_manager
pass # auth_manager deja charge
auth_manager.init_auth_db()

def _init_session_store():
    import sqlite3 as _sq_s
    _c = _sq_s.connect('data/bvmt.db')
    _c.execute('CREATE TABLE IF NOT EXISTS user_sessions (token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, created_at REAL NOT NULL)')
    _c.commit(); _c.close()

def _hash_session_token(tok: str) -> str:
    return _hl_sec.sha256(str(tok).encode('utf-8')).hexdigest()

def _create_persistent_session(user_dict):
    if not user_dict or 'id' not in user_dict: return
    try:
        import secrets as _sec, time as _tm, sqlite3 as _sq_s
        _init_session_store()
        tok = _sec.token_urlsafe(24)
        _c = _sq_s.connect('data/bvmt.db')
        _c.execute('DELETE FROM user_sessions WHERE created_at < ?', (_tm.time() - 604800,))
        _c.execute('INSERT INTO user_sessions (token, user_id, created_at) VALUES (?, ?, ?)', (_hash_session_token(tok), int(user_dict['id']), _tm.time()))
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
        srow = _c.execute('SELECT user_id, created_at FROM user_sessions WHERE token = ?', (_hash_session_token(str(tok)),)).fetchone()
        if srow and (_tm.time() - float(srow["created_at"])) < 604800:
            _c.execute("UPDATE user_sessions SET created_at = ? WHERE token = ?", (_tm.time(), _hash_session_token(str(tok))))
            _c.commit()
            urow = _c.execute('SELECT * FROM users WHERE id = ? AND is_active = 1', (int(srow['user_id']),)).fetchone()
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
            _c.execute('DELETE FROM user_sessions WHERE token IN (?, ?)', (_hash_session_token(str(tok)), str(tok)))
            _c.commit(); _c.close()
        if 'sid' in st.query_params: del st.query_params['sid']
    except Exception: pass

_restore_persistent_session()
import time as _t_sess
_now_ts = _t_sess.time()
_last_ts = st.session_state.get("last_activity_ts")
if st.session_state.get("auth_user") is not None and _last_ts is not None and (_now_ts - float(_last_ts)) > 900:
    _clear_persistent_session()
    st.session_state["auth_user"] = None
    for _qp_k in ("login", "sid"):
        if _qp_k in st.query_params: del st.query_params[_qp_k]
    st.session_state["public_view"] = "login"
    st.session_state["_session_expired_notice"] = True
st.session_state["last_activity_ts"] = _now_ts
if st.session_state.pop("_session_expired_notice", False):
    st.warning("\u23f0 Votre session a expir\u00e9 apr\u00e8s 15 minutes d'inactivit\u00e9. Veuillez vous reconnecter.")

if "auth_user" not in st.session_state or st.session_state["auth_user"] is None:
    if st.query_params.get("page") == "Mon_Compte":
        st.session_state["public_view"] = "login"
    elif st.query_params.get("page") == "Simulateur":
        st.session_state["public_view"] = "sim_cea"
    elif st.query_params.get("view") in ("landing", "sim_cea", "register", "login"):
        if st.session_state.get("_last_qp_view") != st.query_params.get("view"):
            st.session_state["public_view"] = st.query_params.get("view")
            st.session_state["_last_qp_view"] = st.query_params.get("view")
    elif "public_view" not in st.session_state:
        st.session_state["public_view"] = "landing"

    # Barre supérieure publique
    top_c1, top_c2, top_c3 = st.columns([3.8, 0.2, 1.2])
    with top_c1:
        import datetime as _dt_hdr
        _now_tn = _dt_hdr.datetime.now(_dt_hdr.timezone(_dt_hdr.timedelta(hours=1)))
        _is_open = (_now_tn.weekday() < 5) and ((9, 0) <= (_now_tn.hour, _now_tn.minute) <= (14, 10))
        _badge_bg = "#DCFCE7" if _is_open else "#FEF2F2"
        _badge_brd = "#86EFAC" if _is_open else "#FECACA"
        _badge_col = "#15803D" if _is_open else "#B91C1C"
        _badge_dot = "#16A34A" if _is_open else "#DC2626"
        _hm_tn = _now_tn.strftime("%H:%M")
        _badge_txt = f"S\u00e9ance BVMT : OUVERTE ({_hm_tn} Tunis)" if _is_open else f"S\u00e9ance BVMT : FERM\u00c9E ({_hm_tn} Tunis)"
        st.markdown(f'''
        <div style="display:flex; flex-wrap:wrap; align-items:center; gap:10px; padding-top:2px;">
            <span style="display:inline-flex;align-items:center;font-size:1.9rem;font-weight:800;color:#0F172A;letter-spacing:-0.02em;"><svg width="34" height="34" viewBox="0 0 64 64" xmlns="http://w3.org" style="vertical-align:middle;margin-right:8px;"><rect width="64" height="64" rx="14" fill="#0B192C" stroke="#D4AF37" stroke-width="2.5"/><text x="11" y="47" font-family="Georgia, serif" font-size="44" font-weight="bold" fill="#D4AF37">&#946;</text><line x1="39" y1="15" x2="39" y2="31" stroke="#10B981" stroke-width="2"/><rect x="36.5" y="19" width="5" height="8" fill="#10B981" rx="1"/><line x1="47" y1="21" x2="47" y2="43" stroke="#D4AF37" stroke-width="2"/><rect x="44.5" y="26" width="5" height="11" fill="#D4AF37" rx="1"/></svg>βTAQ.AI</span>
            <span style="display:inline-flex; align-items:center; gap:6px; background:{_badge_bg}; color:{_badge_col}; border:1.5px solid {_badge_brd}; border-radius:999px; padding:4px 12px; box-shadow:0 1px 4px rgba(15,23,42,0.06); font-size:11.5px; font-weight:700;">
                <span style="width:7px; height:7px; border-radius:50%; background:{_badge_dot}; display:inline-block;"></span>
                {_badge_txt}
            </span>
        </div>
        <div style="display:flex; flex-wrap:wrap; gap:8px; margin-top:6px; font-size:11.5px; font-weight:600; color:#334155;">
            <span style="background:#EFF6FF; color:#1D4ED8; border:1px solid #BFDBFE; padding:2px 9px; border-radius:6px;">🤖 IA Prévisionnelle</span>
            <span style="background:#F0FDF4; color:#15803D; border:1px solid #BBF7D0; padding:2px 9px; border-radius:6px;">💼 Simulateur CTO / CEA</span>
            <span style="background:#F8FAFC; color:#334155; border:1px solid #CBD5E1; padding:2px 9px; border-radius:6px;">🎓 Académie CFA</span>
        </div>
        ''', unsafe_allow_html=True)
    with top_c3:
        st.link_button("🏛️ Bourse de Tunis (Live)", "https://tunis-stockexchange.com/market-watch", type="primary", width='stretch')

    st.markdown("---")

    _pv_top = st.session_state.get("public_view", "landing")
    if _pv_top == "landing":
        st.markdown('<style>@media(max-width:768px){.st-key-top_pub_login,.st-key-top_pub_reg,.st-key-top_pub_sim,.st-key-top_pub_home,div[data-testid="stHorizontalBlock"]:has(.st-key-top_pub_login){display:none!important;}}</style>', unsafe_allow_html=True)
    _qb1, _qb2, _qb3 = st.columns([1.2, 1.2, 1.0])
    if _qb1.button("\U0001f510 Se connecter (Espace Abonn\u00e9)", key="top_pub_login", type="primary" if _pv_top != "login" else "secondary", use_container_width=True):
        st.session_state["public_view"] = "login"; st.session_state["_last_qp_view"] = "login"; st.query_params["view"] = "login"; st.rerun()
    if _qb2.button("\u2728 Cr\u00e9er un compte", key="top_pub_reg", type="primary" if _pv_top == "register" else "secondary", use_container_width=True):
        st.session_state["public_view"] = "register"; st.session_state["_last_qp_view"] = "register"; st.query_params["view"] = "register"; st.rerun()
    if _pv_top == "landing":
        if _qb3.button("\U0001f9ee Simulateur CEA", key="top_pub_sim", use_container_width=True):
            st.session_state["public_view"] = "sim_cea"; st.session_state["_last_qp_view"] = "sim_cea"; st.query_params["view"] = "sim_cea"; st.rerun()
    elif _qb3.button("\U0001f3e0 Accueil", key="top_pub_home", use_container_width=True):
        st.session_state["public_view"] = "landing"; st.session_state["_last_qp_view"] = None; st.query_params.pop("view", None); st.rerun()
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
                pass  # Synchro geree uniquement par le thread planifie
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
                        f'<strong style="color:#ffffff;">{_tk}</strong> '
                        f'<span style="color:#f1f5f9;">{_c1:,.3f}</span> '
                        f'<span style="color:{_col}; font-weight:600;">{_arr} ({_pct:+.2f}%)</span>'
                        f'</span>'
                    )
                if _spans:
                    _joined = "".join(_spans)
                    _ticker_items_html = _joined + _joined
            _ct.close()
        except Exception:
            _ticker_items_html = ""

        if _ticker_items_html:
            st.markdown(f"""
            <style>
            @keyframes bvmtTickerScroll {{
                0% {{ transform: translateX(0); }}
                100% {{ transform: translateX(-50%); }}
            }}
            .bvmt-ticker-wrap {{
                width: 100%;
                overflow: hidden;
                background: #0b132b;
                border-bottom: 2px solid #1e3a8a;
                padding: 8px 0;
                margin-bottom: 12px;
                border-radius: 6px;
                font-family: 'Segoe UI', sans-serif;
                font-size: 0.86rem;
            }}
            .bvmt-ticker-track {{
                display: inline-block;
                white-space: nowrap;
                animation: bvmtTickerScroll 160s linear infinite;
            }}
            .bvmt-ticker-wrap:hover .bvmt-ticker-track {{
                animation-play-state: paused;
            }}
            </style>
            <div class="bvmt-ticker-wrap" title="Survolez pour mettre en pause le defilement">
                <div class="bvmt-ticker-track">{_ticker_items_html}</div>
            </div>
            """, unsafe_allow_html=True)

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

        # Auto-synchronisation automatique toutes les 15 minutes
        try:
            import sqlite3 as _sq_auto
            from datetime import datetime as _dt_auto
            with _sq_auto.connect("data/bvmt.db") as _ca:
                _last_r = _ca.execute("SELECT MAX(run_at) FROM sync_logs WHERE status='SUCCESS'").fetchone()
            _need_sync = True
            if _last_r and _last_r:
                _last_dt = _dt_auto.strptime(str(_last_r)[:19], "%Y-%m-%d %H:%M:%S")
                if (_dt_auto.now() - _last_dt).total_seconds() < 900:
                    _need_sync = False
            if _need_sync:
                import daily_sync as _ds_auto
                _ds_auto.run_daily_bvmt_sync()
                st.cache_data.clear()
        except Exception:
            pass

        @st.cache_data(ttl=15, show_spinner=False)
        def _get_official_central_book():
            import importlib, market_sync
            importlib.reload(market_sync)
            return market_sync.fetch_bvmt_central_book()

        def _sync_realtime_ws_to_db():
            try:
                import bvmt_ws_official as _ws_rt, sqlite3 as _sq_rt
                from datetime import datetime as _dt_rt
                _ws_d = _ws_rt.fetch_official_bvmt_ws(ttl=15) or {}
                _acts = _ws_d.get('actions') or []
                if not _acts: return _ws_d
                _today = _dt_rt.now().strftime('%Y-%m-%d')
                _sig = tuple((a.get('marketMnemo'), a.get('marketLastTradePrice'), a.get('marketQuantity')) for a in _acts)
                if st.session_state.get('_last_ws_sig') != _sig:
                    with _sq_rt.connect('data/bvmt.db', timeout=10) as _c:
                        for _a in _acts:
                            _tk = str(_a.get('marketMnemo') or '').strip().upper()
                            _cl = float(_a.get('marketLastTradePrice') or _a.get('marketReferencePrice') or 0)
                            if not _tk or _cl <= 0: continue
                            _op = float(_a.get('marketOpenPrice') or _cl) or _cl
                            _hi = max(float(_a.get('marketHighPrice') or _cl), _cl, _op)
                            _lo = min(float(_a.get('marketLowPrice') or _cl) or _cl, _cl, _op)
                            _vo = float(_a.get('marketQuantity') or 0)
                            _c.execute('DELETE FROM prices WHERE UPPER(ticker)=? AND date=?', (_tk, _today))
                            _c.execute('INSERT INTO prices(ticker,date,open,high,low,close,volume) VALUES(?,?,?,?,?,?,?)', (_tk,_today,_op,_hi,_lo,_cl,_vo))
                    st.session_state['_last_ws_sig'] = _sig
                    st.cache_data.clear()
                return _ws_d
            except Exception:
                return {}

        _ws_live_snapshot = _sync_realtime_ws_to_db()

        _off_book = _get_official_central_book()
        _actives_str = f"{_tot_cnt} / 75"
        if _off_book.get("ok"):
            if _off_book.get("tunindex"):
                _tun_val = str(_off_book["tunindex"])
            if _off_book.get("tunindex_var"):
                _tun_var = str(_off_book["tunindex_var"])
            if _off_book.get("capitaux"):
                _vol_tot = _off_book["capitaux"]
            if _off_book.get("hausses") is not None:
                _up_cnt = _off_book["hausses"]
            if _off_book.get("baisses") is not None:
                _dn_cnt = _off_book["baisses"]
            if _off_book.get("actives"):
                _actives_str = _off_book["actives"].replace("/", " / ")

        st.markdown("<style>div[data-testid=\"stMetric\"]{min-height:114px;display:flex;flex-direction:column;justify-content:space-between;}</style>", unsafe_allow_html=True)
        _mc1, _mc2, _mc3, _mc4, _mc5 = st.columns(5)
        _mc1.metric("\U0001f4c8 TUNINDEX", f"{_tun_val}", f"{_tun_var}")
        _mc2.metric("\U0001f4b0 Volume S\u00e9ance (MDT)", (f"{_vol_tot / 1_000_000:,.2f}" if _vol_tot > 100000 else (f"{_vol_tot / 1000:,.2f}" if _vol_tot > 200 else f"{_vol_tot:,.2f}")).replace(",", " ").replace(".", ",") + " MDT" if _vol_tot > 0 else "Cl\u00f4ture EOD")
        _mc3.metric("\U0001f7e2 Hausses", f"{_up_cnt}")
        _mc4.metric("\U0001f534 Baisses", f"{_dn_cnt}")
        _mc5.metric("\U0001f3db\ufe0f Valeurs Suivies / BVMT", _actives_str)
        try:
            import sqlite3 as _sq_sync
            with _sq_sync.connect("data/bvmt.db") as _cs:
                _row_s = _cs.execute("SELECT MAX(run_at) FROM sync_logs WHERE status='SUCCESS'").fetchone()
                if _row_s and _row_s[0]:
                    _sync_dt = _row_s[0]
        except Exception:
            pass
        if _sync_dt:
            _etat_lbl = "\U0001f7e2 S\u00e9ance en cours : les valeurs s'affichent en direct (Flux Officiel Temps R\u00e9el BVMT)" if _is_open else "\U0001f512 March\u00e9 cl\u00f4tur\u00e9 : les valeurs affich\u00e9es repr\u00e9sentent l'\u00e9tat de cl\u00f4ture de la derni\u00e8re s\u00e9ance"
            _dot_e = "#10B981" if _is_open else "#D4AF37"
            st.markdown(f'<div style="background:#F8FAFC;border:1px solid #CBD5E1;border-left:4px solid {_dot_e};color:#0B192C;border-radius:8px;padding:7px 12px;margin:4px 0 8px 0;font-size:12.5px;font-weight:600;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;"><span>{_etat_lbl}</span><span style="font-size:12px;font-weight:600;color:#334155;">\u23f1\ufe0f Derni\u00e8re mise \u00e0 jour : <b>{_sync_dt}</b> &nbsp;\u2022&nbsp; \u2139\ufe0f Flux Officiel Temps R\u00e9el BVMT</span></div>', unsafe_allow_html=True)

        import importlib, bvmt_market_card
        importlib.reload(bvmt_market_card)
        bvmt_market_card.render_bvmt_market_card()
        import landing_page
        import importlib; importlib.reload(landing_page)
        landing_page.render_public_vitrine()
        st.markdown("""<style>@media (max-width: 768px) { div[data-testid="stVerticalBlock"] > div:has(.ct-menu-anchor) + div div[data-testid="stPopover"] { position: fixed !important; bottom: 10px !important; right: 14px !important; top: auto !important; left: auto !important; width: calc(25vw - 10px) !important; height: 54px !important; z-index: 1000010 !important; opacity: 1 !important; pointer-events: auto !important; } div[data-testid="stVerticalBlock"] > div:has(.ct-menu-anchor) + div div[data-testid="stPopover"] button { height: 64px !important; padding-top: 24px !important; width: 100% !important; height: 54px !important; background: transparent !important; border: none !important; color: #cbd5e1 !important; font-size: 11px !important; font-weight: 600 !important; box-shadow: none !important; padding: 0 !important; } div[data-testid="stVerticalBlock"] > div:has(.ct-menu-anchor) + div div[data-testid="stPopover"] button svg { display: none !important; } div[data-testid="stVerticalBlock"] > div:has(.ct-menu-anchor) + div div[data-testid="stPopover"] button p { font-size: 11px !important; color: #cbd5e1 !important; margin: 0 !important; } iframe[title*="vitrine_assistant"], div:has(> iframe[height="46"]) { bottom: 84px !important; } }</style>""", unsafe_allow_html=True)
        _pv = st.session_state.get("public_view", "landing")
        st.markdown(f"""<nav class="bvmt-mobile-tabbar"><a class="{'active' if _pv=='landing' else ''}" href="?view=landing" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><path d="M3 10.5L12 3l9 7.5"/><path d="M5 9.5V20h14V9.5"/><path d="M9.5 20v-6h5v6"/></svg><span>Accueil</span></a><a class="{'active' if _pv=='sim_cea' else ''}" href="?view=sim_cea" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><rect x="4" y="2" width="16" height="20" rx="3"/><line x1="8" y1="6" x2="16" y2="6"/><line x1="8" y1="11" x2="10" y2="11"/><line x1="14" y1="11" x2="16" y2="11"/></svg><span>Simul. CEA</span></a><a class="{'active' if _pv=='register' else ''}" href="?view=register" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><line x1="19" y1="8" x2="19" y2="14"/><line x1="22" y1="11" x2="16" y2="11"/></svg><span>Inscription</span></a><a class="{'active' if _pv=='login' else ''}" href="?view=login" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><circle cx="12" cy="8" r="4"/><path d="M4 20c1.8-3.8 5-5.5 8-5.5s6.2 1.7 8 5.5"/></svg><span>Connexion</span></a></nav>""", unsafe_allow_html=True)
        st.stop()

    elif st.session_state["public_view"] == "sim_cea":
        import cea_simulator
        cea_simulator.render_public_cea_simulator()
        st.markdown((lambda _sq, _cp: f"""<nav class="bvmt-mobile-tabbar"><a class="{'active' if (_cp in ('', 'Accueil') and not st.query_params.get('view')) else ''}" href="?page=Accueil{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><path d="M3 10.5L12 3l9 7.5"/><path d="M5 9.5V20h14V9.5"/><path d="M9.5 20v-6h5v6"/></svg><span>Accueil</span></a><a class="{'active' if 'IA' in _cp else ''}" href="?page=IA%20Pr%C3%A9visionnelle{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><path d="M12 2v4m0 12v4M4.93 4.93l2.83 2.83m8.48 8.48l2.83 2.83M2 12h4m12 0h4M4.93 19.07l2.83-2.83m8.48-8.48l2.83-2.83"/><circle cx="12" cy="12" r="3"/></svg><span>IA Pro</span></a><a class="{'active' if _cp in ('Simulateur', 'Compte Virtuel') else ''}" href="?view=sim_cea" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><rect x="4" y="2" width="16" height="20" rx="3"/><line x1="8" y1="6" x2="16" y2="6"/><line x1="8" y1="11" x2="10" y2="11"/><line x1="14" y1="11" x2="16" y2="11"/><line x1="8" y1="15" x2="10" y2="15"/><line x1="14" y1="15" x2="16" y2="15"/></svg><span>Simulateur</span></a><a class="{'active' if st.query_params.get('view') in ('login', 'register') else ''}" href="?view=login" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><circle cx="12" cy="8" r="4"/><path d="M4 20c1.8-3.8 5-5.5 8-5.5s6.2 1.7 8 5.5"/></svg><span>Connexion</span></a></nav>""")(f"&sid={st.query_params.get('sid')}" if st.query_params.get('sid') else "", str(st.query_params.get('page', ''))), unsafe_allow_html=True)
        st.stop()
    elif st.session_state["public_view"] == "register":
        import random
        if "captcha_a" not in st.session_state or "captcha_b" not in st.session_state:
            st.session_state["captcha_a"] = random.randint(4, 19)
            st.session_state["captcha_b"] = random.randint(3, 15)
        col_r1, col_r2, col_r3 = st.columns([0.5, 2.0, 0.5])
        with col_r2:
            st.markdown("#### 📝 Créer un compte client (Particulier ou Société)")
            st.markdown("#### 📝 Créer un compte βTAQ.AI — Choisissez votre profil")
            st.caption("Sélectionnez votre catégorie pour adapter votre espace (Challenge Campus 2026, Optimisation Fiscale CEA ou Outils Quantitatifs Pro).")
            PROFILS_BTAQ = [
                "🎓 Étudiant (Finance, Gestion, Commerce, Économie — Challenge Campus 2026)",
                "⚖️ Profession Libérale (Médecin, Avocat, Expert-Comptable, Architecte...)",
                "💼 Salarié / Enseignant / Fonctionnaire",
                "🏦 Opérateur Financier / Société (Courtier, OPCVM, Banque, Entreprise)"
            ]
            target_prof = st.selectbox("Votre profil cible *", PROFILS_BTAQ, key="reg_target_profile")
            acc_type = "Société" if "Opérateur Financier" in target_prof else "Particulier"
            with st.form("register_form"):
                rc1, rc2 = st.columns(2)
                reg_u = rc1.text_input("Identifiant souhaité *", placeholder="ex: karim_invest")
                reg_fn = rc2.text_input("Nom complet / Représentant *", placeholder="ex: Karim Ben Salem")
                reg_email = rc1.text_input("Adresse Email *", placeholder="ex: contact@domaine.tn")
                import importlib, captcha_security as _cap_geo; importlib.reload(_cap_geo)
                _ip_cc, _ip_dial = _cap_geo.detect_ip_country_dial()
                _p1, _p2 = rc2.columns([0.38, 0.62])
                _p1.text_input("Indicatif IP", value=f"{_ip_cc} ({_ip_dial})", disabled=True, key="reg_dial_locked")
                _is_tn = (_ip_dial == "+216")
                _raw_tel = _p2.text_input("Numéro local *", max_chars=10 if _is_tn else 15, placeholder="ex: 98 000 000" if _is_tn else "Numéro local", key="reg_tel_local").strip()
                import re as _re_tel
                _digits_tel = _re_tel.sub(r"\D", "", _raw_tel)
                _fmt_tel = f"{_digits_tel[:2]} {_digits_tel[2:5]} {_digits_tel[5:8]}".strip() if (_is_tn and len(_digits_tel) == 8) else _digits_tel
                reg_phone = f"{_ip_dial} {_fmt_tel}".strip() if _digits_tel else ""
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

                import importlib, captcha_security as _cap_sec; importlib.reload(_cap_sec)
                _cap_user, _otp_code_in = _cap_sec.render_visual_captcha_widget()
                import legal_footer; importlib.reload(legal_footer)
                _consent = legal_footer.render_legal_consent_box()
                if st.form_submit_button("Créer mon compte sécurisé", type="primary", width='stretch'):
                    _otp_pending = bool(st.session_state.get("otp_hash")) and (st.session_state.get("otp_email") == reg_email.strip().lower())
                    _cap_ok, _cap_msg = (True, "OK") if _otp_pending else _cap_sec.verify_visual_captcha(_cap_user)
                    if not _consent.get("accepted"):
                        st.error("⚠️ Acceptez les 6 Chartes de Gouvernance βTAQ.AI (v2.0 - 2026).")
                    elif not _cap_ok:
                        st.error(f"🛡️ {_cap_msg}")
                    elif _ip_dial == "+216" and (len(_digits_tel) != 8 or _digits_tel[0] not in "2345789" or len(set(_digits_tel)) == 1):
                        st.error("📱 Numéro tunisien invalide : saisissez exactement 8 chiffres commençant par 2, 3, 4, 5, 7, 8 ou 9 (ex: 98 123 456).")
                    elif _ip_dial != "+216" and not (6 <= len(_digits_tel) <= 15):
                        st.error("📱 Numéro de téléphone invalide (6 à 15 chiffres requis).")
                    elif not (reg_u.strip() and reg_fn.strip() and reg_email.strip() and reg_addr.strip() and reg_pw):
                        st.error("⚠️ Tous les champs marqués d\'un astérisque (*) sont obligatoires (Identifiant, Nom, Email, Téléphone, Adresse, Mot de passe).")
                    elif len(reg_pw) < 10 or not any(c.isupper() for c in reg_pw) or not any(c.islower() for c in reg_pw) or not any(c.isdigit() for c in reg_pw) or not any(not c.isalnum() for c in reg_pw):
                        st.error("🔒 Mot de passe trop faible : minimum 10 caractères avec 1 majuscule, 1 minuscule, 1 chiffre et 1 caractère spécial.")
                    elif reg_pw != reg_pw2:
                        st.error("Les deux mots de passe ne correspondent pas.")
                    elif not st.session_state.get("otp_hash") or st.session_state.get("otp_email") != reg_email.strip().lower():
                        _sent, _smsg = _cap_sec.send_signup_otp_email(reg_email)
                        if _sent:
                            st.info(f"📩 {_smsg}")
                        else:
                            st.error(f"❌ {_smsg}")
                    else:
                        _otp_ok, _otp_msg = _cap_sec.verify_signup_otp(reg_email, _otp_code_in)
                        if not _otp_ok:
                            st.error(f"📧 {_otp_msg}")
                        else:
                            legal_footer.save_signup_consent_to_db(reg_email, _consent)
                            ok_r, msg_r = auth_manager.register_client_profile(
                                reg_u, reg_fn, reg_pw, acc_type, reg_email, reg_phone, reg_addr, reg_comp, reg_tax, reg_hq, target_prof
                            )
                            if ok_r:
                                _u_obj = auth_manager.authenticate_user(reg_u.strip().lower(), reg_pw)
                                for _k in list(st.session_state.keys()):
                                    if _k.startswith(("reg_", "otp_", "captcha_", "FormSubmitter:")):
                                        del st.session_state[_k]
                                st.session_state["public_view"] = "landing"
                                for _qp in ("page", "sid"):
                                    if _qp in st.query_params:
                                        del st.query_params[_qp]
                                if isinstance(_u_obj, dict) and _u_obj:
                                    st.session_state["auth_user"] = _u_obj
                                    _create_persistent_session(_u_obj)
                                    st.rerun()
                                    import account_recovery as _ar_fp; _ar_fp.render_forgot_password_box()
                                else:
                                    st.session_state["public_view"] = "login"
                                    st.warning("⚠️ Profil enregistré en base, mais l'ouverture automatique de session a échoué (compte inactif ou verrouillé). Veuillez vous connecter ci-dessous.")
                            else:
                                st.error(msg_r)
    try:
        import visitor_analytics as _va_p
        _va_p.track_visit("Visiteur:" + str(st.session_state.get("public_view", "landing")), "visiteur")
    except Exception:
        pass
        import visitor_analytics as _va_ck; _va_ck.render_cookie_banner()
        legal_footer.render_legal_footer()
        st.markdown((lambda _sq, _cp: f"""<nav class="bvmt-mobile-tabbar"><a class="{'active' if (_cp in ('', 'Accueil') and not st.query_params.get('view')) else ''}" href="?page=Accueil{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><path d="M3 10.5L12 3l9 7.5"/><path d="M5 9.5V20h14V9.5"/><path d="M9.5 20v-6h5v6"/></svg><span>Accueil</span></a><a class="{'active' if 'IA' in _cp else ''}" href="?page=IA%20Pr%C3%A9visionnelle{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><path d="M12 2v4m0 12v4M4.93 4.93l2.83 2.83m8.48 8.48l2.83 2.83M2 12h4m12 0h4M4.93 19.07l2.83-2.83m8.48-8.48l2.83-2.83"/><circle cx="12" cy="12" r="3"/></svg><span>IA Pro</span></a><a class="{'active' if _cp in ('Simulateur', 'Compte Virtuel') else ''}" href="?view=sim_cea" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><rect x="4" y="2" width="16" height="20" rx="3"/><line x1="8" y1="6" x2="16" y2="6"/><line x1="8" y1="11" x2="10" y2="11"/><line x1="14" y1="11" x2="16" y2="11"/><line x1="8" y1="15" x2="10" y2="15"/><line x1="14" y1="15" x2="16" y2="15"/></svg><span>Simulateur</span></a><a class="{'active' if st.query_params.get('view') in ('login', 'register') else ''}" href="?view=login" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><circle cx="12" cy="8" r="4"/><path d="M4 20c1.8-3.8 5-5.5 8-5.5s6.2 1.7 8 5.5"/></svg><span>Connexion</span></a></nav>""")(f"&sid={st.query_params.get('sid')}" if st.query_params.get('sid') else "", str(st.query_params.get('page', ''))), unsafe_allow_html=True)
        st.stop()

    else:
        col_l1, col_l2, col_l3 = st.columns([1, 1.4, 1])
        with col_l2:
            st.markdown("## 🔐 Connexion à votre espace")
            if st.session_state.get("_show_fp_box"):
                import account_recovery as _ar_fp
                _ar_fp.render_forgot_password_ui()
                if st.button("← Retour à la connexion", key="btn_back_login", use_container_width=True):
                    st.session_state.pop("_show_fp_box", None)
                    st.rerun()
            with st.form("login_form"):
                u_in = st.text_input("Identifiant, E-mail ou T\u00e9l\u00e9phone", placeholder="Utilisateur, e-mail ou t\u00e9l\u00e9phone")
                p_in = st.text_input("Mot de passe", type="password")
                if st.form_submit_button("Se connecter", type="primary", width='stretch'):
                    user_obj = auth_manager.authenticate_user(u_in, p_in)
                    if user_obj:
                        st.session_state["auth_user"] = user_obj
                        _create_persistent_session(user_obj)
                        db_security.log_security_event(str(user_obj.get("username", "user")), "LOGIN_SUCCESS", f"Role={user_obj.get('role')}")
                        st.rerun()
                    else:
                        db_security.log_security_event(str(u_in or "inconnu")[:40], "LOGIN_FAILURE", "Echec authentification")
                        st.error("Identifiant ou mot de passe incorrect (ou compte suspendu).")
            c_fp, c_reg = st.columns(2)
            with c_fp:
                if st.button("🔑 Mot de passe oublié ?", key="btn_fp_open", use_container_width=True):
                    st.session_state["_show_fp_box"] = True
                    st.rerun()
            with c_reg:
                if st.button("✨ S'inscrire (Gratuit)", key="btn_reg_open", use_container_width=True):
                    st.session_state["public_view"] = "register"
                    st.rerun()
        st.markdown((lambda _sq, _cp: f"""<nav class="bvmt-mobile-tabbar"><a class="{'active' if (_cp in ('', 'Accueil') and not st.query_params.get('view')) else ''}" href="?page=Accueil{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><path d="M3 10.5L12 3l9 7.5"/><path d="M5 9.5V20h14V9.5"/><path d="M9.5 20v-6h5v6"/></svg><span>Accueil</span></a><a class="{'active' if 'IA' in _cp else ''}" href="?page=IA%20Pr%C3%A9visionnelle{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><path d="M12 2v4m0 12v4M4.93 4.93l2.83 2.83m8.48 8.48l2.83 2.83M2 12h4m12 0h4M4.93 19.07l2.83-2.83m8.48-8.48l2.83-2.83"/><circle cx="12" cy="12" r="3"/></svg><span>IA Pro</span></a><a class="{'active' if _cp in ('Simulateur', 'Compte Virtuel') else ''}" href="?view=sim_cea" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><rect x="4" y="2" width="16" height="20" rx="3"/><line x1="8" y1="6" x2="16" y2="6"/><line x1="8" y1="11" x2="10" y2="11"/><line x1="14" y1="11" x2="16" y2="11"/><line x1="8" y1="15" x2="10" y2="15"/><line x1="14" y1="15" x2="16" y2="15"/></svg><span>Simulateur</span></a><a class="{'active' if st.query_params.get('view') in ('login', 'register') else ''}" href="?view=login" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><circle cx="12" cy="8" r="4"/><path d="M4 20c1.8-3.8 5-5.5 8-5.5s6.2 1.7 8 5.5"/></svg><span>Connexion</span></a></nav>""")(f"&sid={st.query_params.get('sid')}" if st.query_params.get('sid') else "", str(st.query_params.get('page', ''))), unsafe_allow_html=True)
        st.stop()

current_user = st.session_state["auth_user"]
try:
    _c_chk_u = sqlite3.connect("data/bvmt.db", timeout=5)
    _u_live = _c_chk_u.execute("SELECT role, is_active, subscription_end FROM users WHERE id = ?", (int(current_user["id"]),)).fetchone()
    if not _u_live or int(_u_live[1] or 0) != 1:
        _c_chk_u.close(); _clear_persistent_session(); st.session_state["auth_user"] = None; st.rerun()
    _live_role, _, _live_exp = _u_live
    if _live_role == "pro" and _live_exp and str(_live_exp)[:10] < datetime.now().strftime("%Y-%m-%d"):
        _c_chk_u.execute("UPDATE users SET role = 'free' WHERE id = ?", (int(current_user["id"]),))
        _c_chk_u.commit(); _live_role = "free"
    _c_chk_u.close()
    if _live_role not in ("admin", "moderator", "pro", "free"):
        _live_role = "free"
    current_user["role"] = _live_role
    st.session_state["auth_user"]["role"] = _live_role
except Exception:
    pass
user_role = current_user["role"] if current_user.get("role") in ("admin", "moderator", "pro", "free") else "free"
ROLE_BADGES = {"admin": "🛡️ Administrateur", "moderator": "🛠️ Modérateur", "institutionnel": "🏛️ Institutionnel", "pro": "⭐ Abonné Pro", "free": "👤 Visiteur"}
st.markdown("""<style>@media(min-width:769px){.bvmt-mobile-tabbar{display:none!important;}}@media(max-width:768px){div[data-testid="stVerticalBlock"] > div:has(.ct-menu-anchor) + div{display:none!important;}}div[data-testid="stVerticalBlock"] > div:has(.ct-menu-anchor) + div{position:fixed!important;top:52px!important;left:16px!important;right:auto!important;bottom:auto!important;z-index:999999!important;width:fit-content!important}div[data-testid="stVerticalBlock"] > div:has(.ct-menu-anchor) + div div[data-testid="stPopover"] > button{border:1.5px solid rgba(212,175,55,0.75)!important;border-radius:10px!important;background:rgba(255,255,255,0.88)!important;backdrop-filter:blur(10px)!important;-webkit-backdrop-filter:blur(10px)!important;color:#0B192C!important;font-weight:700!important;padding:5px 12px!important;box-shadow:0 4px 14px rgba(11,25,44,0.16)!important}div:has(> div > .ct-menu-anchor) + div, div:has(> .ct-menu-anchor) + div, div:has(> div > div > .ct-menu-anchor) + div{position:fixed!important;top:52px!important;left:16px!important;right:auto!important;bottom:auto!important;z-index:999999!important;width:fit-content!important}div:has(> div > .ct-menu-anchor) + div button, div:has(> .ct-menu-anchor) + div button, div:has(> div > div > .ct-menu-anchor) + div button{border:1.5px solid rgba(212,175,55,0.75)!important;border-radius:10px!important;background:rgba(255,255,255,0.88)!important;backdrop-filter:blur(10px)!important;-webkit-backdrop-filter:blur(10px)!important;color:#0B192C!important;font-weight:700!important;padding:5px 12px!important;box-shadow:0 4px 14px rgba(11,25,44,0.16)!important}div[data-testid="stElementContainer"]:has(.ct-menu-anchor)+div[data-testid="stElementContainer"],div[data-testid="stElementContainer"]:has(.ct-menu-anchor)+div[data-testid="stElementContainer"] div[data-testid="stPopover"]{position:fixed!important;top:52px!important;left:16px!important;right:auto!important;bottom:auto!important;z-index:999999!important;width:fit-content!important}div[data-testid="stElementContainer"]:has(.ct-menu-anchor)+div[data-testid="stElementContainer"] div[data-testid="stPopover"]>button{border:1.5px solid rgba(212,175,55,0.75)!important;border-radius:10px!important;background:rgba(255,255,255,0.88)!important;backdrop-filter:blur(10px)!important;-webkit-backdrop-filter:blur(10px)!important;color:#0B192C!important;font-weight:700!important;padding:5px 12px!important;box-shadow:0 4px 14px rgba(11,25,44,0.16)!important}div[data-testid="stAppViewContainer"] :is(h1,h2,h3,h4):not(.main-header *),div[data-testid="stHeading"] :is(h1,h2,h3,h4,span,p),div[data-testid="stSubheader"],div[data-testid="stExpander"] summary p,div[data-testid="stMarkdownContainer"] > :is(h1,h2,h3,h4),table th,caption{color:#0B192C!important;font-weight:700!important}
div[data-testid="stAppViewContainer"] [data-testid="stWidgetLabel"] :is(p,span,label),div[data-testid="stAppViewContainer"] [data-testid="stExpander"] summary,div[data-testid="stAppViewContainer"] [data-testid="stExpander"] summary *,div[data-testid="stAppViewContainer"] [data-testid="stCaptionContainer"] p,div[data-testid="stAppViewContainer"] [data-testid="stMarkdownContainer"]:not(.main-header *) strong{color:#0B192C!important;font-weight:700!important}


div:has(.ct-menu-anchor) + div div[data-testid="stPopover"], div:has(> .ct-menu-anchor) ~ div div[data-testid="stPopover"]:first-of-type{position:fixed!important;top:52px!important;left:16px!important;right:auto!important;bottom:auto!important;z-index:999999!important;width:fit-content!important}
div[data-testid="stPopover"] button,div[data-testid="stPopover"] button > div{background:rgba(255,255,255,0.15)!important;backdrop-filter:blur(8px)!important;-webkit-backdrop-filter:blur(8px)!important}
div[data-testid="stPopoverBody"],div[data-testid="stPopoverBody"] > div{background:rgba(255,255,255,0.65)!important;backdrop-filter:blur(12px)!important;-webkit-backdrop-filter:blur(12px)!important}
div:has(> .ct-menu-anchor) ~ div div[data-testid="stPopover"] > button, div:has(.ct-menu-anchor) + div div[data-testid="stPopover"] > button{border:1.5px solid rgba(212,175,55,0.65)!important;border-radius:10px!important;font-weight:700!important;padding:5px 12px!important;background:rgba(255,255,255,0.88)!important;backdrop-filter:blur(10px)!important;-webkit-backdrop-filter:blur(10px)!important;color:#0B192C!important;box-shadow:0 4px 14px rgba(11,25,44,0.16)!important}
div[data-testid="stPopoverBody"]:not(:has(input)){width:270px!important;min-width:270px!important;max-width:270px!important;max-height:82vh!important;overflow-y:auto!important}
</style>""", unsafe_allow_html=True)
def _is_bvmt_session_open() -> tuple[bool, str]:
    from datetime import datetime
    try:
        from zoneinfo import ZoneInfo
        now = datetime.now(ZoneInfo("Africa/Tunis"))
    except Exception:
        now = datetime.now()
    t_str = now.strftime("%H:%M:%S")
    is_open = now.weekday() < 5 and (8, 55) <= (now.hour, now.minute) <= (14, 25)
    return is_open, t_str

_bvmt_open, _tunis_time = _is_bvmt_session_open()
if _bvmt_open:
    _auto_live = False
    st.sidebar.caption(f"Heure Tunis : `{_tunis_time}` · Flux direct actif")

    @st.fragment(run_every=30)
    def _bvmt_live_ticker_pulse():
        import time, market_sync
        if not st.session_state.get("bvmt_auto_refresh_30s", True):
            return
        open_now, _ = _is_bvmt_session_open()
        if not open_now:
            return
        last_pulse = st.session_state.get("_bvmt_last_pulse", 0.0)
        now_p = time.time()
        if last_pulse == 0.0:
            st.session_state["_bvmt_last_pulse"] = now_p
            return
        if (now_p - last_pulse) >= 28.0:
            st.session_state["_bvmt_last_pulse"] = now_p
            market_sync.fetch_optiq_market_snapshot(force_refresh=True)
            st.rerun()

    if _auto_live:
        _bvmt_live_ticker_pulse()
else:
    pass
import messaging as _msg_mod
_unread_msg = _msg_mod.get_unread_count(int(current_user["id"]), user_role)
_msg_label = f"\U0001f4e9 Messagerie ({_unread_msg})" if _unread_msg > 0 else "\U0001f4e9 Messagerie"
pages_map = {
    "🏠 Accueil & Vue d'ensemble": "Accueil",
    "📈 Marché & risque": "Marché & risque",
    "🏛️ Statistiques Sectorielles": "Statistiques Sectorielles",
    "🏦 OPCVM & SICAV": "OPCVM & SICAV",
    "📰 Point de Presse & Actualité": "Point de Presse & Actualité",
    "🔔 Alertes & Exports PDF/Excel": "Alertes & Exports PDF/Excel",
    "🤖 Agent IA Financier": "Agent IA Financier",
    "🎓 Académie Finance CFA": "Académie Finance CFA",
    "🕯️ Analyse technique": "Analyse technique",
    "⚖️ Comparaison": "Comparaison",
    "📑 Analyse fondamentale": "Analyse fondamentale",
    "🔍 Screening": "Screening",
    "💼 Portefeuille": "Portefeuille",
"🧪 Simulateur Virtuel (CTO / CEA)": "Compte Virtuel",
_msg_label: "Messagerie",
    "🤖 IA Analytique & Prévisionnelle": "IA Prévisionnelle",
    "\U0001f464 Mon Compte": "Mon_Compte", "💳 Abonnement & Paiement": "Abonnement",
**({"👥 Gestion Équipe & Clients": "Admin_Clients", "💳 Abonnements & Messagerie": "Admin_Paiements", "📊 Suivi des Internautes": "Admin_Visiteurs", "⚙️ Administration & Données": "Admin_Data", "💾 Sauvegardes (PC / Cloud / USB)": "Admin_Backup", "🛡️ Sécurité & Anti-Brute Force": "Admin_Securite"} if str((current_user or {}).get("role", "")).lower() == "admin" else {})
}
_ROLE_ALLOWED = {
    'admin': None,
    'moderator': ['Accueil', 'Marché & risque', 'Statistiques Sectorielles', 'OPCVM & SICAV', 'Point de Presse & Actualité', 'Alertes & Exports PDF/Excel', 'Agent IA Financier', 'Alertes & Exports PDF/Excel', 'Agent IA Financier', 'Académie Finance CFA', 'Analyse technique', 'Comparaison', 'Analyse fondamentale', 'Screening', 'Portefeuille', 'IA Prévisionnelle', 'Import des données', 'Compte Virtuel', 'Messagerie', 'Mon_Compte', 'Abonnement'],
    'pro': ['Accueil', 'Marché & risque', 'Statistiques Sectorielles', 'OPCVM & SICAV', 'Point de Presse & Actualité', 'Alertes & Exports PDF/Excel', 'Agent IA Financier', 'Académie Finance CFA', 'Analyse technique', 'Comparaison', 'Analyse fondamentale', 'Screening', 'Portefeuille', 'IA Prévisionnelle', 'Compte Virtuel', 'Messagerie', 'Mon_Compte', 'Abonnement'],
    'free': ['Accueil', 'Marché & risque', 'Statistiques Sectorielles', 'OPCVM & SICAV', 'Point de Presse & Actualité', 'Académie Finance CFA', 'Portefeuille', 'Compte Virtuel', 'Messagerie', 'Mon_Compte', 'Abonnement']
}
_allow = _ROLE_ALLOWED.get(user_role)
if _allow is not None:
    import messaging as _msg_mod
    _unread_msg = _msg_mod.get_unread_count(int(current_user["id"]), user_role)
    _msg_label = f"\U0001f4e9 Messagerie ({_unread_msg})" if _unread_msg > 0 else "\U0001f4e9 Messagerie"
    pages_map = {k: v for k, v in pages_map.items() if v in _allow}
if user_role == "admin":
    _adm_codes = {"Admin_Clients", "Admin_Paiements", "Admin_Visiteurs", "Admin_Data", "Admin_Backup", "Admin_Securite"}
    _qp_raw = st.query_params.get("page", "")
    _in_mkt = (_qp_raw != "Menu_Mobile") and any((_clean_pg_title(k) == _clean_pg_title(_qp_raw) or v == _qp_raw) and v not in _adm_codes for k, v in pages_map.items()) if _qp_raw else False
    _adm_opts = ["\U0001f6e1\ufe0f Console Administration", "\U0001f4ca Espace March\u00e9"]
    import streamlit.components.v1 as _stc_adm
    _conn_ap = sqlite3.connect(DB_PATH if "DB_PATH" in globals() else "data/bvmt.db")
    _prows = _conn_ap.execute("SELECT username, amount_tnd, plan FROM payments WHERE LOWER(COALESCE(status,'')) IN ('pending','en_attente','en attente') ORDER BY id DESC").fetchall()
    _conn_ap.close()
    if _prows:
        _nb_p = len(_prows)
        _tot_p = sum(float(r[1] or 0) for r in _prows)
        _last_u = str(_prows[0][0] or "Client")
        _sid_a = f"&sid={st.query_params.get('sid')}" if st.query_params.get("sid") else ""
        if not st.session_state.get("_adm_pend_toasted"):
            st.toast(f"🔔 {_nb_p} achat(s) en attente de validation ({_tot_p:.3f} TND) !", icon="💳")
            st.session_state["_adm_pend_toasted"] = True
        _stc_adm.html(f"""<script>(function(){{var d=window.parent.document,id='btaq-adm-float-ticket',el=d.getElementById(id);if(!el){{el=d.createElement('a');el.id=id;d.body.appendChild(el);}}el.href='?adm_space=admin&page=Abonnements+%26+Messagerie{_sid_a}';el.target='_self';el.style.cssText='position:fixed;bottom:24px;right:24px;z-index:999999;text-decoration:none;background:linear-gradient(135deg,#991b1b 0%,#b45309 100%);color:#fff;border:2px solid #fde047;border-radius:14px;padding:12px 18px;box-shadow:0 12px 30px rgba(0,0,0,0.42);display:flex;align-items:center;gap:12px;font-family:sans-serif;max-width:370px;';el.innerHTML='<span style="font-size:24px;">🔔</span><span style="display:flex;flex-direction:column;gap:2px;"><span style="font-size:10.5px;font-weight:900;color:#fde047;letter-spacing:.6px;">ALERTE ENCAISSEMENT ADMIN</span><span style="font-size:13.5px;font-weight:800;">{_nb_p} achat(s) en attente ({_tot_p:.3f} TND)</span><span style="font-size:11.5px;color:#fef3c7;">Dernier : <b>{_last_u}</b> • Cliquer pour valider →</span></span>';}})();</script>""", height=0)
    else:
        _stc_adm.html("<script>var el=window.parent.document.getElementById('btaq-adm-float-ticket');if(el)el.remove();</script>", height=0)
    if st.query_params.get("adm_space") in ("admin", "market"):
        st.session_state["admin_space_switch"] = _adm_opts[0] if st.query_params.get("adm_space") == "admin" else _adm_opts[1]
        st.session_state.pop("main_mod_radio", None)
    _adm_opts = ["\U0001f6e1\ufe0f Console Administration", "\U0001f4ca Espace March\u00e9"]; _adm_mode = st.session_state.get("admin_space_switch", _adm_opts[1 if _in_mkt else 0])
    if _adm_mode == "🛡️ Console Administration":
        pages_map = {k: v for k, v in pages_map.items() if v in _adm_codes}
    else:
        pages_map = {k: v for k, v in pages_map.items() if v not in _adm_codes}
_qp_pg = _clean_pg_title(st.query_params.get("page", ""))
_opts_pg = list(pages_map.keys())
_def_idx = next((idx for idx, k in enumerate(_opts_pg) if _clean_pg_title(k) == _qp_pg or pages_map.get(k) == st.query_params.get("page", "")), 0)
if st.query_params.get("page") and st.session_state.get("_last_qp_pg") != _qp_pg:
    _lbl_u = next((k for k in _opts_pg if _clean_pg_title(k) == _qp_pg or pages_map.get(k) == st.query_params.get("page", "")), None)
    if _lbl_u: st.session_state["main_mod_radio"] = _lbl_u
if st.session_state.get("main_mod_radio") not in _opts_pg:
    st.session_state["main_mod_radio"] = _opts_pg[_def_idx]
selected_label = st.session_state["main_mod_radio"]
page = pages_map[selected_label]
if st.query_params.get("page") == "Logout_Mobile":
    st.query_params.clear()
    st.session_state.clear()
    st.rerun()
if st.query_params.get("page") == "Menu_Mobile":
    import urllib.parse as _up_m
    _sq_m = f"&sid={st.query_params.get('sid')}" if st.query_params.get("sid") else ""
    _cards_m = "".join(f"<a href='?page={_up_m.quote(_clean_pg_title(_k))}{_sq_m}' target='_self' style='display:flex;align-items:center;background:#FFFFFF;border:1px solid #CBD5E1;border-radius:10px;padding:9px 10px;color:#0F172A;box-shadow:0 1px 2px rgba(15,23,42,0.05);text-decoration:none;font-weight:600;font-size:12px;line-height:1.25;'>{_k}</a>" for _k in _opts_pg if _clean_pg_title(_k) != "Mon Compte") + "<a href='?page=Logout_Mobile' target='_self' style='display:flex;align-items:center;background:#FEF2F2;border:1px solid #FECACA;border-radius:10px;padding:9px 10px;color:#B91C1C;text-decoration:none;font-weight:700;font-size:12px;line-height:1.25;'>🚪 Se déconnecter</a>"
    _adm_bar = ""
    if user_role == "admin":
        _is_adm_on = (st.session_state.get("admin_space_switch") == _adm_opts[0])
        _s_adm = "background:#0F172A;color:#FFFFFF;font-weight:700;" if _is_adm_on else "background:#0f172a;color:#e2e8f0;border:1px solid #334155;"
        _s_mkt = "background:#0F172A;color:#FFFFFF;font-weight:700;" if not _is_adm_on else "background:#0f172a;color:#e2e8f0;border:1px solid #334155;"
        _adm_bar = f"<div style='display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:10px;'><a href='?page=Menu_Mobile&adm_space=admin{_sq_m}' target='_self' style='{_s_adm}border-radius:10px;padding:9px 8px;text-align:center;text-decoration:none;font-size:12px;'>🛡️ Console Admin</a><a href='?page=Menu_Mobile&adm_space=market{_sq_m}' target='_self' style='{_s_mkt}border-radius:10px;padding:9px 8px;text-align:center;text-decoration:none;font-size:12px;'>📊 Espace Marché</a></div>"
    st.markdown(f"{_adm_bar}<div style='background:linear-gradient(135deg,#F8FAFC 0%,#E2E8F0 100%);border:1.5px solid #CBD5E1;border-radius:14px;padding:10px 12px;margin-bottom:8px;color:#0F172A;display:flex;justify-content:space-between;align-items:center;'><span style='font-size:11px;color:#0F172A;font-weight:800;'>MENU PRINCIPAL</span><span style='font-size:12px;font-weight:700;'>👤 {current_user.get('full_name', '')}</span></div><div style='display:grid;grid-template-columns:1fr 1fr;gap:7px;padding-bottom:95px;'>{_cards_m}</div>", unsafe_allow_html=True)
    st.markdown((lambda _sq, _cp: f"""<nav class="bvmt-mobile-tabbar"><a class="{'active' if (_cp in ('', 'Accueil') and not st.query_params.get('view')) else ''}" href="?page=Accueil{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><path d="M3 10.5L12 3l9 7.5"/><path d="M5 9.5V20h14V9.5"/><path d="M9.5 20v-6h5v6"/></svg><span>Accueil</span></a><a class="{'active' if 'IA' in _cp else ''}" href="?page=IA%20Pr%C3%A9visionnelle{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><path d="M12 2v4m0 12v4M4.93 4.93l2.83 2.83m8.48 8.48l2.83 2.83M2 12h4m12 0h4M4.93 19.07l2.83-2.83m8.48-8.48l2.83-2.83"/><circle cx="12" cy="12" r="3"/></svg><span>IA Pro</span></a><a class="{'active' if st.query_params.get('view') in ('login', 'register') else ''}" href="?view=login" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><circle cx="12" cy="8" r="4"/><path d="M4 20c1.8-3.8 5-5.5 8-5.5s6.2 1.7 8 5.5"/></svg><span>Connexion</span></a><a class="{'active' if _cp == 'Menu_Mobile' else ''}" href="?page=Menu_Mobile{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="2"><line x1="4" y1="7" x2="20" y2="7"/><line x1="4" y1="12" x2="20" y2="12"/><line x1="4" y1="17" x2="20" y2="17"/></svg><span>Menu</span></a></nav>""")(f"&sid={st.query_params.get('sid')}" if st.query_params.get('sid') else "", str(st.query_params.get('page', ''))), unsafe_allow_html=True)
    st.stop()
st.markdown("<div class=\"ct-menu-anchor\" style=\"display:none;\"></div>", unsafe_allow_html=True)
st.components.v1.html("""<script>(function(){function pin(){const btns=Array.from(window.parent.document.querySelectorAll("button"));const b=btns.find(x=>x.innerText&&x.innerText.includes("Menu")&&x.closest("[data-testid=stPopover]"));if(!b)return;const pop=b.closest("[data-testid=stPopover]");if(window.parent.innerWidth<=768){pop.style.cssText="position:fixed!important;bottom:10px!important;right:10px!important;top:auto!important;left:auto!important;width:25vw!important;height:60px!important;z-index:1000002!important;opacity:1!important;";b.style.cssText="width:100%!important;height:60px!important;";return;}pop.style.cssText="position:fixed!important;top:52px!important;left:16px!important;z-index:999999!important;width:fit-content!important;";b.style.cssText="border:1.5px solid rgba(212,175,55,0.75)!important;border-radius:10px!important;background:rgba(255,255,255,0.88)!important;backdrop-filter:blur(10px)!important;-webkit-backdrop-filter:blur(10px)!important;color:#0B192C!important;font-weight:700!important;padding:5px 12px!important;box-shadow:0 4px 14px rgba(11,25,44,0.16)!important;";}pin();setInterval(pin,400);})();</script>""", height=0, width=0)
with st.popover("\u2630 Menu"):
    st.markdown(f"**\U0001f464 {current_user['full_name']}** · {ROLE_BADGES.get(user_role, user_role)}")
    if user_role == "admin":
        c1, c2 = st.columns(2)
        if c1.button("\U0001f6e1\ufe0f Admin", key="ct_sw_adm", type="primary" if _adm_mode == _adm_opts[0] else "secondary", use_container_width=True):
            st.session_state["admin_space_switch"] = _adm_opts[0]; st.session_state.pop("main_mod_radio", None); st.rerun()
        if c2.button("\U0001f4ca Marché", key="ct_sw_mkt", type="primary" if _adm_mode != _adm_opts[0] else "secondary", use_container_width=True):
            st.session_state["admin_space_switch"] = _adm_opts[1]; st.session_state.pop("main_mod_radio", None); st.rerun()
    for i, lbl in enumerate(_opts_pg):
        if st.button(lbl, key=f"ct_nav_{i}", type="primary" if lbl == selected_label else "secondary", use_container_width=True):
            st.session_state["main_mod_radio"] = lbl; st.query_params["page"] = _clean_pg_title(lbl); st.rerun()
    if st.button("\U0001f6aa Déconnexion", key="ct_nav_logout", use_container_width=True):
        _clear_persistent_session(); st.session_state["auth_user"] = None; st.session_state["public_view"] = "landing"; st.rerun()
    _real_pg = _clean_pg_title(selected_label)
    if st.query_params.get("page") != _real_pg: st.query_params["page"] = _real_pg
    _pg_title_slot = st.empty()
    st.session_state["_last_qp_pg"] = _real_pg
    try:
        import visitor_analytics as _va_tr
        _va_tr.track_visit(_real_pg, str(user_role))
    except Exception:
        pass
import device_guard as _dg_gate
_u_gate = (st.session_state.get("auth_user") or {}).get("username", "")
if _u_gate and not _dg_gate.enforce_device_registration_ui(_u_gate, st.session_state.get("_btaq_dfp", ""), _va_tr._get_client_ip(), "data/bvmt.db"):
    st.stop()
    if st.session_state.get("_scroll_sig") != str(page):
        st.session_state["_scroll_sig"] = str(page)
        import time as _tm_sc
        st.components.v1.html("<!-- " + str(_tm_sc.time_ns()) + " -->" + '''<script>try{var p=window.parent;function up(){p.scrollTo(0,0);var ta=p.document.querySelector("[data-testid=stChatInputTextArea]");if(ta)ta.blur();p.document.querySelectorAll("div,section,main").forEach(function(e){if(!e.closest("[data-testid=stSidebar]")&&e.scrollTop>0)e.scrollTop=0;});}[0,80,250,600].forEach(function(t){setTimeout(up,t);});if(!p._btaqPop){p._btaqPop=true;p.addEventListener("popstate",function(){p.location.reload();});}if(p.location.href!==p._btaqLastUrl){if(p._btaqLastUrl){p.history.pushState({},"",p.location.href);}p._btaqLastUrl=p.location.href;}}catch(e){}</script>''', height=0)
if not _is_pf_pg:
    st.markdown(f"<h1 style='margin:8px 0 6px 0;padding:0;font-size:24px;font-weight:800;color:#0B192C;'>📌 {_real_pg}</h1>", unsafe_allow_html=True)
    st.divider()

@st.cache_data(ttl=900)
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
    if close is None or close.empty or not hasattr(close.index, 'date'):
        return close
    d0, d1 = close.index.min().date(), close.index.max().date()
    if d0 is None or d1 is None or str(d0) == 'NaT' or str(d1) == 'NaT' or d0 >= d1:
        return close
    if page in ["Accueil", "Marché & risque", "Analyse technique", "Comparaison"]:
        with st.container(border=True):
            _c_dt1, _c_dt2 = st.columns([1.4, 2.6])
            with _c_dt1:
                _dr = st.date_input("📅 Période d'analyse", (d0, d1), min_value=d0, max_value=d1); a = _dr[0] if isinstance(_dr, (tuple, list)) and len(_dr) > 0 else d0; b = _dr[1] if isinstance(_dr, (tuple, list)) and len(_dr) > 1 else a
            with _c_dt2:
                st.caption("📅 Sélectionnez la fenêtre temporelle d'analyse. Les graphiques et indicateurs ci-dessous se mettent à jour instantanément.")
    else:
        a, b = d0, d1
    return close.loc[str(a):str(b)]


def pct(x): return "–" if pd.isna(x) else f"{x:.2%}"


# ---------------------------------------------------------------- Import

st.sidebar.markdown("---")
if user_role in ("admin", "moderator"):
    st.sidebar.markdown("### 🌐 Données de Marché")
    if st.sidebar.button("🔄 Actualiser les données", width='stretch', help="Met à jour les indices et les cotations de la base de données."):
        import market_sync
        with st.sidebar.status("Mise à jour en cours...", expanded=True) as status:
            res_sync = market_sync.sync_all_sources(tickers)
            st.session_state["last_sync_info"] = res_sync
            st.cache_data.clear()
            status.update(label=f"✅ {res_sync['updated_count']} valeurs mises à jour", state="complete")

    if "last_sync_info" in st.session_state:
        si = st.session_state["last_sync_info"]
        mac = si.get("macro", {})
        if mac.get("ok"):
            _m_dict = (locals().get("sync_res") or locals().get("res") or {}).get("macro", {})
            if isinstance(_m_dict, dict) and _m_dict.get("tunindex20"):
                st.sidebar.info(f"TN **TUNINDEX20 : {_m_dict['tunindex20']}** ({_m_dict.get('tunindex20_var', 0)}%)")
        if si.get("updated_count", 0) > 0:
            st.sidebar.caption(f"📈 {si['updated_count']} cotations synchronisées")



st.sidebar.markdown("### 🏛️ Indices Phares BVMT")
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

_live_sb = _ms_idx.fetch_bvmt_live_indices()
if _live_sb.get("tunindex") and _live_sb.get("tunindex20"):
    _t1_v = str(_live_sb["tunindex"])
    _t1_p = str(_live_sb.get("tunindex_var", "0,00 %")).replace("%", "").strip()
    _v20_s = str(_live_sb["tunindex20"])
    _p20_s = str(_live_sb.get("tunindex20_var", "0,00 %")).replace("%", "").strip()
else:
    _t1_v, _t1_p, _v20_s, _p20_s = get_cached_market_indices()
def _render_idx_card(label, val, pct):
    _v = str(val).replace(" ", "\u00a0")
    _ps = str(pct).strip()
    _neg = _ps.startswith("-")
    _col = "#DC2626" if _neg else "#16A34A"
    _arr = "▼" if _neg else "▲"
    _p_fmt = _ps if _ps.startswith(("+", "-")) else f"+{_ps}"
    st.sidebar.markdown(f"<div style=\"background:#F8FAFC;border:1px solid #CBD5E1;border-left:4px solid {_col};border-radius:10px;padding:10px 12px;margin-bottom:8px;\"><div style=\"font-size:12px;font-weight:700;color:#0B192C;letter-spacing:0.4px;margin-bottom:4px;\">{label}</div><div style=\"font-size:16px;font-weight:800;color:#0B192C;white-space:nowrap;\">{_v} <span style=\"font-size:13px;font-weight:700;color:{_col} !important;\">{_arr} {_p_fmt}%</span></div></div>", unsafe_allow_html=True)
_render_idx_card("📈 TUNINDEX", _t1_v, _t1_p)
_render_idx_card("📊 TUNINDEX20", _v20_s, _p20_s)


if st.session_state.get("_prev_nav_page") != page:
    st.session_state["_prev_nav_page"] = page
    import streamlit.components.v1 as _stc_nav
    _stc_nav.html(
        f"<script>/* {page} */try{{const d=window.parent.document;const m=d.querySelector('section[data-testid=\"stMain\"]')||d.querySelector('section.main');if(m)m.scrollTo({{top:0,behavior:'instant'}});window.parent.scrollTo(0,0);}}catch(e){{}}</script>",
        height=0,
    )

if user_role in ("admin", "moderator"):
    try:
        import bvmt_guardrails as _bg_sys
        _pend_df = _bg_sys.get_pending_anomalies("data/bvmt.db")
        if False and not _pend_df.empty:
            _pills = ''.join([f"<span style='display:inline-block;background:{'#FEE2E2' if r['pct_change']<0 else '#FEF3C7'};color:{'#991B1B' if r['pct_change']<0 else '#92400E'};border:1px solid {'#FCA5A5' if r['pct_change']<0 else '#FCD34D'};font-weight:700;font-size:12px;padding:2px 8px;border-radius:999px;margin-left:6px;'>{r['ticker']} ({r['pct_change']:+.2f}%)</span>" for _, r in _pend_df.iterrows()])
            _c_al1, _c_al2 = st.columns([4.2, 1], vertical_alignment='center')
            _c_al1.markdown(f"<div style='display:flex;align-items:center;flex-wrap:wrap;gap:6px;background:linear-gradient(90deg,#FFF5F5 0%,#FEF2F2 100%);border:1px solid #FECACA;border-left:5px solid #DC2626;border-radius:10px;padding:10px 14px;color:#7F1D1D;font-size:13.5px;'><span style='background:#DC2626;color:#FFF;font-weight:800;font-size:11px;padding:2px 8px;border-radius:6px;letter-spacing:0.4px;'>🚨 BVMT ±6,10%</span><b>{len(_pend_df)} valeur(s) en quarantaine :</b>{_pills}</div>", unsafe_allow_html=True)
            if _c_al2.button('🔍 Vérifier & Valider', type='primary', key='btn_goto_quarantine', use_container_width=True):
                st.session_state["admin_space_switch"] = "\U0001f6e1\ufe0f Console Administration"; st.query_params["page"] = "Admin_Data"
                st.rerun()
    except Exception:
        pass

if page == "Messagerie":
    _msg_mod.render_messaging_page(int(current_user["id"]), str(current_user.get("full_name") or current_user.get("username") or "Utilisateur"), user_role)

elif page == "Compte Virtuel":
    import virtual_portfolio as vp
    import importlib as _il; _il.reload(vp); vp.render_virtual_account_page(int(current_user["id"]), tickers)
    st.divider()
    import order_engine as oe, importlib; importlib.reload(oe)
    oe.render_advanced_order_ticket("data/bvmt.db", int(current_user["id"]), tickers)

elif page == "Accueil":
    _acc_left, _acc_right = st.columns([1.35, 1])
    with _acc_left:
        st.subheader("🏛️ Tableau de bord général – Bourse de Tunis (BVMT)")
        if current_user and current_user.get("id"):
            try:
                import company_accounting as _ca_dash
                _dbc = sqlite3.connect(DB_PATH if "DB_PATH" in globals() else "data/bvmt.db")
                _tdoc = _dbc.execute("SELECT doc_code, doc_type, amount_ttc, created_at FROM billing_documents WHERE user_id=? AND doc_type IN ('TCK','FAC') ORDER BY id DESC LIMIT 1", (int(current_user["id"]),)).fetchone()
                _dbc.close()
                if _tdoc:
                    _t_html = _ca_dash.render_signed_document_html(_tdoc[0], DB_PATH if "DB_PATH" in globals() else "data/bvmt.db")
                    _tc1, _tc2 = st.columns([2.2, 1])
                    _tc1.success(f"🎟️ **Dernier justificatif officiel disponible :** `{_tdoc[0]}` (**{float(_tdoc[2]):.3f} TND** — émis le {str(_tdoc[3])[:16]})")
                    _tc2.download_button("⬇️ Télécharger mon Ticket / Facture QR", data=_t_html, file_name=f"{_tdoc[0]}_SIGNE_QR.html", mime="text/html", key=f"dl_dash_{_tdoc[0]}", use_container_width=True)
            except Exception:
                pass
        _u_pend = auth_manager.list_payments(username=current_user["username"]) if current_user else None
        if _u_pend is not None and not _u_pend.empty and "status" in _u_pend.columns:
            _p_rows = _u_pend[_u_pend["status"].astype(str).str.lower().isin(["pending", "en_attente", "en attente"])]
            if not _p_rows.empty:
                _last_p = _p_rows.iloc[0]
                _sq_d = f"&sid={st.query_params.get('sid')}" if st.query_params.get("sid") else ""
                st.warning(f"⏳ **Suivi de votre commande :** `{_last_p.get('plan', 'Pass Pro')}` (**{float(_last_p.get('amount', 0)):.3f} TND**) — Statut : **En attente de validation Admin**. [Voir le détail dans Abonnement & Paiement →](?page=Abonnement+%26+Paiement{_sq_d})")
    with _acc_right:
        _sid_q = f"&sid={st.query_params.get('sid')}" if st.query_params.get("sid") else ""
        st.markdown(f'<a href="?page=Abonnement+%26+Paiement{_sid_q}" target="_self" style="display:flex;align-items:center;justify-content:space-between;gap:12px;text-decoration:none;background:linear-gradient(135deg,#0f172a 0%,#1e3a8a 55%,#78350f 100%);border:2px solid #f59e0b;border-radius:14px;padding:12px 16px;color:#fff;box-shadow:0 6px 22px rgba(245,158,11,.35);"><span style="display:flex;flex-direction:column;gap:3px;"><span style="align-self:flex-start;background:#f59e0b;color:#111827;font-size:10px;font-weight:900;padding:2px 8px;border-radius:999px;">⚡ PASS PRO DÈS 7,900 TND</span><span style="font-size:14px;font-weight:800;color:#fff;">Débloquez l\'IA Prévisionnelle, Top 10 &amp; UCITS</span><span style="font-size:11.5px;color:#e2e8f0;">Pass 48h, 7j ou 30j • <b>100 % déductible</b> de l\'abonnement Pro</span></span><span style="background:#fde047;color:#0f172a;font-weight:800;font-size:12px;padding:8px 12px;border-radius:10px;white-space:nowrap;">Voir les offres →</span></a>', unsafe_allow_html=True)
    try:
        _un_al = current_user.get('username') if current_user else None
        _sq_al = f"&sid={st.query_params.get('sid')}" if st.query_params.get('sid') else ''
        _cal = sqlite3.connect('data/bvmt.db')
        _nb_al = _cal.execute('SELECT COUNT(*) FROM user_alerts WHERE username=?', (_un_al,)).fetchone()[0] if _un_al else 0
        _last_al = _cal.execute("SELECT ticker, detail, sent_at FROM alert_dispatch_logs WHERE username=? AND status='OK' ORDER BY id DESC LIMIT 1", (_un_al,)).fetchone() if _un_al else None
        _cal.close()
        _al_msg = f'🔔 **Mes Alertes BVMT** : **{_nb_al}** alerte(s) active(s)' + (f' • Dernier déclenchement : **{_last_al[0]}** ({_last_al[1]} — {str(_last_al[2])[:16]})' if _last_al else ' • Aucun déclenchement récent')
        st.info(f'{_al_msg} — [Gérer mes alertes Email & WhatsApp →](?page=Alertes+%26+Exports+PDF%2FExcel{_sq_al})')
    except Exception:
        pass
    @st.cache_data(ttl=900)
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
    bvmt_only = st.toggle("🏛️ Afficher uniquement les valeurs cotées à la BVMT (Tunis)", value=True)
    indices_excl = {"PX1", "PX2", "TUNINDEX", "TUNINDEX20"}
    active_tickers = [t for t in tickers if t.upper() not in exclure_us and t.upper() not in indices_excl] if bvmt_only else [t for t in tickers if t.upper() not in indices_excl]
    df_summary = get_market_summary(active_tickers)
    if bvmt_only and not df_summary.empty and "Valeur" in df_summary.columns:
        active_tickers = sorted(df_summary["Valeur"].astype(str).unique().tolist())
    col1, col2, col3, col4 = st.columns(4)
    _nb_act = len(df_summary) if not df_summary.empty else len([x for x in active_tickers if str(x).upper() not in ("PX1", "PX2", "TUNINDEX", "TUNINDEX20")])
    try:
        _c_opc = sqlite3.connect("data/bvmt.db")
        _nb_opc = int(_c_opc.execute("SELECT COUNT(DISTINCT isin) FROM opcvm").fetchone()[0])
        _c_opc.close()
    except Exception:
        _nb_opc = 108
    col1.metric("Valeurs suivies", f"{_nb_act + _nb_opc} titres", f"{_nb_act} Actions BVMT • {_nb_opc} OPCVM")
    _acts_pal = (locals().get('_ws_live_snapshot') or {}).get('actions') or (locals().get('_off_book') or {}).get('actions') or []
    if not _acts_pal:
        try:
            import bvmt_ws_official as _wsp; _acts_pal = (_wsp.fetch_official_bvmt_ws(ttl=15) or {}).get('actions') or []
        except Exception: _acts_pal = []
    _rows_pal = [{'VALEUR': str(a.get('marketMnemo') or '').strip(), 'DERNIER': float(a.get('marketLastTradePrice') or a.get('marketReferencePrice') or 0), 'VARIATION %': float(a.get('marketVarPrevClose') or a.get('marketVarLastPrice') or 0), 'CAPITAUX': float(a.get('marketCapit') or 0), 'QUANTIT\u00c9': int(float(a.get('marketQuantity') or 0)), '\u00c9CHANGES': int(float(a.get('marketTradeCount') or 0))} for a in _acts_pal if str(a.get('marketMnemo') or '').strip() and float(a.get('marketLastTradePrice') or a.get('marketReferencePrice') or 0) > 0]
    _df_pal = pd.DataFrame(_rows_pal)
    if not _df_pal.empty:
        _tg = _df_pal.sort_values('VARIATION %', ascending=False).iloc[0]
        _tl = _df_pal.sort_values('VARIATION %', ascending=True).iloc[0]
        _nh = int((_df_pal['VARIATION %'] > 0).sum()); _na = int((_df_pal['QUANTIT\u00c9'] > 0).sum())
        col2.metric('Top Performance', _tg['VALEUR'], f"{_tg['VARIATION %']:+.2f}%")
        col3.metric('Plus forte baisse', _tl['VALEUR'], f"{_tl['VARIATION %']:+.2f}%")
        col4.metric('Derni\u00e8re s\u00e9ance', f"{_nh} / {_na} ({len(_df_pal)})", 'Hausses / Actives')
        st.markdown('---')
        st.markdown('### \U0001f4ca Palmar\u00e8s Temps R\u00e9el BVMT')
        _specs = [('\U0001f7e2 Top Hausses', _df_pal.sort_values('VARIATION %', ascending=False).head(5), 'CAPITAUX', '{:,.0f}'), ('\U0001f534 Top Baisses', _df_pal.sort_values('VARIATION %', ascending=True).head(5), 'CAPITAUX', '{:,.0f}'), ('\U0001f4b0 Top Capitaux', _df_pal.sort_values('CAPITAUX', ascending=False).head(5), 'CAPITAUX', '{:,.0f}'), ('\U0001f4e6 Top Quantit\u00e9', _df_pal.sort_values('QUANTIT\u00c9', ascending=False).head(5), 'QUANTIT\u00c9', '{:,d}'), ('\U0001f504 Top \u00c9changes', _df_pal.sort_values('\u00c9CHANGES', ascending=False).head(5), '\u00c9CHANGES', '{:,d}')]
        for _rp in (_specs[:3], _specs[3:]):
            for _cp, (_tp, _sp, _mc, _mf) in zip(st.columns(len(_rp)), _rp):
                with _cp:
                    _hdr = f"<tr style='background:#112240;border-bottom:1px solid #D4AF37;'><td style='padding:6px 8px;color:#D4AF37;font-weight:700;text-align:left;'>VALEUR</td><td style='padding:6px 8px;color:#D4AF37;font-weight:700;text-align:right;'>DERNIER</td><td style='padding:6px 8px;color:#D4AF37;font-weight:700;text-align:right;'>VAR %</td><td style='padding:6px 8px;color:#D4AF37;font-weight:700;text-align:right;'>{_mc}</td></tr>"
                    _trs = ''.join([f"<tr style='border-bottom:1px solid rgba(212,175,55,0.18);'><td style='padding:6px 8px;font-weight:700;color:#F8FAFC;'>{r['VALEUR']}</td><td style='padding:6px 8px;text-align:right;color:#E2E8F0;'>{r['DERNIER']:.3f}</td><td style='padding:6px 8px;text-align:right;font-weight:700;color:{'#10B981' if r['VARIATION %']>0 else ('#EF4444' if r['VARIATION %']<0 else '#94A3B8')};'>{r['VARIATION %']:+.2f}%</td><td style='padding:6px 8px;text-align:right;color:#D4AF37;font-weight:600;'>{_mf.format(r[_mc])}</td></tr>" for _, r in _sp.iterrows()])
                    st.markdown(f"<div style='background:#0A192F;border:1px solid #D4AF37;border-radius:10px;padding:10px;margin-bottom:8px;'><div style='color:#D4AF37;font-weight:700;font-size:14px;margin-bottom:6px;'>{_tp}</div><table style='width:100%;border-collapse:collapse;font-size:12.5px;'><tbody>{_hdr}{_trs}</tbody></table></div>", unsafe_allow_html=True)
    st.markdown("---")
    with st.expander(f"📋 Annuaire & Fiches Boursières des {len(active_tickers)} valeurs disponibles", expanded=True):
        if active_tickers:
            _sorted_tks = sorted(active_tickers)
            _q_tk = st.query_params.get("tk", "")
            if isinstance(_q_tk, list): _q_tk = _q_tk[0] if _q_tk else ""
            if _q_tk and _q_tk.upper() in _sorted_tks:
                st.session_state["accueil_fiche_ticker"] = _q_tk.upper()
                st.session_state["_scroll_fiche_resultat"] = True
                try: del st.query_params["tk"]
                except Exception: pass
            if "accueil_fiche_ticker" not in st.session_state or st.session_state["accueil_fiche_ticker"] not in _sorted_tks:
                st.session_state["accueil_fiche_ticker"] = "BIAT" if "BIAT" in _sorted_tks else _sorted_tks[0]
            fiche_ticker = st.selectbox("Recherche rapide BVMT :", options=_sorted_tks, key="accueil_fiche_ticker", placeholder="Ex: BIAT, SFBT...", format_func=_fmt_tk)
            try:
                _c_r = sqlite3.connect(os.path.join("data", "bvmt.db"))
                _eq_r = _c_r.execute("WITH s AS (SELECT ticker, close, LAG(close) OVER (PARTITION BY ticker ORDER BY date) AS prev_close, ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY date DESC) AS rn FROM prices) SELECT ticker, close, prev_close FROM s WHERE rn=1 ORDER BY ticker").fetchall()
                _op_r = _c_r.execute("SELECT name, manager, vl, perf_1y FROM opcvm WHERE date = (SELECT MAX(date) FROM opcvm) ORDER BY name").fetchall()
                _c_r.close()
                _eq_s = "".join([f"<a href='?page=Accueil+%26+Vue+d%27ensemble&tk={t}' target='_self' style='text-decoration:none;margin-right:26px;display:inline-flex;align-items:center;gap:6px;'><b style='color:#D4AF37;'>{t}</b><span style='color:#F8FAFC;'>{float(c or 0):.3f}</span><span style='color:{'#10B981' if (float(c or 0)-float(p or c or 0))>0 else ('#EF4444' if (float(c or 0)-float(p or c or 0))<0 else '#94A3B8')};font-weight:600;'>{((float(c or 0)-float(p or 0))/float(p)*100 if p else 0):+.2f}%</span></a>" for t, c, p in _eq_r])
                _op_s = "".join([f"<span style='margin-right:28px;display:inline-flex;align-items:center;gap:6px;'><b style='color:#D4AF37;'>{n}</b><span style='color:#94A3B8;font-size:11px;'>({m or 'OPCVM'})</span><span style='color:#F8FAFC;'>{f'{float(v):.3f}' if v is not None else ''}</span><span style='color:{'#10B981' if float(pf or 0)>0 else ('#EF4444' if float(pf or 0)<0 else '#94A3B8')};font-weight:600;'>{f'{float(pf):+.2f}%' if pf is not None else ''}</span></span>" for n, m, v, pf in _op_r])
                st.markdown(f"<style>@keyframes btaqRollEq{{0%{{transform:translateX(0)}}100%{{transform:translateX(-50%)}}}}@keyframes btaqRollOp{{0%{{transform:translateX(0)}}100%{{transform:translateX(-50%)}}}}.btaq-roll{{width:100%;overflow:hidden;background:#0b132b;border:1px solid rgba(212,175,55,0.45);border-radius:8px;padding:8px 0;margin:6px 0;white-space:nowrap;font-size:12.5px}}.btaq-track-eq{{display:inline-block;animation:btaqRollEq 140s linear infinite}}.btaq-track-op{{display:inline-block;animation:btaqRollOp 220s linear infinite}}.btaq-roll:hover .btaq-track-eq,.btaq-roll:hover .btaq-track-op{{animation-play-state:paused}}</style><div style='font-size:11.5px;color:#94A3B8;margin-top:4px;'>Ruban roulant Actions BVMT (cliquez sur une valeur pour ouvrir sa fiche) :</div><div class='btaq-roll' title='Survolez pour mettre en pause'><div class='btaq-track-eq'>{_eq_s}{_eq_s}</div></div><div style='font-size:11.5px;color:#94A3B8;margin-top:4px;'>Ruban roulant OPCVM & SICAV ({len(_op_r)} fonds) :</div><div class='btaq-roll' title='Survolez pour mettre en pause'><div class='btaq-track-op'>{_op_s}{_op_s}</div></div>", unsafe_allow_html=True)
            except Exception as _re:
                st.caption(f"Ruban indisponible : {_re}")
            st.markdown("---")
            st.markdown("<div id=fiche-resultat></div>", unsafe_allow_html=True)
            st.markdown("###### Fiche boursiere detaillee de la valeur selectionnee")
            if st.session_state.pop("_scroll_fiche_resultat", False):
                import streamlit.components.v1 as components
                components.html("<script>window.parent.document.getElementById('fiche-resultat').scrollIntoView({behavior:'smooth',block:'start'});</script>", height=0)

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
                    st.plotly_chart(fig_mini, width='stretch', config=dict(displayModeBar=False))

                # Données financières fondamentales liées
                if not df_fin.empty:
                    st.markdown(f"**📑 Derniers états financiers enregistrés pour {fiche_ticker} :**")
                    st.dataframe(df_fin.drop(columns=["id"], errors="ignore").fillna("\u2014"), width='stretch', hide_index=True)
                else:
                    st.caption(f"Aucun état financier annuel enregistré pour {fiche_ticker} (importable via '⚙️ Administration des données').")

    st.markdown("---")
    with st.expander("\U0001f91d Devenir Annonceur / Partenaire B2B — Offre Multi-Postes & Espaces Publicitaires", expanded=False):
        p1, p2 = st.columns([1.2, 1.2])
        p1.markdown("**\U0001f465 Abonnement Multi-Postes Institutionnel**\n- **Pack 5 postes : 149 TND HT/mois** (49 TND base + 20 TND/poste)\n- Extension par tranches de 5 sièges (remise dégressive jusqu'a **-25 %**)\n- Covariance lissée (\u03bb = 0,4), 108 OPCVM/CEA, simulateur CTO/CEA")
        p2.markdown("**\U0001f4e2 Espaces Publicitaires & Sponsoring B2B (Tarifs HT)**\n- **Bannière Header Premium** : 950 TND/mois (2 420 TND/trim.)\n- **Sponsoring Module 108 OPCVM / CEA** : 750 TND/mois\n- **Pavé Latéral Navigation** : 550 TND/mois | **Pack Intégral** : 1 850 TND/mois")
        with st.form("form_b2b_partner", clear_on_submit=True):
            f1, f2, f3 = st.columns([1.2, 1.2, 1.3])
            p_org = f1.text_input("Société / Institution", placeholder="Ex: Amen Invest / Tunisie Valeurs")
            p_mail = f2.text_input("Email professionnel", placeholder="contact@institution.tn")
            p_need = f3.selectbox("Formule souhaitée", ["Essai Multi-Postes 7 jours (5 sièges)", "Bannière Header Premium (950 TND/mois)", "Sponsoring Module OPCVM (750 TND/mois)", "Pavé Latéral Navigation (550 TND/mois)", "Pack Partenaire Integral (1 850 TND/mois)"])
            if st.form_submit_button("\U0001f4e9 Demander une activation / reservation"):
                if p_org.strip() and "@" in p_mail:
                    with sqlite3.connect("data/bvmt.db") as _cp:
                        _cp.execute("CREATE TABLE IF NOT EXISTS partner_inquiries(id INTEGER PRIMARY KEY AUTOINCREMENT, org TEXT, email TEXT, offer TEXT, created_at TEXT)")
                        _cp.execute("INSERT INTO partner_inquiries(org, email, offer, created_at) VALUES (?,?,?,datetime('now'))", (p_org.strip(), p_mail.strip(), p_need))
                    st.success("Demande enregistrée. L'équipe betaTAQ.AI vous recontacte sous 24h.")
                else:
                    st.warning("Veuillez renseigner le nom de votre societe et un email professionnel valide.")

elif page == "Marché & risque":
    with st.container(border=True):
        _cm1, _cm2 = st.columns(2)
        with _cm1:
            t = st.selectbox("Valeur", tickers, format_func=_fmt_tk)
            _render_recap(t)
        with _cm2:
            rf = st.number_input("Taux sans risque annuel (%)", 0.0, 30.0, 7.0, 0.25) / 100
    close = pick_range(an.load_prices(t)["close"])
    s = an.risk_summary(close, rf)
    if s:
        cols = st.columns(len(s))
        for c, (k, v) in zip(cols, s.items()):
            c.metric(k, f"{v:.2f}" if k == "Ratio de Sharpe" else pct(v))
    st.plotly_chart(go.Figure(go.Scatter(x=close.index, y=close, name=t)).update_layout(
        title=f"Cours de clôture – {t}", height=380), width='stretch')
    dd = an.drawdown(close)
    st.plotly_chart(go.Figure(go.Scatter(x=dd.index, y=dd, fill="tozeroy", name="Drawdown")).update_layout(
        title="Drawdown", yaxis_tickformat=".0%", height=280), width='stretch')

    st.subheader("Synthèse de toutes les valeurs")
    rows = {tk: an.risk_summary(an.load_prices(tk)["close"], rf) for tk in tickers}
    _df_syn = pd.DataFrame(rows).T
    for _col in ['Rendement total', 'Rendement annualis\u00e9', 'Volatilit\u00e9 annualis\u00e9e', 'Drawdown max']:
        if _col in _df_syn.columns:
            _df_syn[_col] = _df_syn[_col].apply(lambda v: f'{v:.2%}' if isinstance(v, (int, float)) and pd.notna(v) else '\u2014')
    if 'Ratio de Sharpe' in _df_syn.columns:
        _df_syn['Ratio de Sharpe'] = _df_syn['Ratio de Sharpe'].apply(lambda v: f'{v:.2f}' if isinstance(v, (int, float)) and pd.notna(v) else '\u2014')
    st.dataframe(_df_syn.fillna('\u2014'), width='stretch')

# ---------------------------------------------------------------- Technique

    # ---------- Indicateurs proprietaires BVMT & OPCVM ----------
    st.divider()
    st.subheader("Indice de Peur & Avidite BVMT")
    from db import get_conn as _get_conn
    _conn = _get_conn()
    _all_prices = pd.read_sql("SELECT * FROM prices", _conn)
    _all_comp = pd.read_sql("SELECT * FROM companies", _conn)
    _opcvm_df = pd.read_sql("SELECT name AS Fonds, manager AS Gestionnaire, CASE WHEN risk IS NULL OR TRIM(CAST(risk AS TEXT)) IN ('', 'nan', 'NaN', 'None') THEN '\u2014' ELSE TRIM(CAST(risk AS TEXT)) END AS Risque, perf_1y AS 'Perf 1 an %', perf_3y AS 'Perf 3 ans %', date AS Date FROM opcvm WHERE date = (SELECT MAX(date) FROM opcvm) ORDER BY perf_1y DESC", _conn)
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
        st.plotly_chart(fig_fg, width='stretch')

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
            st.dataframe(filtered_anom, width='stretch', hide_index=True)
        else:
            st.info("Aucune anomalie majeure detectee sur les 5 dernieres seances.")
    else:
        st.info("\U0001f512 **Fonctionnalit\u00e9 r\u00e9serv\u00e9e aux abonn\u00e9s Pro.** Passez \u00e0 l'offre Pro dans l'onglet **Abonnement & Paiement** pour d\u00e9bloquer le Radar d'anomalies et le R\u00e9capitulatif quotidien.")

    st.divider()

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

    st.markdown("---")
    with st.container(border=True):
        st.subheader("\U0001f4e1 Radar d'anomalies & Activit\u00e9 inhabituelle (5 derni\u00e8res s\u00e9ances)")
        try:
            import risque_bvmt as _rb_rad
            _anomalies = _rb_rad.radar_anomalies_bvmt(jours_recents=5)
            if _anomalies:
                _df_rad = pd.DataFrame(_anomalies)
                _rc1, _rc2, _rc3 = st.columns(3)
                _rc1.metric("Signaux d\u00e9tect\u00e9s (5j)", len(_df_rad))
                _rc2.metric("Pics de volume (\u22652.5x)", int((_df_rad["rvol"] >= 2.5).sum()))
                _rc3.metric("Variations atypiques (|Z|\u22652)", int((_df_rad["z_score"].abs() >= 2.0).sum()))
                def _cat_anom(s):
                    if "Pic volume" in s and "Variation" in s: return "\U0001f525\u26a1 Volume + Prix"
                    if "Pic volume" in s: return "\U0001f525 Pic de volume"
                    if "Variation" in s: return "\u26a1 Variation prix"
                    return "\U0001f4a4 R\u00e9veil dormant"
                _df_rad["Type"] = _df_rad["signaux"].apply(_cat_anom)
                _fc1, _fc2 = st.columns([1.5, 1.5])
                _sel_type = _fc1.selectbox("Type d'anomalie", ["Toutes les anomalies"] + sorted(_df_rad["Type"].unique().tolist()), key="rad_type_sel")
                _sel_tks = _fc2.multiselect("Filtrer par valeur(s)", options=sorted(_df_rad["ticker"].unique().tolist()), default=[], placeholder="Toutes les valeurs...", key="rad_filter_tks", format_func=_fmt_tk)
                if _sel_type != "Toutes les anomalies": _df_rad = _df_rad[_df_rad["Type"] == _sel_type]
                if _sel_tks: _df_rad = _df_rad[_df_rad["ticker"].isin(_sel_tks)]
                _df_rad = _df_rad.sort_values(["ticker", "date"], ascending=[True, False])
                _df_show = pd.DataFrame({"Valeur": _df_rad["ticker"], "Soci\u00e9t\u00e9": _df_rad["nom"], "Type d'anomalie": _df_rad["Type"], "S\u00e9ance & Cours": _df_rad.apply(lambda r: f"{r['date']} | {r['cours']:.3f} TND ({r['var_pct']:+.2f}%)", axis=1), "Explication": _df_rad["signaux"]})
                st.caption("\U0001f4a1 **L\u00e9gende :** \U0001f525 Volume \u2265 2.5x la moyenne 20j | \u26a1 Variation brutale (|Z| \u2265 2.0) | \U0001f4a4 R\u00e9veil d'un titre peu actif")
                st.dataframe(
                    _df_show,
                    width="stretch",
                    hide_index=True,
                    height=min(420, 42 + 35 * len(_df_show)),
                    column_config={
                        "Valeur": st.column_config.TextColumn(width="small"),
                        "Soci\u00e9t\u00e9": st.column_config.TextColumn(width="medium"),
                        "Type d'anomalie": st.column_config.TextColumn(width="medium"),
                        "S\u00e9ance & Cours": st.column_config.TextColumn(width="medium"),
                        "Explication": st.column_config.TextColumn(width="large"),
                    },
                )
            else:
                st.info("Aucune anomalie significative de volume ou de prix d\u00e9tect\u00e9e sur les 5 derni\u00e8res s\u00e9ances.")
        except Exception as _e_rad:
            st.warning(f"Radar d'anomalies indisponible : {_e_rad}")

elif page == "Statistiques Sectorielles":
    import sector_analytics, importlib; importlib.reload(sector_analytics)
    sector_analytics.render_sector_analytics_page("data/bvmt.db")

elif page == "OPCVM & SICAV":
    from opcvm_ui import render_opcvm_universe
    render_opcvm_universe()

elif page == "Point de Presse & Actualité":
    import press_and_news, importlib; importlib.reload(press_and_news)
    press_and_news.render_press_and_news_page("data/bvmt.db", is_admin=(user_role == "admin"))

elif page == "Alertes & Exports PDF/Excel":
    import alerts_and_exports, importlib; importlib.reload(alerts_and_exports)
    alerts_and_exports.render_alerts_and_exports_page("data/bvmt.db", username=st.session_state.get("username", "invité"))

elif page == "Agent IA Financier":
    import ai_financial_agent, importlib; importlib.reload(ai_financial_agent)
    st.session_state["active_uid"] = int(current_user["id"]); ai_financial_agent.render_ai_agent_page("data/bvmt.db")

elif page == "Académie Finance CFA":
    import cfa_academy, importlib; importlib.reload(cfa_academy)
    import cfa_academy; cfa_academy.render_cfa_academy_page(username=str(current_user.get("username", "etudiant")))

elif page == "Analyse technique":
    with st.container(border=True):
        t = st.selectbox("Valeur", tickers, format_func=_fmt_tk)
        _render_recap(t)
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
    st.plotly_chart(fig, width='stretch')

# ---------------------------------------------------------------- Comparaison
elif page == "Comparaison":
    _cmp_tks = [t for t in tickers if not an.load_prices(t).empty]
    _cmp_def = [t for t in ['BIAT', 'AB', 'SFBT', 'DH'] if t in _cmp_tks] or _cmp_tks[:4]
    with st.container(border=True):
        sel = st.multiselect("Valeurs", _cmp_tks, default=_cmp_def, format_func=_fmt_tk)
    if len(sel) < 2:
        st.info("Sélectionnez au moins deux valeurs.")
        st.markdown((lambda _sq, _cp: f"""<nav class="bvmt-mobile-tabbar"><a class="{'active' if (_cp in ('', 'Accueil') and not st.query_params.get('view')) else ''}" href="?page=Accueil{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><path d="M3 10.5L12 3l9 7.5"/><path d="M5 9.5V20h14V9.5"/><path d="M9.5 20v-6h5v6"/></svg><span>Accueil</span></a><a class="{'active' if 'IA' in _cp else ''}" href="?page=IA%20Pr%C3%A9visionnelle{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><path d="M12 2v4m0 12v4M4.93 4.93l2.83 2.83m8.48 8.48l2.83 2.83M2 12h4m12 0h4M4.93 19.07l2.83-2.83m8.48-8.48l2.83-2.83"/><circle cx="12" cy="12" r="3"/></svg><span>IA Pro</span></a><a class="{'active' if _cp in ('Simulateur', 'Compte Virtuel') else ''}" href="?page=Simulateur{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><rect x="4" y="2" width="16" height="20" rx="3"/><line x1="8" y1="6" x2="16" y2="6"/><line x1="8" y1="11" x2="10" y2="11"/><line x1="14" y1="11" x2="16" y2="11"/><line x1="8" y1="15" x2="10" y2="15"/><line x1="14" y1="15" x2="16" y2="15"/></svg><span>Simulateur</span></a><a class="{'active' if _cp == 'Mon_Compte' else ''}" href="?page=IA%20Pr%C3%A9visionnelle{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><circle cx="12" cy="8" r="4"/><path d="M4 20c1.8-3.8 5-5.5 8-5.5s6.2 1.7 8 5.5"/></svg><span>Mon Compte</span></a></nav>""")(f"&sid={st.query_params.get('sid')}" if st.query_params.get('sid') else "", str(st.query_params.get('page', ''))), unsafe_allow_html=True)
        st.stop()
    px = an.load_close_matrix(sel).dropna(how="all")
    px = pick_range(px.dropna(how="all"))  # période commune
    if px is None or px.empty:
        st.info("Donn\u00e9es historiques insuffisantes pour comparer ces valeurs sur une p\u00e9riode commune.")
    else:
        base100 = px / px.iloc[0] * 100
        st.plotly_chart(go.Figure([go.Scatter(x=base100.index, y=base100[c], name=c) for c in base100]).update_layout(
            title="Performance relative (base 100)", height=420), width='stretch')
        corr = px.pct_change().dropna().corr()
        st.plotly_chart(go.Figure(go.Heatmap(z=corr.values, x=corr.columns, y=corr.index, zmin=-1, zmax=1,
                                             colorscale="RdBu", text=corr.round(2).values, texttemplate="%{text}"))
                        .update_layout(title="Corrélation des rendements quotidiens", height=450), width='stretch')

# ---------------------------------------------------------------- Fondamental
elif page == "Analyse fondamentale":
    fin = an.load_financials()
    if fin.empty:
        st.warning("Aucun état financier. Importez-les d'abord.")
        st.markdown((lambda _sq, _cp: f"""<nav class="bvmt-mobile-tabbar"><a class="{'active' if (_cp in ('', 'Accueil') and not st.query_params.get('view')) else ''}" href="?page=Accueil{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><path d="M3 10.5L12 3l9 7.5"/><path d="M5 9.5V20h14V9.5"/><path d="M9.5 20v-6h5v6"/></svg><span>Accueil</span></a><a class="{'active' if 'IA' in _cp else ''}" href="?page=IA%20Pr%C3%A9visionnelle{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><path d="M12 2v4m0 12v4M4.93 4.93l2.83 2.83m8.48 8.48l2.83 2.83M2 12h4m12 0h4M4.93 19.07l2.83-2.83m8.48-8.48l2.83-2.83"/><circle cx="12" cy="12" r="3"/></svg><span>IA Pro</span></a><a class="{'active' if _cp in ('Simulateur', 'Compte Virtuel') else ''}" href="?page=Simulateur{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><rect x="4" y="2" width="16" height="20" rx="3"/><line x1="8" y1="6" x2="16" y2="6"/><line x1="8" y1="11" x2="10" y2="11"/><line x1="14" y1="11" x2="16" y2="11"/><line x1="8" y1="15" x2="10" y2="15"/><line x1="14" y1="15" x2="16" y2="15"/></svg><span>Simulateur</span></a><a class="{'active' if _cp == 'Mon_Compte' else ''}" href="?page=IA%20Pr%C3%A9visionnelle{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><circle cx="12" cy="8" r="4"/><path d="M4 20c1.8-3.8 5-5.5 8-5.5s6.2 1.7 8 5.5"/></svg><span>Mon Compte</span></a></nav>""")(f"&sid={st.query_params.get('sid')}" if st.query_params.get('sid') else "", str(st.query_params.get('page', ''))), unsafe_allow_html=True)
        st.stop()
    last = {tk: float(_dfp["close"].iloc[-1]) for tk in tickers for _dfp in [an.load_prices(tk)] if not _dfp.empty and "close" in _dfp.columns}
    ratios = an.fundamental_ratios(fin, last)
    latest = ratios.sort_values("year").groupby("ticker").tail(1).set_index("ticker")
    show = ["year", "EPS", "PER", "PBR", "Rendement div. %", "ROE %", "ROA %", "Marge nette %",
            "Dette/Fonds propres", "Croissance CA %", "Croissance RN %"]
    st.subheader("📊 Derniers ratios fondamentaux par valeur")
    st.caption("PER, PBR et rendement calculés sur la base du dernier cours enregistré.")
    _df_disp = latest[show].round(2).astype(object).where(latest[show].notna(), "—")
    st.dataframe(_df_disp, width='stretch')

    with st.container(border=True):
        t = st.selectbox("Valeur", sorted(ratios.ticker.unique()), format_func=_fmt_tk)
        _render_recap(t)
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
                    width='stretch')
    c2.plotly_chart(go.Figure([go.Scatter(x=d.index, y=d["ROE %"], name="ROE %"),
                               go.Scatter(x=d.index, y=d["Marge nette %"], name="Marge nette %")])
                    .update_layout(title=f"{t} – rentabilité", height=350), width='stretch')

# ---------------------------------------------------------------- Screening

elif page == "Screening":
    import screening as sc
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
    st.dataframe(_res_sorted.fillna("\u2014"), width='stretch')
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
    import real_portfolio as rp
    import importlib as _il; _il.reload(rp); rp.render_real_portfolio_page(int(current_user["id"]), tickers)
    st.markdown("---")
    with st.expander("🧠 Optimisation Quantitative de Portefeuille (Markowitz Strict – Normes UCITS)", expanded=True):
        st.caption("Optimisation mathématique exacte (SLSQP) sous contraintes strictes de diversification internationale : somme des poids = 100%, positions longues uniquement (w ≥ 0), et plafond strict par émetteur (w ≤ W_max).")
        default_sel = [t for t in ["BIAT", "AB", "SFBT", "TPR", "DELICE", "SAH"] if t in tickers]
        if len(default_sel) < 3:
            default_sel = tickers[:5]
        
        with sqlite3.connect("data/bvmt.db") as _c_mk:
            _mk_smap = dict(_c_mk.execute("SELECT ticker, COALESCE(NULLIF(TRIM(sector), ''), 'Autre') FROM companies").fetchall())
            _opc_rows = _c_mk.execute("SELECT DISTINCT code, name, COALESCE(NULLIF(TRIM(cmf_category), ''), 'OPCVM') FROM opcvm WHERE vl > 0").fetchall()
        _mk_nmap = {r[0]: r[1] for r in _opc_rows}
        for r in _opc_rows: _mk_smap[r[0]] = f"\U0001f3e6 OPCVM ({r[2]})"
        _all_universe = list(tickers) + [r[0] for r in _opc_rows if r[0] not in tickers]
        _sec_of = lambda t: _mk_smap.get(t, "Autre")
        _fmt_uni = lambda t: f"{t} \u2014 {_mk_nmap[t]}" if t in _mk_nmap else _fmt_tk(t)
        if "mk_basket" not in st.session_state: st.session_state["mk_basket"] = list(default_sel)
        c_s1, c_s2, c_s3 = st.columns([1.2, 2.0, 0.8])
        _sel_sec = c_s1.selectbox("1. Secteur BVMT", ["Tous les secteurs"] + sorted(list({_sec_of(t) for t in _all_universe})), key="mk_sec_f")
        _avail = sorted([t for t in _all_universe if t not in st.session_state["mk_basket"] and (_sel_sec == "Tous les secteurs" or _sec_of(t) == _sel_sec)])
        _to_add = c_s2.selectbox("2. Valeur \u00e0 ajouter", _avail if _avail else ["(Toutes ajout\u00e9es)"], key="mk_add_sel", format_func=lambda t: f"{_fmt_uni(t)} [{_sec_of(t)}]" if t in _all_universe else t)
        c_s3.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
        if c_s3.button("\u2795 Ajouter", use_container_width=True, key="mk_add_btn", disabled=not bool(_avail)):
            st.session_state["mk_basket"].append(_to_add); st.rerun()
        sel_tickers = list(st.session_state["mk_basket"])
        st.markdown(f"**Panier actif ({len(sel_tickers)} valeurs — cliquez sur \u2715 pour retirer un titre) :**")
        for _r0 in range(0, len(sel_tickers), 5):
            _cols_b = st.columns(5)
            for _j, _tk_b in enumerate(sel_tickers[_r0:_r0+5]):
                if _cols_b[_j].button(f"\u2715 {_mk_nmap.get(_tk_b, _tk_b)[:14]} ({_sec_of(_tk_b)[:9]})", key=f"mk_rm_{_tk_b}", use_container_width=True):
                    st.session_state["mk_basket"].remove(_tk_b); st.rerun()
        c_opt2, c_opt3, c_opt4 = st.columns(3)
        _acc_s = st.session_state.get("active_real_account_summary", {})
        _acc_cash_mk = float(_acc_s.get("cash_dt", 0.0))
        _def_cap_mk = max(500.0, round(_acc_cash_mk, 2)) if _acc_cash_mk >= 500.0 else 10000.0
        capital_inv = c_opt2.number_input(f"Capital (TND) • {_acc_s.get('name', 'Compte actif')}", min_value=500.0, value=_def_cap_mk, step=1.0, key=f"mk_cap_{_acc_s.get('id', 0)}")
        rf_mk = c_opt3.number_input("Taux sans risque (%)", min_value=0.0, max_value=25.0, value=7.0, step=0.25, key="mk_rf") / 100.0
        
        n_sel = len(sel_tickers)
        min_possible_cap = int(np.ceil(100.0 / max(n_sel, 1)))
        default_cap = max(35, min_possible_cap)
        min_possible_cap = min(99, max(1, int(min_possible_cap)))
        if "mk_max_w_val" not in st.session_state:
            st.session_state["mk_max_w_val"] = int(default_cap)
        st.session_state["mk_max_w_val"] = max(int(min_possible_cap), min(100, int(st.session_state["mk_max_w_val"])))
        def _sync_mk_num():
            st.session_state["mk_max_w_val"] = int(st.session_state["mk_max_w_num"])
            st.session_state["mk_max_w_sld"] = int(st.session_state["mk_max_w_num"])
        def _sync_mk_sld():
            st.session_state["mk_max_w_val"] = int(st.session_state["mk_max_w_sld"])
            st.session_state["mk_max_w_num"] = int(st.session_state["mk_max_w_sld"])
        max_weight_pct = c_opt4.number_input(
            "Plafond max / action (%)",
            min_value=int(min_possible_cap),
            max_value=100,
            value=int(st.session_state["mk_max_w_val"]),
            step=1,
            help="Norme prudentielle UCITS : limite l'exposition maximale sur un seul émetteur (ex. 25% ou 35%).",
            key="mk_max_w_num",
            on_change=_sync_mk_num,
        )
        c_opt4.slider(
            "Ajustement rapide (%)",
            min_value=int(min_possible_cap),
            max_value=100,
            value=int(st.session_state["mk_max_w_val"]),
            step=1,
            label_visibility="collapsed",
            key="mk_max_w_sld",
            on_change=_sync_mk_sld,
        )
        _max_floor = max(0, int(100 // max(1, n_sel)))
        min_weight_pct = st.number_input("Plancher min / action choisie (%) — 0% = libre, >0% = inclut tous vos titres", min_value=0, max_value=_max_floor, value=min(5, _max_floor), step=1, key="mk_min_w")
        w_max = max_weight_pct / 100.0
        w_min = min_weight_pct / 100.0

        if n_sel >= 2:
            mat_mk = an.load_close_matrix(sorted(sel_tickers)).ffill().dropna()
            if len(mat_mk) >= 15:
                rets = mat_mk.pct_change().dropna()
                mean_rets = (rets.mean() * 252).values
                cov_mat = (rets.cov() * 252).values
                tickers_sorted = list(mat_mk.columns)
                n_assets = len(tickers_sorted)

                # Projection mathématique exacte sur le simplexe plafonné : sum(w)=1 et 0 <= w_i <= w_max
                def project_capped_simplex(v, cap, floor_w=w_min):
                    lo, hi = np.min(v) - 1.0, np.max(v)
                    for _ in range(60):
                        mid = 0.5 * (lo + hi)
                        s = np.sum(np.clip(v - mid, floor_w, cap))
                        if s > 1.0:
                            lo = mid
                        else:
                            hi = mid
                    w = np.clip(v - 0.5 * (lo + hi), floor_w, cap)
                    return w / np.sum(w)

                def port_vol_fn(w):
                    return float(np.sqrt(np.dot(w.T, np.dot(cov_mat, w))))

                def sharpe_fn(w):
                    v = port_vol_fn(w)
                    return float((np.dot(w, mean_rets) - rf_mk) / max(v, 1e-8))

                # Descente de gradient projetée (PGD) stricte
                w_sh = project_capped_simplex(np.ones(n_assets) / n_assets, w_max)
                w_mv = w_sh.copy()
                eps = 1e-5
                for step in range(400):
                    lr = 0.05 / (1.0 + 0.01 * step)
                    # Gradient Sharpe
                    g_sh = np.zeros(n_assets)
                    f0 = sharpe_fn(w_sh)
                    for i in range(n_assets):
                        dw = np.zeros(n_assets); dw[i] = eps
                        g_sh[i] = (sharpe_fn(w_sh + dw) - f0) / eps
                    w_sh = project_capped_simplex(w_sh + lr * g_sh, w_max)
                    # Gradient Volatilité Min
                    g_mv = 2.0 * (cov_mat @ w_mv)
                    w_mv = project_capped_simplex(w_mv - lr * g_mv, w_max)

                best_w = w_sh
                minv_w = w_mv

                opt_ret = float(np.dot(best_w, mean_rets))
                opt_vol = float(port_vol_fn(best_w))
                opt_sharpe = (opt_ret - rf_mk) / max(opt_vol, 1e-8)

                minv_ret = float(np.dot(minv_w, mean_rets))
                minv_vol = float(port_vol_fn(minv_w))

                # --- 2. Nuage de portefeuilles respectant strictement la contrainte w_max ---
                np.random.seed(42)
                valid_w = []
                for _ in range(15000):
                    w_cand = np.random.dirichlet(np.ones(n_assets))
                    if np.max(w_cand) <= w_max + 1e-6:
                        valid_w.append(w_cand)
                    if len(valid_w) >= 2000:
                        break
                valid_w = np.array(valid_w) if valid_w else np.array([best_w, minv_w])
                sim_rets = valid_w @ mean_rets
                sim_vols = np.sqrt(np.einsum("ij,jk,ik->i", valid_w, cov_mat, valid_w))
                sim_sharpes = (sim_rets - rf_mk) / np.where(sim_vols > 0, sim_vols, 1e-6)

                # --- 3. Graphique Frontière Efficiente sans chevauchement de légende ---
                fig_ef = go.Figure()
                fig_ef.add_trace(go.Scatter(
                    x=sim_vols * 100, y=sim_rets * 100, mode="markers",
                    marker=dict(color=sim_sharpes, colorscale="Viridis", size=5, showscale=True, colorbar=dict(title="Sharpe", x=1.02)),
                    name="Portefeuilles valides"
                ))
                fig_ef.add_trace(go.Scatter(
                    x=[opt_vol * 100], y=[opt_ret * 100],
                    mode="markers+text", text=["⭐ Sharpe Max"], textposition="top center",
                    marker=dict(color="#10B981", size=15, symbol="star", line=dict(color="#0F172A", width=1)),
                    name="Optimal (Sharpe Max)"
                ))
                fig_ef.add_trace(go.Scatter(
                    x=[minv_vol * 100], y=[minv_ret * 100],
                    mode="markers+text", text=["🛡️ Risque Min"], textposition="bottom center",
                    marker=dict(color="#38BDF8", size=13, symbol="diamond", line=dict(color="#0F172A", width=1)),
                    name="Risque Minimum"
                ))
                fig_ef.update_layout(
                    title=dict(text=f"📈 Frontière Efficiente (Plafond strict ≤ {max_weight_pct}%)", y=0.98),
                    xaxis_title="Volatilité annuelle (%)",
                    yaxis_title="Rendement annuel espéré (%)",
                    height=430,
                    template="plotly_white",
                    margin=dict(l=20, r=60, t=115, b=30),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0)
                )

                # --- 4. Matrice de Corrélation ---
                corr = rets.corr()
                fig_corr = go.Figure(data=go.Heatmap(
                    z=corr.values, x=corr.columns, y=corr.index,
                    colorscale="RdBu_r", zmin=-1, zmax=1,
                    text=np.round(corr.values, 2), texttemplate="%{text}"
                ))
                fig_corr.update_layout(
                    title=dict(text="🔗 Matrice de Corrélation des Rendements", y=0.98),
                    height=430,
                    template="plotly_white",
                    margin=dict(l=20, r=20, t=85, b=30)
                )

                col_g1, col_g2 = st.columns(2)
                col_g1.plotly_chart(fig_ef, width='stretch', config=dict(displayModeBar=False))
                col_g2.plotly_chart(fig_corr, width='stretch', config=dict(displayModeBar=False))

                # --- 5. Métriques & Tableau strict ---
                st.markdown(f"#### 🎯 Allocation Optimale Sous Contrainte Stricte (Max {max_weight_pct}% / titre)")
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Rendement annuel espéré", f"{opt_ret*100:.2f}%")
                m2.metric("Volatilité annuelle", f"{opt_vol*100:.2f}%")
                m3.metric("Ratio de Sharpe", f"{opt_sharpe:.2f}")
                m4.metric("Concentration Max", f"{np.max(best_w)*100:.1f}%", f"Plafond : {max_weight_pct}%")

                df_alloc = pd.DataFrame({
                    "Valeur BVMT": tickers_sorted,
                    "Poids Optimal (%)": np.round(best_w * 100, 2),
                    "Montant à allouer (TND)": np.round(best_w * capital_inv, 2),
                    "Poids Risque Min (%)": np.round(minv_w * 100, 2)
                }).sort_values("Poids Optimal (%)", ascending=False)
                st.dataframe(df_alloc, width='stretch', hide_index=True)
            else:
                st.warning("Historique commun insuffisant entre ces titres.")
        else:
            st.info("Veuillez sélectionner au moins 2 valeurs.")

    with st.expander("🏛️ Simulateur d'Ordre & Fiscalité Réelle BVMT (Frais IB, TVA & Retenue 10%)", expanded=False):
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


    st.divider()
    with st.expander("⚠️ Zone de réinitialisation du Portefeuille Réel", expanded=False):
        st.caption("Cette action supprime définitivement toutes vos transactions enregistrées dans votre Portefeuille Réel (n'affecte pas votre Compte Virtuel CTO/CEA).")
        confirm_rst = st.checkbox("Je confirme vouloir supprimer tout l'historique de mon portefeuille réel", key="chk_rst_real_pf")
        if st.button("🗑️ Réinitialiser mon portefeuille réel", type="secondary", disabled=not confirm_rst, key="btn_rst_real_pf"):
            import sqlite3 as _sq_rst
            _c_rst = _sq_rst.connect("data/bvmt.db")
            _uid_rst = int(current_user["id"])
            _accs_rst = [r[0] for r in _c_rst.execute("SELECT id FROM real_accounts WHERE user_id=?", (_uid_rst,)).fetchall()]
            for _aid_rst in _accs_rst:
                for _tbl_rst in ("real_transactions", "real_dividends", "real_cash_movements", "real_accounting_journal", "rp_order_blotter", "broker_scheduled_orders"):
                    _c_rst.execute(f"DELETE FROM {_tbl_rst} WHERE account_id=?", (_aid_rst,))
            _c_rst.execute("DELETE FROM broker_scheduled_orders WHERE user_id=?", (_uid_rst,))
            _c_rst.execute("UPDATE real_accounts SET cash_dt=0.0 WHERE user_id=?", (_uid_rst,))
            _c_rst.commit(); _c_rst.close()
            st.session_state["last_mail_status"] = None
            st.success("✅ Votre portefeuille réel a été réinitialisé à zéro.")
            st.rerun()
elif page == "IA Prévisionnelle":
    st.subheader("🤖 Intelligence Artificielle Analytique & Prévisionnelle")
    st.caption("Modélisation stochastique Monte Carlo (1 500 trajectoires), détection d'Anomalies (Z-Score) et scoring prédictif multi-facteurs.")
    try:
        import bvmt_guardrails as _bg_top
        _df_top_gc = _bg_top.scan_recent_bvmt_crosses("data/bvmt.db", lookback=15)
        with st.expander(f"📡 Scanner Golden Cross & Death Cross BVMT — {len(_df_top_gc)} signal(aux) valide(s) sur 15 seances (point de depart)", expanded=True):
            if _df_top_gc.empty:
                st.caption("Aucun nouveau croisement valide par les 3 verrous (Volume > MM20, RSI14, +/-6,10%).")
            else:
                _df_gold = _df_top_gc[_df_top_gc["Signal"] == "GOLDEN CROSS"].drop(columns=["Signal"])
                _df_death = _df_top_gc[_df_top_gc["Signal"] == "DEATH CROSS"].drop(columns=["Signal"])
                _cg, _cd = st.columns(2)
                _cg.markdown(f"**🟢 Golden Cross ({len(_df_gold)}) — Haussier**")
                if not _df_gold.empty:
                    _cg.dataframe(_df_gold, width="stretch", hide_index=True)
                else:
                    _cg.caption("Aucun Golden Cross recent.")
                _cd.markdown(f"**🔴 Death Cross ({len(_df_death)}) — Baissier**")
                if not _df_death.empty:
                    _cd.dataframe(_df_death, width="stretch", hide_index=True)
                else:
                    _cd.caption("Aucun Death Cross recent.")
                _opts = [f"{'🟢' if r['Signal']=='GOLDEN CROSS' else '🔴'} {r['Valeur']} ({r['Signal']} — {r['Date']})" for _, r in _df_top_gc.iterrows()]
                _sc1, _sc2 = st.columns([3, 1])
                _sel_lbl = _sc1.selectbox("Selectionner une cible detectee :", _opts, key="sel_gc_ia_target", label_visibility="collapsed")
                if _sc2.button("🔍 Analyser la cible", key="btn_gc_ia_go", type="primary", width="stretch"):
                    st.session_state["ai_tk"] = _sel_lbl.split()[1]
                    st.rerun()
    except Exception:
        pass
    c1, c2 = st.columns(2)
    ai_tk = c1.selectbox("Valeur BVMT", sorted(tickers), index=sorted(tickers).index("BIAT") if "BIAT" in tickers else 0, key="ai_tk", format_func=_fmt_tk)
    ai_hor = c2.slider("Horizon de prévision (séances)", 5, 30, 15, 5, key="ai_hor")
    import ai_engine
    r = ai_engine.run_ai_analysis(ai_tk, ai_hor)
    if r:
        if len(r.get('closes', [])) < 40:
            st.warning(f"⚠️ **Historique court ({len(r.get('closes', []))} séances / 40 minimum recommandées) :** projection purement indicative sur **{r['ticker']}**.")
        st.info(f"**Synthèse IA ({r['ticker']}) :** {r['synthese']}")
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Score IA", f"{r['score_ia']} / 100")
        k2.metric(f'Cible Mediane J+{ai_hor}', f'{r["target_median"]:.3f} TND', f'{r["expected_move_pct"]:+.2f}%')
        k3.metric("Probabilité Hausse", f"{r['prob_up']:.1f}%")
        k4.metric("Volatilité Annuelle", f"{r['ann_vol_pct']:.1f}%")
        g1, g2 = st.columns(2)
        g1.success(f"**Régime de marché :** {r['regime']}")
        g2.warning(f"**Radar d'anomalies :** {r['anomalie']}")
        _tk_gc = str(r.get("ticker", ""))
        try:
            import bvmt_guardrails as _bg_ia_p
            _df_p_gc = an.load_prices(_tk_gc).reset_index() if _tk_gc else None
            if _df_p_gc is not None and not _df_p_gc.empty:
                _gci = _bg_ia_p.analyze_bvmt_cross_df(_df_p_gc, ticker=_tk_gc)
                st.info(f"📡 **Signal Golden / Death Cross BVMT ({_tk_gc}) :** {_gci['regime']} (EMA20: `{_gci['ema_fast']}` | EMA50: `{_gci['ema_slow']}` | RSI14: `{_gci['rsi14']}` | Vol: `{_gci['vol']}` vs MM20 `{_gci['vol_ma20']}`)")
        except Exception:
            pass
        hl = min(60, len(r['closes'])); hx = list(range(-hl+1, 1)); fx = list(range(0, ai_hor+1)); lp = r['last_price']
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=fx, y=[lp]+list(r['p95_path']), mode="lines", line=dict(width=0), showlegend=False))
        fig.add_trace(go.Scatter(x=fx, y=[lp]+list(r['p05_path']), mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(16, 185, 129, 0.12)", name="Confiance 95%"))
        fig.add_trace(go.Scatter(x=fx, y=[lp]+list(r['p84_Path'] if 'p84_Path' in r else r['p84_path']), mode="lines", line=dict(width=0), showlegend=False))
        fig.add_trace(go.Scatter(x=fx, y=[lp]+list(r['p16_path']), mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(16, 185, 129, 0.28)", name="Probable 68%"))
        fig.add_trace(go.Scatter(x=hx, y=r['closes'][-hl:], mode="lines", line=dict(color="#1E3A8A", width=2.5), name="Historique (60 séances)"))
        fig.add_trace(go.Scatter(x=fx, y=[lp]+list(r['median_path']), mode="lines+markers", line=dict(color="#059669", width=2.5, dash="dash"), name="Projection Médiane IA"))
        fig.update_layout(title=dict(text=f"Projection Prévisionnelle IA - {r['ticker']} (J+{ai_hor}) séances)", y=0.97), xaxis_title="Séances (0 = Dernière clôture)", yaxis_title="Cours (TND)", height=430, template="plotly_white", margin=dict(l=16, r=16, t=132, b=32), legend=dict(orientation="h", yanchor="top", y=1.18, xanchor="left", x=0))
        st.plotly_chart(fig, width='stretch', config=dict(displayModeBar=False))
        _c_arr = np.asarray(r.get("closes", []), dtype=float)
        _lr = np.diff(np.log(np.maximum(_c_arr, 1e-6))) if len(_c_arr) > 1 else np.array([0.0])
        _mu_l, _mu_s = float(np.mean(_lr[-min(120, len(_lr)):])), float(np.mean(_lr[-min(20, len(_lr)):]))
        _mu_a = float(np.clip(0.60 * _mu_l + 0.40 * _mu_s, -0.0035, 0.0035)) * (len(_c_arr) / 40.0 if len(_c_arr) < 40 else 1.0)
        _sig_d = (r["ann_vol_pct"] / 100.0) / np.sqrt(252.0)
        _p16_end = float(r["p16_path"][-1]) if len(r.get("p16_path", [])) > 0 else r["target_median"]
        _p84_end = float(r["p84_path"][-1]) if len(r.get("p84_path", [])) > 0 else r["target_median"]
        _p05_end = float(r["p05_path"][-1]) if len(r.get("p05_path", [])) > 0 else r["target_median"]
        _p95_end = float(r["p95_path"][-1]) if len(r.get("p95_path", [])) > 0 else r["target_median"]
        _ch_r = sqlite3.connect('data/bvmt.db')
        _h_px = [float(x[0]) for x in _ch_r.execute('SELECT close FROM prices WHERE ticker=? AND close IS NOT NULL ORDER BY date ASC', (r['ticker'],)).fetchall()]
        _ch_r.close()
        if len(_h_px) >= 15:
            _p_cur, _p_hi = _h_px[-1], max(_h_px[-250:])
            _dd_hist = ((_p_cur / _p_hi) - 1.0) * 100.0 if _p_hi > 0 else 0.0
            _w20 = _h_px[-20:] if len(_h_px) >= 20 else _h_px
            _rng20 = ((max(_w20) - min(_w20)) / max(0.001, min(_w20))) * 100.0
            _var20 = ((_p_cur / _w20[0]) - 1.0) * 100.0 if _w20[0] > 0 else 0.0
            if _dd_hist <= -20.0 or (_var20 <= -12.0 and r['rsi_14'] < 35):
                st.error(f"🚨 **Diagnostic Historique — ÉTAT DE KRACH / BAISSE SÉVÈRE** (Repli de **{_dd_hist:.1f} %** vs plus haut 1 an | Var. 20j : **{_var20:+.1f} %** | RSI : **{r['rsi_14']:.1f}**).\n\n**Conseil de gestion :** Prudence maximale — Évitez d'acheter précipitamment en pleine chute ; attendez une stabilisation confirmée et un franchissement de la MM20 ({r['mm20']:.3f} TND) avant toute entrée.")
            elif _rng20 <= 6.5 and abs((_p_cur / max(0.001, r['mm20'])) - 1.0) * 100.0 <= 3.0:
                st.info(f"⚖️ **Diagnostic Historique — PHASE DE CONSOLIDATION (RANGE)** (Canal 20j étroit : **{min(_w20):.3f} – {max(_w20):.3f} TND**, amplitude **{_rng20:.1f} %** | Repli vs sommet : **{_dd_hist:.1f} %**).\n\n**Conseil de gestion :** Le titre digère ses mouvements dans une zone d'équilibre — Privilégiez une accumulation fractionnée près du bas du canal ({min(_w20):.3f} TND) ou attendez la cassure haussière de {max(_w20):.3f} TND.")
            elif _p_cur >= r['mm20'] >= r['mm50'] and _dd_hist > -10.0:
                st.success(f"📈 **Diagnostic Historique — TENDANCE HAUSSIÈRE ÉTABLIE** (Cours > MM20 > MM50 | Repli vs sommet : **{_dd_hist:.1f} %** | Var. 20j : **{_var20:+.1f} %**).\n\n**Conseil de gestion :** Dynamique constructive — Accompagnement de tendance envisageable tant que le cours préserve le support dynamique MM20 ({r['mm20']:.3f} TND).")
            else:
                st.warning(f"📉 **Diagnostic Historique — CORRECTION TECHNIQUE MODÉRÉE** (Repli de **{_dd_hist:.1f} %** vs sommet | Var. 20j : **{_var20:+.1f} %** | Amplitude 20j : **{_rng20:.1f} %**).\n\n**Conseil de gestion :** Phase de repli intermédiaire — Surveillez le comportement du titre au contact de la MM50 ({r['mm50']:.3f} TND) avant de renforcer.")
        # Section Methodologie Quantitative & Formules masquee
    else:
        st.warning("Historique insuffisant pour la modélisation prévisionnelle sur ce titre.")


    st.markdown("---")
    st.markdown(f"### 🏆 Palmarès IA Automatique : Top 10 des Opportunités BVMT (Horizon J+{ai_hor})")
    st.caption("Classement quantitatif calculé automatiquement sur l'ensemble des valeurs cotées de la base selon leur Score IA multi-facteurs.")

    @st.cache_data(ttl=900)
    def _cached_ai_scan(tks_tuple, hor):
        import ai_engine
        return ai_engine.scan_bvmt_opportunities(list(tks_tuple), horizon_days=hor)

    import risque_bvmt as _rb_scan
    _valid_tks = tuple(sorted(t for t in tickers if t.upper() not in ('PX1', 'PX2', 'TUNINDEX', 'TUNINDEX20') and _rb_scan.diagnostic_titre(t).get('nb_jours', 0) >= 40))
    df_scan = _cached_ai_scan(_valid_tks, ai_hor)
    if not df_scan.empty:
        st.markdown("#### 🟢 Top 10 Meilleurs Scores IA")
        st.dataframe(df_scan.head(10), width='stretch', hide_index=True)
        st.markdown("#### 🔴 Top 5 Sous Pression")
        st.dataframe(
            df_scan.tail(5).sort_values("Score IA (/100)", ascending=True),
            width='stretch',
            hide_index=True
        )



elif page in ("Admin_Clients", "Admin_Paiements", "Admin_Visiteurs", "Admin_Data", "Admin_Backup", "Admin_Securite") and str((current_user or {}).get("role", "")).lower() == "admin":
    import importlib as _imp_bo, admin_backoffice as _bo_mod
    _imp_bo.reload(_bo_mod)
    _bo_map = {"Admin_Clients": "👥 Gestion Équipe & Clients", "Admin_Paiements": "💳 Abonnements & Messagerie", "Admin_Visiteurs": "📊 Suivi des Internautes", "Admin_Data": "⚙️ Administration & Importation des Données", "Admin_Backup": "💾 Sauvegardes (PC / Cloud / USB)", "Admin_Securite": "🛡️ Sécurité & Anti-Brute Force"}
    _bo_mod.render_embedded_backoffice(_bo_map[page], current_user)
    if page == "Admin_Clients":
        st.markdown("---")
        import institutional_org as _inst_adm
        _inst_adm.render_admin_org_billing(DB_PATH if "DB_PATH" in globals() else "data/bvmt.db")
elif page == "Mon_Compte":
    import user_account as _uacc, importlib as _imp_ua; _imp_ua.reload(_uacc)
    def _on_acc_deleted():
        st.session_state.pop("auth_user", None)
        st.query_params.clear()
        st.rerun()
    _uacc.render_mon_compte(current_user, on_deleted=_on_acc_deleted)
elif page == "Abonnement":
    if current_user and (str(current_user.get("role", "")).lower() in ("institutionnel", "admin") or str(current_user.get("username", "")).lower() == "instit.test@btaq.tn" or bool(current_user.get("org_id"))):
        import institutional_org as _inst_sub
        _inst_sub.render_institutional_workspace(DB_PATH if "DB_PATH" in globals() else "data/bvmt.db", int(current_user["id"]))
    auth_manager.init_billing_db()
    st.subheader("💳 Abonnement Investisseur Pro & Facturation (TND)")
    real_role, exp_date = auth_manager.get_user_subscription_info(current_user["id"])
    st.session_state["auth_user"]["role"] = real_role

    import importlib as _imp_am; _imp_am.reload(auth_manager); auth_manager.ensure_pass_columns()
    _pconn = sqlite3.connect(DB_PATH if "DB_PATH" in globals() else "data/bvmt.db")
    _prow = _pconn.execute("SELECT pass_quota, last_pass_amount FROM users WHERE id=?", (int(current_user["id"]),)).fetchone()
    _pconn.close()
    _p_quota = int(_prow[0]) if (_prow and _prow[0] is not None) else -1
    _p_credit = float(_prow[1]) if (_prow and _prow[1] is not None) else 0.0
    _pro_discounted = max(0.0, round(49.0 - _p_credit, 3))
    if real_role == "pro" and _p_quota > 0:
        st.success(f"⚡ **Pass Pro Actif : {_p_quota} simulation(s) restante(s)** — Valable jusqu'au **{exp_date or '—'}** • Crédit déductible sur Mensuel Pro : **{_p_credit:.3f} TND** (Mensuel Pro à **{_pro_discounted:.1f} TND**).")
    elif real_role == "pro":
        st.success(f"⭐ **Statut actif : Abonné Investisseur Pro** — Valide jusqu'au **{exp_date or 'Illimité'}**")
    elif real_role == "free":
        _cred_txt = f" • Crédit Pass déductible : **{_p_credit:.3f} TND** (Mensuel Pro à **{_pro_discounted:.1f} TND**)" if _p_credit > 0 else ""
        st.info(f"👤 **Statut actuel : Compte Découverte (Gratuit)** — Testez nos Pass sans engagement dès 7,900 TND ou passez à l'offre Pro{_cred_txt}.")
    st.markdown("#### ⚡ Paliers Pass Évolutifs — Pay-As-You-Go → Abonnement Pro")
    st.caption("Testez l'IA Prévisionnelle, le Palmarès Top 10 et l'Optimiseur UCITS sans engagement. Le montant de votre dernier Pass est intégralement déduit si vous migrez vers l'abonnement Mensuel Pro !")
    st.markdown("""<style>
    @keyframes btaqShine { 0% { left: -75%; } 100% { left: 135%; } }
    @keyframes btaqPulse { 0%,100% { box-shadow: 0 6px 20px rgba(245,158,11,0.18); } 50% { box-shadow: 0 10px 28px rgba(245,158,11,0.38); } }
    .btaq-ad-card { position:relative; overflow:hidden; border-radius:16px; padding:18px 16px 14px 16px; color:#f8fafc; transition:transform .25s ease, box-shadow .25s ease; min-height:215px; }
    .btaq-ad-card:hover { transform:translateY(-5px) scale(1.01); }
    .btaq-ad-card::after { content:""; position:absolute; top:0; left:-75%; width:50%; height:100%; background:linear-gradient(120deg,transparent,rgba(255,255,255,0.16),transparent); transform:skewX(-22deg); animation:btaqShine 4.5s infinite; pointer-events:none; }
    .btaq-ad-1 { background:linear-gradient(135deg,#0f172a 0%,#1e3a8a 100%); border:1.5px solid #38bdf8; }
    .btaq-ad-2 { background:linear-gradient(135deg,#1e1b4b 0%,#78350f 100%); border:2px solid #f59e0b; animation:btaqPulse 3s infinite; }
    .btaq-ad-3 { background:linear-gradient(135deg,#064e3b 0%,#0f172a 100%); border:1.5px solid #10b981; }
    .btaq-badge { display:inline-block; font-size:11px; font-weight:800; letter-spacing:.6px; padding:3px 10px; border-radius:999px; margin-bottom:8px; text-transform:uppercase; }
    .btaq-price { font-size:26px; font-weight:900; margin:4px 0 8px 0; color:#fde047; }
    .btaq-list { margin:0; padding-left:16px; font-size:13.5px; line-height:1.55; color:#e2e8f0; }
    </style>""", unsafe_allow_html=True)
    p1, p2, p3 = st.columns(3)
    with p1:
        st.markdown("""<div class="btaq-ad-card btaq-ad-1"><span class="btaq-badge" style="background:#0284c7;color:#fff;">⚡ DÉCOUVERTE RAPIDE</span><div style="font-size:17px;font-weight:800;">Pass Flash 48h</div><div class="btaq-price">7,900 <span style="font-size:13px;font-weight:600;">TND</span></div><ul class="btaq-list"><li><b>10 simulations IA Pro</b> (48h)</li><li>Palmarès Top 10 &amp; UCITS inclus</li><li>Mensuel Pro ensuite à <b>41,1 TND</b></li></ul></div>""", unsafe_allow_html=True)
        if st.button("⚡ Commander Pass Flash (7,9 TND) →", key="btn_pass_0", type="primary", use_container_width=True):
            st.session_state["selected_pass_idx"] = 0
            st.session_state["scroll_to_pay"] = True
            st.rerun()
    with p2:
        st.markdown("""<div class="btaq-ad-card btaq-ad-2"><span class="btaq-badge" style="background:#f59e0b;color:#111827;">🔥 LE PLUS POPULAIRE</span><div style="font-size:17px;font-weight:800;">Pass Semaine Active 7j</div><div class="btaq-price">19,900 <span style="font-size:13px;font-weight:600;">TND</span></div><ul class="btaq-list"><li><b>35 simulations IA Pro</b> (7 jours)</li><li>Idéal suivi hebdomadaire BVMT</li><li>Mensuel Pro ensuite à <b>29,1 TND</b></li></ul></div>""", unsafe_allow_html=True)
        if st.button("🚀 Commander Pass Semaine (19,9 TND) →", key="btn_pass_1", type="primary", use_container_width=True):
            st.session_state["selected_pass_idx"] = 1
            st.session_state["scroll_to_pay"] = True
            st.rerun()
    with p3:
        st.markdown("""<div class="btaq-ad-card btaq-ad-3"><span class="btaq-badge" style="background:#10b981;color:#052e16;">💎 MEILLEURE VALEUR</span><div style="font-size:17px;font-weight:800;">Pass Mois Découverte 30j</div><div class="btaq-price">34,900 <span style="font-size:13px;font-weight:600;">TND</span></div><ul class="btaq-list"><li><b>80 simulations IA Pro</b> (30 jours)</li><li>Accès complet sans engagement</li><li>Mensuel Pro ensuite à <b>14,1 TND</b></li></ul></div>""", unsafe_allow_html=True)
        if st.button("💎 Commander Pass Mois (34,9 TND) →", key="btn_pass_2", type="primary", use_container_width=True):
            st.session_state["selected_pass_idx"] = 2
            st.session_state["scroll_to_pay"] = True
            st.rerun()
    st.markdown("---")
    if real_role not in ('pro', 'free'):
        st.info(f"🛡️ **Compte Équipe ({real_role.upper()})** — Aperçu complet des offres et des 5 moyens de paiement disponibles pour vos clients.")

    if real_role in ("free", "pro", "admin", "moderator", "moderateur"):
        c_p1, c_p2 = st.columns(2)
        with c_p1:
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

        st.markdown('<div id="btaq-pay-anchor"></div>', unsafe_allow_html=True)
        st.markdown("#### 🔄 Renouvellement ou Migration d'offre")
        if st.session_state.get("selected_pass_idx") is not None:
            _chosen_names = ["Pass Flash 48h (7,900 TND)", "Pass Semaine Active 7j (19,900 TND)", "Pass Mois Découverte 30j (34,900 TND)"]
            st.success(f"🎯 **Offre sélectionnée : {_chosen_names[st.session_state['selected_pass_idx']]}** — Choisissez votre moyen de paiement (Flouci, D17 ou Virement), indiquez la référence et cliquez sur **Confirmer ma demande** ci-dessous.")
        if st.session_state.pop("scroll_to_pay", False):
            import streamlit.components.v1 as _stc_scroll
            _stc_scroll.html("<script>setTimeout(function(){var el=window.parent.document.getElementById('btaq-pay-anchor');if(el){el.scrollIntoView({behavior:'smooth',block:'start'});}},180);</script>", height=0)
        _pro_lbl = f"Mensuel Pro ({_pro_discounted:.1f} TND / 30 jours - Crédit Pass déduit)" if _p_credit > 0 else "Mensuel Pro (49 TND / 30 jours)"
        _plans = [
            "Pass Flash 48h (7.9 TND / 48h - 10 simulations Pro)",
            "Pass Semaine Active 7j (19.9 TND / 7j - 35 simulations Pro)",
            "Pass Mois Découverte 30j (34.9 TND / 30j - 80 simulations Pro)",
            "Pack Étudiant -50 % (24.5 TND / 30 jours - Carte étudiant requise)",
            _pro_lbl,
            "Annuel Pro (450 TND / 365 jours)",
            "Pack Institutionnel / Trimestriel (390 TND / 90 jours)",
        ]
        _cp_raw = str(current_user.get("plan") or current_user.get("subscription_plan") or "").lower()
        _pass_sel = st.session_state.get("selected_pass_idx")
        _def_i = int(_pass_sel) if _pass_sel in (0, 1, 2) else (3 if ("etudiant" in _cp_raw or "étudiant" in _cp_raw) else (5 if "annuel" in _cp_raw else (6 if ("institutionnel" in _cp_raw or "trimestriel" in _cp_raw) else 4)))
        with st.form("payment_sub_form"):
            op_type = st.selectbox("Type d'opération", ["🔁 Renouveler mon abonnement actuel (cumul des jours restants)", "🚀 Migrer vers une autre offre (changement de formule)"])
            _is_mig = op_type.startswith("🚀")
            sel_plan = st.selectbox("Formule souhaitée (renouvellement ou nouvelle offre)", _plans, index=_def_i)
            amt = 7.9 if "Pass Flash" in sel_plan else (19.9 if "Pass Semaine" in sel_plan else (34.9 if "Pass Mois" in sel_plan else (450.0 if "Annuel" in sel_plan else (390.0 if ("Institutionnel" in sel_plan or "Trimestriel" in sel_plan) else (24.5 if "Étudiant" in sel_plan else _pro_discounted)))))
            _days = 2 if "Pass Flash" in sel_plan else (7 if "Pass Semaine" in sel_plan else (365 if "Annuel" in sel_plan else (90 if ("Institutionnel" in sel_plan or "Trimestriel" in sel_plan) else 30)))
            st.caption(f"💳 **Tarifs & durées :** Mensuel 49 TND (30j) • Trimestriel 390 TND (90j) • Annuel 450 TND (365j) • Étudiant 24.5 TND (30j). Votre solde restant est cumulé automatiquement.")
            sel_method = st.selectbox(
                "Moyen de règlement (Cartes bancaires acceptées via Flouci & D17)",
                [
                    "Flouci (Portefeuille Mobile / Carte Bancaire CIB)",
                    "D17 (La Poste Tunisienne / e-Dinar / Carte Bancaire)",
                    "Virement Bancaire (RIB)",
                "Virement sur carte en devise (EUR / USD)",
                "Paiement par carte bancaire (CIB / Visa / Mastercard)"
                ]
            )
            ref_in = st.text_input("Référence de transaction / N° de reçu", placeholder="ex: FLOUCI-94821 ou D17-849201")
            proof_file = st.file_uploader("📎 Joindre votre reçu de paiement (et votre Carte d'Étudiant pour le Pack Étudiant -50 %) [JPG, PNG, PDF]", type=["png", "jpg", "jpeg", "pdf"])
            if st.form_submit_button("✅ Confirmer ma demande (Renouvellement / Migration)", type="primary", width="stretch"):
                amt = 7.9 if "Pass Flash" in sel_plan else (19.9 if "Pass Semaine" in sel_plan else (34.9 if "Pass Mois" in sel_plan else (450.0 if "Annuel" in sel_plan else (390.0 if ("Institutionnel" in sel_plan or "Trimestriel" in sel_plan) else (24.5 if "Étudiant" in sel_plan else _pro_discounted)))))
                if "Étudiant" in sel_plan and proof_file is None:
                    st.error("🎓 Pour bénéficier du Pack Étudiant à moitié prix (-50 %), veuillez obligatoirement joindre une copie lisible de votre carte d'étudiant en cours de validité.")
                    st.markdown((lambda _sq, _cp: f"""<nav class="bvmt-mobile-tabbar"><a class="{'active' if (_cp in ('', 'Accueil') and not st.query_params.get('view')) else ''}" href="?page=Accueil{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><path d="M3 10.5L12 3l9 7.5"/><path d="M5 9.5V20h14V9.5"/><path d="M9.5 20v-6h5v6"/></svg><span>Accueil</span></a><a class="{'active' if 'IA' in _cp else ''}" href="?page=IA%20Pr%C3%A9visionnelle{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><path d="M12 2v4m0 12v4M4.93 4.93l2.83 2.83m8.48 8.48l2.83 2.83M2 12h4m12 0h4M4.93 19.07l2.83-2.83m8.48-8.48l2.83-2.83"/><circle cx="12" cy="12" r="3"/></svg><span>IA Pro</span></a><a class="{'active' if _cp in ('Simulateur', 'Compte Virtuel') else ''}" href="?page=Simulateur{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><rect x="4" y="2" width="16" height="20" rx="3"/><line x1="8" y1="6" x2="16" y2="6"/><line x1="8" y1="11" x2="10" y2="11"/><line x1="14" y1="11" x2="16" y2="11"/><line x1="8" y1="15" x2="10" y2="15"/><line x1="14" y1="15" x2="16" y2="15"/></svg><span>Simulateur</span></a><a class="{'active' if _cp == 'Mon_Compte' else ''}" href="?page=IA%20Pr%C3%A9visionnelle{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><circle cx="12" cy="8" r="4"/><path d="M4 20c1.8-3.8 5-5.5 8-5.5s6.2 1.7 8 5.5"/></svg><span>Mon Compte</span></a></nav>""")(f"&sid={st.query_params.get('sid')}" if st.query_params.get('sid') else "", str(st.query_params.get('page', ''))), unsafe_allow_html=True)
                    st.stop()
                _proof_tag = ""
                if proof_file is not None:
                    os.makedirs("data/payment_proofs", exist_ok=True)
                    _raw_bytes = proof_file.getvalue()
                    if len(_raw_bytes) > 5 * 1024 * 1024:
                        st.error("Le fichier justificatif depasse la limite autorisee de 5 Mo."); st.stop()
                    _ext = os.path.splitext(proof_file.name)[1].lower()
                    if _ext not in (".png", ".jpg", ".jpeg", ".pdf"): _ext = ".png"
                    _safe_u = _re_sec.sub(r"[^a-zA-Z0-9_-]", "", str(current_user.get("username", "user")))[:30] or "user"
                    _fname = f"proof_{_safe_u}_{__import__('datetime').datetime.now().strftime('%Y%m%d_%H%M%S')}{_ext}"
                    with open(os.path.join("data/payment_proofs", _fname), "wb") as _fp:
                        _fp.write(_raw_bytes)
                    _proof_tag = f" [Reçu: {_fname}]"
                ok_p, msg_p = auth_manager.submit_payment_request(current_user["id"], current_user["username"], sel_plan, amt, sel_method, ("[MIGRATION] " if _is_mig else "[RENOUVELLEMENT] ") + (ref_in or "").strip() + _proof_tag)
                if ok_p:
                    st.session_state['selected_pass_idx'] = None
                    st.session_state['btaq_purchase_modal'] = {'plan': sel_plan, 'amount': f'{amt:.3f} TND', 'method': sel_method, 'ref': (ref_in or 'Non renseignée').strip(), 'date': __import__('datetime').datetime.now().strftime('%d/%m/%Y à %H:%M')}
                    st.rerun()
                else:
                    st.error(msg_p)

    if st.session_state.get('btaq_purchase_modal'):
        _pm = st.session_state['btaq_purchase_modal']
        @st.dialog('🧾 Confirmation de votre commande — βTAQ.AI')
        def _show_btaq_purchase_modal():
            st.success('✅ **Votre demande d\'achat a bien été enregistrée !**')
            st.markdown(f"- **Offre commandée :** `{_pm['plan']}`\n- **Montant TTC :** **`{_pm['amount']}`**\n- **Moyen de paiement :** {_pm['method']}\n- **Référence transmise :** `{_pm['ref']}`\n- **Date & heure :** {_pm['date']}\n- **État actuel :** ⏳ **`En attente de validation Admin`**")
            st.info('📌 **Prochaine étape :** Dès vérification de votre règlement par l\'équipe **βTAQ.AI**, votre Pass ou abonnement sera activé automatiquement et votre **Ticket de caisse / Facture avec QR Code officiel** apparaîtra dans votre espace.')
            if st.button('✅ J\'ai lu et compris — Fermer cette fenêtre', type='primary', use_container_width=True):
                st.session_state.pop('btaq_purchase_modal', None)
                st.rerun()
        _show_btaq_purchase_modal()
        st.markdown("#### 📜 Historique de mes paiements")
        df_my_pay = auth_manager.list_payments(username=current_user["username"])
        if not df_my_pay.empty:
            st.dataframe(df_my_pay, width='stretch', hide_index=True)
        else:
            st.caption("Aucune transaction enregistrée sur ce compte.")


elif page in ("Gestion Utilisateurs", "Import des données"):
    st.warning("🛡️ Module réservé au Back-Office Administrateur isolé (port 8502).")

st.markdown("---")
st.markdown(
    """
    <div style="margin-top:26px; padding:18px 20px; background:#F8FAFC; border:1px solid #E2E8F0; border-radius:12px;"><div style="text-align:center; font-size:13px; font-weight:800; color:#0B192C; letter-spacing:0.5px; margin-bottom:12px; text-transform:uppercase;">Espace Partenaires Institutionnels &amp; Sponsors Officiels (4 Emplacements Disponibles)</div><div style="display:grid; grid-template-columns:repeat(4, 1fr); gap:14px; margin-bottom:18px;"><div style="background:#FFFFFF; border:1.5px dashed #CBD5E1; border-radius:10px; padding:16px 10px; text-align:center;"><div style="font-size:11px; font-weight:800; color:#D4AF37;">EMPLACEMENT 01</div><div style="font-size:13px; font-weight:700; color:#0B192C; margin:4px 0;">Banque Partenaire</div><div style="font-size:11px; color:#64748B;">Présentation institutionnelle</div></div><div style="background:#FFFFFF; border:1.5px dashed #CBD5E1; border-radius:10px; padding:16px 10px; text-align:center;"><div style="font-size:11px; font-weight:800; color:#D4AF37;">EMPLACEMENT 02</div><div style="font-size:13px; font-weight:700; color:#0B192C; margin:4px 0;">Soci&eacute;t&eacute; de Gestion OPCVM</div><div style="font-size:11px; color:#64748B;">Présentation institutionnelle</div></div><div style="background:#FFFFFF; border:1.5px dashed #CBD5E1; border-radius:10px; padding:16px 10px; text-align:center;"><div style="font-size:11px; font-weight:800; color:#D4AF37;">EMPLACEMENT 03</div><div style="font-size:13px; font-weight:700; color:#0B192C; margin:4px 0;">Interm&eacute;diaire en Bourse</div><div style="font-size:11px; color:#64748B;">Information institutionnelle</div></div><div style="background:#FFFFFF; border:1.5px dashed #CBD5E1; border-radius:10px; padding:16px 10px; text-align:center;"><div style="font-size:11px; font-weight:800; color:#D4AF37;">EMPLACEMENT 04</div><div style="font-size:13px; font-weight:700; color:#0B192C; margin:4px 0;">Compagnie d&#39;Assurance</div><div style="font-size:11px; color:#64748B;">&Eacute;pargne &amp; Pr&eacute;voyance</div></div></div><div style="display:flex; justify-content:center; align-items:center; gap:14px; padding:10px 0; border-top:1px solid #E2E8F0;"><span style="font-size:12px; font-weight:700; color:#0B192C;">Suivez <span style="color:#D4AF37;">&#946;</span>TAQ<span style="color:#10B981;">.AI</span> :</span><a href="https://linkedin.com" target="_blank" title="LinkedIn BTAQ.AI" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#0B192C; color:#FFFFFF; text-decoration:none; font-weight:800; font-size:13px;">in</a><a href="https://facebook.com" target="_blank" title="Facebook BTAQ.AI" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#0B192C; color:#FFFFFF; text-decoration:none; font-weight:800; font-size:14px;">f</a><a href="https://instagram.com" target="_blank" title="Instagram BTAQ.AI" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#0B192C; color:#FFFFFF; text-decoration:none; font-weight:700; font-size:11px;">IG</a><a href="https://x.com" target="_blank" title="X BTAQ.AI" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#0B192C; color:#FFFFFF; text-decoration:none; font-weight:800; font-size:13px;">X</a><a href="mailto:contact@btaq.tn" title="Email contact@btaq.tn" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#10B981; color:#FFFFFF; text-decoration:none; font-weight:800; font-size:13px;">@</a></div><div style="text-align:center; padding-top:10px; color:#475569; font-size:0.84rem;"><strong><span style="color:#D4AF37;">&#946;</span>TAQ<span style="color:#10B981;">.AI</span> &mdash; Bourse, Technologie &amp; Analyse Quantitative</strong><br><span style="font-size:0.78rem; color:#64748B;">&copy; 2026 &beta;TAQ.AI &mdash; Tous droits r&eacute;serv&eacute;s &bull; 01 Rue 13 Ao&ucirc;t 1956, Carthage Byrsa, 2025 Tunis &bull; <a href="https://btaq.tn" target="_blank" style="color:#0B192C; font-weight:600; text-decoration:none;">www.btaq.tn</a> &bull; contact@btaq.tn</span></div></div>
        <span>Données de marché &amp; indices officiels (TUNINDEX / TUNINDEX20) · Outil d'aide à la décision, gestion de portefeuille &amp; recherche quantitative</span><br/>
    <style>
        header[data-testid="stHeader"] { background: transparent !important; visibility: visible !important; }
        [data-testid="stExpandSidebarButton"], [data-testid="collapsedControl"] {
            visibility: visible !important;
            opacity: 1 !important;
            color: #0f294a !important;
        }
        [data-testid="stExpandSidebarButton"] svg, [data-testid="collapsedControl"] svg {
            fill: #0f294a !important;
            color: #0f294a !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)






st.markdown("""<style>
div[data-testid="stDownloadButton"] > button {
    background-color: #0B192C !important;
    color: #FFFFFF !important;
    border: 1.5px solid #D4AF37 !important;
}
div[data-testid="stDownloadButton"] > button *,
div[data-testid="stDownloadButton"] > button p,
div[data-testid="stDownloadButton"] > button span {
    color: #FFFFFF !important;
}
</style>""", unsafe_allow_html=True)


st.markdown('''<style>
html body [data-testid="stAppViewContainer"] div[data-testid="stDownloadButton"] > button,
html body [data-testid="stAppViewContainer"] [data-testid="stDownloadButton"] button {
    background-color: #0B192C !important;
    background: #0B192C !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    border: 1.5px solid #D4AF37 !important;
    border-radius: 8px !important;
    opacity: 1 !important;
}
html body [data-testid="stAppViewContainer"] div[data-testid="stDownloadButton"] > button *,
html body [data-testid="stAppViewContainer"] [data-testid="stDownloadButton"] button *,
html body [data-testid="stAppViewContainer"] [data-testid="stDownloadButton"] button p,
html body [data-testid="stAppViewContainer"] [data-testid="stDownloadButton"] button span {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    opacity: 1 !important;
}
</style>''', unsafe_allow_html=True)


st.markdown('''<style>
[data-testid="stDownloadButton"] button, [data-testid="stDownloadButton"] button:hover {
    background-color: #0B192C !important; background: #0B192C !important; border: 1.5px solid #D4AF37 !important;
}
[data-testid="stDownloadButton"] [data-testid="stMarkdownContainer"],
[data-testid="stDownloadButton"] [data-testid="stMarkdownContainer"] p,
[data-testid="stDownloadButton"] button span, [data-testid="stDownloadButton"] button div {
    background-color: transparent !important; color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; font-weight: 700 !important;
}
</style>''', unsafe_allow_html=True)


st.markdown('''<style>
div[data-testid="stDownloadButton"] > button,
div[data-testid="stDownloadButton"] > button > div,
div[data-testid="stDownloadButton"] > button > div > p,
div[data-testid="stDownloadButton"] > button span {
    background-color: #0B192C !important;
    background: #0B192C !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}
</style>''', unsafe_allow_html=True)

st.markdown('''<style>
/* CHARTE GRAPHIQUE STRICTE BTAQ.AI SUR TOUS LES BOUTONS DU SITE */
html body [data-testid="stAppViewContainer"] button[kind="primary"],
html body [data-testid="stAppViewContainer"] [data-testid="stBaseButton-primary"],
html body [data-testid="stAppViewContainer"] div[data-testid="stDownloadButton"] > button,
html body [data-testid="stAppViewContainer"] [data-testid="stDownloadButton"] button {
    background: #0B192C !important;
    background-color: #0B192C !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    border: 1.5px solid #D4AF37 !important;
    border-radius: 8px !important;
    font-weight: 700 !important;
    transition: all 0.2s ease !important;
}
html body [data-testid="stAppViewContainer"] button[kind="primary"] *,
html body [data-testid="stAppViewContainer"] [data-testid="stBaseButton-primary"] *,
html body [data-testid="stAppViewContainer"] div[data-testid="stDownloadButton"] button *,
html body [data-testid="stAppViewContainer"] div[data-testid="stDownloadButton"] button p,
html body [data-testid="stAppViewContainer"] div[data-testid="stDownloadButton"] button span,
html body [data-testid="stAppViewContainer"] div[data-testid="stDownloadButton"] button div {
    background: transparent !important;
    background-color: transparent !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}
html body [data-testid="stAppViewContainer"] button[kind="primary"]:hover,
html body [data-testid="stAppViewContainer"] [data-testid="stBaseButton-primary"]:hover,
html body [data-testid="stAppViewContainer"] div[data-testid="stDownloadButton"] button:hover {
    background: #0B192C !important;
    background-color: #0B192C !important;
    border-color: #10B981 !important;
    box-shadow: 0 4px 12px rgba(16, 185, 129, 0.25) !important;
}
html body [data-testid="stAppViewContainer"] button[kind="secondary"],
html body [data-testid="stAppViewContainer"] [data-testid="stBaseButton-secondary"],
html body [data-testid="stAppViewContainer"] a[data-testid="stLinkButton"] {
    background: #FFFFFF !important;
    background-color: #FFFFFF !important;
    color: #0B192C !important;
    -webkit-text-fill-color: #0B192C !important;
    border: 1.5px solid #0B192C !important;
    border-radius: 8px !important;
    font-weight: 700 !important;
}
html body [data-testid="stAppViewContainer"] button[kind="secondary"] *,
html body [data-testid="stAppViewContainer"] [data-testid="stBaseButton-secondary"] *,
html body [data-testid="stAppViewContainer"] a[data-testid="stLinkButton"] * {
    color: #0B192C !important;
    -webkit-text-fill-color: #0B192C !important;
}
html body [data-testid="stAppViewContainer"] button[kind="secondary"]:hover,
html body [data-testid="stAppViewContainer"] [data-testid="stBaseButton-secondary"]:hover,
html body [data-testid="stAppViewContainer"] a[data-testid="stLinkButton"]:hover {
    background: #F8FAFC !important;
    background-color: #F8FAFC !important;
    border-color: #D4AF37 !important;
}
</style>''', unsafe_allow_html=True)


st.markdown('''<style>
[data-testid="stChatInput"], [data-testid="stChatInput"] > div {
    background-color: #FFFFFF !important;
    border: 2px solid #0B192C !important;
    border-radius: 10px !important;
    box-shadow: 0 3px 10px rgba(11, 25, 44, 0.08) !important;
}
[data-testid="stChatInput"]:focus-within, [data-testid="stChatInput"] > div:focus-within {
    border-color: #10B981 !important;
}
[data-testid="stChatInput"] button {
    background-color: #0B192C !important;
    border: 1.5px solid #D4AF37 !important;
    border-radius: 8px !important;
}
[data-testid="stChatInput"] button svg {
    fill: #D4AF37 !important;
    color: #D4AF37 !important;
}
</style>''', unsafe_allow_html=True)


with st.expander('\U0001f4ac Forum \u00c9conomique \u03b2TAQ.AI (Espace Membres Inscrits)', expanded=False):
    import sqlite3 as _sq_m
    with _sq_m.connect('data/bvmt.db', timeout=10) as _cm:
        _cm.execute('CREATE TABLE IF NOT EXISTS forum_posts(id INTEGER PRIMARY KEY AUTOINCREMENT, author TEXT, topic TEXT, message TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)')
        with st.form('member_forum_form', clear_on_submit=True):
            _mt = st.selectbox('Th\u00e8me', ['March\u00e9 BVMT', 'Fiscalit\u00e9 & CEA', 'Analyse Technique & IA', 'Macro\u00e9conomie Tunisie'], key='mf_top')
            _mm = st.text_area('Partagez votre analyse ou question avec la communaut\u00e9', height=75, key='mf_msg')
            if st.form_submit_button('Publier') and _mm.strip():
                _u_m = st.session_state.get('auth_user') or {}
                _cm.execute('INSERT INTO forum_posts(author,topic,message) VALUES(?,?,?)', (_u_m.get('full_name') or _u_m.get('username') or 'Membre', _mt, _mm.strip()))
                st.success('Message publi\u00e9 !')
        for _au, _tp, _ms, _dt in _cm.execute('SELECT author, topic, message, created_at FROM forum_posts ORDER BY id DESC LIMIT 8').fetchall():
            st.info(f'**{_tp}** \u2022 *{_au}* ({str(_dt)[:16]})\n\n{_ms}')
from legal_footer import render_legal_footer
render_legal_footer()
st.markdown("""<style>@media(min-width:769px){.bvmt-mobile-tabbar{display:none!important;}}@media(max-width:768px){div[data-testid="stVerticalBlock"] > div:has(.ct-menu-anchor) + div{display:block!important;position:fixed!important;bottom:10px!important;right:calc(1rem + 6px)!important;top:auto!important;left:auto!important;width:22vw!important;height:62px!important;z-index:1000020!important;}div[data-testid="stVerticalBlock"] > div:has(.ct-menu-anchor) + div div[data-testid="stPopover"]{display:block!important;opacity:0.02!important;pointer-events:auto!important;width:100%!important;height:62px!important;}div[data-testid="stVerticalBlock"] > div:has(.ct-menu-anchor) + div div[data-testid="stPopover"] button{width:100%!important;height:62px!important;}}</style>""", unsafe_allow_html=True)
st.markdown((lambda _sq, _cp: f"""<nav class="bvmt-mobile-tabbar"><a class="{'active' if (_cp in ('', 'Accueil') and not st.query_params.get('view')) else ''}" href="?page=Accueil{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><path d="M3 10.5L12 3l9 7.5"/><path d="M5 9.5V20h14V9.5"/><path d="M9.5 20v-6h5v6"/></svg><span>Accueil</span></a><a class="{'active' if 'IA' in _cp else ''}" href="?page=IA%20Pr%C3%A9visionnelle{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><path d="M12 2v4m0 12v4M4.93 4.93l2.83 2.83m8.48 8.48l2.83 2.83M2 12h4m12 0h4M4.93 19.07l2.83-2.83m8.48-8.48l2.83-2.83"/><circle cx="12" cy="12" r="3"/></svg><span>IA Pro</span></a><a class="{'active' if _cp == 'Mon_Compte' else ''}" href="?page=IA%20Pr%C3%A9visionnelle{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.9"><circle cx="12" cy="8" r="4"/><path d="M4 20c1.8-3.8 5-5.5 8-5.5s6.2 1.7 8 5.5"/></svg><span>Mon Compte</span></a><a class="{'active' if _cp == 'Menu_Mobile' else ''}" href="?page=Menu_Mobile{_sq}" target="_self"><svg viewBox="0 0 24 24" fill="none" stroke-width="2"><line x1="4" y1="7" x2="20" y2="7"/><line x1="4" y1="12" x2="20" y2="12"/><line x1="4" y1="17" x2="20" y2="17"/></svg><span>Menu</span></a></nav>""")(f"&sid={st.query_params.get('sid')}" if st.query_params.get('sid') else "", str(st.query_params.get('page', ''))), unsafe_allow_html=True)

st.markdown("<style id=\"bvmt-mobile-bottom-pad\">@media(max-width:768px){.main .block-container{padding-bottom:95px!important;}}</style>", unsafe_allow_html=True)
