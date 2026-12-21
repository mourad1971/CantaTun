import time as _am_time
_FAILED_LOGINS = {}

def _check_rate_limit(ident):
    k = str(ident or "").strip().lower()
    rec = _FAILED_LOGINS.get(k)
    if rec and rec["count"] >= 5 and (_am_time.time() - rec["last"]) < 900:
        return False, int((900 - (_am_time.time() - rec["last"])) // 60) + 1
    return True, 0

def _record_login_failure(ident):
    k = str(ident or "").strip().lower()
    rec = _FAILED_LOGINS.get(k, {"count": 0, "last": 0})
    if (_am_time.time() - rec["last"]) > 900:
        rec = {"count": 0, "last": 0}
    rec["count"] += 1
    rec["last"] = _am_time.time()
    _FAILED_LOGINS[k] = rec
    try:
        conn = sqlite3.connect(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db"))
        conn.execute("INSERT INTO security_audit_log (timestamp, event_time, username, actor, action, details) VALUES (datetime('now','localtime'), datetime('now','localtime'), ?, 'AUTH_MANAGER', 'LOGIN_FAILURE', ?)", (k, f"Tentative echouee ({rec['count']}/5)"))
        pass
        conn.close()
    except Exception:
        pass

import os, hmac, hashlib, sqlite3
from datetime import datetime
import pandas as pd

def _hash_password(password: str, salt: bytes = None) -> str:
    if salt is None:
        salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 600000)
    return salt.hex() + ":" + dk.hex()

def verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, dk_hex = stored.split(":")
        check = _hash_password(password, bytes.fromhex(salt_hex)).split(":")[1]
        return hmac.compare_digest(check, dk_hex)
    except Exception:
        return False

def init_auth_db(db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")):
    import os, shutil
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    try:
        conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
        conn.execute('PRAGMA journal_mode=WAL;')
        conn.execute('PRAGMA busy_timeout=30000;')
        conn.execute("PRAGMA integrity_check").fetchone()
    except sqlite3.DatabaseError:
        try:
            conn.close()
        except Exception:
            pass
        if os.path.exists(db_path):
            shutil.move(db_path, db_path + ".corrupt")
        conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
        conn.execute('PRAGMA journal_mode=WAL;')
        conn.execute('PRAGMA busy_timeout=30000;')
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            full_name TEXT,
            role TEXT NOT NULL DEFAULT 'free',
            password_hash TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT,
            last_login TEXT
        )
    """)
    cur.execute("SELECT COUNT(*) FROM users")
    if cur.fetchone()[0] == 0:
        pass
    conn.close()

def authenticate_user(username: str, password: str, db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")):
    _ok_rl, _wait_m = _check_rate_limit(username)
    if not _ok_rl:
        return False, f'Compte temporairement verrouillé (5 échecs). Réessayez dans {_wait_m} min.', None
    import time
    init_auth_db(db_path)
    uname = (username or "").strip().lower()
    if not uname or not password:
        return None
    init_auth_db(db_path)
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA busy_timeout=30000;')
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS login_attempts (username TEXT PRIMARY KEY, fail_count INTEGER DEFAULT 0, locked_until REAL DEFAULT 0)")
    now_ts = time.time()
    att = cur.execute("SELECT fail_count, locked_until FROM login_attempts WHERE username = ?", (uname,)).fetchone()
    att_fails, att_lock = (int(att[0] or 0), float(att[1] or 0.0)) if att else (0, 0.0)
    if att_lock > now_ts:
        conn.close()
        return None

    _tel_q = "".join(c for c in uname if c.isdigit())
    if _tel_q.startswith("00216") and len(_tel_q) == 13: _tel_q = _tel_q[5:]
    elif _tel_q.startswith("216") and len(_tel_q) == 11: _tel_q = _tel_q[3:]
    _tel_sql = "REPLACE(REPLACE(REPLACE(REPLACE(COALESCE(phone, ''), ' ', ''), '+216', ''), '00216', ''), '-', '')"
    cur.execute("SELECT id, username, full_name, role, password_hash, is_active FROM users WHERE LOWER(username) = ? OR LOWER(COALESCE(email, '')) = ?", (uname, uname))
    row = cur.fetchone()
    if not row and len(_tel_q) >= 8:
        for _r in cur.execute("SELECT id, username, full_name, role, password_hash, is_active, COALESCE(phone, '') FROM users WHERE COALESCE(phone, '') <> ''"):
            _p_dig = "".join(c for c in str(_r[6]) if c.isdigit())
            if len(_p_dig) >= 8 and _p_dig[-8:] == _tel_q[-8:]:
                row = _r[:6]
                break
    if row:
        uid, u_name, f_name, u_role, p_hash, is_act = row
        if is_act == 1 and verify_password(password, p_hash):
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
            try:
                cur.execute("UPDATE users SET last_login = ? WHERE id = ?", (now_str, uid))
                cur.execute("DELETE FROM login_attempts WHERE username = ?", (uname,))
            except Exception:
                pass
            finally:
                conn.close()
            return {"id": uid, "username": u_name, "full_name": f_name, "role": u_role}

    new_fails = (att_fails if att_lock <= now_ts else 0) + 1
    lock_until = (now_ts + 900.0) if new_fails >= 5 else 0.0
    cur.execute("INSERT INTO login_attempts(username, fail_count, locked_until) VALUES (?, ?, ?) ON CONFLICT(username) DO UPDATE SET fail_count=excluded.fail_count, locked_until=excluded.locked_until", (uname, new_fails, lock_until))
    if lock_until > 0:
        try:
            cur.execute("INSERT INTO security_audit_log(timestamp, event_time, username, actor, action, details) VALUES (?, datetime('now','localtime'), ?, 'AUTH_MANAGER', ?, ?)", (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), uname, "BRUTEFORCE_LOCK", "Blocage 15 min apres 5 echecs"))
        except Exception:
            pass
    pass
    conn.close()
    return None

def list_users(db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")) -> pd.DataFrame:
    init_auth_db(db_path)
    ensure_kyc_columns(db_path)
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA busy_timeout=30000;')
    df = pd.read_sql_query("SELECT id, username AS Identifiant, COALESCE(target_profile, account_type) AS Profil_Cible, account_type AS Type, full_name AS Nom_Contact, email AS Email, phone AS Telephone, address AS Adresse, company_name AS Societe, tax_id AS Immatriculation_MF_RNE, hq_address AS Siege_Social, role AS Role, is_active AS Actif, subscription_end AS Expiration_Pro FROM users ORDER BY id", conn)
    conn.close()
    return df

def create_user(username: str, full_name: str, role: str, password: str, db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")):
    if not username.strip():
        return False, "Identifiant requis."
    ok_pw, msg_pw = validate_strong_password(password)
    if not ok_pw:
        return False, msg_pw
    try:
        conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
        conn.execute('PRAGMA journal_mode=WAL;')
        conn.execute('PRAGMA busy_timeout=30000;')
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        conn.execute("INSERT INTO users (username, full_name, role, password_hash, is_active, created_at) VALUES (?, ?, ?, ?, 1, ?)", (username.strip().lower(), full_name.strip(), role, _hash_password(password), now))
        pass
        conn.close()
        return True, f"Compte '{username}' ({role}) créé avec succès."
    except sqlite3.IntegrityError:
        return False, "Cet identifiant existe déjà."

def update_user_role_status(user_id: int, new_role: str, is_active: int, db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")):
    if new_role not in ("admin", "moderator", "pro", "free"):
        return False, "Role invalide."
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA busy_timeout=30000;')
    conn.execute("UPDATE users SET role = ?, is_active = ? WHERE id = ?", (new_role, is_active, user_id))
    pass
    conn.close()


def init_billing_db(db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")):
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA busy_timeout=30000;')
    cur = conn.cursor()
    try:
        cur.execute("ALTER TABLE users ADD COLUMN subscription_end TEXT")
    except Exception:
        pass
    cur.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            username TEXT NOT NULL,
            plan TEXT NOT NULL,
            amount_tnd REAL NOT NULL,
            method TEXT NOT NULL,
            reference TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL,
            validated_by TEXT
        )
    """)
    pass
    conn.close()

