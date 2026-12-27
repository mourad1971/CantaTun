import os
import sqlite3
from contextlib import contextmanager

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")

@contextmanager
def get_db_connection():
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=30000;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    try:
        yield conn
        conn.commit()
    except sqlite3.Error as e:
        conn.rollback()
        print(f"Erreur base de données : {e}")
        raise
    finally:
        conn.close()

def get_all_tables():
    with get_db_connection() as conn:
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        return [r[0] for r in rows]

def get_app_settings() -> dict:
    with get_db_connection() as conn:
        rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
        return dict(rows)

def save_indices_cache(t20_val: str, t20_var: str):
    with get_db_connection() as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)",
            [("last_tunindex20", t20_val), ("last_tunindex20_var", t20_var)],
        )
