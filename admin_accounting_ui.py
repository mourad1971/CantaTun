import sqlite3
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import company_accounting as ca

def render_accounting_hub(executor_name: str, db_path: str = "data/bvmt.db"):
    import importlib; importlib.reload(ca)
    ca.sync_actor_matricules(db_path)
    exe_code = ca.resolve_actor_code(executor_name, db_path, "ADM")
    st.markdown(f"#### 📒 Facturation QR, Bannières Pub, Index & Comptabilité SCE (Exécuteur actif : `{exe_code}`)")
    _sec_acc = st.selectbox("📂 Rubrique Comptable & Facturation QR", [
        "🧾 Devis, Proforma, Tickets & Factures QR",
        "📊 Journal des Ventes",
        "📢 Allocation Bannières & Panneaux Pub",
        "🔍 Index Universel & Matricules",
        "🏛️ Journal Général & Balance SCE"
    ], key="acc_hub_select")
    if _sec_acc.startswith("🧾"):
        _render_billing_tab(exe_code, db_path)
    elif _sec_acc.startswith("📊"):
        _render_sales_journal_tab(db_path)
    elif _sec_acc.startswith("📢"):
        _render_ads_tab(exe_code, db_path)
    elif _sec_acc.startswith("🔍"):
        _render_index_tab(db_path)
    else:
        _render_ledger_tab(exe_code, db_path)

def _render_sales_journal_tab(db_path: str):
    import datetime as _dt
    st.markdown("##### 📊 Journal des Ventes (Quotidien & À la demande)")
    c1, c2, c3 = st.columns([1.2, 1, 1])
    mode_j = c1.radio("Mode d'édition", ["📅 Journal Quotidien (Aujourd'hui)", "📆 Période à la demande"], horizontal=True, key="jv_mode")
    today = _dt.date.today()
    d_start = today if "Quotidien" in mode_j else c2.date_input("Du", value=today.replace(day=1), key="jv_d1")
    d_end = today if "Quotidien" in mode_j else c3.date_input("Au", value=today, key="jv_d2")
    conn = sqlite3.connect(db_path)
    df_v = pd.read_sql_query("SELECT created_at AS Date_Heure, doc_code AS Pièce, doc_type AS Type, client_segment AS Segment, client_code AS Matricule, client_name AS Client, description AS Libellé, payment_method AS Règlement, amount_ht AS HT, amount_tva AS TVA, timbre_tnd AS Timbre, amount_ttc AS TTC FROM billing_documents WHERE doc_type IN ('TCK','FAC','AVR') AND COALESCE(source_type,'') != 'ABONNEMENT_FACTURE_B2C' AND substr(created_at,1,10) BETWEEN ? AND ? ORDER BY id DESC", conn, params=(str(d_start), str(d_end)))
    conn.close()
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Opérations", len(df_v))
    m2.metric("Total HT", f"{df_v['HT'].sum() if not df_v.empty else 0.0:.3f} TND")
    m3.metric("Total TVA", f"{df_v['TVA'].sum() if not df_v.empty else 0.0:.3f} TND")
    m4.metric("Total TTC Encaissé", f"{df_v['TTC'].sum() if not df_v.empty else 0.0:.3f} TND")
    st.dataframe(df_v, use_container_width=True, hide_index=True)
    if not df_v.empty:
        b1, b2 = st.columns(2)
        b1.download_button("⬇️ Télécharger Journal des Ventes (CSV)", data=df_v.to_csv(index=False).encode("utf-8-sig"), file_name=f"Journal_Ventes_BTAQ_{d_start}_{d_end}.csv", mime="text/csv", use_container_width=True)
        html_jv = f"<html><head><meta charset='utf-8'><title>Journal des Ventes βTAQ.AI</title></head><body style='font-family:Arial;padding:24px;'><h2>📊 Journal des Ventes — βTAQ.AI ({d_start} au {d_end})</h2><p><b>Opérations :</b> {len(df_v)} | <b>Total HT :</b> {df_v['HT'].sum():.3f} TND | <b>TVA :</b> {df_v['TVA'].sum():.3f} TND | <b>Total TTC :</b> {df_v['TTC'].sum():.3f} TND</p>{df_v.to_html(index=False)}</body></html>"
        b2.download_button("⬇️ Télécharger État Imprimable / PDF (HTML)", data=html_jv.encode("utf-8"), file_name=f"Journal_Ventes_BTAQ_{d_start}_{d_end}.html", mime="text/html", use_container_width=True)

