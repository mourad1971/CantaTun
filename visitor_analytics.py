import sqlite3, uuid, re
from datetime import datetime, timezone, timedelta
import pandas as pd
import plotly.express as px
import streamlit as st

DB_PATH = "data/bvmt.db"
TUNIS_TZ = timezone(timedelta(hours=1))

def _tunis_now():
    return datetime.now(TUNIS_TZ)

def _init_table():
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.execute("""CREATE TABLE IF NOT EXISTS visitor_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, day TEXT, session_id TEXT,
        ip_address TEXT, country TEXT, country_code TEXT, region TEXT, city TEXT,
        page TEXT, user_role TEXT, username TEXT, user_agent TEXT, browser_os TEXT,
        referrer TEXT, cookie_consent TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS cookie_consents (
        id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, session_id TEXT,
        ip_address TEXT, username TEXT, choice TEXT, user_agent TEXT)""")
    existing = {r[1] for r in conn.execute("PRAGMA table_info(visitor_logs)")}
    for col in ("ip_address", "username", "user_agent", "browser_os", "referrer", "cookie_consent"):
        if col not in existing:
            conn.execute(f"ALTER TABLE visitor_logs ADD COLUMN {col} TEXT DEFAULT ''")
    conn.commit()
    conn.close()

def _get_client_ip() -> str:
    try:
        ip_ctx = getattr(st.context, "ip_address", None)
        if ip_ctx and str(ip_ctx).strip() not in ("", "None"):
            return str(ip_ctx).strip()
        hdrs = st.context.headers or {}
        for h in ("CF-Connecting-IP", "True-Client-IP", "X-Forwarded-For", "X-Real-Ip", "x-forwarded-for", "x-real-ip"):
            val = hdrs.get(h)
            if val:
                return str(val).split(",")[0].strip()
    except Exception:
        pass
    return "127.0.0.1 (Local)"
def _parse_ua(ua: str) -> str:
    u = (ua or "").lower()
    os_n = "Windows" if "windows" in u else ("Android" if "android" in u else ("iOS" if ("iphone" in u or "ipad" in u) else ("macOS" if "mac os" in u else ("Linux" if "linux" in u else "Autre OS"))))
    br_n = "Edge" if "edg/" in u else ("Chrome" if "chrome/" in u else ("Firefox" if "firefox/" in u else ("Safari" if "safari/" in u else "Navigateur")))
    dev = "Mobile" if any(k in u for k in ("mobile", "android", "iphone")) else "Desktop"
    return f"{br_n} / {os_n} ({dev})"

@st.cache_data(ttl=86400, show_spinner=False)
def _geolocate_ip(ip: str) -> dict:
    clean_ip = (ip or "").split(" ")[0].strip()
    if not clean_ip or clean_ip.startswith(("127.", "10.", "192.168.", "::1")):
        return {"country": "Tunisie (Local)", "country_code": "TN", "region": "Tunis", "city": "Tunis"}
    try:
        import requests
        r = requests.get(f"https://ipwho.is{clean_ip}", timeout=3)
        if r.status_code == 200 and r.json().get("success"):
            d = r.json()
            return {"country": d.get("country") or "Inconnu", "country_code": d.get("country_code") or "", "region": d.get("region") or "Non specifiee", "city": d.get("city") or "Non specifiee"}
    except Exception:
        pass
    return {"country": "Inconnu", "country_code": "", "region": "Non specifiee", "city": "Non specifiee"}

def get_cookie_choice() -> str:
    if "btaq_cookie_choice" in st.session_state:
        return st.session_state["btaq_cookie_choice"]
    try:
        ck = st.context.cookies or {}
        if ck.get("btaq_commercial_cookie") in ("accepted", "essential_only"):
            st.session_state["btaq_cookie_choice"] = ck["btaq_commercial_cookie"]
            return ck["btaq_commercial_cookie"]
    except Exception:
        pass
    return "pending"
def _save_cookie_choice(choice: str):
    _init_table()
    st.session_state["btaq_cookie_choice"] = choice
    ip = _get_client_ip()
    ua = (st.context.headers or {}).get("User-Agent", "") if hasattr(st, "context") else ""
    sid = st.session_state.get("visitor_sid", uuid.uuid4().hex[:16])
    uname = (st.session_state.get("auth_user") or {}).get("username", "anonyme")
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.execute("INSERT INTO cookie_consents (ts, session_id, ip_address, username, choice, user_agent) VALUES (?, ?, ?, ?, ?, ?)", (_tunis_now().strftime("%Y-%m-%d %H:%M:%S"), sid, ip, uname, choice, ua))
    conn.commit(); conn.close()
    st.components.v1.html(f"<script>try{{window.parent.document.cookie='btaq_commercial_cookie={choice}; path=/; max-age=15552000; SameSite=Lax';}}catch(e){{}}</script>", height=0)

