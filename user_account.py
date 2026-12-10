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
    _opts_user_account_py = ["📋 Mes Informations", "🔐 Mot de passe & Sécurité", "⚠️ Abonnement & Suppression"]
    _sel_user_account_py = st.selectbox("Mon Compte", _opts_user_account_py, key="mob_user_account_py")
    if _opts_user_account_py.index(_sel_user_account_py) == 0:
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
    if _opts_user_account_py.index(_sel_user_account_py) == 1:
        import account_recovery as _ar
        st.caption("🔐 Toute modification fondamentale (identifiant, e-mail ou mot de passe) exige votre mot de passe actuel et un code OTP à 6 chiffres.")
        cur_pw = st.text_input("Mot de passe actuel *", type="password", key="ua_cur_pw")
        n_un = st.text_input("Identifiant de connexion *", value=uname, key="ua_new_un")
        n_em = st.text_input("Adresse e-mail (ajouter ou modifier)", value=str(prof.get("email") or ""), key="ua_new_em")
        n_pw = st.text_input("Nouveau mot de passe (laisser vide si inchangé)", type="password", key="ua_new_pw")
        n_pw2 = st.text_input("Confirmer le nouveau mot de passe", type="password", key="ua_new_pw2")
        ch = st.radio("Canal d'envoi du code OTP de confirmation :", ["📧 Ancien E-mail", "💬 WhatsApp"], horizontal=True, key="ua_otp_ch")
        if st.button("📩 Envoyer mon code OTP (6 chiffres)", key="ua_send_otp", width="stretch"):
            if not auth_manager.authenticate_user(uname, cur_pw, db_path): st.error("Mot de passe actuel incorrect.")
            elif n_pw and n_pw != n_pw2: st.error("Les deux nouveaux mots de passe ne correspondent pas.")
            elif n_pw and not _ar.validate_strong_password(n_pw)[0]: st.error(_ar.validate_strong_password(n_pw)[1])
            else:
                ok_o, msg_o, wa_u = _ar.issue_otp("ua_otp", "email" if "E-mail" in ch else "wa", str(prof.get("email") or ""), str(prof.get("phone") or ""))
                if ok_o: st.session_state["ua_wa"] = wa_u; st.success(msg_o)
                else: st.error(msg_o)
        if st.session_state.get("ua_wa"): st.link_button("📲 Ouvrir mon code OTP sur WhatsApp", st.session_state["ua_wa"], width="stretch")
        if st.session_state.get("ua_otp_hash"):
            otp_in = st.text_input("Saisir le code OTP reçu (6 chiffres) *", max_chars=6, key="ua_otp_in")
            if st.button("✅ Confirmer et enregistrer les modifications", type="primary", key="ua_apply", width="stretch"):
                ok_v, msg_v = _ar.check_otp("ua_otp", otp_in)
                if not ok_v: st.error(msg_v)
                else:
                    ok_s, msg_s = _ar.apply_verified_account_security_update(uid, n_un, n_em, n_pw, db_path)
                    if ok_s:
                        st.session_state.pop("ua_wa", None)
                        if isinstance(st.session_state.get("auth_user"), dict): st.session_state["auth_user"]["username"] = n_un.strip()
                        st.success(msg_s); st.rerun()
                    else: st.error(msg_s)
    if _opts_user_account_py.index(_sel_user_account_py) == 2:
        st.markdown("#### 🚀 Changer d'offre ou migrer votre abonnement")
        st.info(f"Offre actuelle : **{role}** — Passez à **Pro**, **Institutionnel** ou **Étudiant** avec activation rapide.")
        st.link_button("💎 Comparer et migrer vers les autres offres", "?page=Abonnement+%26+Paiement", type="primary", width="stretch")
        st.divider()
        st.error("⚠️ **Zone irréversible — Suppression définitive de votre compte**")
        c1_d = st.checkbox("Je confirme vouloir supprimer définitivement mon compte.", key="ua_del_c1")
        p_d = st.text_input("Mot de passe actuel *", type="password", key="ua_del_pw")
        if st.button("🗑️ Supprimer définitivement mon compte", disabled=not c1_d, key="ua_del_btn", width="stretch"):
            if not auth_manager.authenticate_user(uname, p_d, db_path): st.error("Mot de passe incorrect.")
            else:
                delete_user_account_permanently(uid, uname, db_path)
                if callable(on_deleted): on_deleted()
