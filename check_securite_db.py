"""
check_securite_db.py - Controle de securite de data/bvmt.db (LECTURE SEULE).

Ne modifie rien : la base est ouverte en mode lecture seule.
A lancer depuis le dossier qui contient le dossier "data" :
    python check_securite_db.py
N'affiche jamais de mot de passe ni de jeton.
"""
import hashlib
import hmac
import os
import sqlite3
import sys
import time
from datetime import datetime

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

DB_PATH = os.path.join("data", "bvmt.db")
KNOWN_ROLES = {"admin", "moderator", "pro", "free"}

# Mots de passe par defaut ecrits dans auth_manager.py (init_auth_db)
DEFAULTS = {
    "admin": "Admin@2026",
    "moderateur": "Mod@2026",
    "client_pro": "Pro@2026",
    "visiteur": "Free@2026",
}

RESULTS = []


def say(level, msg):
    RESULTS.append(level)
    print(f"[{level}] {msg}")


def pbkdf2_ok(password, stored):
    try:
        salt_hex, dk_hex = stored.split(":")
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                 bytes.fromhex(salt_hex), 120000)
        return hmac.compare_digest(dk.hex(), dk_hex)
    except Exception:
        return False


def table_exists(conn, name):
    return conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone() is not None


def columns(conn, table):
    return [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]


def check(title, fn, conn):
    print(f"\n--- {title} ---")
    try:
        fn(conn)
    except Exception as e:
        say("INFO", f"Controle impossible ({type(e).__name__}: {e})")


def c_integrity(conn):
    r = conn.execute("PRAGMA quick_check").fetchone()[0]
    say("OK" if r == "ok" else "ALERTE", f"Integrite de la base : {r}")
    jm = conn.execute("PRAGMA journal_mode").fetchone()[0]
    say("OK" if jm == "wal" else "INFO", f"Mode du journal : {jm}")
    fk = conn.execute("PRAGMA foreign_keys").fetchone()[0]
    say("INFO", "Cles etrangeres : " + ("actives" if fk else
        "DESACTIVEES sur cette connexion (c'est aussi le cas par defaut dans l'application)"))
    size = os.path.getsize(DB_PATH) / (1024 * 1024)
    say("INFO", f"Taille du fichier : {size:.1f} Mo")


def c_default_accounts(conn):
    rows = conn.execute("SELECT username, role, password_hash, is_active FROM users").fetchall()
    found = False
    for uname, role, p_hash, active in rows:
        pw = DEFAULTS.get(str(uname).lower())
        if pw and pbkdf2_ok(pw, p_hash):
            found = True
            say("ALERTE", f"Le compte '{uname}' (role={role}, actif={active}) "
                          f"utilise encore le mot de passe PAR DEFAUT du code source.")
    if not found:
        say("OK", "Aucun compte ne garde un mot de passe par defaut du code source.")


def c_roles(conn):
    rows = conn.execute("SELECT role, COUNT(*) FROM users GROUP BY role").fetchall()
    for role, n in rows:
        if role in KNOWN_ROLES:
            say("INFO", f"Role '{role}' : {n} compte(s)")
        else:
            say("ALERTE", f"Role INCONNU '{role}' : {n} compte(s) "
                          f"(l'application leur donne un menu non filtre)")
    admins = conn.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND is_active=1").fetchone()[0]
    say("OK" if admins >= 1 else "ALERTE", f"Administrateurs actifs : {admins}")


def c_expired_pro(conn):
    if "subscription_end" not in columns(conn, "users"):
        say("INFO", "Colonne subscription_end absente (facturation jamais initialisee).")
        return
    today = datetime.now().strftime("%Y-%m-%d")
    rows = conn.execute(
        "SELECT username, subscription_end FROM users "
        "WHERE role='pro' AND subscription_end IS NOT NULL AND subscription_end < ?", (today,)
    ).fetchall()
    if rows:
        for u, d in rows:
            say("ALERTE", f"'{u}' est encore 'pro' alors que l'abonnement a expire le {d}.")
    else:
        say("OK", "Aucun abonne Pro avec un abonnement expire.")