def _render_billing_tab(exe_code: str, db_path: str):
    conn = sqlite3.connect(db_path)
    users_df = pd.read_sql_query("SELECT id, matricule_code, username, full_name, company_name, tax_id, address FROM users ORDER BY id", conn)
    with st.expander("➕ Émettre un nouveau document signé QR (Devis, Proforma, Ticket B2C, Facture B2B/B2C, Avoir)", expanded=False):
        c1, c2, c3 = st.columns(3)
        dtype = c1.selectbox("Type de document", ["DEV", "PRF", "TCK", "FAC", "AVR"], format_func=lambda x: {"DEV":"Devis (DEV)","PRF":"Proforma (PRF)","TCK":"Ticket de Caisse B2C (TCK)","FAC":"Facture Définitive (FAC)","AVR":"Facture d'Avoir (AVR)"}[x])
        seg = c2.selectbox("Catégorie Client", ["B2C", "B2B"], format_func=lambda x: "Particulier sans MF (B2C)" if x=="B2C" else "Entreprise avec MF + Timbre 1 TND (B2B)")
        u_opts = ["Externe / Libre"] + [f"{r['matricule_code']} | {r['company_name'] or r['full_name'] or r['username']}" for _, r in users_df.iterrows()]
        sel_u = c3.selectbox("Client / Donneur d'ordre", u_opts)
        u_rec = None if sel_u == "Externe / Libre" else users_df[users_df["matricule_code"] == sel_u.split(" | ")[0]].iloc[0]
        c4, c5, c6 = st.columns(3)
        cname = c4.text_input("Nom / Raison sociale", value=(u_rec["company_name"] or u_rec["full_name"] or u_rec["username"]) if u_rec is not None else "")
        ctax = c5.text_input("Matricule Fiscal (MF)", value=(u_rec["tax_id"] or "") if u_rec is not None else "")
        caddr = c6.text_input("Adresse", value=(u_rec["address"] or "") if u_rec is not None else "")
        c7, c8, c9 = st.columns([2, 1, 1])
        desc = c7.text_input("Désignation de la prestation", value="Abonnement βTAQ.AI Pro")
        amt = c8.number_input("Montant TTC (TND)", min_value=0.0, value=49.0, step=1.0)
        pmeth = c9.selectbox("Mode de règlement", ["", "D17", "Flouci", "Virement Bancaire", "Carte Bancaire", "Espèces"])
        if st.button("✅ Générer, Indexer & Signer QR Code", type="primary", key="btn_emit_doc"):
            ccode = u_rec["matricule_code"] if u_rec is not None else ("INST-EXT" if seg=="B2B" else "CLI-EXT")
            res = ca.issue_billing_document(dtype, seg, ccode, cname or "Client", "ABONNEMENT", desc, amt, exe_code, ccode, int(u_rec["id"]) if u_rec is not None else None, ctax, caddr, payment_method=pmeth, db_path=db_path)
            st.success(f"Document {res['doc_code']} émis et signé QR Code (TTC : {res['ttc']:.3f} TND | Exécuteur : {exe_code}).")
            st.rerun()
    docs_df = pd.read_sql_query("SELECT doc_code AS Pièce, doc_type AS Type, client_segment AS Seg, client_code AS Donneur_Ordre, client_name AS Client, client_tax_id AS MF, amount_ht AS HT, amount_tva AS TVA, timbre_tnd AS Timbre, amount_ttc AS TTC, executor_code AS Exécuteur, created_at AS Date FROM billing_documents ORDER BY id DESC", conn)
    conn.close()
    st.dataframe(docs_df, width="stretch", hide_index=True)
    if not docs_df.empty:
        sel_doc = st.selectbox("👁️ Aperçu & Téléchargement du document signé QR Code", docs_df["Pièce"].tolist(), key="sel_view_qr")
        html_doc = ca.render_signed_document_html(sel_doc, db_path)
        st.download_button("⬇️ Télécharger le document signé QR (HTML / Imprimable PDF)", data=html_doc, file_name=f"{sel_doc}_SIGNE_QR.html", mime="text/html")
        _q_uri, _q_sig = ca.generate_document_qr_base64(sel_doc, db_path)
        if _q_uri:
            c_qr1, c_qr2 = st.columns([1, 3])
            c_qr1.markdown(f'<img src="{_q_uri}" style="width:110px;border:1px solid #cbd5e1;padding:4px;border-radius:6px;background:#fff;"/>', unsafe_allow_html=True)
            c_qr2.info(f"**Signature HMAC-SHA256 :** `{_q_sig}`\n\n**URL :** `https://btaq.tn?" + "verify" + f"_doc={sel_doc}&sig={_q_sig}`")
    with st.expander("🔍 Vérificateur d'Authenticité QR / Empreinte HMAC-SHA256", expanded=False):
        vc1, vc2 = st.columns([2, 2])
        v_doc = vc1.text_input("Index Pièce (ex: FAC-2026-0001)", value=(docs_df["Pièce"].iloc[0] if not docs_df.empty else ""), key="v_doc_in")
        v_sig = vc2.text_input("Empreinte HMAC-SHA256 (optionnel)", value="", key="v_sig_in")
        if st.button("🛡️ Vérifier l'authenticité", key="btn_verif_qr"):
            vres = ca.verify_document_authenticity(v_doc.strip().upper(), v_sig.strip().upper(), db_path)
            if vres.get("valid"):
                st.success(f"✅ {vres['reason']} | Pièce : {vres['doc_code']} | Client : {vres['client']} | TTC : {vres['ttc']:.3f} TND | Hash : `{vres['expected_sig']}`")
            else:
                st.error(f"❌ {vres['reason']}")
        if "html_doc" in locals() and html_doc:
            components.html(html_doc, height=440, scrolling=True)

