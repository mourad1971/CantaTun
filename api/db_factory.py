import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent / "data"
ALLOWED_MARKETS = ('BVMT', 'TADAWUL', 'ADX', 'DFM', 'CSE', 'EGX', 'ASE', 'QSE', 'KWX', 'JSE', 'BRVM')

def open_optimized_sqlite(db_path: Path) -> sqlite3.Connection:
    if not db_path.exists():
        raise FileNotFoundError(f"Base introuvable : {db_path.name}")
    conn = sqlite3.connect(str(db_path), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=30000;")
    conn.execute("PRAGMA cache_size=-64000;")
    conn.execute("PRAGMA temp_store=MEMORY;")
    return conn

def get_auth_db() -> sqlite3.Connection:
    return open_optimized_sqlite(BASE_DIR / "global" / "core_auth.db")

def get_market_db(exchange: str) -> sqlite3.Connection:
    code = (exchange or "BVMT").strip().upper()
    if code not in ALLOWED_MARKETS:
        raise ValueError(f"Bourse non autorisee : {code}")
    return open_optimized_sqlite(BASE_DIR / code.lower() / f"{code.lower()}.db")

def get_market_db_path(exchange: str) -> str:
    code = (exchange or "BVMT").strip().upper()
    if code not in ALLOWED_MARKETS:
        raise ValueError(f"Bourse non autorisee : {code}")
    p = BASE_DIR / code.lower() / f"{code.lower()}.db"
    if not p.exists():
        raise FileNotFoundError(f"Base introuvable : {p.name}")
    return str(p)
