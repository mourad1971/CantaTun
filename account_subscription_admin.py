import os, sqlite3
import pandas as pd
import streamlit as st
import auth_manager

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")

def render_accounts_and_subscriptions_admin(validator_name: str = "admin"):
    auth_manager.init_auth_db(DB_PATH)
    auth_manager.init_billing_db(DB_PATH)
    auth_manager.ensure_kyc_columns(DB_PATH)

    st.markdown("""<div style="background:linear-gradient(135deg,#0f294a,#1e3a8a);padding:1.4rem 1.6rem;border-radius:12px;color:white;margin-top:0.5rem;margin-bottom:1rem;">
    <div style="font-size:24px;font-weight:800;color:#ffffff !important;-webkit-text-fill-color:#ffffff !important;margin:0 0 6px 0;">👥 Gestion des Comptes & Validation des Abonnements</div>
    <div style="opacity:0.92;font-size:0.9rem;color:#ffffff !important;">Contrôle des membres, vérification des justificatifs de paiement (RIB / D17 / Flouci) et activation des accès Pro.</div></div>""", unsafe_allow_html=True)

    df_users = auth_manager.list_users(DB_PATH)
    df_pay = auth_manager.list_payments(db_path=DB_PATH)

    pending_cnt = int((df_pay["status"] == "pending").sum()) if (not df_pay.empty and "status" in df_pay.columns) else 0
    pro_cnt = int((df_users["role"] == "pro").sum()) if (not df_users.empty and "role" in df_users.columns) else 0
    active_cnt = int((df_users["is_active"] == 1).sum()) if (not df_users.empty and "is_active" in df_users.columns) else len(df_users)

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

    # --- ONGLET 1 : VALIDATION DES PAIEMENTS & RE?US ---
    with tab_pay:
        if df_pay.empty:
            st.info("Aucune demande de paiement enregistrée pour le moment.")
        else:
            f_stat = st.selectbox("Filtrer par statut", ["Tous", "pending", "approved", "rejected"], index=0, key="flt_pay_stat")
            view_pay = df_pay if f_stat == "Tous" else df_pay[df_pay["status"] == f_stat]
            st.dataframe(view_pay, width="stretch", hide_index=True)

            st.markdown("#### ⚡ Traiter une demande & Vérifier le justificatif")
            pay_ids = view_pay["id"].tolist()
            if pay_ids:
                sel_pid = st.selectbox(
                    "Sélectionner l'ID de transaction",
                    pay_ids,
                    format_func=lambda x: f"#{x} ? {view_pay.loc[view_pay['id']==x, 'username'].values[0]} ({view_pay.loc[view_pay['id']==x, 'plan'].values[0]} | {view_pay.loc[view_pay['id']==x, 'amount_tnd'].values[0]} TND | {view_pay.loc[view_pay['id']==x, 'status'].values[0]})",
                    key="sel_pay_id",
                )
                row_p = view_pay[view_pay["id"] == sel_pid].iloc[0]
                uname = str(row_p["username"])

                # Chercher un recu uploade dans payment_proof_blobs
                conn = sqlite3.connect(DB_PATH, timeout=5)
                proofs = conn.execute("SELECT id, filename, mime, data, created_at FROM payment_proof_blobs WHERE username=? ORDER BY id DESC LIMIT 3", (uname,)).fetchall()
                conn.close()

                if proofs:
                    st.markdown(f"**📎 Justificatif(s) envoyé(s) par `{uname}` :**")
                    for pr_id, fn, mm, blob, dt_p in proofs:
                        c_pr1, c_pr2 = st.columns([3, 1])
                        c_pr1.caption(f"Fichier : {fn} ({dt_p})")
                        c_pr2.download_button("⬇️ Télécharger reçu", blob, fn, mm or "application/octet-stream", key=f"dl_pr_{pr_id}")
                        if mm and str(mm).startswith("image/"):
                            st.image(blob, caption=fn, width=380)
                else:
                    st.caption(f"Aucun fichier justificatif uploadé pour {uname} (Référence déclarée : {row_p.get('reference', 'N/A')}).")

                b1, b2 = st.columns(2)
                if b1.button("✅ Valider & Activer l'abonnement Pro", type="primary", width="stretch", key="btn_app_pay"):
                    auth_manager.approve_payment(int(sel_pid), validator_name, DB_PATH)
                    st.success(f"Paiement #{sel_pid} validé ! Le compte {uname} est désormais Pro.")
                    st.rerun()
                if b2.button("❌ Rejeter la demande", width="stretch", key="btn_rej_pay"):
                    auth_manager.reject_payment(int(sel_pid), validator_name, DB_PATH)
                    st.warning(f"Paiement #{sel_pid} rejeté.")
                    st.rerun()

    # --- ONGLET 2 : GESTION DIRECTE DES COMPTES ---
    with tab_users:
        st.dataframe(df_users, width="stretch", hide_index=True)
        if not df_users.empty:
            st.markdown("#### 🛠️ Modifier le rôle ou le statut d'un compte")
            u_ids = df_users["id"].tolist()
            sel_uid = st.selectbox(
                "Choisir un utilisateur",
                u_ids,
                format_func=lambda x: f"#{x} ? {df_users.loc[df_users['id']==x, 'username'].values[0]} ({df_users.loc[df_users['id']==x, 'full_name'].values[0]} | Rôle: {df_users.loc[df_users['id']==x, 'role'].values[0]})",
                key="sel_edit_uid",
            )
            cur_u = df_users[df_users["id"] == sel_uid].iloc[0]
            roles_list = ["free", "pro", "moderator", "admin"]
            cur_idx = roles_list.index(cur_u["role"]) if cur_u["role"] in roles_list else 0

            cu1, cu2, cu3 = st.columns([2, 1, 1])
            new_r = cu1.selectbox("Nouveau rôle", roles_list, index=cur_idx, key="sel_new_role")
            new_act = cu2.checkbox("Compte actif", value=bool(cur_u.get("is_active", 1)), key="chk_u_act")
            if cu3.button("💾 Enregistrer", type="primary", width="stretch", key="btn_save_u"):
                auth_manager.update_user_role_status(int(sel_uid), new_r, 1 if new_act else 0, DB_PATH)
                st.success(f"Compte {cur_u['username']} mis à jour (Rôle : {new_r}, Actif : {new_act}).")
                st.rerun()

    # --- ONGLET 3 : PARAM?TRES RIB / D17 ---
    with tab_rib:
        det = auth_manager.get_payment_details(DB_PATH)
        with st.container(border=True):
            rib = st.text_input("RIB Bancaire", value=str(det.get("rib", "")), key="cfg_rib")
            bank = st.text_input("Banque & Titulaire", value=str(det.get("bank_name", "")), key="cfg_bank")
            d17 = st.text_input("Numéro D17 / Flouci", value=str(det.get("d17_phone", "")), key="cfg_d17")
            if st.button("💾 Mettre à jour les coordonnées", type="primary", key="btn_save_rib"):
                det.update({"rib": rib, "bank_name": bank, "d17_phone": d17})
                auth_manager.update_payment_details(det, DB_PATH)
                st.success("Coordonnées de paiement mises à jour.")
