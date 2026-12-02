import os, sqlite3, uuid, requests
from datetime import datetime
import pandas as pd
import plotly.express as px
import streamlit as st

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")

def _init_table():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS visitor_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            day TEXT NOT NULL,
            session_id TEXT NOT NULL,
            country TEXT,
            country_code TEXT,
            region TEXT,
            city TEXT,
            page TEXT,
            user_role TEXT
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_vlogs_day ON visitor_logs(day);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_vlogs_sid ON visitor_logs(session_id);")
    conn.commit()
    conn.close()

@st.cache_data(ttl=86400, show_spinner=False)
def _geolocate_ip(ip: str) -> dict:
    if not ip or ip in ("127.0.0.1", "::1", "localhost") or ip.startswith(("10.", "192.168.", "172.")):
        return {"country": "Tunisie (Local)", "country_code": "TUN", "region": "Tunis", "city": "Tunis"}
    try:
        r = requests.get(f"https://ipwho.is{ip}", timeout=3)
        if r.status_code == 200:
            d = r.json()
            if d.get("success"):
                return {
                    "country": d.get("country") or "Inconnu",
                    "country_code": d.get("country_code") or "",
                    "region": d.get("region") or "Non specifiee",
                    "city": d.get("city") or "Non specifiee",
                }
    except Exception:
        pass
    return {"country": "Inconnu", "country_code": "", "region": "Non specifiee", "city": "Non specifiee"}

def _get_client_ip() -> str:
    try:
        hdrs = st.context.headers
        xff = hdrs.get("X-Forwarded-For") or hdrs.get("x-forwarded-for") or ""
        if xff:
            return xff.split(",")[0].strip()
        xri = hdrs.get("X-Real-Ip") or hdrs.get("x-real-ip") or ""
        if xri:
            return xri.strip()
    except Exception:
        pass
    return ""

def track_visit(page_name: str = "Accueil", user_role: str = "visiteur"):
    try:
        _init_table()
        if "visitor_sid" not in st.session_state:
            st.session_state["visitor_sid"] = uuid.uuid4().hex[:16]
        sid = st.session_state["visitor_sid"]
        last_tracked = st.session_state.get("_last_tracked_page")
        if last_tracked == page_name:
            return
        st.session_state["_last_tracked_page"] = page_name
        geo = _geolocate_ip(_get_client_ip())
        now = datetime.now()
        conn = sqlite3.connect(DB_PATH, timeout=5)
        conn.execute(
            "INSERT INTO visitor_logs (ts, day, session_id, country, country_code, region, city, page, user_role) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (now.strftime("%Y-%m-%d %H:%M:%S"), now.strftime("%Y-%m-%d"), sid, geo["country"], geo["country_code"], geo["region"], geo["city"], page_name, user_role),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass

def render_audience_dashboard():
    _init_table()
    st.markdown("""<div style="background:linear-gradient(135deg,#0f294a,#1a4b84);padding:1.4rem 1.6rem;border-radius:12px;color:white;margin-top:0.5rem;margin-bottom:1rem;">
    <div style="font-size:24px;font-weight:800;color:#ffffff !important;-webkit-text-fill-color:#ffffff !important;margin:0 0 6px 0;">🌍 Audience & Régions des Internautes</div>
    <div style="opacity:0.92;font-size:0.9rem;color:#ffffff !important;">Suivi en direct des visiteurs uniques, pages consultées et répartition géographique (Pays, Régions / Gouvernorats et Villes).</div></div>""", unsafe_allow_html=True)

    conn = sqlite3.connect(DB_PATH, timeout=5)
    df = pd.read_sql_query("SELECT * FROM visitor_logs ORDER BY id DESC", conn)
    conn.close()

    if df.empty:
        st.info("Aucune visite enregistrée pour le moment.")
        return

    today_str = datetime.now().strftime("%Y-%m-%d")
    df_today = df[df["day"] == today_str]

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("👥 Visiteurs Uniques (Total)", f"{df['session_id'].nunique():,}".replace(",", " "), f"+{df_today['session_id'].nunique()} aujourd'hui")
    k2.metric("📄 Pages Vues (Total)", f"{len(df):,}".replace(",", " "), f"+{len(df_today)} aujourd'hui")
    k3.metric("🌐 Pays Représentés", f"{df['country'].nunique()}")
    top_reg = df["region"].value_counts().index[0] if not df["region"].empty else "N/A"
    k4.metric("📍 Région Principale", top_reg)

    c1, c2 = st.columns(2)
    by_country = df.groupby("country", as_index=False)["session_id"].nunique().rename(columns={"country": "Pays", "session_id": "Visiteurs"}).sort_values("Visiteurs", ascending=False)
    fig_map = px.choropleth(by_country, locations="Pays", locationmode="country names", color="Visiteurs", color_continuous_scale="Blues", title="Carte Mondiale des Visiteurs")
    fig_map.update_layout(height=360, margin=dict(l=0, r=0, t=35, b=0))
    c1.plotly_chart(fig_map, width="stretch")

    by_reg = df.groupby(["country", "region", "city"], as_index=False)["session_id"].nunique().rename(columns={"country": "Pays", "region": "Région / Gouvernorat", "city": "Ville", "session_id": "Visiteurs"}).sort_values("Visiteurs", ascending=False)
    fig_reg = px.bar(by_reg.head(12), x="Visiteurs", y="Région / Gouvernorat", color="Pays", orientation="h", title="Top Régions & Gouvernorats")
    fig_reg.update_layout(height=360, yaxis={"categoryorder": "total ascending"}, margin=dict(l=0, r=10, t=35, b=0))
    c2.plotly_chart(fig_reg, width="stretch")

    c3, c4 = st.columns(2)
    by_day = df.groupby("day", as_index=False).agg(Visiteurs=("session_id", "nunique"), Pages_Vues=("id", "count"))
    c3.plotly_chart(px.area(by_day, x="day", y=["Visiteurs", "Pages_Vues"], title="Évolution Quotidienne du Trafic"), width="stretch")

    by_page = df.groupby("page", as_index=False)["id"].count().rename(columns={"page": "Page", "id": "Vues"}).sort_values("Vues", ascending=False)
    c4.plotly_chart(px.bar(by_page, x="Page", y="Vues", title="Pages les Plus Consultées"), width="stretch")

    st.markdown("### 📋 Détail Géographique & Export")
    st.download_button("⬇️ Exporter les statistiques (CSV)", by_reg.to_csv(index=False).encode("utf-8-sig"), "cantatun_audience_regions.csv", "text/csv", key="dl_aud_csv")
    st.dataframe(by_reg, width="stretch", hide_index=True)
