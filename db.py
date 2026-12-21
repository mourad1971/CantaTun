"""Accès SQLite : schéma et connexion."""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "bvmt.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS companies (
    ticker TEXT PRIMARY KEY,
    name   TEXT,
    sector TEXT
);
CREATE TABLE IF NOT EXISTS prices (
    ticker TEXT NOT NULL,
    date   TEXT NOT NULL,
    open REAL, high REAL, low REAL, close REAL, volume REAL,
    PRIMARY KEY (ticker, date)
);
CREATE TABLE IF NOT EXISTS opcvm (
    code     TEXT NOT NULL,
    name     TEXT NOT NULL,
    
    manager  TEXT,
    date     TEXT NOT NULL,
    risk TEXT, perf_1y REAL, perf_3y REAL,
    PRIMARY KEY (code, date)
);
CREATE TABLE IF NOT EXISTS financials (
    ticker TEXT NOT NULL,
    year   INTEGER NOT NULL,
    revenue REAL, net_income REAL, total_assets REAL, equity REAL,
    total_debt REAL, operating_cf REAL, dividend_per_share REAL, shares REAL,
    PRIMARY KEY (ticker, year)
);
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    ticker TEXT NOT NULL,
    side TEXT NOT NULL,
    quantity REAL NOT NULL,
    price REAL NOT NULL,
    fees REAL NOT NULL DEFAULT 0
);
"""

ALLOWED_EX = {'CSE', 'EGX', 'TADAWUL', 'BVMT', 'JSE', 'DFM', 'BRVM', 'ASE', 'QSE', 'ADX', 'KWX'}

def resolve_exchange_db(exchange: str = "BVMT") -> Path:
    raw = str(exchange or "BVMT").strip().upper()
    ex = raw.split(":")[-1] if ":" in raw else raw
    if ex not in ALLOWED_EX:
        raise ValueError(f"Salle non autorisee : {ex}")
    if ex == "BVMT":
        return DB_PATH
    ex_file = DB_PATH.parent / "exchanges" / f"{ex}.db"
    if ex_file.exists():
        return ex_file
    p = DB_PATH.parent / ex.lower() / f"{ex.lower()}.db"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p

def get_conn(exchange: str = "BVMT") -> sqlite3.Connection:
    target = resolve_exchange_db(exchange)
    conn = sqlite3.connect(target, timeout=30.0)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=30000;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA cache_size=-64000;")
    conn.execute("PRAGMA temp_store=MEMORY;")
    if not getattr(get_conn, "_init", False):
        conn.executescript(SCHEMA)
        get_conn._init = True
    return conn