def c_sessions(conn):
    if not table_exists(conn, "user_sessions"):
        say("INFO", "Table user_sessions absente.")
        return
    now = time.time()
    total = conn.execute("SELECT COUNT(*) FROM user_sessions").fetchone()[0]
    actives = conn.execute("SELECT COUNT(*) FROM user_sessions WHERE created_at >= ?",
                           (now - 86400,)).fetchone()[0]
    say("INFO", f"Sessions en base : {total} (valides : {actives}) - jetons stockes en clair")
    bad = conn.execute(
        "SELECT u.username FROM user_sessions s JOIN users u ON u.id = s.user_id "
        "WHERE u.is_active = 0 AND s.created_at >= ?", (now - 86400,)).fetchall()
    for (u,) in bad:
        say("ALERTE", f"Le compte SUSPENDU '{u}' a une session encore valide.")
    if not bad:
        say("OK", "Aucun compte suspendu avec une session valide.")
    orphans = conn.execute(
        "SELECT COUNT(*) FROM user_sessions WHERE user_id NOT IN (SELECT id FROM users)").fetchone()[0]
    say("OK" if orphans == 0 else "ALERTE", f"Sessions orphelines (compte supprime) : {orphans}")


def c_audit(conn):
    if not table_exists(conn, "security_audit_log"):
        say("ALERTE", "Table security_audit_log absente : aucun journal d'audit.")
        return
    cols = columns(conn, "security_audit_log")
    say("INFO", "Colonnes du journal d'audit : " + ", ".join(cols))
    if "event_time" in cols and "actor" in cols and ("username" not in cols or "timestamp" not in cols):
        say("ALERTE", "Schema 'event_time/actor' : les ecritures de auth_manager.py "
                      "(colonnes username/timestamp) echouent en silence.")
    rows = conn.execute("SELECT action, COUNT(*) FROM security_audit_log GROUP BY action "
                        "ORDER BY 2 DESC LIMIT 8").fetchall()
    for a, n in rows:
        say("INFO", f"Evenement {a} : {n}")
    names = {a for a, _ in conn.execute("SELECT action, 1 FROM security_audit_log GROUP BY action")}
    for needed in ("LOGIN_FAILURE", "BRUTEFORCE_LOCK"):
        if needed not in names:
            say("ALERTE", f"Aucun evenement {needed} jamais enregistre.")


def c_orphans(conn):
    if table_exists(conn, "payments"):
        n = conn.execute(
            "SELECT COUNT(*) FROM payments WHERE user_id NOT IN (SELECT id FROM users)").fetchone()[0]
        say("OK" if n == 0 else "ALERTE", f"Paiements d'un compte supprime (orphelins) : {n}")
    if table_exists(conn, "transactions") and "user_id" in columns(conn, "transactions"):
        n = conn.execute(
            "SELECT COUNT(*) FROM transactions WHERE user_id NOT IN (SELECT id FROM users)").fetchone()[0]
        say("OK" if n == 0 else "ALERTE", f"Transactions d'un compte supprime (orphelines) : {n}")


def c_triggers(conn):
    names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='trigger'")]
    say("INFO", f"Triggers presents : {len(names)} ({', '.join(names) if names else 'aucun'})")


def c_proofs(conn):
    folder = os.path.join("data", "payment_proofs")
    if os.path.isdir(folder):
        n = len(os.listdir(folder))
        say("INFO", f"Dossier des reçus de paiement : {n} fichier(s) (donnees personnelles)")
        if os.path.isdir("static") or os.path.isdir(os.path.join("data", "static")):
            say("INFO", "Un dossier 'static' existe : verifier qu'il ne contient pas payment_proofs.")
    else:
        say("INFO", "Aucun dossier data/payment_proofs.")


def main():
    if not os.path.exists(DB_PATH):
        print(f"Base introuvable : {os.path.abspath(DB_PATH)}")
        print("Lance ce script depuis le dossier qui contient le dossier 'data'.")
        sys.exit(1)
    uri = "file:" + os.path.abspath(DB_PATH).replace("\\", "/") + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    print(f"Controle (lecture seule) de : {os.path.abspath(DB_PATH)}")
    check("1. Etat general de la base", c_integrity, conn)
    check("2. Mots de passe par defaut", c_default_accounts, conn)
    check("3. Roles", c_roles, conn)
    check("4. Abonnements Pro expires", c_expired_pro, conn)
    check("5. Sessions", c_sessions, conn)
    check("6. Journal d'audit", c_audit, conn)
    check("7. Donnees orphelines", c_orphans, conn)
    check("8. Triggers", c_triggers, conn)
    check("9. Recus de paiement", c_proofs, conn)
    conn.close()
    print("\n=== RESUME ===")
    print(f"ALERTE : {RESULTS.count('ALERTE')} | OK : {RESULTS.count('OK')} | INFO : {RESULTS.count('INFO')}")
    print("Copie tout ce texte et envoie-le moi.")


if __name__ == "__main__":
    main()