def _render_ads_tab(exe_code: str, db_path: str):
    st.caption("Allocation d'espaces publicitaires (Bannières Web, Panneaux Accueil / IA Pro) — Compte produit 706200.")
    c1, c2, c3 = st.columns(3)
    adv_name = c1.text_input("Annonceur / Société", key="ad_adv")
    adv_tax = c2.text_input("Matricule Fiscal (MF) — vide si particulier", key="ad_tax")
    slot = c3.selectbox("Emplacement Bannière / Panneau", ["Bannière Header Accueil", "Panneau Latéral IA Pro", "Bannière Marché & Indices", "Sponsoring Newsletter"])
    c4, c5, c6, c7 = st.columns(4)
    d_start = str(c4.date_input("Date début", key="ad_ds"))
    d_end = str(c5.date_input("Date fin", key="ad_de"))
    ad_ttc = c6.number_input("Montant TTC (TND)", min_value=0.0, value=350.0, step=10.0, key="ad_amt")
    ad_doc = c7.selectbox("Pièce à émettre", ["PRF", "FAC", "TCK", "DEV"], key="ad_dt")
    ad_pay = st.selectbox("Mode de règlement", ["", "Virement Bancaire", "D17", "Flouci", "Carte Bancaire"], key="ad_pm")
    if st.button("📢 Enregistrer l'allocation Pub & Signer QR Code", type="primary", key="btn_ad_pub"):
        seg = "B2B" if adv_tax.strip() else "B2C"
        ord_c = "INST-PUB" if seg == "B2B" else "CLI-PUB"
        pub_code = ca.register_indexed_act("PUB", "PUBLICITE", ord_c, exe_code, ad_ttc, "billing_documents", "", f"{slot} ({d_start} -> {d_end}) | {adv_name}", db_path=db_path)
        res = ca.issue_billing_document(ad_doc, seg, ord_c, adv_name or "Annonceur", "PUBLICITE_BANNIERE", f"Allocation {slot} du {d_start} au {d_end} (Contrat {pub_code})", ad_ttc, exe_code, ord_c, None, adv_tax, "", d_start, d_end, payment_method=ad_pay, linked_doc_code=pub_code, db_path=db_path)
        st.success(f"Contrat {pub_code} + Pièce {res['doc_code']} signés QR Code (Exécuteur : {exe_code}).")
        st.rerun()

