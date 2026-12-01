import pandas as pd
import streamlit as st
import db

def _current_uid(user_id=None) -> int:
    if user_id is not None:
        return int(user_id)
    u = st.session_state.get("auth_user") or {}
    return int(u.get("id", 1))

def _ensure_user_col(conn):
    cols = {c[1] for c in conn.execute("PRAGMA table_info(transactions)").fetchall()}
    if "user_id" not in cols:
        conn.execute("ALTER TABLE transactions ADD COLUMN user_id INTEGER DEFAULT 1")
        conn.execute("UPDATE transactions SET user_id = 1 WHERE user_id IS NULL")

def load_transactions(user_id=None) -> pd.DataFrame:
    uid = _current_uid(user_id)
    with db.get_conn() as conn:
        _ensure_user_col(conn)
        return pd.read_sql("SELECT * FROM transactions WHERE user_id = ? ORDER BY date, id", conn, params=(uid,))

def add_transaction(date, ticker, side, quantity, price, fees=0.0, user_id=None):
    uid = _current_uid(user_id)
    with db.get_conn() as conn:
        _ensure_user_col(conn)
        conn.execute(
            "INSERT INTO transactions(date,ticker,side,quantity,price,fees,user_id) VALUES (?,?,?,?,?,?,?)",
            (str(date), ticker.strip().upper(), side, float(quantity), float(price), float(fees), uid)
        )

def delete_transaction(tx_id: int, user_id=None):
    uid = _current_uid(user_id)
    with db.get_conn() as conn:
        _ensure_user_col(conn)
        conn.execute("DELETE FROM transactions WHERE id = ? AND user_id = ?", (int(tx_id), uid))

def holding_qty(tx: pd.DataFrame, ticker: str) -> float:
    g = tx[tx.ticker == ticker]
    return float(g.loc[g.side == "ACHAT", "quantity"].sum() - g.loc[g.side == "VENTE", "quantity"].sum())


def positions(tx: pd.DataFrame, last_prices: dict) -> pd.DataFrame:
    """Une ligne par valeur : quantité, PRU (coût moyen pondéré), valeur, plus-value latente et réalisée."""
    rows = []
    for tk, g in tx.sort_values(["date", "id"]).groupby("ticker"):
        qty = cost = realized = 0.0
        for r in g.itertuples():
            if r.side == "ACHAT":
                qty += r.quantity
                cost += r.quantity * r.price + r.fees
            elif qty > 0:
                q = min(r.quantity, qty)
                pru = cost / qty
                realized += q * r.price - r.fees - q * pru
                cost -= q * pru
                qty -= q
        px = last_prices.get(tk, np.nan)
        mv = qty * px
        rows.append({"Valeur": tk, "Quantité": qty, "PRU": cost / qty if qty > 0 else np.nan,
                     "Coût de revient": cost, "Dernier cours": px, "Valeur de marché": mv,
                     "+/- value latente": mv - cost, "+/- value latente %": (mv / cost - 1) if cost > 0 else np.nan,
                     "+/- value réalisée": realized})
    df = pd.DataFrame(rows)
    if not df.empty:
        total = df["Valeur de marché"].sum()
        df["Poids"] = df["Valeur de marché"] / total if total else np.nan
    return df


def performance(tx: pd.DataFrame, close: pd.DataFrame) -> pd.DataFrame:
    """Valeur quotidienne du portefeuille et indice de performance (base 100) neutralisant les flux."""
    px = close.ffill()
    tx = tx[tx.ticker.isin(px.columns)].copy()
    if tx.empty:
        return pd.DataFrame()
    tx["date"] = pd.to_datetime(tx["date"])
    idx = px.index[px.index >= tx["date"].min()]
    pos = idx.searchsorted(tx["date"].values)           # opération hors séance -> séance suivante
    tx = tx[pos < len(idx)].copy()
    tx["d"] = idx[pos[pos < len(idx)]]
    sign = np.where(tx.side == "ACHAT", 1.0, -1.0)
    tx["q"] = sign * tx.quantity
    tx["flow"] = sign * tx.quantity * tx.price
    qty = (tx.pivot_table(index="d", columns="ticker", values="q", aggfunc="sum")
             .reindex(index=idx, columns=px.columns, fill_value=0).fillna(0).cumsum())
    value = (qty * px.loc[idx]).sum(axis=1)
    flows = tx.groupby("d")["flow"].sum().reindex(idx, fill_value=0.0)
    prev = value.shift(1)
    r = ((value - flows) / prev - 1).where(prev > 0, 0.0)
    return pd.DataFrame({"valeur": value, "flux": flows, "indice": (1 + r).cumprod() * 100})

def reset_portfolio(user_id=None):
    uid = _current_uid(user_id)
    with db.get_conn() as conn:
        _ensure_user_col(conn)
        conn.execute("DELETE FROM transactions WHERE user_id = ?", (uid,))
        conn.commit()

