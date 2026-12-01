import os
import shutil
import sqlite3
import time
from datetime import datetime

DB_PATH = "data/bvmt.db"

def harden_database() -> dict:
    """Applique les protections structurelles SQLite (WAL, Triggers anti-suppression, Audit Log)."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=FULL;")
    conn.execute("PRAGMA foreign_keys=ON;")

    # 1. Table de journalisation d'audit
    conn.execute("""
        CREATE TABLE IF NOT EXISTS security_audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_time TEXT NOT NULL,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            details TEXT
        )
    """)

    # 2. Triggers de protection contre la suppression accidentelle du referential BVMT ou de l'Admin principal
    conn.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_protect_companies_delete
        BEFORE DELETE ON companies
        BEGIN
            SELECT RAISE(ABORT, 'SECURITE DB : Suppression directe interdite sur le referentiel des societes cotees BVMT.');
        END;
    """)

    conn.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_protect_primary_admin
        BEFORE DELETE ON users
        WHEN OLD.id = 1 OR OLD.role = 'admin'
        BEGIN
            SELECT RAISE(ABORT, 'SECURITE DB : Impossible de supprimer le compte Administrateur principal.');
        END;
    """)

    # 3. Triggers d'audit automatique sur users et transactions
    conn.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_audit_user_update
        AFTER UPDATE ON users
        BEGIN
            INSERT INTO security_audit_log (event_time, actor, action, details)
            VALUES (datetime('now', 'localtime'), 'SYSTEM_DB', 'USER_MODIFIED', 'User ID ' || NEW.id || ' (' || NEW.username || ') -> role=' || NEW.role);
        END;
    """)

    conn.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_audit_tx_insert
        AFTER INSERT ON transactions
        BEGIN
            INSERT INTO security_audit_log (event_time, actor, action, details)
            VALUES (datetime('now', 'localtime'), 'PORTFOLIO_ENGINE', 'TX_RECORDED', NEW.side || ' ' || NEW.qty || ' ' || NEW.ticker || ' @ ' || NEW.price);
        END;
    """)

    # 4. Purge automatique des sessions expirees (> 24h)
    try:
        conn.execute("DELETE FROM user_sessions WHERE created_at < ?", (time.time() - 86400,))
    except Exception:
        pass

    conn.commit()
    integrity = next(iter(conn.execute("PRAGMA integrity_check").fetchone()))
    wal_mode = next(iter(conn.execute("PRAGMA journal_mode").fetchone()))
    triggers = [next(iter(r)) for r in conn.execute("SELECT name FROM sqlite_master WHERE type='trigger'").fetchall()]
    conn.close()
    return {"integrity": integrity, "journal_mode": wal_mode, "triggers": triggers}

def log_security_event(actor: str, action: str, details: str = ""):
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            "INSERT INTO security_audit_log (event_time, actor, action, details) VALUES (?, ?, ?, ?)",
            (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), str(actor), str(action), str(details)),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass

def create_secure_backup(actor: str = "ADMIN") -> str:
    """Cree une sauvegarde SQLite coherente via l'API backup native (sans verrouillage)."""
    os.makedirs(r"C:\Users\DELL\BVMT_Backups_Securises", exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest_dir = os.path.join(r"C:\Users\DELL\BVMT_Backups_Securises", f"secure_db_{ts}")
    os.makedirs(dest_dir, exist_ok=True)
    dest_file = os.path.join(dest_dir, "bvmt.db")
    src = sqlite3.connect(DB_PATH)
    dst = sqlite3.connect(dest_file)
    src.backup(dst)
    dst.close()
    src.close()
    log_security_event(actor, "SECURE_BACKUP", f"Sauvegarde SQLite native creee : {dest_file}")
    return dest_file

if __name__ == "__main__":
    res = harden_database()
    log_security_event("ADMIN_CLI", "DB_HARDENING", f"Mode={res['journal_mode']}, Triggers={len(res['triggers'])}")
    print("SECURITE DB ACTIVEE :", res)

