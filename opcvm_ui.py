import sqlite3, pandas as pd, streamlit as st
from datetime import datetime
import portfolio

def render_opcvm_universe(db_path="data/bvmt.db"):
    st.subheader("🏦 Référentiel Complet des OPCVM Tunisiens (SICAV & FCP)")
    con = sqlite3.connect(db_path)
    df = pd.read_sql("SELECT code AS ISIN, name AS Fonds, manager AS Gestionnaire, cmf_category AS [Catégorie CMF], cea_eligible, vl AS [VL (TND)], perf_1y AS [Perf 1 an %], perf_3y AS [Perf 3 ans %], date AS MAJ FROM opcvm WHERE date = (SELECT MAX(date) FROM opcvm) ORDER BY perf_1y DESC", con)
    con.close()
    if df.empty:
        st.info("Aucune donnée OPCVM disponible."); return
    c1, c2, c3 = st.columns([2, 1.5, 2])
    cats = ["Toutes"] + sorted(df["Catégorie CMF"].dropna().unique().tolist())
    sel_cat = c1.selectbox("Classification CMF", cats, key="opcvm_cat_f")
    only_cea = c2.checkbox("✅ Éligibles CEA (≥ 80 % Actions)", value=False, key="opcvm_cea_f")
    q_txt = c3.text_input("Rechercher (Nom, ISIN, Gestionnaire)", "", key="opcvm_q_f").strip().lower()
    sub = df.copy()
    if sel_cat != "Toutes": sub = sub[sub["Catégorie CMF"] == sel_cat]
    if only_cea: sub = sub[sub["cea_eligible"] == 1]
    if q_txt: sub = sub[sub.apply(lambda r: q_txt in f"{r['ISIN']} {r['Fonds']} {r['Gestionnaire']}".lower(), axis=1)]
    sub["Éligible CEA"] = sub["cea_eligible"].apply(lambda x: "✅ Oui (≥80%)" if x == 1 else "—")
    disp = sub[["ISIN", "Fonds", "Gestionnaire", "Catégorie CMF", "Éligible CEA", "VL (TND)", "Perf 1 an %", "Perf 3 ans %", "MAJ"]].copy()
    for c in ["VL (TND)", "Perf 1 an %", "Perf 3 ans %"]:
        disp[c] = disp[c].apply(lambda v: f"{v:,.3f}" if c == "VL (TND)" and pd.notnull(v) else (f"{v:+.2f}%" if pd.notnull(v) else "—"))
    st.caption(f"**{len(disp)} fonds affichés** sur {len(df)} | Source : Référentiel OPCVM Tunisie (VL actualisée au {df['MAJ'].iloc[0]})")
    st.dataframe(disp, width="stretch", hide_index=True)
    from opcvm_export import build_opcvm_excel
    from datetime import datetime as _dt
    c_ex1, c_ex2 = st.columns([1.3, 1.3])
    c_ex1.download_button("\U0001f4e5 Exporter Tous les OPCVM (.xlsx — CEA / Mixte / Libre)", data=build_opcvm_excel(df), file_name=f"OPCVM_Tunisie_Complet_{_dt.now().strftime('%Y%m%d')}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
    if not sub.empty and len(sub) < len(df):
        c_ex2.download_button(f"\U0001f50d Exporter la s\u00e9lection filtr\u00e9e ({len(sub)} fonds)", data=build_opcvm_excel(sub), file_name=f"OPCVM_Tunisie_Filtre_{_dt.now().strftime('%Y%m%d')}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
    _render_opcvm_order_box(sub, db_path)
def _render_opcvm_order_box(sub: pd.DataFrame, db_path: str):
    valid = sub[sub["VL (TND)"].notna() & (sub["VL (TND)"] > 0)]
    if valid.empty: return
    with st.expander("➕ Souscrire un FCP / SICAV (Portefeuille Réel ou Simulateur CTO / CEA)", expanded=False):
        opts = {f"{r['Fonds']} ({r['ISIN']}) — VL: {r['VL (TND)']:.3f} TND {'[CEA]' if r['cea_eligible']==1 else ''}": r for _, r in valid.iterrows()}
        pick = st.selectbox("Sélectionner le fonds", list(opts.keys()), key="opc_buy_pick")
        row = opts[pick]
        b1, b2, b3 = st.columns([1.4, 1, 1.2])
        dest = b1.radio("Destination", ["Portefeuille Réel (transactions)", "Portefeuille Virtuel (CTO / CEA)"], horizontal=True, key="opc_dest")
        parts = b2.number_input("Nombre de parts", min_value=0.01, value=10.0, step=1.0, key="opc_parts")
        montant = round(float(parts) * float(row["VL (TND)"]), 3)
        b3.metric("Montant estimé", f"{montant:,.3f} TND")
        if st.button("✅ Enregistrer la souscription OPCVM", key="opc_exec_btn", type="primary"):
            today = datetime.now().strftime("%Y-%m-%d")
            if "Réel" in dest:
                portfolio.add_transaction(today, row["ISIN"], "ACHAT", float(parts), float(row["VL (TND)"]), fees=0.0)
                st.success(f"Souscription enregistrée dans votre Portefeuille Réel : {parts} parts de {row['Fonds']} ({montant:,.3f} TND).")
            else:
                u = st.session_state.get("auth_user") or {}
                uid = int(u.get("id", 1))
                con = sqlite3.connect(db_path)
                acc = con.execute("SELECT account_type, cash_balance FROM virtual_accounts WHERE user_id=?", (uid,)).fetchone()
                if not acc:
                    con.close(); st.warning("Initialisez d'abord votre compte virtuel CTO/CEA dans l'onglet Simulateur."); return
                if acc[0] == "CEA" and int(row["cea_eligible"]) != 1:
                    con.close(); st.error("Règle CMF : votre compte virtuel est un **CEA**. Seuls les OPCVM éligibles CEA (≥ 80 % actions) sont autorisés."); return
                if float(acc[1]) < montant:
                    con.close(); st.error(f"Solde espèces virtuel insuffisant ({acc[1]:,.3f} TND)."); return
                con.execute("UPDATE virtual_accounts SET cash_balance = cash_balance - ? WHERE user_id=?", (montant, uid))
                con.execute("INSERT INTO virtual_transactions(user_id, exec_date, ticker, side, qty, price, gross_amount, total_fees, net_amount) VALUES (?,?,?,?,?,?,?,?,?)", (uid, today, row["ISIN"], "ACHAT", float(parts), float(row["VL (TND)"]), montant, 0.0, montant))
                con.commit(); con.close()
                st.success(f"Souscription exécutée sur votre compte virtuel **{acc[0]}** : {parts} parts de {row['Fonds']} ({montant:,.3f} TND).")
