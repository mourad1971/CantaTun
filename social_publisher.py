import os, sys, time, hmac, uuid, base64, hashlib, sqlite3, urllib.parse, requests
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")
ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")

def load_env(path=ENV_PATH):
    if not os.path.exists(path): return
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = [x.strip().strip('"').strip("'") for x in line.split("=", 1)]
            if k and v and k not in os.environ: os.environ[k] = v

def init_log_table(db_path=DB_PATH):
    con = sqlite3.connect(db_path)
    con.execute("CREATE TABLE IF NOT EXISTS social_posts_log (id INTEGER PRIMARY KEY AUTOINCREMENT, session_date TEXT, platform TEXT, status TEXT, post_id TEXT, content TEXT, created_at TEXT)")
    con.commit(); con.close()

def build_bvmt_recap(db_path=DB_PATH):
    con = sqlite3.connect(db_path)
    dates = [r[0] for r in con.execute("SELECT DISTINCT date FROM prices ORDER BY date DESC LIMIT 2")]
    if len(dates) < 2: con.close(); raise RuntimeError("Moins de 2 seances dans data/bvmt.db")
    d_last, d_prev = dates[0], dates[1]
    sync_row = con.execute("SELECT * FROM sync_logs WHERE status='SUCCESS' ORDER BY rowid DESC LIMIT 1").fetchone()
    tun_str = f"{sync_row[5]} pts ({sync_row[6]})" if (sync_row and len(sync_row) > 6 and sync_row[5]) else ""
    q = "SELECT p1.ticker, COALESCE(c.name, p1.ticker), p1.close, p0.close, ((p1.close-p0.close)/p0.close)*100.0 AS pct FROM prices p1 JOIN prices p0 ON p1.ticker=p0.ticker AND p0.date=? LEFT JOIN companies c ON p1.ticker=c.ticker WHERE p1.date=? AND p0.close>0 AND p1.close>0 ORDER BY pct DESC"
    rows = con.execute(q, (d_prev, d_last)).fetchall(); con.close()
    gainers = [r for r in rows if r[4] > 0][:3]
    losers = [r for r in reversed(rows) if r[4] < 0][:3]
    tun_txt = f"TUNINDEX : {tun_str}\n\n" if tun_str else ""
    g_txt = "\n".join([f"+ {r[0]} : {r[2]:.2f} TND ({r[4]:+.2f}%)" for r in gainers]) or "- Aucune hausse"
    l_txt = "\n".join([f"- {r[0]} : {r[2]:.2f} TND ({r[4]:+.2f}%)" for r in losers]) or "- Aucune baisse"
    long_text = f"Cloture BVMT - Seance du {d_last}\n\n{tun_txt}Top Hausses :\n{g_txt}\n\nTop Baisses :\n{l_txt}\n\nAnalyse complete & simulateur CEA : https://btaq.tn #BVMT #Tunindex #bTAQ"
    tg = f"{gainers[0][0]} {gainers[0][4]:+.2f}%" if gainers else ""
    tl = f"{losers[0][0]} {losers[0][4]:+.2f}%" if losers else ""
    t_short = f"TUNINDEX {tun_str} | " if tun_str else ""
    short_text = f"BVMT ({d_last}) : {t_short}Top hausse {tg} | Top baisse {tl}. Analyse sur https://btaq.tn #BVMT #Tunindex"[:280]
    return {"session_date": d_last, "sync_ok": bool(sync_row), "long_text": long_text, "short_text": short_text}
def post_linkedin(text):
    token, author = os.getenv("LINKEDIN_ACCESS_TOKEN", ""), os.getenv("LINKEDIN_AUTHOR_URN", "")
    if not token or not author: return False, "Cles LinkedIn manquantes dans .env"
    headers = {"Authorization": f"Bearer {token}", "X-Restli-Protocol-Version": "2.0.0", "Content-Type": "application/json"}
    payload = {"author": author, "lifecycleState": "PUBLISHED", "specificContent": {"com.linkedin.ugc.ShareContent": {"shareCommentary": {"text": text}, "shareMediaCategory": "NONE"}}, "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"}}
    r = requests.post("https://" + "https://api.linkedin.com/v2/ugcPosts", headers=headers, json=payload, timeout=20)
    return (True, r.headers.get("x-restli-id", "OK")) if r.status_code in (200, 201) else (False, f"HTTP {r.status_code}: {r.text[:180]}")

