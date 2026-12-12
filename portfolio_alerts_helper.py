# -*- coding: utf-8 -*-
import sqlite3
import pandas as pd
import streamlit as st

def load_opcvm_quotes(db_path: str = "data/bvmt.db") -> pd.DataFrame:
    con = sqlite3.connect(db_path)
    try:
        df = pd.read_sql_query("SELECT code, isin, name, cmf_category, date, vl, perf_1y FROM opcvm ORDER BY code, date ASC", con)
    except Exception:
        return pd.DataFrame()
    finally:
        con.close()
    if df.empty: return pd.DataFrame()
    rows = []
    for code, g in df.groupby("code"):
        g = g.sort_values("date")
        last_vl = float(g["vl"].iloc[-1])
        prev_vl = float(g["vl"].iloc[-2]) if len(g) >= 2 else last_vl
        var_pct = ((last_vl / prev_vl) - 1.0) * 100.0 if prev_vl > 0 else 0.0
        isin_val = str(g["isin"].iloc[-1] or "").strip()
        rows.append({"Code": str(code).strip(), "ISIN": isin_val, "Soci\u00e9t\u00e9": f"[OPCVM] {g['name'].iloc[-1]}", "Secteur": f"OPCVM - {g['cmf_category'].iloc[-1] or 'FCP/SICAV'}", "Date": g["date"].iloc[-1], "Cours (TND)": round(last_vl, 3), "Var. S\u00e9ance (%)": round(var_pct, 2), "Capitaux (TND)": 0.0})
    return pd.DataFrame(rows)
def get_client_holdings(db_path: str = "data/bvmt.db", price_map: dict = None, name_map: dict = None) -> pd.DataFrame:
    u = st.session_state.get("auth_user") or {}
    if not u.get("id"): return pd.DataFrame()
    uid = int(u["id"])
    con = sqlite3.connect(db_path)
    frames, opcvm_codes, isin_to_code = [], set(), {}
    try:
        for c, i, nm, vl in con.execute("SELECT code, isin, name, vl FROM opcvm").fetchall():
            c_up = str(c or "").strip().upper()
            if c_up: opcvm_codes.add(c_up)
            if i: isin_to_code[str(i).strip().upper()] = c_up
            if price_map is not None and c_up and c_up not in price_map and vl: price_map[c_up] = float(vl)
            if name_map is not None and c_up and c_up not in name_map and nm: name_map[c_up] = f"[OPCVM] {nm}"
        cols = {c[1] for c in con.execute("PRAGMA table_info(transactions)").fetchall()}
        if "user_id" in cols:
            frames.append(pd.read_sql("SELECT date AS dt, ticker, side, quantity, price, fees, 'R\u00e9el' AS src FROM transactions WHERE user_id = ? ORDER BY date ASC", con, params=(uid,)))
        frames.append(pd.read_sql("SELECT exec_date AS dt, ticker, side, qty AS quantity, price, total_fees AS fees, 'Virtuel' AS src FROM virtual_transactions WHERE user_id = ? ORDER BY exec_date ASC", con, params=(uid,)))
    except Exception: pass
    finally: con.close()
    tx = pd.concat([f for f in frames if not f.empty], ignore_index=True) if any(not f.empty for f in frames) else pd.DataFrame()
    if tx.empty: return pd.DataFrame()
    tx["ticker_norm"] = tx["ticker"].astype(str).str.strip().str.upper().map(lambda x: isin_to_code.get(x, x))
    rows = []
    for (tk, src), g in tx.sort_values("dt").groupby(["ticker_norm", "src"], sort=False):
        qty, cost = 0.0, 0.0
        for _, r in g.iterrows():
            q_i, p_i, f_i = float(r["quantity"]), float(r["price"]), float(r.get("fees") or 0.0)
            if str(r["side"]).upper() in ("ACHAT", "BUY", "SOUSCRIPTION"): cost += q_i * p_i + f_i; qty += q_i
            elif qty > 0: pru = cost / qty; qty = max(0.0, qty - q_i); cost = qty * pru
        if qty > 1e-6:
            pru = cost / qty
            cur = float((price_map or {}).get(tk, pru))
            pnl_pct = ((cur - pru) / pru * 100.0) if pru > 0 else 0.0
            classe = "OPCVM / FCP" if tk in opcvm_codes else "Action BVMT"
            rows.append({"Portefeuille": src, "Classe": classe, "Code / ISIN": tk, "Nom / Fonds": str((name_map or {}).get(tk, tk)), "Qt\u00e9": round(qty, 3), "PRU (TND)": round(pru, 3), "Cours/VL (TND)": round(cur, 3), "Valo (TND)": round(qty * cur, 3), "+/- Value (%)": round(pnl_pct, 2)})
    return pd.DataFrame(rows)
