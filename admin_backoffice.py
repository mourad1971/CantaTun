import db_security
import analytics as an
import os, sys, sqlite3
from datetime import datetime, date, timedelta
import pandas as pd
import streamlit as st
import db
import auth_manager
import sqlite3, json
from datetime import datetime, timedelta

def _bo_init_sessions():
    conn = sqlite3.connect("data/bvmt.db", timeout=15)
    conn.execute("CREATE TABLE IF NOT EXISTS bo_sessions (slot TEXT PRIMARY KEY, user_json TEXT, expires_at TEXT)")
    conn.commit()
    conn.close()

def _bo_save_session(usr):
    _bo_init_sessions()
    exp = (datetime.now() + timedelta(hours=24)).isoformat()
    conn = sqlite3.connect("data/bvmt.db", timeout=15)
    conn.execute("INSERT OR REPLACE INTO bo_sessions (slot, user_json, expires_at) VALUES ('active_local', ?, ?)", (json.dumps(usr, ensure_ascii=False), exp))
    conn.commit()
    conn.close()

def _bo_restore_session():
    _bo_init_sessions()
    conn = sqlite3.connect("data/bvmt.db", timeout=15)
    row = conn.execute("SELECT user_json, expires_at FROM bo_sessions WHERE slot = 'active_local'").fetchone()
    conn.close()
    if row and row[1] > datetime.now().isoformat():
        return json.loads(row[0])
    return None

def _bo_clear_session():
    _bo_init_sessions()
    conn = sqlite3.connect("data/bvmt.db", timeout=15)
    conn.execute("DELETE FROM bo_sessions WHERE slot = 'active_local'")
    conn.commit()
    conn.close()


st.set_page_config(page_title="βTAQ.AI — Bourse, Technologie & Analyse Quantitative — Back-Office Admin", page_icon="🛡️", layout="wide", initial_sidebar_state="expanded")
st.markdown("""
<style>
# section[data-testid="stSidebar"] {
#     width: 280px !important;
#     min-width: 280px !important;
    transform: translateX(0px) !important;
    visibility: visible !important;
    display: flex !important;
}
</style>
""", unsafe_allow_html=True)
st.markdown("""
<style>
[data-testid="collapsedControl"] { display: flex !important; visibility: visible !important; z-index: 999999 !important; }
# section[data-testid="stSidebar"] { min-width: 260px !important; }
[data-testid="stHeader"] { background: transparent !important; }
</style>
""", unsafe_allow_html=True)
st.markdown("""<style>[data-testid="stToolbar"], .stDeployButton, #MainMenu, footer {display: none !important; visibility: hidden !important;} .block-container {padding-top: 1.5rem !important;}</style><meta name="google" content="notranslate">""", unsafe_allow_html=True)

st.markdown("""
<style>
.stApp { background-color: #f8fafc !important; color: #0f172a !important; }
section[data-testid='stSidebar'] > div:first-child { padding-top: 1.4rem !important; }
.block-container { padding-top: 1.4rem !important; }
[data-testid='stAppDeployButton'], .stDeployButton, #MainMenu { display: none !important; visibility: hidden !important; }
h1, h2, h3 { color: #1e3a8a !important; }
div[data-testid="stMetric"] {
    background: #ffffff !important; border: 1px solid #cbd5e1 !important;
    border-top: 3px solid #1e3a8a !important; border-radius: 10px !important; padding: 14px !important;
}
button[kind="primary"] {
    background: linear-gradient(135deg, #F8FAFC 0%, #E2E8F0 100%) !important; color: #0F172A !important; border: 1px solid #CBD5E1 !important; border-left: 5px solid #1E40AF !important;
    color: #ffffff !important; border: none !important; border-radius: 8px !important; font-weight: 700 !important;
}
button[kind="secondary"], div[data-testid="stDownloadButton"] button {
    background: #ffffff !important; color: #1e3a8a !important;
    border: 1.5px solid #1e3a8a !important; border-radius: 8px !important; font-weight: 700 !important;
}
</style>
""", unsafe_allow_html=True)

auth_manager.init_auth_db()