def render_cookie_banner():
    if get_cookie_choice() != "pending":
        return
    with st.container(border=True):
        c_txt, c_ok, c_min = st.columns([5.8, 2.1, 2.1])
        c_txt.markdown("🍪 **Cookies & Traçabilité Réglementaire (βTAQ.AI — Loi n° 2004-63 / INPDP)** — Journaux techniques obligatoires (IP, navigateur, sécurité) + cookie facultatif **à titre indicatif et commercial** (6 mois).")
        if c_ok.button("✅ Accepter (Commercial)", key="ck_accept_btn", use_container_width=True):
            _save_cookie_choice("accepted"); st.rerun()
        if c_min.button("🔒 Essentiels uniquement", key="ck_ess_btn", use_container_width=True):
            _save_cookie_choice("essential_only"); st.rerun()
        with st.expander("📋 Détail des traceurs et cookies utilisés", expanded=False):
            st.markdown("""| Catégorie | Nom / Traceur | Finalité exacte | Base légale & Durée |

| :--- | :--- | :--- | :--- |
| **1. Sécurité & Audit (Obligatoire)** | isitor_logs (IP, User-Agent, horodatage) | Prévention de la fraude, traçabilité réglementaire CMF/INPDP | Obligation légale — Conservation d'audit |
| **2. Session Essentielle (Obligatoire)** | sid / st.session_state | Maintien sécurisé de la connexion et des paramètres de portefeuille | Strictement nécessaire — Fin de session / 30 min |
| **3. Analytique & Commercial (Facultatif)** | taq_commercial_cookie | Mesure d'audience des rubriques BVMT/OPCVM et offres commerciales adaptées | Consentement explicite — 6 mois (révocable) |""")
def track_visit(page_name: str = "Accueil", user_role: str = "visiteur"):
    try:
        _init_table()
        if "visitor_sid" not in st.session_state:
            st.session_state["visitor_sid"] = uuid.uuid4().hex[:16]
        sid = st.session_state["visitor_sid"]
        if st.session_state.get("_last_tracked_page") == page_name:
            return
        st.session_state["_last_tracked_page"] = page_name
        ip = _get_client_ip()
        geo = _geolocate_ip(ip)
        hdrs = (st.context.headers or {}) if hasattr(st, "context") else {}
        ua = str(hdrs.get("User-Agent") or hdrs.get("user-agent") or "")
        ref = str(hdrs.get("Referer") or hdrs.get("referer") or "Direct")
        uname = (st.session_state.get("auth_user") or {}).get("username") or "anonyme"
        now = _tunis_now()
        conn = sqlite3.connect(DB_PATH, timeout=5)
        conn.execute("INSERT INTO visitor_logs (ts, day, session_id, ip_address, country, country_code, region, city, page, user_role, username, user_agent, browser_os, referrer, cookie_consent) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (now.strftime("%Y-%m-%d %H:%M:%S"), now.strftime("%Y-%m-%d"), sid, ip, geo["country"], geo["country_code"], geo["region"], geo["city"], page_name, user_role, uname, ua, _parse_ua(ua), ref, get_cookie_choice()))
        conn.commit(); conn.close()
    except Exception:
        pass
def render_audience_dashboard():
    _init_table()
    st.markdown("<div style='background:linear-gradient(135deg,#F8FAFC,#E2E8F0);border:1px solid #CBD5E1;border-left:5px solid #1E40AF;padding:1.2rem 1.5rem;border-radius:12px;color:#0F172A;margin-bottom:1rem;'><h3 style='margin:0;color:#fff;'>🛡️ Suivi Réglementaire & Audience des Internautes</h3><div style='opacity:0.9;font-size:0.88rem;'>Traçabilité IP exacte, empreinte navigateur/OS, consentements cookies (INPDP) & géolocalisation</div></div>", unsafe_allow_html=True)
    conn = sqlite3.connect(DB_PATH, timeout=5)
    df = pd.read_sql_query("SELECT * FROM visitor_logs ORDER BY id DESC LIMIT 2000", conn)
    conn.close()
    if df.empty:
        st.info("Aucune visite enregistrée pour le moment.")
        return
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Visiteurs Uniques", df["session_id"].nunique())
    k2.metric("Adresses IP Distinctes", df[df["ip_address"] != ""]["ip_address"].nunique())
    k3.metric("Pages Consultées", len(df))
    acc = int((df["cookie_consent"] == "accepted").sum())
    k4.metric("Cookies Commerciaux Acceptés", f"{acc} ({round(acc*100/max(len(df),1))}%)")
    c1, c2 = st.columns(2)
    by_c = df.groupby("country", as_index=False)["session_id"].nunique().rename(columns={"country": "Pays", "session_id": "Visiteurs"})
    c1.plotly_chart(px.choropleth(by_c, locations="Pays", locationmode="country names", color="Visiteurs", title="Carte Mondiale"), use_container_width=True)
    by_p = df.groupby("page", as_index=False)["id"].count().rename(columns={"page": "Page", "id": "Vues"}).sort_values("Vues", ascending=False)
    c2.plotly_chart(px.bar(by_p.head(10), x="Page", y="Vues", title="Pages les Plus Consultées"), use_container_width=True)
    st.markdown("### 📋 Journal Réglementaire Complet (IP, Navigateur, Compte, Cookie)")
    cols_show = [c for c in ["ts", "ip_address", "country", "city", "username", "user_role", "browser_os", "page", "cookie_consent", "referrer"] if c in df.columns]
    st.download_button("⬇️ Exporter le Journal d'Audit Légal (CSV)", df[cols_show].to_csv(index=False).encode("utf-8-sig"), "btaq_audit_internautes.csv", "text/csv", key="dl_audit_ip")
    st.dataframe(df[cols_show], use_container_width=True, hide_index=True)
    st.markdown("### 🍪 Preuves Horodatées de Consentement Cookies (INPDP / Loi n° 2004-63)")
    conn2 = sqlite3.connect(DB_PATH, timeout=5)
    df_ck = pd.read_sql_query("SELECT ts AS Horodatage, ip_address AS Adresse_IP, username AS Utilisateur, choice AS Choix_Cookie, user_agent AS Navigateur_Brut FROM cookie_consents ORDER BY id DESC LIMIT 500", conn2)
    conn2.close()
    if df_ck.empty:
        st.info("Aucun consentement cookie enregistré pour le moment.")
    else:
        st.dataframe(df_ck, use_container_width=True, hide_index=True)