def post_facebook(text, link="https://btaq.tn"):
    pid, token = os.getenv("FACEBOOK_PAGE_ID", ""), os.getenv("FACEBOOK_PAGE_TOKEN", "")
    if not pid or not token: return False, "Cles Facebook manquantes dans .env"
    r = requests.post(f"https://graph.facebook.com/v21.0/{pid}/feed", data={"message": text, "link": link, "access_token": token}, timeout=20)
    return (True, r.json().get("id", "OK")) if r.status_code == 200 else (False, f"HTTP {r.status_code}: {r.text[:180]}")

def post_x(text):
    ck, cs, tk, ts = os.getenv("X_API_KEY",""), os.getenv("X_API_SECRET",""), os.getenv("X_ACCESS_TOKEN",""), os.getenv("X_ACCESS_SECRET","")
    if not all([ck, cs, tk, ts]): return False, "Cles X manquantes dans .env"
    url = "https://" + "https://api.x.com/2/tweets"
    p = {"oauth_consumer_key": ck, "oauth_nonce": uuid.uuid4().hex, "oauth_signature_method": "HMAC-SHA1", "oauth_timestamp": str(int(time.time())), "oauth_token": tk, "oauth_version": "1.0"}
    enc = "&".join(f"{urllib.parse.quote(k,safe='')}={urllib.parse.quote(v,safe='')}" for k, v in sorted(p.items()))
    base = f"POST&{urllib.parse.quote(url,safe='')}&{urllib.parse.quote(enc,safe='')}"
    key = f"{urllib.parse.quote(cs,safe='')}&{urllib.parse.quote(ts,safe='')}"
    p["oauth_signature"] = base64.b64encode(hmac.new(key.encode(), base.encode(), hashlib.sha1).digest()).decode()
    auth = "OAuth " + ", ".join(f'{urllib.parse.quote(k,safe="")}="{urllib.parse.quote(v,safe="")}"' for k, v in sorted(p.items()))
    r = requests.post(url, headers={"Authorization": auth, "Content-Type": "application/json"}, json={"text": text[:280]}, timeout=20)
    return (True, r.json().get("data",{}).get("id","OK")) if r.status_code in (200, 201) else (False, f"HTTP {r.status_code}: {r.text[:180]}")

def publish_all(platforms=None, custom_long=None, custom_short=None, force=False):
    load_env(); init_log_table(); recap = build_bvmt_recap(); d = recap["session_date"]
    if not recap["sync_ok"] and not force: return {"all": (False, "Sync BVMT non validee")}
    l_txt = custom_long if custom_long is not None else recap["long_text"]
    s_txt = custom_short if custom_short is not None else recap["short_text"]
    res, con = {}, sqlite3.connect(DB_PATH)
    for plat in (platforms or ["linkedin", "facebook", "x"]):
        if not force and con.execute("SELECT 1 FROM social_posts_log WHERE platform=? AND session_date=? AND status='SUCCESS'", (plat, d)).fetchone():
            res[plat] = (False, f"Deja publie pour {d}"); continue
        ok, info = post_linkedin(l_txt) if plat=="linkedin" else (post_facebook(l_txt) if plat=="facebook" else post_x(s_txt))
        txt = s_txt if plat=="x" else l_txt
        con.execute("INSERT INTO social_posts_log (session_date,platform,status,post_id,content,created_at) VALUES (?,?,?,?,?,?)", (d, plat, "SUCCESS" if ok else "ERROR", info, txt, datetime.now().isoformat(timespec="seconds")))
        con.commit(); res[plat] = (ok, info)
    con.close(); return res

if __name__ == "__main__":
    load_env(); r = build_bvmt_recap()
    if "--dry-run" in sys.argv:
        print("=== LINKEDIN / FACEBOOK ===\n" + r["long_text"] + "\n\n=== X ===\n" + r["short_text"])
    else:
        for k, (ok, m) in publish_all(force="--force" in sys.argv).items(): print(f"[{k.upper()}] {'OK' if ok else 'ERR'} -> {m}")