if __name__ == "__main__":
    if "bo_user" not in st.session_state:
        st.session_state["bo_user"] = None

    if not st.session_state["bo_user"]:
        st.markdown("""
        <div style="max-width:460px;margin:40px auto 20px auto;background:linear-gradient(135deg,#0f172a,#1e3a8a);color:#fff;padding:22px 26px;border-radius:12px;text-align:center;">
          <div style="font-size:20px;font-weight:800;">🛡️ BACK-OFFICE ADMINISTRATEUR ISOLÉ</div>
          <div style="font-size:12.5px;opacity:0.88;margin-top:4px;">Accès strictement réservé à l'Administrateur et aux Modérateurs</div>
        </div>
        """, unsafe_allow_html=True)
        _restored_bo = _bo_restore_session()
        if _restored_bo and _restored_bo.get("role") in ("admin", "moderator"):
            st.session_state["bo_user"] = _restored_bo
            st.rerun()
        _, col_c, _ = st.columns([1, 1.3, 1])
        with col_c:
            with st.form("bo_login_form"):
                u_in = st.text_input("Identifiant Administrateur / Modérateur")
                p_in = st.text_input("Mot de passe", type="password")
                sub = st.form_submit_button("🔐 Connexion Sécurisée Back-Office", type="primary", width='stretch')
                if sub:
                    usr = auth_manager.authenticate_user(u_in, p_in)
                    if usr and usr.get("role") in ("admin", "moderator"):
                        st.session_state["bo_user"] = usr
                        st.rerun()
                    else:
                        st.error("Accès refusé : identifiants invalides, compte verrouillé (anti-brute force) ou privilèges insuffisants.")
        st.stop()

    user = st.session_state["bo_user"]
    user_role = user.get("role", "moderator")

    st.sidebar.markdown(f"""
    <div style="background:linear-gradient(135deg,#F8FAFC,#E2E8F0);color:#0F172A;border:1px solid #CBD5E1;border-left:5px solid #1E40AF;padding:14px;border-radius:10px;margin-bottom:12px;">
      <div style="font-weight:800;font-size:14px;">🛡️ BACK-OFFICE PRIVÉ</div>
      <div style="font-size:12px;margin-top:4px;">Connecté : <b>{user.get("full_name") or user.get("username")}</b> ({user_role.upper()})</div>
    </div>
    """, unsafe_allow_html=True)

    _bo_menus = (
        ["👥 Gestion Équipe & Clients", "💳 Abonnements & Messagerie", "📊 Suivi des Internautes", "⚙️ Administration & Importation des Données", "💾 Sauvegardes (PC / Cloud / USB)", "🛡️ Sécurité & Anti-Brute Force"]
        if user_role == "admin" else
        ["👥 Gestion Équipe & Clients", "💳 Abonnements & Messagerie", "📊 Suivi des Internautes", "⚙️ Administration & Importation des Données"]
    )
    bo_tab = st.sidebar.radio(
        "Console d'Administration :",
        _bo_menus,
        key="bo_nav_radio"
    )

    st.sidebar.link_button("🌐 Ouvrir le Site Public (8501)", "http://localhost:8501", width='stretch')
    if st.sidebar.button("🚪 Déconnexion Back-Office", width='stretch'):
        st.session_state["bo_user"] = None
        st.rerun()

