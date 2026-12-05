import sqlite3, pandas as pd, streamlit as st

def load_opcvm_quotes(db_path: str = "data/bvmt.db") -> pd.DataFrame:
    con = sqlite3.connect(db_path)
    try:
        df = pd.read_sql("SELECT code AS Code, name AS [Soci\u00e9t\u00e9], COALESCE(cmf_category, 'OPCVM') AS Secteur, date AS Date, vl AS [Cours (TND)], COALESCE(perf_1y, 0.0) AS [Var. S\u00e9ance (%)], 0.0 AS [Capitaux (TND)] FROM opcvm WHERE date = (SELECT MAX(date) FROM opcvm) AND vl IS NOT NULL", con)
        return df
    except Exception:
        return pd.DataFrame()
    finally:
        con.close()

def get_client_holdings(db_path: str = "data/bvmt.db", price_map: dict = None) -> pd.DataFrame:
    u = st.session_state.get("auth_user") or {}
    uid = int(u.get("id", 1))
    con = sqlite3.connect(db_path)
    try:
        cols = {c[1] for c in con.execute("PRAGMA table_info(transactions)").fetchall()}
        q = "SELECT ticker, side, quantity, price, fees FROM transactions WHERE user_id = ?" if "user_id" in cols else "SELECT ticker, side, quantity, price, fees FROM transactions"
        tx = pd.read_sql(q, con, params=(uid,) if "user_id" in cols else None)
    except Exception:
        tx = pd.DataFrame()
    finally:
        con.close()
    if tx.empty:
        return pd.DataFrame()
    rows = []
    for tk, g in tx.groupby("ticker"):
        qty, cost = 0.0, 0.0
        for _, r in g.iterrows():
            q_i, p_i, f_i = float(r["quantity"]), float(r["price"]), float(r.get("fees") or 0.0)
            if str(r["side"]).upper() == "ACHAT":
                cost += q_i * p_i + f_i; qty += q_i
            elif qty > 0:
                pru = cost / qty; qty = max(0.0, qty - q_i); cost = qty * pru
        if qty > 1e-6:
            pru = cost / qty
            cur = float((price_map or {}).get(tk, pru))
            pnl_pct = ((cur - pru) / pru * 100.0) if pru > 0 else 0.0
            rows.append({"Code": tk, "Qt\u00e9": round(qty, 3), "PRU (TND)": round(pru, 3), "Cours/VL (TND)": round(cur, 3), "Valo (TND)": round(qty * cur, 3), "+/- Value (%)": round(pnl_pct, 2)})
    return pd.DataFrame(rows)
