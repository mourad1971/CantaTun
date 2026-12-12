import sqlite3
from datetime import datetime
import pandas as pd
import streamlit as st

def render_formula_composer(sel_acc_id, pos_df, snap, patrimoine_tot, DB_PATH, compute_real_fees, _fmt_tk):
    with st.expander("\U0001f9ea Compositeur de Formule Express (Ajouter / Effacer / Tester)", expanded=True):
        st.caption("Ajoutez, modifiez ou supprimez librement des titres pour tester votre formule, puis appliquez en 1 clic.")
        sb_key = f"rp_sandbox_{sel_acc_id}"
        if sb_key not in st.session_state:
            rows = [{"Valeur": str(r["Code"]), "Quantit\u00e9": float(r["Quantit\u00e9"]), "Cours (DT)": float(r["Cours / VL (DT)"])} for _, r in pos_df.iterrows()] if not pos_df.empty else []
            st.session_state[sb_key] = pd.DataFrame(rows, columns=["Valeur", "Quantit\u00e9", "Cours (DT)"])
        b1, b2 = st.columns(2)
        if b1.button("\U0001f504 Charger portefeuille actuel", key=f"sb_ld_{sel_acc_id}", use_container_width=True):
            st.session_state.pop(sb_key, None); st.rerun()
        if b2.button("\U0001f5d1\ufe0f Tout effacer (Feuille blanche)", key=f"sb_cl_{sel_acc_id}", use_container_width=True):
            st.session_state[sb_key] = pd.DataFrame(columns=["Valeur", "Quantit\u00e9", "Cours (DT)"]); st.rerun()
        tks = sorted(list(snap.keys())) if isinstance(snap, dict) and snap else (pos_df["Code"].tolist() if not pos_df.empty else ["AB", "BIAT", "SFBT"])
        c1, c2, c3 = st.columns([2.2, 1.0, 1.0])
        pk = c1.selectbox("Titre \u00e0 ajouter", options=tks, format_func=_fmt_tk, key=f"sb_pk_{sel_acc_id}")
        pq = c2.number_input("Quantit\u00e9", min_value=1.0, value=10.0, step=1.0, key=f"sb_pq_{sel_acc_id}")
        c3.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
        if c3.button("\u2795 Ajouter", key=f"sb_ad_{sel_acc_id}", use_container_width=True):
            df = st.session_state[sb_key].copy()
            px = float(snap.get(pk, {}).get("close", 10.0)) if isinstance(snap, dict) else 10.0
            if not df.empty and pk in df["Valeur"].values:
                df.loc[df["Valeur"] == pk, "Quantit\u00e9"] += float(pq)
            else:
                df = pd.concat([df, pd.DataFrame([{"Valeur": str(pk), "Quantit\u00e9": float(pq), "Cours (DT)": px}])], ignore_index=True)
            st.session_state[sb_key] = df; st.rerun()
        ed = st.data_editor(st.session_state[sb_key], num_rows="dynamic", use_container_width=True, hide_index=True, key=f"sb_ed_{sel_acc_id}",
            column_config={"Valeur": st.column_config.SelectboxColumn("Titre", options=tks, required=True), "Quantit\u00e9": st.column_config.NumberColumn("Quantit\u00e9", min_value=0.0, step=1.0), "Cours (DT)": st.column_config.NumberColumn("Cours (DT)", min_value=0.001, step=0.01)})
        if ed is not None and not ed.dropna(subset=["Valeur"]).empty:
            cdf = ed.dropna(subset=["Valeur"]).copy()
            cdf["Montant (DT)"] = pd.to_numeric(cdf["Quantit\u00e9"], errors="coerce").fillna(0) * pd.to_numeric(cdf["Cours (DT)"], errors="coerce").fillna(0)
            tot = float(cdf["Montant (DT)"].sum())
            m1, m2 = st.columns(2)
            m1.metric("Total Formule (Titres)", f"{tot:,.2f} DT", f"{len(cdf)} ligne(s)")
            m2.metric("Liquidit\u00e9s restantes", f"{float(patrimoine_tot) - tot:,.2f} DT")
            if st.button("\u2705 Appliquer cette formule au portefeuille r\u00e9el", type="primary", key=f"sb_ap_{sel_acc_id}", use_container_width=True):
                c = sqlite3.connect(DB_PATH); now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S"); td = datetime.now().strftime("%Y-%m-%d")
                old_m = {str(r["Code"]): float(r["Quantit\u00e9"]) for _, r in pos_df.iterrows()} if not pos_df.empty else {}
                new_m = cdf.groupby("Valeur")["Quantit\u00e9"].sum().to_dict()
                px_m = cdf.set_index("Valeur")["Cours (DT)"].to_dict()
                cd = 0.0
                for tk in set(old_m) | set(new_m):
                    df_q = round(float(new_m.get(tk, 0)) - float(old_m.get(tk, 0)), 4)
                    if abs(df_q) < 0.0001: continue
                    px_u = float(px_m.get(tk) or (snap.get(tk, {}).get("close", 10.0) if isinstance(snap, dict) else 10.0))
                    fc = compute_real_fees(abs(df_q) * px_u, is_opcv=str(tk).startswith("OPCVM:"))["total_fees"]
                    side = "ACHAT" if df_q > 0 else "VENTE"
                    c.execute("INSERT INTO real_transactions (account_id, tx_date, ticker, side, qty, price, fees, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, 'Formule Express', ?)", (int(sel_acc_id), td, str(tk), side, abs(df_q), px_u, float(fc), now_s))
                    cd += -(abs(df_q)*px_u + fc) if df_q > 0 else max(0.0, abs(df_q)*px_u - fc)
                c.execute("UPDATE real_accounts SET cash_dt = cash_dt + ? WHERE id=?", (float(cd), int(sel_acc_id)))
                c.commit(); c.close(); st.session_state.pop(sb_key, None); st.rerun()