st.markdown("<style>[data-testid=\"stSidebar\"],[data-testid=\"collapsedControl\"]{display:none !important;}</style>", unsafe_allow_html=True)
def render_quarantine_panel(current_user):
    import bvmt_guardrails as _bg_q
    st.markdown("### 🚨 Quarantaine & Anomalies BVMT (Plafond ±6,10 % / séance)")
    st.caption("Toute variation séance-à-séance dépassant ±6,10 % est automatiquement bloquée lors des mises à jour et écartée des calculs.")
    df_q = _bg_q.get_pending_anomalies("data/bvmt.db")
    if df_q.empty:
        st.success("✅ Aucune anomalie de cours en attente de validation manuelle.")
        import sqlite3 as _sq, pandas as _pd
        _c=_sq.connect("data/bvmt.db"); _df=_pd.read_sql_query("SELECT ticker AS Ticker, session_date AS \"Séance\", printf(\"%.3f TND\", prev_close) AS \"Cours préc.\", printf(\"%.3f TND\", candidate_close) AS \"Cours détecté\", printf(\"%+.2f %%\", pct_change) AS \"Variation\", CASE status WHEN 'REJECTED' THEN 'Rejetée' WHEN 'APPROVED' THEN 'Approuvée' ELSE status END AS \"Statut\", COALESCE(reviewed_by, '-') AS \"Validé par\" FROM price_anomalies_quarantine WHERE status != 'PENDING' ORDER BY id DESC LIMIT 20",_c); _c.close()
        if not _df.empty:
            with st.expander(f"Historique des anomalies BVMT traitées ({len(_df)})", expanded=False):
                st.dataframe(_df, use_container_width=True, hide_index=True)
                st.markdown("##### ✏️ Rectifier & Valider manuellement un cours en quarantaine")
                _c2 = _sq.connect("data/bvmt.db")
                _rows_all = _c2.execute("SELECT id, ticker, session_date, prev_close, candidate_close, status FROM price_anomalies_quarantine ORDER BY id DESC LIMIT 30").fetchall()
                _c2.close()
                if _rows_all:
                    _opts = {f"{r[1]} | Séance {r[2]} | Préc: {r[3]:.3f} TND | Détecté: {r[4]:.3f} TND ({r[5]})": r for r in _rows_all}
                    _sel_k = st.selectbox("Sélectionner la ligne d'anomalie à corriger :", list(_opts.keys()), key="q_manual_sel")
                    _sel_r = _opts[_sel_k]
                    _col_in, _col_bt = st.columns([2, 1])
                    _exact_v = _col_in.number_input("Cours officiel exact (TND)", min_value=0.001, value=float(_sel_r[4]), step=0.010, format="%.3f", key=f"q_val_{_sel_r[0]}")
                    if _col_bt.button("Enregistrer & Mettre à jour les calculs", key=f"q_save_{_sel_r[0]}", type="primary", use_container_width=True):
                        from datetime import datetime as _dt
                        _rev = str((current_user or {}).get("username") or (current_user or {}).get("full_name") or "Admin")
                        _cu = _sq.connect("data/bvmt.db", timeout=15)
                        _cu.execute("DELETE FROM prices WHERE UPPER(ticker)=? AND date=?", (_sel_r[1].upper(), _sel_r[2]))
                        _cu.execute("INSERT INTO prices (ticker, date, open, high, low, close, volume) VALUES (?, ?, ?, ?, ?, ?, 0)", (_sel_r[1].upper(), _sel_r[2], _exact_v, _exact_v, _exact_v, _exact_v))
                        _cu.execute("UPDATE price_anomalies_quarantine SET candidate_close=?, pct_change=CASE WHEN prev_close>0 THEN ((?-prev_close)/prev_close)*100 ELSE 0 END, status='APPROVED', reviewed_by=?, reviewed_at=? WHERE id=?", (_exact_v, _exact_v, _rev, _dt.now().strftime("%Y-%m-%d %H:%M:%S"), _sel_r[0]))
                        _cu.commit()
                        _cu.close()
                        st.cache_data.clear()
                        st.success(f"Cours officiel {_exact_v:.3f} TND enregistré pour {_sel_r[1]} ({_sel_r[2]}).")
                        st.rerun()
        st.markdown("<style>[data-testid=\"stSidebar\"],[data-testid=\"collapsedControl\"]{display:none !important;}</style>", unsafe_allow_html=True)
        return
    reviewer = str((current_user or {}).get("username") or (current_user or {}).get("full_name") or "Admin")
    for _, row in df_q.iterrows():
        aid = int(row["id"])
        with st.container(border=True):
            c1, c2, c3 = st.columns([3, 1, 1])
            c1.markdown(f"**{row['ticker']}** — Séance `{row['session_date']}` | Précédent (`{row['prev_date']}`) : **{row['prev_close']:.3f} TND** → Candidat : **{row['candidate_close']:.3f} TND** (**{row['pct_change']:+.2f} %**) • Source : `{row['source']}`")
            if c2.button("✅ Approuver", key=f"q_app_{aid}", width="stretch"):
                _bg_q.approve_anomaly("data/bvmt.db", aid, reviewer)
                st.cache_data.clear()
                st.rerun()
            if c3.button("❌ Rejeter", key=f"q_rej_{aid}", width="stretch"):
                _bg_q.reject_anomaly("data/bvmt.db", aid, reviewer)
                st.cache_data.clear()
                st.rerun()

