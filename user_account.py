import sqlite3
import streamlit as st
import auth_manager

PROFILS_LIST = [
    "Salarié / Investisseur Particulier",
    "Étudiant (Finance, Gestion, Commerce, Économie — Challenge Campus 2026)",
    "Enseignant / Chercheur Universitaire",
    "Professionnel de la Finance (Intermédiaire, Analyste, OPCVM, Banque)",
    "Dirigeant d'Entreprise / Trésorier Corporate",
    "Autre Profil",
]

def _purge_user_related_data(user_id: int, username: str, db_path: str):
    conn = sqlite3.connect(db_path)
    try:
        for sql, params in [
            ("DELETE FROM user_sessions WHERE user_id = ?", (int(user_id),)),
            ("DELETE FROM login_attempts WHERE username = ?", (username,)),
            ("DELETE FROM payment_requests WHERE user_id = ?", (int(user_id),)),
            ("DELETE FROM support_messages WHERE username = ?", (username,)),
            ("DELETE FROM virtual_accounts WHERE username = ?", (username,)),
            ("DELETE FROM portfolios WHERE owner = ?", (username,)),
        ]:
            try:
                conn.execute(sql, params)
            except Exception:
                pass
        conn.commit()
    finally:
        conn.close()

def render_mon_compte(current_user: dict, db_path: str = "data/bvmt.db", on_deleted=None):
    uid = int((current_user or {}).get("id") or 0)
    prof = auth_manager.get_client_profile(uid, db_path)
    if not prof:
        st.error("Impossible de charger les informations de votre compte.")
        return
    uname = prof.get("username", "")
    role = str(prof.get("role", "free")).upper()
    st.markdown("## 👤 Mon Compte & Paramètres Personnels")
    c1, c2, c3 = st.columns(3)
    c1.metric("Identifiant", uname)
    c2.metric("Offre / Rôle", role)
    c3.metric("Membre depuis", str(prof.get("created_at") or "—")[:10])
    t_prof, t_sec, t_del = st.tabs(["📋 Mes Informations", "🔐 Mot de passe & Sécurité", "⚠️ Abonnement & Suppression"])
    with t_prof:
        with st.form("mon_compte_profil_form"):
            acc_type = st.radio("Type de compte", ["Particulier", "Société"], index=1 if prof.get("account_type") == "Société" else 0, horizontal=True)
            cur_p = prof.get("target_profile") or PROFILS_LIST[0]
            p_idx = PROFILS_LIST.index(cur_p) if cur_p in PROFILS_LIST else 0
            t_profile = st.selectbox("Profil cible", PROFILS_LIST, index=p_idx)
            full_name = st.text_input("Nom complet / Contact *", value=prof.get("full_name") or "")
            col_a, col_b = st.columns(2)
            email = col_a.text_input("Adresse e-mail *", value=prof.get("email") or "")
            phone = col_b.text_input("Téléphone *", value=prof.get("phone") or "")
            address = st.text_input("Adresse *", value=prof.get("address") or "")
            comp_name, tax_id, hq_addr = prof.get("company_name") or "", prof.get("tax_id") or "", prof.get("hq_address") or ""
            if acc_type == "Société":
                c_s1, c_s2 = st.columns(2)
                comp_name = c_s1.text_input("Raison sociale *", value=comp_name)
                tax_id = c_s2.text_input("Matricule Fiscal / RNE *", value=tax_id)
                hq_addr = st.text_input("Siège social *", value=hq_addr)
            if st.form_submit_button("💾 Enregistrer mes modifications", type="primary"):
                ok, msg = auth_manager.update_client_profile(uid, full_name, acc_type, email, phone, address, comp_name, tax_id, hq_addr, t_profile, db_path)
                if ok:
                    st.session_state["auth_user"]["full_name"] = full_name.strip()
                    st.success(msg)
                else:
                    st.error(msg)
    with t_sec:
        with st.form("mon_compte_pw_form"):
            cur_pw = st.text_input("Mot de passe actuel *", type="password")
            new_pw1 = st.text_input("Nouveau mot de passe fort *", type="password")
            new_pw2 = st.text_input("Confirmer le nouveau mot de passe *", type="password")
            if st.form_submit_button("🔑 Mettre à jour le mot de passe", type="primary"):
                if not auth_manager.authenticate_user(uname, cur_pw, db_path):
                    st.error("Le mot de passe actuel est incorrect.")
                elif new_pw1 != new_pw2:
                    st.error("Les deux nouveaux mots de passe ne correspondent pas.")
                else:
                    ok_p, msg_p = auth_manager.change_user_password(uid, new_pw1, db_path)
                    st.success(msg_p) if ok_p else st.error(msg_p)
    with t_del:
        exp_txt = prof.get("subscription_end") or "Aucune (offre Free)"
        st.info(f"Statut actuel : **{role}** — Expiration Pro : **{exp_txt}**")
        st.markdown("#### 🗑️ Suppression définitive de mon compte (Droit à l'effacement — INPDP / Loi n° 2004-63)")
        st.warning("Attention : la suppression efface définitivement votre profil, vos portefeuilles virtuels, vos sessions et vos demandes. Cette action est irréversible.")
        if uname.lower() == "admin":
            st.info("Le compte Administrateur principal est protégé contre la suppression.")
        else:
            with st.form("mon_compte_delete_form"):
                del_pw = st.text_input("Saisissez votre mot de passe actuel pour confirmer *", type="password")
                confirm_chk = st.checkbox("Je confirme vouloir supprimer définitivement mon compte βTAQ.AI et toutes mes données associées.")
                if st.form_submit_button("🗑️ Supprimer définitivement mon compte", type="secondary"):
                    if not confirm_chk:
                        st.error("Veuillez cocher la case de confirmation irréversible.")
                    elif not auth_manager.authenticate_user(uname, del_pw, db_path):
                        st.error("Mot de passe incorrect. Suppression annulée.")
                    else:
                        ok_d, msg_d = auth_manager.delete_user_account(uid, db_path)
                        if ok_d:
                            _purge_user_related_data(uid, uname, db_path)
                            if callable(on_deleted):
                                on_deleted()
                        else:
                            st.error(msg_d)
