import sqlite3
from datetime import datetime
import numpy as np
import pandas as pd

BVMT_DAILY_LIMIT = 0.0610
EXEMPT_TICKERS = {"PX1", "PX20", "TUNINDEX", "TUNINDEX20", "NVDA", "KO", "JPM", "AAPL", "MSFT", "GOOGL", "AMZN", "TSLA", "META"}

QUARANTINE_SCHEMA = """
CREATE TABLE IF NOT EXISTS price_anomalies_quarantine (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    detected_at TEXT NOT NULL,
    ticker TEXT NOT NULL,
    session_date TEXT NOT NULL,
    prev_date TEXT,
    prev_close REAL,
    candidate_close REAL NOT NULL,
    pct_change REAL NOT NULL,
    source TEXT DEFAULT 'SYNC',
    status TEXT DEFAULT 'PENDING',
    reviewed_by TEXT,
    reviewed_at TEXT,
    UNIQUE(ticker, session_date, candidate_close)
);
"""

def ensure_quarantine_table(conn):
    conn.executescript(QUARANTINE_SCHEMA)
    conn.commit()


def get_approved_overrides(db_path: str = "data/bvmt.db") -> set:
    try:
        conn = sqlite3.connect(db_path, timeout=15)
        ensure_quarantine_table(conn)
        rows = conn.execute("SELECT UPPER(ticker), session_date FROM price_anomalies_quarantine WHERE status='APPROVED'").fetchall()
        conn.close()
        return {(r[0], str(r[1])[:10]) for r in rows}
    except Exception:
        return set()

def sanitize_close_series(s: pd.Series, ticker: str = "", limit: float = BVMT_DAILY_LIMIT) -> pd.Series:
    if s is None or s.empty or str(ticker).upper() in EXEMPT_TICKERS:
        return s
    clean = s.copy().astype(float)
    approved = get_approved_overrides()
    last_valid = None
    for idx, val in clean.items():
        if pd.isna(val) or val <= 0:
            clean.loc[idx] = np.nan
            continue
        if last_valid is not None:
            pct = abs((val - last_valid) / last_valid)
            dt_key = str(idx)[:10]
            if pct > limit and (str(ticker).upper(), dt_key) not in approved:
                clean.loc[idx] = np.nan
                continue
        last_valid = float(val)
    return clean.ffill()

def sanitize_close_matrix(mat: pd.DataFrame, limit: float = BVMT_DAILY_LIMIT) -> pd.DataFrame:
    if mat is None or mat.empty:
        return mat
    out = mat.copy()
    for col in out.columns:
        out[col] = sanitize_close_series(out[col], ticker=str(col), limit=limit)
    return out

def check_and_quarantine_price(conn, ticker: str, session_date: str, candidate_close: float, source: str = "SYNC", limit: float = BVMT_DAILY_LIMIT) -> bool:
    ensure_quarantine_table(conn)
    tk = str(ticker).upper().strip()
    if tk in EXEMPT_TICKERS or candidate_close is None or candidate_close <= 0:
        return True
    row = conn.execute(
        "SELECT date, close FROM prices WHERE ticker=? AND date < ? AND close > 0 ORDER BY date DESC LIMIT 1",
        (tk, session_date)
    ).fetchone()
    if row and row[1] and row[1] > 0:
        prev_date, prev_close = row[0], float(row[1])
        pct = (float(candidate_close) - prev_close) / prev_close
        if abs(pct) > limit:
            conn.execute(
                """INSERT OR IGNORE INTO price_anomalies_quarantine
                   (detected_at, ticker, session_date, prev_date, prev_close, candidate_close, pct_change, source, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING')""",
                (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), tk, session_date, prev_date, prev_close, float(candidate_close), round(pct * 100, 2), source)
            )
            conn.commit()
            return False
    return True

def get_pending_anomalies(db_path: str = "data/bvmt.db") -> pd.DataFrame:
    conn = sqlite3.connect(db_path, timeout=15)
    try:
        ensure_quarantine_table(conn)
        return pd.read_sql_query("SELECT * FROM price_anomalies_quarantine WHERE status='PENDING' ORDER BY detected_at DESC, ticker", conn)
    finally:
        conn.close()

def filter_price_tuples(conn, rows, ticker_idx=0, date_idx=1, close_idx=5, source="BATCH"):
    ensure_quarantine_table(conn)
    valid = []
    for r in rows:
        if check_and_quarantine_price(conn, r[ticker_idx], r[date_idx], r[close_idx], source=source):
            valid.append(r)
    return valid

def approve_anomaly(db_path: str, anomaly_id: int, reviewer: str):
    conn = sqlite3.connect(db_path, timeout=15)
    try:
        ensure_quarantine_table(conn)
        row = conn.execute("SELECT ticker, session_date, candidate_close FROM price_anomalies_quarantine WHERE id=? AND status='PENDING'", (anomaly_id,)).fetchone()
        if not row:
            return False
        tk, dt, cl = row
        conn.execute("DELETE FROM prices WHERE UPPER(ticker)=? AND date=?", (tk.upper(), dt))
        conn.execute("INSERT INTO prices (ticker, date, open, high, low, close, volume) VALUES (?, ?, ?, ?, ?, ?, 0)", (tk.upper(), dt, cl, cl, cl, cl))
        conn.execute("UPDATE price_anomalies_quarantine SET status='APPROVED', reviewed_by=?, reviewed_at=? WHERE id=?", (reviewer, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), anomaly_id))
        conn.commit()
        return True
    finally:
        conn.close()

def reject_anomaly(db_path: str, anomaly_id: int, reviewer: str):
    conn = sqlite3.connect(db_path, timeout=15)
    try:
        ensure_quarantine_table(conn)
        conn.execute("UPDATE price_anomalies_quarantine SET status='REJECTED', reviewed_by=?, reviewed_at=? WHERE id=?", (reviewer, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), anomaly_id))
        conn.commit()
        return True
    finally:
        conn.close()