def submit_payment_request(user_id: int, username: str, plan: str, amount_tnd: float, method: str, reference: str, db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")):
    init_billing_db(db_path)
    if not reference.strip():
        return False, "Veuillez saisir la référence de votre transaction (D17, virement ou reçu)."
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA busy_timeout=30000;')
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    conn.execute(
        "INSERT INTO payments (user_id, username, plan, amount_tnd, method, reference, status, created_at) VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)",
        (user_id, username, plan, amount_tnd, method, reference.strip(), now)
    )
    pass
    conn.close()
    try:
        import company_accounting as _ca
        _ca.sync_actor_matricules(db_path)
        _c = sqlite3.connect(db_path, timeout=30.0)
        _u = _c.execute("SELECT full_name, tax_id, address, matricule_code, company_name FROM users WHERE id=?", (user_id,)).fetchone()
        _c.close()
        _cname = (_u[4] or _u[0] or username) if _u else username
        _tax = (_u[1] or "") if _u else ""
        _addr = (_u[2] or "") if _u else ""
        _ccode = (_u[3] or f"CLI-{user_id:04d}") if _u else f"CLI-{user_id:04d}"
        _ca.issue_billing_document("PRF", "B2B" if _tax else "B2C", _ccode, _cname, "ABONNEMENT", f"{plan} ({reference.strip()})", float(amount_tnd), "SYS-0000", _ccode, user_id, _tax, _addr, payment_method=method, db_path=db_path)
    except Exception:
        pass
    return True, "Votre demande de paiement a été enregistrée et une facture Proforma signée a été générée."

def list_payments(username: str = None, db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")) -> pd.DataFrame:
    init_billing_db(db_path)
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA busy_timeout=30000;')
    if username:
        df = pd.read_sql_query(
            "SELECT id, plan AS Offre, amount_tnd AS Montant_TND, method AS Mode, reference AS Reference, status AS Statut, created_at AS Date FROM payments WHERE LOWER(username) = ? ORDER BY id DESC",
            conn, params=(username.lower(),)
        )
    else:
        df = pd.read_sql_query(
            "SELECT id, username AS Utilisateur, plan AS Offre, amount_tnd AS Montant_TND, method AS Mode, reference AS Reference, status AS Statut, created_at AS Date, validated_by AS Valide_par FROM payments ORDER BY id DESC",
            conn
        )
    conn.close()
    return df

def ensure_pass_columns(db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")):
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA busy_timeout=30000;')
    cols = [r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
    if "pass_quota" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN pass_quota INTEGER DEFAULT -1")
    if "last_pass_amount" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN last_pass_amount REAL DEFAULT 0.0")
    pass
    conn.close()

def consume_pass_quota(user_id: int, db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")) -> tuple:
    ensure_pass_columns(db_path)
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA busy_timeout=30000;')
    row = conn.execute("SELECT role, subscription_end, pass_quota FROM users WHERE id=?", (int(user_id),)).fetchone()
    if not row:
        conn.close()
        return False, "Utilisateur introuvable."
    q = row[2] if row[2] is not None else -1
    if q == -1:
        conn.close()
        return True, "Illimité"
    if q <= 0:
        conn.execute("UPDATE users SET role='free', pass_quota=0 WHERE id=?", (int(user_id),))
        pass
        conn.close()
        return False, "Quota de simulations de votre Pass épuisé. Passez au palier supérieur ou à l'abonnement Pro !"
    conn.execute("UPDATE users SET pass_quota=? WHERE id=?", (q - 1, int(user_id)))
    pass
    conn.close()
    return True, f"{q - 1} simulation(s) restante(s) sur votre Pass"

def approve_payment(payment_id: int, validator_name: str, db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")):
    from datetime import timedelta
    init_billing_db(db_path)
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA busy_timeout=30000;')
    cur = conn.cursor()
    cur.execute("SELECT user_id, plan, status, reference, amount_tnd, method FROM payments WHERE id = ?", (payment_id,))
    row = cur.fetchone()
    if row and row[2] == "pending":
        uid, plan, _, ref, amt_tnd, pay_meth = row
        ref_str = str(ref or "")
        ensure_pass_columns(db_path)
        is_pass = "Pass " in plan
        p_quota = 10 if "Pass Flash" in plan else (35 if "Pass Semaine" in plan else (80 if "Pass Mois" in plan else -1))
        days = 2 if "Pass Flash" in plan else (7 if "Pass Semaine" in plan else (365 if "Annuel" in plan else (90 if ("Trimestriel" in plan or "Institutionnel" in plan) else 30)))
        base_dt = datetime.now()
        if "[RENOUVELLEMENT]" in ref_str or "[MIGRATION]" in ref_str:
            cur.execute("SELECT subscription_end FROM users WHERE id = ?", (uid,))
            u_row = cur.fetchone()
            if u_row and u_row[0]:
                try:
                    cur_exp = datetime.strptime(str(u_row[0])[:10], "%Y-%m-%d")
                    if cur_exp > base_dt:
                        base_dt = cur_exp
                except Exception:
                    pass
        exp_date = (base_dt + timedelta(days=days)).strftime("%Y-%m-%d")
        cur.execute("UPDATE payments SET status = 'approved', validated_by = ? WHERE id = ?", (validator_name, payment_id))
        if is_pass:
            cur.execute("UPDATE users SET role = 'pro', subscription_end = ?, pass_quota = ?, last_pass_amount = ? WHERE id = ?", (exp_date, p_quota, float(amt_tnd), uid))
        else:
            cur.execute("UPDATE users SET role = 'pro', subscription_end = ?, pass_quota = -1, last_pass_amount = 0.0 WHERE id = ?", (exp_date, uid))
        pass
        try:
            import company_accounting as _ca
            _ca.sync_actor_matricules(db_path)
            _u = conn.execute("SELECT username, full_name, tax_id, address, matricule_code, company_name FROM users WHERE id=?", (uid,)).fetchone()
            _cname = (_u[5] or _u[1] or _u[0]) if _u else f"User#{uid}"
            _tax, _addr = ((_u[2] or ""), (_u[3] or "")) if _u else ("", "")
            _ccode = (_u[4] or f"CLI-{uid:04d}") if _u else f"CLI-{uid:04d}"
            _seg = "B2C" if "Pass " in plan else ("B2B" if str(_tax).strip() else "B2C")
            if _seg == "B2C":
                _tck = _ca.issue_billing_document("TCK", "B2C", _ccode, _cname, "ABONNEMENT", f"{plan} ({ref})", float(amt_tnd or 0), validator_name, _ccode, uid, "", _addr, payment_method=str(pay_meth or ""), db_path=db_path)
                _ca.issue_billing_document("FAC", "B2C", _ccode, _cname, "ABONNEMENT_FACTURE_B2C", f"{plan} ({ref})", float(amt_tnd or 0), validator_name, _ccode, uid, "", _addr, payment_method="", linked_doc_code=_tck["doc_code"], db_path=db_path)
                _dispatch_ticket_email(uid, _tck["doc_code"], plan, float(amt_tnd or 0), _ca.render_signed_document_html(_tck["doc_code"], db_path), db_path)
            else:
                _bfac = _ca.issue_billing_document("FAC", "B2B", _ccode, _cname, "ABONNEMENT", f"{plan} ({ref})", float(amt_tnd or 0), validator_name, _ccode, uid, _tax, _addr, payment_method=str(pay_meth or ""), db_path=db_path)
                _dispatch_ticket_email(uid, _bfac["doc_code"], plan, float(amt_tnd or 0), _ca.render_signed_document_html(_bfac["doc_code"], db_path), db_path)
        except Exception:
            pass
    conn.close()

def _dispatch_ticket_email(user_id: int, doc_code: str, plan: str, amt_tnd: float, html_body: str, db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")):
    try:
        import os, smtplib, tomllib
        from email.message import EmailMessage
        cfg = {}
        if os.path.exists(".streamlit/secrets.toml"):
            with open(".streamlit/secrets.toml", "rb") as sf:
                cfg = tomllib.load(sf)
        host = os.environ.get("SMTP_HOST") or cfg.get("SMTP_HOST", "")
        port = int(os.environ.get("SMTP_PORT") or cfg.get("SMTP_PORT", 587))
        suser = os.environ.get("SMTP_USER") or cfg.get("SMTP_USER", "")
        spass = os.environ.get("SMTP_PASS") or cfg.get("SMTP_PASS", "")
        adm_mail = os.environ.get("ADMIN_SALES_EMAIL") or cfg.get("ADMIN_SALES_EMAIL", "")
        if not (host and suser and spass):
            return False
        c = sqlite3.connect(db_path, timeout=30.0)
        row = c.execute("SELECT email, username FROM users WHERE id=?", (int(user_id),)).fetchone()
        c.close()
        to_mail = (row[0] or "").strip() if row else ""
        if not to_mail and not adm_mail:
            return False
        msg = EmailMessage()
        msg["Subject"] = f"Votre justificatif officiel βTAQ.AI — {doc_code} ({amt_tnd:.3f} TND)"
        msg["From"] = suser
        msg["To"] = to_mail or adm_mail
        if to_mail and adm_mail and adm_mail != to_mail:
            msg["Bcc"] = adm_mail
        msg.set_content(f"Bonjour {row[1] if row else ''},\n\nVotre règlement pour {plan} ({amt_tnd:.3f} TND) est validé.\nVotre justificatif signé QR Code ({doc_code}) est joint à ce message.\n\nÉquipe βTAQ.AI")
        msg.add_attachment(html_body.encode("utf-8"), maintype="text", subtype="html", filename=f"{doc_code}_SIGNE_QR.html")
        with smtplib.SMTP(host, port, timeout=8) as srv:
            srv.starttls()
            srv.login(suser, spass)
            srv.send_message(msg)
        return True
    except Exception:
        return False

def reject_payment(payment_id: int, validator_name: str, db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")):
    init_billing_db(db_path)
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA busy_timeout=30000;')
    conn.execute("UPDATE payments SET status = 'rejected', validated_by = ? WHERE id = ?", (validator_name, payment_id))
    pass
    conn.close()


def get_user_subscription_info(user_id: int, db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")):
    init_billing_db(db_path)
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA busy_timeout=30000;')
    cur = conn.cursor()
    cur.execute("SELECT role, subscription_end FROM users WHERE id = ?", (user_id,))
    row = cur.fetchone()
    if row:
        r_role, r_exp = row
        if r_role == "pro" and r_exp:
            try:
                if datetime.strptime(r_exp, "%Y-%m-%d") < datetime.now():
                    cur.execute("UPDATE users SET role = 'free' WHERE id = ?", (user_id,))
                    pass
                    conn.close()
                    return "free", r_exp
            except Exception:
                pass
        conn.close()
        return r_role, r_exp
    conn.close()
    return "free", None


def get_payment_details(db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")) -> dict:
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA busy_timeout=30000;')
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS app_settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    defaults = {
        "beneficiary": "BVMT Analytics Pro",
        "flouci_number": "50448418", "d17_number": "+216 XX XXX XXX",
        "bank_name": "BIAT / Banque Tunisienne",
        "rib_number": "XX XXX XXXXXXXXXXXXXXX XX",
        "support_email": "contact@bvmt-analytics.tn",
        "fx_card_number": "XXXX XXXX XXXX XXXX (IBAN / Carte Devise)",
        "fx_card_network": "Carte Internationale EUR / USD (Visa / Mastercard)",
        "card_pay_provider": "Carte Bancaire CIB / e-Dinar / Visa / Mastercard",
        "card_pay_link": "Paiement par carte via Flouci / Konnect ou lien TPE"
    }
    for k, v in defaults.items():
        cur.execute("INSERT OR IGNORE INTO app_settings (key, value) VALUES (?, ?)", (k, v))
    pass
    rows = dict(cur.execute("SELECT key, value FROM app_settings").fetchall())
    conn.close()
    return rows

def update_payment_details(details: dict, db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")):
    get_payment_details(db_path)
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA busy_timeout=30000;')
    for k, v in details.items():
        conn.execute("UPDATE app_settings SET value = ? WHERE key = ?", (str(v).strip(), k))
    pass
    conn.close()


def ensure_kyc_columns(db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")):
    try:
        _c = sqlite3.connect(db_path, timeout=30.0); _c.execute("ALTER TABLE users ADD COLUMN target_profile TEXT DEFAULT 'Salari? / Investisseur'"); _c.commit(); _c.close()
    except Exception:
        pass
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA busy_timeout=30000;')
    cur = conn.cursor()
    cols = [
        ("account_type", "TEXT DEFAULT 'Particulier'"),
        ("email", "TEXT"),
        ("phone", "TEXT"),
        ("address", "TEXT"),
        ("company_name", "TEXT"),
        ("tax_id", "TEXT"),
        ("hq_address", "TEXT")
    ]
    for col_name, col_def in cols:
        try:
            cur.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}")
        except Exception:
            pass
    pass
    conn.close()

def register_client_profile(username: str, full_name: str, password: str, account_type: str, email: str, phone: str, address: str, company_name: str = "", tax_id: str = "", hq_address: str = "", target_profile: str = "Salari? / Investisseur", db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")):
    init_auth_db(db_path)
    ensure_kyc_columns(db_path)
    if not username.strip():
        return False, "Identifiant requis."
    ok_pw, msg_pw = validate_strong_password(password)
    if not ok_pw:
        return False, msg_pw
    if not email.strip() or not phone.strip() or not address.strip():
        return False, "Veuillez renseigner votre email, numéro de téléphone et adresse."
    if account_type == "Société" and (not company_name.strip() or not tax_id.strip() or not hq_address.strip()):
        return False, "Pour une société, veuillez renseigner la raison sociale, l'immatriculation (MF / RNE) et l'adresse du siège social."
    try:
        conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
        conn.execute('PRAGMA journal_mode=WAL;')
        conn.execute('PRAGMA busy_timeout=30000;')
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        conn.execute(
            """INSERT INTO users (username, full_name, role, password_hash, is_active, created_at, account_type, email, phone, address, company_name, tax_id, hq_address, target_profile)
               VALUES (?, ?, 'free', ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (username.strip().lower(), full_name.strip(), _hash_password(password), now, account_type, email.strip(), phone.strip(), address.strip(), company_name.strip(), tax_id.strip(), hq_address.strip(), target_profile.strip())
        )
        pass
        conn.close()
        return True, "Compte créé avec succès !"
    except sqlite3.IntegrityError as ie:
        err_l = str(ie).lower()
        if "email" in err_l:
            return False, "Cette adresse e-mail est deja associee a un compte."
        if "username" in err_l:
            return False, "Cet identifiant est deja utilise."
        if "phone" in err_l:
            return False, "Ce numero de telephone est deja utilise."
        return False, f"Conflit d'enregistrement en base ({ie})."
    except Exception as e:
        return False, str(e)


def validate_strong_password(password: str) -> tuple:
    if len(password) < 10:
        return False, "Sécurité : le mot de passe doit contenir au moins 10 caractères."
    if not any(c.isupper() for c in password):
        return False, "Sécurité : le mot de passe doit contenir au moins une lettre majuscule (A-Z)."
    if not any(c.islower() for c in password):
        return False, "Sécurité : le mot de passe doit contenir au moins une lettre minuscule (a-z)."
    if not any(c.isdigit() for c in password):
        return False, "Sécurité : le mot de passe doit contenir au moins un chiffre (0-9)."
    if not any(not c.isalnum() for c in password):
        return False, "Sécurité : le mot de passe doit contenir au moins un caractère spécial (@, #, $, !, %, *, ?, &...)."
    return True, "OK"



def change_user_password(user_id: int, new_password: str, db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")) -> tuple:
    ok, msg = validate_strong_password(new_password)
    if not ok:
        return False, msg
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA busy_timeout=30000;')
    try:
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (_hash_password(new_password), int(user_id)))
        pass
        return True, "Mot de passe mis à jour avec succès."
    finally:
        conn.close()


def delete_user_account(user_id: int, db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")) -> tuple:
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA busy_timeout=30000;')
    try:
        row = conn.execute("SELECT username FROM users WHERE id = ?", (int(user_id),)).fetchone()
        if not row:
            return False, "Compte introuvable."
        if str(row[0]).lower() == "admin":
            return False, "Le compte admin principal est protégé et ne peut pas être supprimé."
        conn.execute("DELETE FROM users WHERE id = ?", (int(user_id),))
        pass
        return True, f"Compte '{row}' supprimé définitivement."
    except sqlite3.IntegrityError:
        return False, "Action bloquée : le compte Administrateur principal est protégé par la base de données."
    finally:
        conn.close()




def get_client_profile(user_id: int, db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")) -> dict:
    ensure_kyc_columns(db_path)
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA busy_timeout=30000;')
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (int(user_id),)).fetchone()
        if not row: return {}
        d = dict(row)
        se = str(d.get("subscription_end") or "").strip()
        if str(d.get("role") or "") == "pro" and se and se < datetime.now().strftime("%Y-%m-%d"):
            conn.execute("UPDATE users SET role = 'free' WHERE id = ?", (int(user_id),))
            d["role"] = "free"
        return d
    finally:
        conn.close()


def update_client_profile(
    user_id: int, full_name: str, account_type: str, email: str, phone: str,
    address: str, company_name: str = "", tax_id: str = "", hq_address: str = "",
    target_profile: str = "", db_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")
) -> tuple:
    ensure_kyc_columns(db_path)
    if not full_name.strip() or not email.strip() or not phone.strip() or not address.strip():
        return False, "Veuillez renseigner le nom, l'email, le téléphone et l'adresse."
    if account_type == "Société" and (not company_name.strip() or not tax_id.strip() or not hq_address.strip()):
        return False, "Pour une société, veuillez renseigner la raison sociale, le MF / RNE et le siège social."
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA busy_timeout=30000;')
    try:
        conn.execute(
            """UPDATE users SET full_name=?, account_type=?, email=?, phone=?, address=?,
               company_name=?, tax_id=?, hq_address=?, target_profile=? WHERE id=?""",
            (full_name.strip(), account_type, email.strip().lower(), phone.strip(), address.strip(),
             company_name.strip(), tax_id.strip().upper(), hq_address.strip(), target_profile, int(user_id))
        )
        pass
        return True, "Vos informations de profil ont été mises à jour."
    except sqlite3.IntegrityError as ie:
        el = str(ie).lower()
        if "email" in el:
            return False, "Cette adresse e-mail est déjà utilisée par un autre compte."
        if "phone" in el:
            return False, "Ce numéro de téléphone est déjà utilisé par un autre compte."
        return False, f"Conflit de données ({ie})."
    finally:
        conn.close()