def render_embedded_backoffice(bo_tab, current_user):
    st.markdown("<style>section[data-testid='stMain'],section[data-testid='stMain'] > div,[data-testid='stMainBlockContainer'],.block-container,.stMainBlockContainer{max-width:100% !important;width:100% !important;margin-left:0 !important;margin-right:0 !important;padding-left:1rem !important;padding-right:1rem !important;}</style>", unsafe_allow_html=True)
    user = current_user or {}
    if "Importation" in str(bo_tab) or "Quarantaine" in str(bo_tab):
        render_quarantine_panel(user)
        st.divider()
    import sqlite3
    user_role = str((current_user or {}).get("role", "")).lower()
    bo_user = current_user or {}
    # Compatibilite avec les variables attendues par les blocs extraits
    conn = db.get_conn()
    try:
        prices_df = pd.read_sql("SELECT * FROM prices", conn)
    except Exception:
        prices_df = pd.DataFrame()
    finally:
        conn.close()


    st.markdown("""
    <div style="background:linear-gradient(135deg,#F8FAFC 0%,#E2E8F0 100%);color:#0F172A;border:1px solid #CBD5E1;border-left:5px solid #1E40AF;padding:14px 22px 14px 118px;border-radius:10px;margin-bottom:16px;box-shadow:0 3px 10px rgba(15,23,42,0.08);">
      <div style="font-size:18px;font-weight:800;letter-spacing:-0.01em;">🛡️ βTAQ.AI — Bourse, Technologie & Analyse Quantitative — Console d'Administration & Opérations</div>
      <div style="font-size:12.5px;opacity:0.88;margin-top:2px;">Environnement cloisonné • Gestion abonnés, validation paiements, support et données marché</div>
    </div>
    """, unsafe_allow_html=True)

    if bo_tab == "👥 Gestion Équipe & Clients":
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
    
        tab_clients, tab_equipe, tab_new = st.tabs(["👥 Clients & Abonnés", "🏢 Direction & Employés", "➕ Créer un compte"])
    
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
            st.dataframe(page_df, width='stretch', hide_index=True)
        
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
            if b1.button("💾 Enregistrer (Rôle / Blocage / Mot de passe)", type="primary", width='stretch', key=f"{prefix_key}_save"):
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
                if b2.button("🗑️ Supprimer définitivement", disabled=not conf, width='stretch', key=f"{prefix_key}_del"):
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
            if st.button("➕ Créer le compte", type="primary", width='stretch', key="btn_create_u"):
                ok_c, msg_c = auth_manager.create_user(nu_id, nu_name, role_map[nu_cat], nu_pwd)
                if ok_c:
                    st.success(msg_c)
                    st.rerun()
                else:
                    st.error(msg_c)
        st.markdown("---")
        st.markdown("#### 🏦 Paramètres des Coordonnées Bancaires, Flouci & D17 (Encaissements)")
        p_det = auth_manager.get_payment_details()
        with st.form("edit_bank_details_form"):
            eb1, eb2 = st.columns(2)
            in_ben = eb1.text_input("Nom du bénéficiaire / Société", value=p_det["beneficiary"])
            in_d17 = eb1.text_input("Numéro D17 / Mobile Money", value=p_det["d17_number"])
            in_flouci = st.text_input("Numéro / Identifiant Flouci (Wallet & Cartes Bancaires)", value=p_det.get("flouci_number", p_det.get("d17_number", "")))
            in_bnk = eb2.text_input("Nom de la Banque", value=p_det["bank_name"])
            in_rib = eb2.text_input("RIB Bancaire (20 chiffres)", value=p_det["rib_number"])
            if st.form_submit_button("💾 Enregistrer les coordonnées de paiement", width='stretch'):
                auth_manager.update_payment_details({
                    "beneficiary": in_ben,
                    "d17_number": in_d17,
                    "flouci_number": in_flouci,
                        "flouci_number": in_flouci,
                    "bank_name": in_bnk,
                    "rib_number": in_rib
                })
                st.success("Coordonnées bancaires et D17 mises à jour avec succès !")
                st.rerun()



    elif bo_tab == "💳 Abonnements & Messagerie":
        st.subheader("💳 Validation des Paiements & Centre Support Messagerie")
        _tab_pay, _tab_msg, _tab_cpt = st.tabs(["💳 Validation Paiements D17 / Virement", "📩 Messagerie & Support Abonnés", "📒 Facturation QR, Pub & Comptabilité"])
        with _tab_pay:
            st.markdown("#### 🛡️ Espace Équipe : Validation des Paiements Clients")
            st.caption("Vérifiez la référence D17, Flouci, carte ou virement reçu puis validez en un clic pour activer automatiquement l'accès Pro du client.")
            with st.expander("⚙️ Paramétrer les 5 Moyens de Paiement (D17, Flouci, RIB, Carte Bancaire & Carte Devise)", expanded=False):
                _p_cur = auth_manager.get_payment_details()
                with st.form("edit_5_pay_form"):
                    _c1, _c2 = st.columns(2)
                    _in_ben = _c1.text_input("Bénéficiaire / Titulaire", value=_p_cur.get("beneficiary", "βTAQ.AI"))
                    _in_bnk = _c2.text_input("Banque (RIB)", value=_p_cur.get("bank_name", ""))
                    _in_rib = _c1.text_input("Numéro RIB Bancaire", value=_p_cur.get("rib_number", ""))
                    _in_d17 = _c2.text_input("📱 Numéro D17 (La Poste Tunisienne)", value=_p_cur.get("d17_number", ""))
                    _in_flc = _c1.text_input("⚡ Numéro Wallet Flouci (TND)", value=_p_cur.get("flouci_number", _p_cur.get("d17_number", "")))
                    _in_cpv = _c2.text_input("💳 Cartes acceptées (Paiement par carte)", value=_p_cur.get("card_pay_provider", "CIB / e-Dinar / Visa / Mastercard"))
                    _in_cpl = _c1.text_input("🔗 Lien / Passerelle Paiement par Carte", value=_p_cur.get("card_pay_link", ""))
                    _in_fxn = _c2.text_input("🌍 Réseau / Devise (Carte Devise)", value=_p_cur.get("fx_card_network", "Carte Internationale EUR / USD"))
                    _in_fxc = st.text_input("🌍 N° Carte en Devise / IBAN SWIFT", value=_p_cur.get("fx_card_number", ""))
                    if st.form_submit_button("💾 Enregistrer les 5 moyens de paiement", use_container_width=True):
                        import sqlite3 as _sq_p
                        with _sq_p.connect("data/bvmt.db") as _cp_cfg:
                            for _k_p, _v_p in [
                                ("beneficiary", _in_ben), ("bank_name", _in_bnk), ("rib_number", _in_rib),
                                ("d17_number", _in_d17), ("flouci_number", _in_flc),
                                ("card_pay_provider", _in_cpv), ("card_pay_link", _in_cpl),
                                ("fx_card_network", _in_fxn), ("fx_card_number", _in_fxc)
                            ]:
                                _cp_cfg.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)", (_k_p, _v_p.strip()))
                            _cp_cfg.commit()
                        st.success("✅ Coordonnées des 5 moyens de paiement mises à jour !")
                        st.rerun()
            _df_all_pay = auth_manager.list_payments()
            if _df_all_pay is None or _df_all_pay.empty:
                st.info("Aucun paiement client enregistré pour le moment.")
            else:
                st.dataframe(_df_all_pay, width='stretch', hide_index=True)
                if os.path.exists("data/payment_proofs"):
                    _proofs = sorted(os.listdir("data/payment_proofs"), reverse=True)
                    if _proofs:
                        with st.expander(f"📎 Voir les copies de reçus joints ({len(_proofs)})"):
                            _sel_pr = st.selectbox("Choisir un justificatif :", _proofs)
                            _pr_path = os.path.join("data/payment_proofs", _sel_pr)
                            if _sel_pr.lower().endswith((".png", ".jpg", ".jpeg")):
                                st.image(_pr_path, caption=_sel_pr, width=420)
                            else:
                                with open(_pr_path, "rb") as _fpdf:
                                    st.download_button("📥 Télécharger le reçu PDF", _fpdf.read(), file_name=_sel_pr)
                _pending = _df_all_pay[_df_all_pay["Statut"] == "pending"] if "Statut" in _df_all_pay.columns else _df_all_pay
                if not _pending.empty:
                    _sel_pid = st.selectbox(
                        "Sélectionner la demande à traiter :",
                        _pending["id"].tolist(),
                        format_func=lambda pid: f"Demande #{pid} — {_pending.loc[_pending['id']==pid, 'Utilisateur'].values[0] if 'Utilisateur' in _pending.columns else ''} ({_pending.loc[_pending['id']==pid, 'Reference'].values[0] if 'Reference' in _pending.columns else ''})"
                    )
                    _cp1, _cp2 = st.columns(2)
                    with _cp1:
                        if st.button("✅ Valider le paiement & Activer Pro", type="primary", width='stretch'):
                            if hasattr(auth_manager, "approve_payment"):
                                auth_manager.approve_payment(int(_sel_pid), user.get("username", "admin"))
                                st.success(f"✅ Paiement #{_sel_pid} validé et compte client activé en Abonné Pro !")
                            else:
                                _c_p = sqlite3.connect("data/bvmt.db", timeout=15)
                                _row_p = _c_p.execute("SELECT user_id, plan, amount FROM payments WHERE id=?", (int(_sel_pid),)).fetchone()
                                if _row_p:
                                    _days = 365 if float(_row_p[2] or 0) >= 300 else 30
                                    _exp = (datetime.now() + timedelta(days=_days)).strftime("%Y-%m-%d")
                                    _c_p.execute("UPDATE payments SET status='approved' WHERE id=?", (int(_sel_pid),))
                                    _c_p.execute("UPDATE users SET role='subscriber', subscription_status='active', subscription_end=? WHERE id=?", (_exp, _row_p[0]))
                                    _c_p.commit()
                                _c_p.close()
                                st.success(f"✅ Paiement #{_sel_pid} validé et compte client activé en Abonné Pro !")
                            st.rerun()
                    with _cp2:
                        if st.button("❌ Rejeter la référence", width='stretch'):
                            if hasattr(auth_manager, "reject_payment"):
                                auth_manager.reject_payment(int(_sel_pid), user.get("username", "admin"))
                                st.warning(f"Demande #{_sel_pid} rejetée.")
                            else:
                                _c_p = sqlite3.connect("data/bvmt.db", timeout=15)
                                _c_p.execute("UPDATE payments SET status='rejected' WHERE id=?", (int(_sel_pid),))
                                _c_p.commit()
                                _c_p.close()
                                st.warning(f"Demande #{_sel_pid} rejetée.")
                            st.rerun()

        with _tab_msg:
            try:
                import importlib as _imp_m, messaging as _msg_mod
                _msg_mod.render_messaging_page(
                    int(user["id"]),
                    str(user.get("full_name") or user.get("username") or "Admin"),
                    user_role
                )
            except Exception as _e_msg:
                st.error("Erreur chargement messagerie : " + str(_e_msg))

        with _tab_cpt:
            import importlib, admin_accounting_ui; importlib.reload(admin_accounting_ui)
            admin_accounting_ui.render_accounting_hub((current_user.get("username") if isinstance(current_user, dict) else str(current_user or "admin")), "data/bvmt.db")
    elif bo_tab == "📊 Suivi des Internautes":
        import importlib as _imp_va, visitor_analytics as _va_mod
        _imp_va.reload(_va_mod)
        _va_mod.render_audience_dashboard()

    elif bo_tab == "⚙️ Administration & Importation des Données":
        if user_role == "admin":
            with st.expander("🛡️ Sécurité de la Base de Données, Sauvegardes & Journal d'Audit", expanded=True):
                st.subheader("\U0001f6e1\ufe0f S\u00e9curit\u00e9 de la Base de Donn\u00e9es & Journal d'Audit")
                sc1, sc2 = st.columns([1.2, 2])
                with sc1:
                    if st.button("\U0001f512 Ex\u00e9cuter Sauvegarde S\u00e9curis\u00e9e (SQLite Backup)", type="primary", key="adm_sec_bkp_end"):
                        b_path = db_security.create_secure_backup(str(user.get("username", "admin")))
                        st.success("Sauvegarde SQLite sécurisée effectuée avec succès hors du serveur web.")
                with sc2:
                    st.info("Protections actives : **Journalisation WAL**, **Verrouillage anti-suppression des 75 soci\u00e9t\u00e9s BVMT & du compte Admin**, **Audit automatique des transactions et r\u00f4les**.")
                try:
                    import sqlite3 as _sq_aud, pandas as _pd_aud
                    _ca = _sq_aud.connect("data/bvmt.db")
                    _aud_df = _pd_aud.read_sql_query("SELECT event_time AS Horodatage, actor AS Acteur, action AS Action, details AS D\u00e9tails FROM security_audit_log ORDER BY id DESC LIMIT 25", _ca)
                    _ca.close()
                    if not _aud_df.empty:
                        st.dataframe(_aud_df, width='stretch', hide_index=True)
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
        tickers = an.load_tickers()
        st.info(f"**Valeurs actives en base :** {len([x for x in tickers if x != "PX1"])} sociétés BVMT")

        st.markdown("---")
        st.markdown("### 🕒 Historique des Synchronisations Automatiques (Robot 15h30)")
        if st.button("🔄 Forcer la Synchronisation BVMT en direct", type="primary", key="btn_force_sync"):
            import daily_sync
            with st.spinner("Synchronisation des cotations BVMT en cours..."):
                _res = daily_sync.run_daily_bvmt_sync()
            if _res.get("status") == "SUCCESS":
                st.cache_data.clear()
                st.success(f"Synchronisation réussie : {_res.get('updated', 0)} actions + {_res.get('opcvm', 0)} OPCVM mis à jour.")
                st.rerun()
            else:
                st.error(f"Erreur de synchronisation : {_res.get('error', _res)}")

        st.caption("Journal des exécutions planifiées (Lundi au Vendredi à 15h30) et manuelles.")
        try:
            import sqlite3, pandas as _pd_log
            with sqlite3.connect("data/bvmt.db", timeout=15) as _c_log:
                _df_logs = _pd_log.read_sql_query("SELECT * FROM sync_logs ORDER BY id DESC LIMIT 15", _c_log)
            if not _df_logs.empty:
                st.dataframe(_df_logs, width='stretch', hide_index=True)
            else:
                st.info("Aucune exécution enregistrée dans le journal.")
        except Exception as _e_log:
            st.info(f"Journal en attente de première exécution ({_e_log}).")
        st.divider()
        import social_admin_ui as _sau, importlib as _imp_sau; _imp_sau.reload(_sau)
        _sau.render_social_publisher_panel()









    elif bo_tab == "💾 Sauvegardes (PC / Cloud / USB)" and user_role == "admin":
        import shutil
        st.subheader("💾 Centre de Sauvegarde Sécurisée (3 Supports : PC + Cloud + Clé USB)")
        st.info("Protégez l'intégralité de votre base SQLite (bvmt.db) et de votre code source sur vos 3 emplacements de sécurité.")

        ts = datetime.now().strftime("%Y-%m-%d_%H%M")
        col_b1, col_b2 = st.columns(2)

        with col_b1:
            with st.container(border=True):
                st.markdown("#### 🗄️ 1. Sauvegarde Base de Données (`bvmt.db`)")
                usb_drive = st.text_input("Lettre de votre Clé USB (si branchée) :", value="E:\\")
                cloud_dir = st.text_input("Dossier Cloud (OneDrive / Google Drive) :", value=r"C:\Users\DELL\OneDrive\Sauvegardes_BVMT")
                if st.button("🔒 Lancer la Sauvegarde Base (PC + Cloud + USB)", type="primary", width='stretch'):
                    os.makedirs(r"C:\Users\DELL\Desktop\Sauvegardes_BVMT\DB_Backups", exist_ok=True)
                    dst_pc = rf"C:\Users\DELL\Desktop\Sauvegardes_BVMT\DB_Backups\bvmt_{ts}.db"
                    src_conn = sqlite3.connect("data/bvmt.db", timeout=15)
                    dst_conn = sqlite3.connect(dst_pc)
                    src_conn.backup(dst_conn)
                    dst_conn.close()
                    src_conn.close()
                    res_msg = [f"✅ PC : {dst_pc}"]
                    try:
                        os.makedirs(cloud_dir, exist_ok=True)
                        dst_cl = os.path.join(cloud_dir, f"bvmt_{ts}.db")
                        shutil.copy2(dst_pc, dst_cl)
                        res_msg.append(f"✅ Cloud : {dst_cl}")
                    except Exception as e:
                        res_msg.append(f"⚠️ Cloud non copié : {e}")
                    try:
                        if os.path.exists(usb_drive):
                            usb_sub = os.path.join(usb_drive, "Sauvegardes_BVMT")
                            os.makedirs(usb_sub, exist_ok=True)
                            dst_usb = os.path.join(usb_sub, f"bvmt_{ts}.db")
                            shutil.copy2(dst_pc, dst_usb)
                            res_msg.append(f"✅ Clé USB : {dst_usb}")
                        else:
                            res_msg.append("⚠️ Clé USB non détectée sur ce lecteur")
                    except Exception as e:
                        res_msg.append(f"⚠️ Erreur USB : {e}")
                    for m in res_msg:
                        st.write(m)

        with col_b2:
            with st.container(border=True):
                st.markdown("#### 📦 2. Sauvegarde Complète Application (Code + Base)")
                st.caption("Enregistre une copie propre complète dans C:\\Users\\DELL\\Desktop\\Sauvegardes_BVMT")
                if st.button("📦 Créer un Point de Restauration Complet", type="primary", width='stretch'):
                    target_dir = rf"C:\Users\DELL\Desktop\Sauvegardes_BVMT\BVMT_Propre_{ts}"
                    shutil.copytree(
                        os.path.dirname(os.path.abspath(__file__)),
                        target_dir,
                        ignore=shutil.ignore_patterns("venv", ".git", "__pycache__", "*.pyc", "*.bak*"),
                        dirs_exist_ok=True
                    )
                    st.success(f"✅ Sauvegarde complète créée : {target_dir}")

        if os.path.exists(r"C:\Users\DELL\Desktop\Sauvegardes_BVMT"):
            st.markdown("#### 📂 Dernières sauvegardes présentes sur le Bureau")
            items = sorted(os.listdir(r"C:\Users\DELL\Desktop\Sauvegardes_BVMT"), reverse=True)[:10]
            st.write(items)

    elif bo_tab == "🛡️ Sécurité & Anti-Brute Force" and user_role == "admin":
        st.subheader("🛡️ Contrôle Anti-Brute Force & Journal d'Audit")
        _c_sec = sqlite3.connect("data/bvmt.db", timeout=15)
        _cur_sec = _c_sec.cursor()
        _cur_sec.execute("CREATE TABLE IF NOT EXISTS login_attempts (username TEXT PRIMARY KEY, fail_count INTEGER DEFAULT 0, locked_until REAL DEFAULT 0)")
        _locks = pd.read_sql("SELECT username AS Identifiant, fail_count AS Echecs, datetime(locked_until, 'unixepoch', 'localtime') AS Verrouille_Jusqua FROM login_attempts WHERE fail_count > 0", _c_sec)
        if _locks.empty:
            st.success("✅ Aucun compte bloqué ou sous tentative d'intrusion.")
        else:
            st.dataframe(_locks, width='stretch', hide_index=True)
            _to_unlock = st.selectbox("Débloquer manuellement un identifiant :", _locks["Identifiant"].tolist())
            if st.button("🔓 Lever le verrouillage", type="primary"):
                _cur_sec.execute("DELETE FROM login_attempts WHERE username = ?", (_to_unlock,))
                _c_sec.commit()
                st.success(f"Compte {_to_unlock} débloqué.")
                st.rerun()
        if _cur_sec.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='security_audit_log'").fetchone():
            st.markdown("#### 📜 Derniers événements de sécurité")
            _logs = pd.read_sql("SELECT * FROM security_audit_log ORDER BY rowid DESC LIMIT 100", _c_sec)
            st.dataframe(_logs, width='stretch', hide_index=True)
        _c_sec.close()




