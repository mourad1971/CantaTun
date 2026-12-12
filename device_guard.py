# -*- coding: utf-8 -*-
"""Presence temps reel & protection anti-partage multi-IP / appareils autorises."""
import hashlib, sqlite3, time
from datetime import datetime

MAX_DEVICES = 3
MULTI_IP_THRESHOLD = 3

def init_guard_tables(db_path: str = "data/bvmt.db") -> None:
    with sqlite3.connect(db_path, timeout=5) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS active_presence (
            session_id TEXT PRIMARY KEY, username TEXT, user_role TEXT, ip_address TEXT,
            device_fp TEXT, page TEXT, last_seen_ts REAL, last_seen_str TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS user_devices (
            id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL, device_fp TEXT NOT NULL,
            device_label TEXT NOT NULL, ip_address TEXT, created_at TEXT, last_seen TEXT,
            UNIQUE(username, device_fp))""")
        c.execute("""CREATE TABLE IF NOT EXISTS account_security_flags (
            username TEXT PRIMARY KEY, multi_ip_flagged INTEGER DEFAULT 0, distinct_ips_24h INTEGER DEFAULT 0,
            flagged_at TEXT, reason TEXT)""")

def compute_device_fp(ua: str, dev_seed: str = "") -> str:
    raw = f"{(ua or '').strip()}|{(dev_seed or '').strip()}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:24]

def update_presence_and_check_multi_ip(sid: str, username: str, role: str, ip: str, device_fp: str, page: str, db_path: str = "data/bvmt.db") -> dict:
    init_guard_tables(db_path)
    now_ts = time.time()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    uname = (username or "anonyme").strip().lower()
    with sqlite3.connect(db_path, timeout=5) as c:
        c.execute("INSERT OR REPLACE INTO active_presence VALUES (?,?,?,?,?,?,?,?)",
                  (sid, uname, role, ip, device_fp, page, now_ts, now_str))
        c.execute("DELETE FROM active_presence WHERE last_seen_ts < ?", (now_ts - 86400,))
        if uname and uname != "anonyme":
            c.execute("UPDATE user_devices SET last_seen=?, ip_address=? WHERE LOWER(username)=? AND device_fp=?",
                      (now_str, ip, uname, device_fp))
            rows = c.execute("SELECT DISTINCT ip_address FROM visitor_logs WHERE LOWER(username)=? AND ts >= datetime('now','-24 hours') AND ip_address NOT IN ('','127.0.0.1','localhost')", (uname,)).fetchall()
            ips = {r[0] for r in rows if r[0]}
            if ip and ip not in ("127.0.0.1", "localhost"):
                ips.add(ip)
            flagged = 1 if len(ips) >= MULTI_IP_THRESHOLD else 0
            if flagged:
                c.execute("INSERT OR REPLACE INTO account_security_flags VALUES (?,1,?,?,?)",
                          (uname, len(ips), now_str, f"{len(ips)} adresses IP distinctes en 24h"))
            row_f = c.execute("SELECT multi_ip_flagged, distinct_ips_24h FROM account_security_flags WHERE LOWER(username)=?", (uname,)).fetchone()
            return {"flagged": bool(row_f and row_f[0]), "ips_24h": max(len(ips), int(row_f[1]) if row_f else 0)}
    return {"flagged": False, "ips_24h": 0}
def get_online_users(window_sec: int = 300, db_path: str = "data/bvmt.db") -> list:
    init_guard_tables(db_path)
    cutoff = time.time() - window_sec
    with sqlite3.connect(db_path, timeout=5) as c:
        return c.execute("SELECT session_id, username, user_role, ip_address, page, last_seen_str FROM active_presence WHERE last_seen_ts >= ? ORDER BY last_seen_ts DESC", (cutoff,)).fetchall()

def enforce_device_registration_ui(username: str, device_fp: str, ip: str, db_path: str = "data/bvmt.db") -> bool:
    import streamlit as st
    init_guard_tables(db_path)
    uname = (username or "").strip().lower()
    if not uname or uname == "anonyme":
        return True
    with sqlite3.connect(db_path, timeout=5) as c:
        flg = c.execute("SELECT multi_ip_flagged, distinct_ips_24h FROM account_security_flags WHERE LOWER(username)=?", (uname,)).fetchone()
        if not flg or not flg[0]:
            return True
        devs = c.execute("SELECT id, device_fp, device_label, ip_address, last_seen FROM user_devices WHERE LOWER(username)=? ORDER BY id", (uname,)).fetchall()
    if any(d[1] == device_fp for d in devs):
        return True
    st.error(f"Protection anti-partage activée ({flg[1]} adresses IP détectées sur ce compte). Vous devez enregistrer cet appareil pour continuer ({len(devs)}/{MAX_DEVICES} appareils enregistrés).")
    if len(devs) < MAX_DEVICES:
        lbl = st.text_input("Nom de cet appareil (ex: PC Maison, Smartphone)", value="Mon Appareil", key="dg_dev_lbl")
        if st.button("Enregistrer cet appareil autorisé", type="primary", key="dg_reg_btn"):
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with sqlite3.connect(db_path, timeout=5) as c:
                c.execute("INSERT OR IGNORE INTO user_devices (username, device_fp, device_label, ip_address, created_at, last_seen) VALUES (?,?,?,?,?,?)",
                          (uname, device_fp, (lbl or "Appareil").strip()[:40], ip, now_str, now_str))
            st.rerun()
    else:
        st.warning("Quota maximum de 3 appareils atteint. Supprimez un ancien appareil ci-dessous pour autoriser celui-ci :")
        for did, _, dlbl, dip, dlast in devs:
            if st.button(f"Retirer : {dlbl} ({dip} - {dlast})", key=f"dg_del_{did}"):
                with sqlite3.connect(db_path, timeout=5) as c:
                    c.execute("DELETE FROM user_devices WHERE id=? AND LOWER(username)=?", (did, uname))
                st.rerun()
    return False