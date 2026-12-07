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
        _inst_adm.render_admin_org_billing(DB_PATH if "DB_PATH" in globals() else "data/bvmt.db")
elif page == "Abonnement":
    if current_user and (str(current_user.get("role", "")).lower() in ("institutionnel", "admin") or str(current_user.get("username", "")).lower() == "instit.test@btaq.tn" or bool(current_user.get("org_id"))):
        import institutional_org as _inst_sub
        _inst_sub.render_institutional_workspace(DB_PATH if "DB_PATH" in globals() else "data/bvmt.db", int(current_user["id"]))
    auth_manager.init_billing_db()
    st.subheader("💳 Abonnement Investisseur Pro & Facturation (TND)")
    real_role, exp_date = auth_manager.get_user_subscription_info(current_user["id"])
    st.session_state["auth_user"]["role"] = real_role

    if real_role == "pro":
        st.success(f"⭐ **Statut actif : Abonné Investisseur Pro** — Valide jusqu'au **{exp_date or 'Illimité'}**")
    elif real_role == "free":
        st.info("👤 **Statut actuel : Compte Découverte (Gratuit)** — Passez à l'offre Pro pour débloquer l'IA Prévisionnelle, le Palmarès Top 10 et l'Optimiseur UCITS.")
    else:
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

        st.markdown("#### 🧾 Souscrire ou renouveler mon abonnement")
        with st.form("payment_sub_form"):
            sel_plan = st.selectbox(
                "Formule choisie",
                [
                    "Pack Étudiant -50 % (24.5 TND / 30 jours — Carte étudiant requise)",
                    "Mensuel Pro (49 TND / 30 jours)",
                    "Annuel Pro (450 TND / 365 jours)",
                    "Pack Institutionnel / Trimestriel (390 TND / 90 jours)"
                ]
            )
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
            if st.form_submit_button("Confirmer ma demande d'activation", type="primary", width='stretch'):
                amt = 450.0 if "Annuel" in sel_plan else (390.0 if ("Institutionnel" in sel_plan or "Trimestriel" in sel_plan) else (24.5 if "Étudiant" in sel_plan else 49.0))
                if "Étudiant" in sel_plan and proof_file is None:
                    st.error("🎓 Pour bénéficier du Pack Étudiant à moitié prix (-50 %), veuillez obligatoirement joindre une copie lisible de votre carte d'étudiant en cours de validité.")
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
                    _fname = f"proof_{_safe_u}_{datetime.now().strftime('%Y%m%d_%H%M%S')}{_ext}"
                    with open(os.path.join("data/payment_proofs", _fname), "wb") as _fp:
                        _fp.write(_raw_bytes)
                    _proof_tag = f" [Reçu: {_fname}]"
                ok_p, msg_p = auth_manager.submit_payment_request(current_user["id"], current_user["username"], sel_plan, amt, sel_method, (ref_in or "").strip() + _proof_tag)
                if ok_p:
                    st.success(msg_p)
                else:
                    st.error(msg_p)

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
    <div style="margin-top:26px; padding:18px 20px; background:#F8FAFC; border:1px solid #E2E8F0; border-radius:12px;"><div style="text-align:center; font-size:13px; font-weight:800; color:#0B192C; letter-spacing:0.5px; margin-bottom:12px; text-transform:uppercase;">Espace Partenaires Institutionnels &amp; Sponsors Officiels (4 Emplacements Disponibles)</div><div style="display:grid; grid-template-columns:repeat(4, 1fr); gap:14px; margin-bottom:18px;"><div style="background:#FFFFFF; border:1.5px dashed #CBD5E1; border-radius:10px; padding:16px 10px; text-align:center;"><div style="font-size:11px; font-weight:800; color:#D4AF37;">EMPLACEMENT 01</div><div style="font-size:13px; font-weight:700; color:#0B192C; margin:4px 0;">Banque Partenaire</div><div style="font-size:11px; color:#64748B;">Logo &amp; Lien Direct</div></div><div style="background:#FFFFFF; border:1.5px dashed #CBD5E1; border-radius:10px; padding:16px 10px; text-align:center;"><div style="font-size:11px; font-weight:800; color:#D4AF37;">EMPLACEMENT 02</div><div style="font-size:13px; font-weight:700; color:#0B192C; margin:4px 0;">Soci&eacute;t&eacute; de Gestion OPCVM</div><div style="font-size:11px; color:#64748B;">Mise en avant FCP / CEA</div></div><div style="background:#FFFFFF; border:1.5px dashed #CBD5E1; border-radius:10px; padding:16px 10px; text-align:center;"><div style="font-size:11px; font-weight:800; color:#D4AF37;">EMPLACEMENT 03</div><div style="font-size:13px; font-weight:700; color:#0B192C; margin:4px 0;">Interm&eacute;diaire en Bourse</div><div style="font-size:11px; color:#64748B;">Courtage &amp; Comptes Titres</div></div><div style="background:#FFFFFF; border:1.5px dashed #CBD5E1; border-radius:10px; padding:16px 10px; text-align:center;"><div style="font-size:11px; font-weight:800; color:#D4AF37;">EMPLACEMENT 04</div><div style="font-size:13px; font-weight:700; color:#0B192C; margin:4px 0;">Compagnie d&#39;Assurance</div><div style="font-size:11px; color:#64748B;">&Eacute;pargne &amp; Pr&eacute;voyance</div></div></div><div style="display:flex; justify-content:center; align-items:center; gap:14px; padding:10px 0; border-top:1px solid #E2E8F0;"><span style="font-size:12px; font-weight:700; color:#0B192C;">Suivez <span style="color:#D4AF37;">&#946;</span>TAQ<span style="color:#10B981;">.AI</span> :</span><a href="https://linkedin.com" target="_blank" title="LinkedIn BTAQ.AI" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#0B192C; color:#FFFFFF; text-decoration:none; font-weight:800; font-size:13px;">in</a><a href="https://facebook.com" target="_blank" title="Facebook BTAQ.AI" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#0B192C; color:#FFFFFF; text-decoration:none; font-weight:800; font-size:14px;">f</a><a href="https://instagram.com" target="_blank" title="Instagram BTAQ.AI" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#0B192C; color:#FFFFFF; text-decoration:none; font-weight:700; font-size:11px;">IG</a><a href="https://x.com" target="_blank" title="X BTAQ.AI" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#0B192C; color:#FFFFFF; text-decoration:none; font-weight:800; font-size:13px;">X</a><a href="mailto:contact@btaq.tn" title="Email contact@btaq.tn" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#10B981; color:#FFFFFF; text-decoration:none; font-weight:800; font-size:13px;">@</a></div><div style="text-align:center; padding-top:10px; color:#475569; font-size:0.84rem;"><strong><span style="color:#D4AF37;">&#946;</span>TAQ<span style="color:#10B981;">.AI</span> &mdash; Bourse, Technologie &amp; Analyse Quantitative</strong><br><span style="font-size:0.78rem; color:#64748B;">&copy; 2026 &beta;TAQ.AI &mdash; Tous droits r&eacute;serv&eacute;s &bull; 01 Rue 13 Ao&ucirc;t 1956, Carthage Byrsa, 2025 Tunis &bull; <a href="https://btaq.tn" target="_blank" style="color:#0B192C; font-weight:600; text-decoration:none;">www.btaq.tn</a> &bull; contact@btaq.tn</span></div></div>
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


from legal_footer import render_legal_footer
render_legal_footer()