if __name__ == "__main__":
    render_embedded_backoffice(bo_tab, st.session_state.get("bo_user", {}))




def render_telemetry_panel():
    import sqlite3, pandas as pd
    from datetime import datetime, timedelta
    st.markdown("---")
    st.subheader("📡 Console Admin — Téléchargements GitHub & Internautes Connectés (2 min)")
    db_p = r"C:\Users\DELL\Desktop\CantaTun\data\bvmt.db"
    conn = sqlite3.connect(db_p, timeout=5)
    conn.execute("CREATE TABLE IF NOT EXISTS app_downloads (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, source TEXT DEFAULT 'github_release', platform TEXT DEFAULT 'web', ip_address TEXT DEFAULT '', user_agent TEXT DEFAULT '', username TEXT DEFAULT '')")
    conn.execute("CREATE TABLE IF NOT EXISTS active_sessions (session_id TEXT PRIMARY KEY, last_seen TEXT NOT NULL, username TEXT DEFAULT 'Invité', role TEXT DEFAULT 'visitor', page TEXT DEFAULT '/', platform TEXT DEFAULT 'web', ip_address TEXT DEFAULT '')")
    cutoff = (datetime.utcnow() - timedelta(minutes=2)).strftime("%Y-%m-%d %H:%M:%S")
    today = datetime.utcnow().strftime("%Y-%m-%d")
    online = conn.execute("SELECT COUNT(*) FROM active_sessions WHERE last_seen >= ?", (cutoff,)).fetchone()[0]
    tot_dl = conn.execute("SELECT COUNT(*) FROM app_downloads").fetchone()[0]
    day_dl = conn.execute("SELECT COUNT(*) FROM app_downloads WHERE ts LIKE ?", (f"{today}%",)).fetchone()[0]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🟢 Connectés (2 min)", online)
    c2.metric("📥 Total Téléchargements", tot_dl)
    c3.metric("📅 Téléchargements Aujourd'hui", day_dl)
    if c4.button("🔄 Actualiser Live", key="btn_tel_refresh"): st.rerun()
    t1, t2 = st.tabs(["🟢 Sessions Actives (2 min)", "📥 Journal Téléchargements GitHub"])
    with t1:
        df_s = pd.read_sql_query("SELECT username AS Utilisateur, role AS Role, page AS Page, platform AS Plateforme, ip_address AS IP, last_seen AS Derniere_Activite FROM active_sessions WHERE last_seen >= ? ORDER BY last_seen DESC", conn, params=(cutoff,))
        st.dataframe(df_s, use_container_width=True) if not df_s.empty else st.info("Aucun internaute actif dans les 2 dernières minutes.")
    with t2:
        df_d = pd.read_sql_query("SELECT ts AS Date_UTC, platform AS Plateforme, source AS Source, username AS Utilisateur, ip_address AS IP FROM app_downloads ORDER BY id DESC LIMIT 50", conn)
        st.dataframe(df_d, use_container_width=True) if not df_d.empty else st.info("Aucun téléchargement enregistré pour le moment.")
    conn.close()
