import os, sqlite3
import pandas as pd
import streamlit as st
import auth_manager

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")

def _col(df: pd.DataFrame, candidates: list, fallback_idx: int = 0):
    for c in candidates:
        if c in df.columns:
            return c
    return df.columns[fallback_idx] if len(df.columns) > fallback_idx else None

def _purge_proofs(username: str, proof_id: int = None):
    conn = sqlite3.connect(DB_PATH, timeout=5)
    if proof_id is not None:
        conn.execute("DELETE FROM payment_proof_blobs WHERE id=?", (int(proof_id),))
    else:
        conn.execute("DELETE FROM payment_proof_blobs WHERE username=?", (str(username),))
    conn.commit()
    conn.close()

def render_accounts_and_subscriptions_admin(validator_name: str = "admin"):
    auth_manager.init_auth_db(DB_PATH)
    auth_manager.init_billing_db(DB_PATH)
    auth_manager.ensure_kyc_columns(DB_PATH)

    st.markdown("<style>[data-testid='stAppViewContainer'] div[data-testid='stDownloadButton'] button * { color: #ffffff !important; -webkit-text-fill-color: #ffffff !important; }</style>", unsafe_allow_html=True)
    st.markdown("""<div style="background:linear-gradient(135deg,#0f294a,#1e3a8a);padding:1.4rem 1.6rem;border-radius:12px;color:white;margin-top:0.5rem;margin-bottom:1rem;">
    <div style="font-size:24px;font-weight:800;color:#ffffff !important;-webkit-text-fill-color:#ffffff !important;margin:0 0 6px 0;">👥 Gestion des Comptes & Validation des Abonnements</div>
    <div style="opacity:0.92;font-size:0.9rem;color:#ffffff !important;">Contrôle des membres, vérification des justificatifs de paiement (RIB / D17 / Flouci) et activation des accès Pro.</div></div>""", unsafe_allow_html=True)

    df_users = auth_manager.list_users(DB_PATH)
    df_pay = auth_manager.list_payments(db_path=DB_PATH)

    u_id_col = _col(df_users, ["id", "ID", "Id"], 0)
    u_name_col = _col(df_users, ["username", "Identifiant", "Utilisateur"], 1)
    u_full_col = _col(df_users, ["full_name", "Nom complet", "Nom"], 2)
    u_role_col = _col(df_users, ["role", "Rôle", "Role"], 3)
    u_act_col = _col(df_users, ["is_active", "Actif", "Statut"], 4)

    p_id_col = _col(df_pay, ["id", "ID", "Id"], 0)
    p_user_col = _col(df_pay, ["username", "Utilisateur", "Identifiant"], 1)
    p_plan_col = _col(df_pay, ["plan", "Formule", "Offre"], 2)
    p_amt_col = _col(df_pay, ["amount_tnd", "Montant", "Montant (TND)"], 3)
    p_stat_col = _col(df_pay, ["status", "Statut"], 6)
    p_ref_col = _col(df_pay, ["reference", "Référence", "Reference"], 5)

    pending_cnt = int(df_pay[p_stat_col].astype(str).str.lower().isin(["pending", "en attente"]).sum()) if (not df_pay.empty and p_stat_col) else 0
    pro_cnt = int((df_users[u_role_col].astype(str).str.lower() == "pro").sum()) if (not df_users.empty and u_role_col) else 0
    active_cnt = int(df_users[u_act_col].isin([1, True, "1", "Actif", "Oui"]).sum()) if (not df_users.empty and u_act_col) else len(df_users)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("👤 Comptes Inscrits", f"{len(df_users)}")
    k2.metric("✅ Comptes Actifs", f"{active_cnt}")
    k3.metric("⭐ Abonnés Pro", f"{pro_cnt}")
    k4.metric("⏳ Paiements en Attente", f"{pending_cnt}")

    tab_pay, tab_users, tab_rib = st.tabs([
        f"💳 Validation Abonnements ({pending_cnt} en attente)",
        "👥 Gestion des Comptes Utilisateurs",
        "🏦 Coordonnées de Paiement (RIB / D17)",
    ])

    with tab_pay:
        if df_pay.empty:
            st.info("Aucune demande de paiement enregistrée pour le moment.")
        else:
            st.dataframe(df_pay, width="stretch", hide_index=True)
            st.markdown("#### ⚡ Traiter une demande & Vérifier le justificatif")
            pay_ids = df_pay[p_id_col].tolist()
            if pay_ids:
                sel_pid = st.selectbox(
                    "Sélectionner l'ID de transaction",
                    pay_ids,
                    format_func=lambda x: f"#{x} — {df_pay.loc[df_pay[p_id_col]==x, p_user_col].values[0]} ({df_pay.loc[df_pay[p_id_col]==x, p_plan_col].values[0]} | {df_pay.loc[df_pay[p_id_col]==x, p_amt_col].values[0]} TND | {df_pay.loc[df_pay[p_id_col]==x, p_stat_col].values[0]})",
                    key="sel_pay_id",
                )
                row_p = df_pay[df_pay[p_id_col] == sel_pid].iloc[0]
                uname = str(row_p[p_user_col])

                conn = sqlite3.connect(DB_PATH, timeout=5)
                proofs = conn.execute("SELECT id, filename, mime, data, created_at FROM payment_proof_blobs WHERE username=? ORDER BY id DESC LIMIT 3", (uname,)).fetchall()
                conn.close()

                if proofs:
                    st.markdown(f"**📎 Justificatif(s) envoyé(s) par `{uname}` :**")
                    for pr_id, fn, mm, blob, dt_p in proofs:
                        c_pr1, c_pr2 = st.columns([3, 1])
                        c_pr1.caption(f"Fichier : {fn} ({dt_p})")
                        c_pr2.download_button("⬇️ Télécharger reçu", blob, fn, mm or "application/octet-stream", key=f"dl_pr_{pr_id}")
                        if c_pr2.button("🗑️ Supprimer pièce jointe", key=f"del_pr_{pr_id}"):
                            _purge_proofs(uname, pr_id)
                            st.success("Pièce jointe supprimée définitivement.")
                            st.rerun()
                        if mm and str(mm).startswith("image/"):
                            st.image(blob, caption=fn, width=380)
                else:
                    ref_txt = row_p[p_ref_col] if p_ref_col else "N/A"
                    st.caption(f"Aucun fichier justificatif uploadé pour {uname} (Référence déclarée : {ref_txt}).")

                if st.session_state.get("_sub_flash_msg"):
                    st.success(st.session_state.pop("_sub_flash_msg"))
                b1, b2 = st.columns(2)
                if b1.button("✅ Valider & Activer l'abonnement Pro", type="primary", width="stretch", key="btn_app_pay"):
                    auth_manager.approve_payment(int(sel_pid), validator_name, DB_PATH)
                    _purge_proofs(uname)
                    _c_chk = sqlite3.connect(DB_PATH)
                    _new_exp = (_c_chk.execute("SELECT subscription_end FROM users WHERE LOWER(username)=LOWER(?)", (str(uname),)).fetchone() or ["N/A"])[0]
                    _ref_v = str(row_p[p_ref_col]) if p_ref_col else ""
                    _c_chk.close()
                    _cumul_txt = " (jours restants cumulés)" if (("[RENOUVELLEMENT]" in _ref_v or "[MIGRATION]" in _ref_v) and str(df_users.loc[df_users["id"].astype(str)==str(row_p.get("user_id", "")), "subscription_end"].values[:1] or [""])[0] > datetime.now().strftime("%Y-%m-%d")) else ""
                    st.session_state["_sub_flash_msg"] = f"Paiement #{sel_pid} validé ! Compte {uname} actif jusqu'au {_new_exp}{_cumul_txt}."
                    st.rerun()
                if b2.button("❌ Rejeter la demande", width="stretch", key="btn_rej_pay"):
                    auth_manager.reject_payment(int(sel_pid), validator_name, DB_PATH)
                    _purge_proofs(uname)
                    st.warning(f"Paiement #{sel_pid} rejeté.")
                    st.rerun()

    with tab_users:
        df_u_view = df_users.copy()
        if "Profil_Cible" in df_u_view.columns:
            _profs = ["Tous les profils"] + sorted(df_u_view["Profil_Cible"].dropna().unique().tolist())
            _sel_p = st.selectbox("Filtrer les inscrits par profil cible (Vagues Marketing)", _profs, key="admin_filter_prof")
            if _sel_p != "Tous les profils":
                df_u_view = df_u_view[df_u_view["Profil_Cible"] == _sel_p]
        st.dataframe(df_u_view, width="stretch", hide_index=True)
        if not df_users.empty:
            st.markdown("#### 🛠️ Modifier le rôle ou le statut d'un compte")
            u_ids = df_users[u_id_col].tolist()
            sel_uid = st.selectbox(
                "Choisir un utilisateur",
                u_ids,
                format_func=lambda x: f"#{x} — {df_users.loc[df_users[u_id_col]==x, u_name_col].values[0]} ({df_users.loc[df_users[u_id_col]==x, u_full_col].values[0]} | Rôle: {df_users.loc[df_users[u_id_col]==x, u_role_col].values[0]})",
                key="sel_edit_uid",
            )
            cur_u = df_users[df_users[u_id_col] == sel_uid].iloc[0]
            roles_list = ["free", "pro", "moderator", "admin"]
            cur_role_val = str(cur_u[u_role_col]).lower()
            cur_idx = roles_list.index(cur_role_val) if cur_role_val in roles_list else 0

            cu1, cu2, cu3 = st.columns([2, 1, 1])
            new_r = cu1.selectbox("Nouveau rôle", roles_list, index=cur_idx, key="sel_new_role")
            is_act_now = cur_u[u_act_col] in [1, True, "1", "Actif", "Oui"]
            new_act = cu2.checkbox("Compte actif", value=bool(is_act_now), key="chk_u_act")
            if cu3.button("💾 Enregistrer", type="primary", width="stretch", key="btn_save_u"):
                auth_manager.update_user_role_status(int(sel_uid), new_r, 1 if new_act else 0, DB_PATH)
                st.success(f"Compte {cur_u[u_name_col]} mis à jour (Rôle : {new_r}, Actif : {new_act}).")
                st.rerun()

        st.divider()
        with st.expander("➕ Créer un nouveau compte utilisateur (Direct)", expanded=True):
            with st.form("asa_create_user_direct_form"):
                _cu1, _cu2 = st.columns(2)
                _new_u = _cu1.text_input("Identifiant (username) *", placeholder="ex: investor2026")
                _new_fn = _cu2.text_input("Nom complet *", placeholder="ex: Ahmed Ben Ali")
                _new_em = _cu1.text_input("Email *", placeholder="ex: ahmed@exemple.tn")
                _new_pw = _cu2.text_input("Mot de passe initial *", type="password")
                _new_rl = _cu1.selectbox("Rôle du compte", ["free", "pro", "moderator", "admin"], index=1)
                _new_ac = _cu2.checkbox("Compte activé immédiatement", value=True)
                if st.form_submit_button("✅ Créer le compte maintenant", type="primary", use_container_width=True):
                    if not _new_u.strip() or not _new_pw.strip():
                        st.error("Identifiant et mot de passe obligatoires.")
                    else:
                        _ok_c, _msg_c = auth_manager.register_user(
                            _new_u.strip(),
                            _new_em.strip() or f"{_new_u.strip()}@btaq.tn",
                            _new_pw.strip(),
                            _new_fn.strip() or _new_u.strip()
                        )
                        if _ok_c:
                            with sqlite3.connect(DB_PATH, timeout=5) as _c_nu:
                                _c_nu.execute(
                                    "UPDATE users SET role = ?, is_active = ? WHERE LOWER(username) = LOWER(?)",
                                    (_new_rl, 1 if _new_ac else 0, _new_u.strip())
                                )
                                _c_nu.commit()
                            st.success(f"Compte '{_new_u.strip()}' ({_new_rl.upper()}) créé avec succès !")
                            st.rerun()
                        else:
                            st.error(str(_msg_c))

        with st.expander("🔑 Modifier / Réinitialiser le mot de passe d'un compte", expanded=True):
            with sqlite3.connect(DB_PATH, timeout=5) as _c_pw:
                _pw_rows = _c_pw.execute("SELECT id, username, full_name, role FROM users ORDER BY id ASC").fetchall()
            _pw_choices = [f"#{r[0]} — {r[1]} ({r[2] or ''}) [{r[3]}]" for r in _pw_rows]
            if _pw_choices:
                _pc1, _pc2 = st.columns(2)
                _sel_pw_u = _pc1.selectbox("Compte utilisateur à modifier", _pw_choices, key="asa_pwd_user_sel")
                _new_pw_val = _pc2.text_input("Nouveau mot de passe *", type="password", key="asa_pwd_new_val")
                if st.button("🔑 Enregistrer le nouveau mot de passe", type="primary", key="asa_pwd_save_btn"):
                    if len(_new_pw_val.strip()) < 4:
                        st.warning("Veuillez saisir un mot de passe d'au moins 4 caractères.")
                    else:
                        _pw_uid = int(_sel_pw_u.split("—")[0].replace("#", "").strip())
                        import hashlib as _hl_pw
                        _hashed = auth_manager._hash_password(_new_pw_val.strip()) if hasattr(auth_manager, "_hash_password") else _hl_pw.sha256(_new_pw_val.strip().encode()).hexdigest()
                        with sqlite3.connect(DB_PATH, timeout=5) as _c_pw2:
                            _c_pw2.execute("UPDATE users SET password_hash = ? WHERE id = ?", (_hashed, _pw_uid))
                            _c_pw2.commit()
                        st.success("Mot de passe mis à jour avec succès !")

        with st.expander("🗑️ Suppression définitive d'un compte utilisateur", expanded=False):
            with sqlite3.connect(DB_PATH, timeout=5) as _c_du:
                _all_u_rows = _c_du.execute("SELECT id, username, full_name, role FROM users ORDER BY id ASC").fetchall()
            _del_choices = [f"#{r[0]} — {r[1]} ({r[2] or ''}) [{r[3]}]" for r in _all_u_rows if str(r[1]).lower() not in ("admin", str(validator_name).lower())]
            if _del_choices:
                _sel_del = st.selectbox("Sélectionner le compte à supprimer définitivement", _del_choices, key="asa_del_user_sel")
                _chk_del = st.checkbox("⚠️ Je confirme la suppression définitive de ce compte et de ses accès", key="asa_del_user_chk")
                if st.button("🗑️ Supprimer définitivement ce compte", type="secondary", key="asa_del_user_btn"):
                    if not _chk_del:
                        st.warning("Veuillez cocher la case de confirmation avant de supprimer.")
                    else:
                        _del_id = int(_sel_del.split("—")[0].replace("#", "").strip())
                        with sqlite3.connect(DB_PATH, timeout=5) as _c_du2:
                            _c_du2.execute("DELETE FROM users WHERE id = ?", (_del_id,))
                            _c_du2.commit()
                        st.success("Compte supprimé définitivement.")
                        st.rerun()
            else:
                st.caption("Aucun compte client supprimable disponible.")

    with tab_rib:
        det = auth_manager.get_payment_details()
        with st.container(border=True):
            st.markdown("##### ⚙️ Paramétrage des 5 Moyens de Paiement (Affichés aux clients)")
            c_m1, c_m2 = st.columns(2)
            ben = c_m1.text_input("Bénéficiaire / Titulaire", value=str(det.get("beneficiary", "βTAQ.AI")), key="cfg_ben")
            bank = c_m2.text_input("Banque (RIB)", value=str(det.get("bank_name", "")), key="cfg_bank")
            rib = c_m1.text_input("Numéro RIB Bancaire", value=str(det.get("rib_number", "")), key="cfg_rib")
            d17 = c_m2.text_input("📱 Numéro D17 (La Poste Tunisienne)", value=str(det.get("d17_number", "")), key="cfg_d17")
            flouci = c_m1.text_input("⚡ Numéro Wallet Flouci (TND)", value=str(det.get("flouci_number", det.get("d17_number", ""))), key="cfg_flouci")
            cpv = c_m2.text_input("💳 Cartes acceptées (Paiement par carte)", value=str(det.get("card_pay_provider", "CIB / e-Dinar / Visa / Mastercard")), key="cfg_cpv")
            cpl = c_m1.text_input("🔗 Lien / Passerelle Paiement par Carte", value=str(det.get("card_pay_link", "")), key="cfg_cpl")
            fxn = c_m2.text_input("🌍 Réseau / Devise (Carte Devise)", value=str(det.get("fx_card_network", "Carte Internationale EUR / USD")), key="cfg_fxn")
            fxc = st.text_input("🌍 N° Carte en Devise / IBAN SWIFT", value=str(det.get("fx_card_number", "")), key="cfg_fxc")
            if st.button("💾 Enregistrer tous les moyens de paiement", type="primary", width="stretch", key="btn_save_rib"):
                with sqlite3.connect(DB_PATH, timeout=5) as _c_cfg:
                    for _k, _v in [
                        ("beneficiary", ben), ("bank_name", bank), ("rib_number", rib),
                        ("d17_number", d17), ("flouci_number", flouci),
                        ("card_pay_provider", cpv), ("card_pay_link", cpl),
                        ("fx_card_network", fxn), ("fx_card_number", fxc)
                    ]:
                        _c_cfg.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)", (_k, _v.strip()))
                    _c_cfg.commit()
                st.success("✅ Coordonnées des 5 moyens de paiement mises à jour !")
                st.rerun()





