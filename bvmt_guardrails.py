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

def analyze_bvmt_cross_df(df_ticker: pd.DataFrame, ticker: str = "") -> dict:
    tk = str(ticker or (df_ticker["ticker"].iloc[0] if "ticker" in df_ticker.columns and not df_ticker.empty else "")).upper().strip()
    if df_ticker is None or len(df_ticker) < 25:
        return {"ticker": tk, "regime": "DONNEES INSUFFISANTES", "cross": None, "ema_fast": None, "ema_slow": None, "rsi14": None, "vol": 0, "vol_ma20": 0, "vol_ok": False, "date": ""}
    g = df_ticker.sort_values("date").reset_index(drop=True) if "date" in df_ticker.columns else df_ticker.reset_index(drop=True)
    c = sanitize_close_series(g["close"], ticker=tk)
    v = g["volume"].fillna(0) if "volume" in g.columns else pd.Series(0, index=g.index)
    fast, slow = (50, 200) if tk in ("PX1", "TUNINDEX") else (20, 50)
    ef = c.rolling(fast).mean() if tk in ("PX1", "TUNINDEX") else c.ewm(span=fast, adjust=False).mean()
    es = c.rolling(slow).mean() if tk in ("PX1", "TUNINDEX") else c.ewm(span=slow, adjust=False).mean()
    v20 = v.rolling(20, min_periods=5).mean()
    d = c.diff()
    rsi = 100 - (100 / (1 + d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean() / (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean().replace(0, np.nan)))
    up = (ef.shift(1) <= es.shift(1)) & (ef > es)
    dn = (ef.shift(1) >= es.shift(1)) & (ef < es)
    vol_ok = bool(tk in ("PX1", "TUNINDEX") or (v.iloc[-1] > v20.iloc[-1] and v.iloc[-1] > 0))
    r_last = float(rsi.iloc[-1]) if pd.notna(rsi.iloc[-1]) else 50.0
    ef_last, es_last = float(ef.iloc[-1]), float(es.iloc[-1])
    cross_lbl = "GOLDEN_CROSS" if (bool(up.iloc[-1]) and vol_ok and r_last > 50) else ("DEATH_CROSS" if (bool(dn.iloc[-1]) and vol_ok and r_last < 50) else None)
    if cross_lbl == "GOLDEN_CROSS": reg = "GOLDEN CROSS VALIDE (Haussier confirme)"
    elif cross_lbl == "DEATH_CROSS": reg = "DEATH CROSS VALIDE (Baissier confirme)"
    elif ef_last > es_last: reg = "Tendance haussiere (EMA20 > EMA50)" if vol_ok else "Haussier faible volume (prudence)"
    else: reg = "Tendance baissiere (EMA20 < EMA50)"
    return {"ticker": tk, "date": str(g["date"].iloc[-1])[:10] if "date" in g.columns else "", "close": round(float(c.iloc[-1]), 3), "regime": reg, "cross": cross_lbl, "ema_fast": round(ef_last, 3), "ema_slow": round(es_last, 3), "rsi14": round(r_last, 1), "vol": int(v.iloc[-1]), "vol_ma20": int(v20.iloc[-1]) if pd.notna(v20.iloc[-1]) else 0, "vol_ok": vol_ok}

def scan_recent_bvmt_crosses(db_path: str = "data/bvmt.db", lookback: int = 15) -> pd.DataFrame:
    conn = sqlite3.connect(db_path, timeout=15)
    try: df = pd.read_sql_query("SELECT ticker, date, close, volume FROM prices WHERE close > 0 ORDER BY ticker, date", conn)
    finally: conn.close()
    hits = []
    for tk, g in df.groupby("ticker"):
        if len(g) < 30: continue
        g = g.sort_values("date").reset_index(drop=True)
        c = sanitize_close_series(g["close"], ticker=tk)
        v = g["volume"].fillna(0)
        fast, slow = (50, 200) if tk in ("PX1", "TUNINDEX") else (20, 50)
        ef = c.rolling(fast).mean() if tk in ("PX1", "TUNINDEX") else c.ewm(span=fast, adjust=False).mean()
        es = c.rolling(slow).mean() if tk in ("PX1", "TUNINDEX") else c.ewm(span=slow, adjust=False).mean()
        v20 = v.rolling(20, min_periods=5).mean()
        d = c.diff()
        rsi = 100 - (100 / (1 + d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean() / (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean().replace(0, np.nan)))
        up = (ef.shift(1) <= es.shift(1)) & (ef > es)
        dn = (ef.shift(1) >= es.shift(1)) & (ef < es)
        for i in range(max(1, len(g) - lookback), len(g)):
            if up.iloc[i] or dn.iloc[i]:
                vol_ok = bool(tk in ("PX1", "TUNINDEX") or (v.iloc[i] > v20.iloc[i] and v.iloc[i] > 0))
                r_val = float(rsi.iloc[i]) if pd.notna(rsi.iloc[i]) else 50.0
                if up.iloc[i] and vol_ok and r_val > 50:
                    hits.append({"Date": str(g["date"].iloc[i])[:10], "Valeur": tk, "Signal": "GOLDEN CROSS", "Cours (TND)": round(float(c.iloc[i]), 3), "RSI(14)": round(r_val, 1), "Volume": int(v.iloc[i]), "MM20 Vol": int(v20.iloc[i])})
                elif dn.iloc[i] and vol_ok and r_val < 50:
                    hits.append({"Date": str(g["date"].iloc[i])[:10], "Valeur": tk, "Signal": "DEATH CROSS", "Cours (TND)": round(float(c.iloc[i]), 3), "RSI(14)": round(r_val, 1), "Volume": int(v.iloc[i]), "MM20 Vol": int(v20.iloc[i])})
    return pd.DataFrame(hits).sort_values(["Date", "Valeur"], ascending=[False, True]).reset_index(drop=True) if hits else pd.DataFrame(columns=["Date", "Valeur", "Signal", "Cours (TND)", "RSI(14)", "Volume", "MM20 Vol"])