def _render_index_tab(db_path: str):
    conn = sqlite3.connect(db_path)
    q = st.text_input("🔎 Filtrer par N° Pièce / Ticket, Donneur d'ordre, Exécuteur ou Libellé", key="idx_search")
    df_idx = pd.read_sql_query("SELECT doc_code AS Index_Pièce, doc_type AS Type, category AS Catégorie, orderer_code AS Donneur_Ordre, executor_code AS Exécuteur, amount_ttc AS Montant_TTC, status AS Statut, details AS Détails, created_at AS Horodatage, substr(row_hash,1,16) AS Signature_SHA256 FROM document_index ORDER BY id DESC", conn)
    if q.strip():
        m = df_idx.apply(lambda r: q.strip().lower() in " ".join(r.astype(str)).lower(), axis=1)
        df_idx = df_idx[m]
    st.dataframe(df_idx, width="stretch", hide_index=True)
    st.markdown("##### 🪪 Répertoire des Matricules (Administratifs `ADM-` & Clients `CLI-` / `INST-`)")
    df_act = pd.read_sql_query("SELECT matricule_code AS Matricule, username AS Identifiant, COALESCE(NULLIF(company_name,''), full_name, username) AS Nom_Raison_Sociale, role AS Rôle, COALESCE(tax_id,'') AS Matricule_Fiscal FROM users ORDER BY id", conn)
    conn.close()
    st.dataframe(df_act, width="stretch", hide_index=True)

def _render_ledger_tab(exe_code: str, db_path: str):
    conn = sqlite3.connect(db_path)
    coa = pd.read_sql_query("SELECT code, libelle FROM company_chart_of_accounts ORDER BY code", conn)
    with st.expander("➕ Saisir une écriture comptable manuelle (Charges VPS/Cloud, Frais bancaires, OD)", expanded=False):
        c1, c2, c3, c4 = st.columns(4)
        j_code = c1.selectbox("Journal", ["ACH", "OD", "TRES"], key="od_j")
        c_deb = c2.selectbox("Compte Débit", [f"{r['code']} - {r['libelle']}" for _, r in coa.iterrows()], index=9, key="od_d")
        c_crd = c3.selectbox("Compte Crédit", [f"{r['code']} - {r['libelle']}" for _, r in coa.iterrows()], index=7, key="od_c")
        m_od = c4.number_input("Montant (TND)", min_value=0.0, value=50.0, step=5.0, key="od_m")
        lib_od = st.text_input("Libellé de l'opération", value="Facture hébergement VPS / Cloud", key="od_l")
        if st.button("✅ Enregistrer & Indexer l'écriture", type="primary", key="btn_od"):
            p_code = ca.register_indexed_act("PCE", "COMPTA_OD", exe_code, exe_code, m_od, "company_accounting_journal", "", lib_od, db_path=db_path)
            ca.post_accounting_entries(j_code, pd.Timestamp.now().strftime("%Y-%m-%d"), p_code, [
                {"compte": c_deb.split(" - ")[0], "libelle": lib_od, "debit": m_od, "credit": 0.0},
                {"compte": c_crd.split(" - ")[0], "libelle": lib_od, "debit": 0.0, "credit": m_od},
            ], exe_code, exe_code, db_path)
            st.success(f"Écriture enregistrée sous la pièce {p_code} (Exécuteur : {exe_code}).")
            st.rerun()
    j_df = pd.read_sql_query("SELECT entry_seq AS N_Seq, journal_code AS Jnl, date_op AS Date, piece_code AS Pièce, compte_code AS Compte, compte_libelle AS Intitulé, libelle AS Libellé, debit AS Débit, credit AS Crédit, orderer_code AS Donneur_Ordre, executor_code AS Exécuteur FROM company_accounting_journal ORDER BY entry_seq DESC", conn)
    bal_df = pd.read_sql_query("SELECT compte_code AS Compte, compte_libelle AS Intitulé, ROUND(SUM(debit),3) AS Total_Débit, ROUND(SUM(credit),3) AS Total_Crédit, ROUND(SUM(debit)-SUM(credit),3) AS Solde FROM company_accounting_journal GROUP BY compte_code, compte_libelle ORDER BY compte_code", conn)
    conn.close()
    st.markdown("##### ⚖️ Balance Générale des Comptes (SCE Tunisie)")
    st.dataframe(bal_df, width="stretch", hide_index=True)
    st.markdown("##### 📖 Journal Général Chronologique")
    st.dataframe(j_df, width="stretch", hide_index=True)
    if not j_df.empty:
        st.download_button("⬇️ Exporter le Journal Général (CSV / FEC)", data=j_df.to_csv(index=False).encode("utf-8-sig"), file_name="Journal_General_BTAQ.csv", mime="text/csv")
