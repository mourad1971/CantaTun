import sqlite3
import urllib.request
import xml.etree.ElementTree as ET
import pandas as pd
import streamlit as st

RSS_SOURCES = [
    ("IlBoursa — Actualités BVMT", "https://ilboursa.com", "Actualités Boursières & BVMT", "Marché Général"),
    ("Tustex — Bourse & Économie", "https://tustex.com", "Macro-économie & Expertise", "Économie Tunisie"),
]

def _sync_daily_news_sources(db_path: str, force: bool = False) -> int:
    import ssl
    from bs4 import BeautifulSoup
    conn = sqlite3.connect(db_path, timeout=20.0)
    conn.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT)")
    today_str = pd.Timestamp.now().strftime("%Y-%m-%d")
    last_sync = conn.execute("SELECT value FROM app_settings WHERE key = 'last_news_sync_date'").fetchone()

    if not force and last_sync and last_sync == today_str:
        conn.close()
        return 0

    inserted = 0
    now_s = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M")
    ctx = ssl._create_unverified_context()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/122.0 Safari/537.36"}

    def _classify_impact(txt: str) -> str:
        low = txt.lower()
        if any(w in low for w in ["hausse", "bénéfice", "dividende", "croissance", "progression", "excédent", "record", "rebond"]):
            return "🟢 Positif"
        if any(w in low for w in ["baisse", "recul", "perte", "déficit", "chute", "repli", "tension"]):
            return "🔴 Négatif"
        return "🟡 Neutre"

    def _save_item(rub: str, sec: str, title: str, link: str, source_lbl: str) -> int:
        clean_t = " ".join(title.split()).strip()
        if len(clean_t) < 25:
            return 0
        if conn.execute("SELECT 1 FROM editorial_news WHERE titre = ? LIMIT 1", (clean_t,)).fetchone():
            return 0
        res = f"Dépêche financière synchronisée depuis **{source_lbl}** : **{clean_t}**. [🔗 Lire l'article complet]({link})"
        conn.execute(
            "INSERT INTO editorial_news (created_at, rubrique, secteur_impacte, impact_type, titre, resume, auteur) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (now_s, rub, sec, _classify_impact(clean_t), clean_t, res, f"Flux Auto — {source_lbl}")
        )
        return 1

    # Source 1 : IlBoursa (Bourse de Tunis & Sociétés Cotées)
    try:
        html_ib = urllib.request.urlopen(urllib.request.Request("https://ilboursa.com", headers=headers), timeout=10, context=ctx).read().decode("utf-8", errors="ignore")
        soup_ib = BeautifulSoup(html_ib, "html.parser")
        cnt = 0
        for a in soup_ib.find_all("a", href=True):
            href = a["href"]
            if "/marches/" in href and any(ch.isdigit() for ch in href):
                t = a.get_text(" ", strip=True)
                full_u = href if href.startswith("http") else f"https://ilboursa.com{href}"
                added = _save_item("Actualités Boursières & BVMT", "Sociétés Cotées BVMT", t, full_u, "IlBoursa")
                inserted += added
                cnt += added
                if cnt >= 5:
                    break
    except Exception:
        pass

    # Source 2 : Tustex (Bourse & Finance Tunisie)
    try:
        html_tx = urllib.request.urlopen(urllib.request.Request("https://tustex.com", headers=headers), timeout=10, context=ctx).read().decode("utf-8", errors="ignore")
        soup_tx = BeautifulSoup(html_tx, "html.parser")
        cnt = 0
        for h in soup_tx.find_all(["h2", "h3"]):
            a = h.find("a", href=True)
            if a:
                href = a["href"]
                full_u = href if href.startswith("http") else f"https://tustex.com{href}"
                added = _save_item("Actualités Boursières & BVMT", "Marché Financier", a.get_text(" ", strip=True), full_u, "Tustex")
                inserted += added
                cnt += added
                if cnt >= 5:
                    break
    except Exception:
        pass

    # Source 3 : African Manager (Finances & Macro-économie Tunisie)
    try:
        html_am = urllib.request.urlopen(urllib.request.Request("https://africanmanager.com", headers=headers), timeout=10, context=ctx).read().decode("utf-8", errors="ignore")
        soup_am = BeautifulSoup(html_am, "html.parser")
        cnt = 0
        for h in soup_am.find_all(["h2", "h3"]):
            a = h.find("a", href=True)
            if a and "africanmanager.com" in a["href"]:
                added = _save_item("Macro-économie & Expertise", "Économie & Banques", a.get_text(" ", strip=True), a["href"], "African Manager")
                inserted += added
                cnt += added
                if cnt >= 5:
                    break
    except Exception:
        pass

    conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('last_news_sync_date', ?)", (today_str,))
    conn.commit()
    conn.close()
    return inserted
def render_press_and_news_page(db_path: str, is_admin: bool = False):
    st.header("📰 Point de Presse & Actualité")

    conn = sqlite3.connect(db_path, timeout=20.0)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS editorial_news (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            rubrique TEXT NOT NULL,
            secteur_impacte TEXT NOT NULL,
            impact_type TEXT NOT NULL,
            titre TEXT NOT NULL,
            resume TEXT NOT NULL,
            auteur TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

    # Synchronisation automatique quotidienne silencieuse
    auto_added = _sync_daily_news_sources(db_path, force=False)
    if auto_added > 0:
        st.toast(f"📰 {auto_added} nouvelle(s) dépêche(s) synchronisée(s) aujourd'hui.", icon="🔄")

    # Panneau Administrateur : Synchronisation manuelle + Publication manuelle
    if is_admin:
        c_sync_info, c_sync_btn = st.columns([0.72, 0.28], vertical_alignment="center")
        c_sync_info.info("🛡️ Mode Administrateur : Synchronisation quotidienne active + Publication éditoriale")
        if c_sync_btn.button("🔄 Synchroniser les sources", width='stretch', key="btn_force_news_sync"):
            nb = _sync_daily_news_sources(db_path, force=True)
            st.success(f"✅ Synchronisation terminée ({nb} nouvel(s) article(s) importé(s)).")
            st.rerun()

        with st.expander("✍️ Rédiger & publier une actualité manuellement", expanded=False):
            with st.form("form_manual_editorial", clear_on_submit=True):
                r1c1, r1c2, r1c3 = st.columns([0.42, 0.33, 0.25])
                rubrique = r1c1.selectbox("Rubrique", ["Actualités Boursières & BVMT", "Macro-économie & Expertise", "Lois & Réglementation Boursière", "Résultats & Dividendes", "Analyse Sectorielle"])
                secteur = r1c2.text_input("Secteur / Valeur impactée", value="Tous Secteurs (BVMT)")
                impact = r1c3.selectbox("Impact Marché", ["🟢 Positif", "🟡 Neutre", "🔴 Négatif"])
                titre = st.text_input("Titre de l'article *")
                resume = st.text_area("Résumé / Analyse détaillée *", height=120)
                auteur = st.text_input("Auteur / Source", value="Direction Recherche & Stratégie")
                if st.form_submit_button("📢 Publier l'article", type="primary"):
                    if titre.strip() and resume.strip():
                        c_ins = sqlite3.connect(db_path, timeout=20.0)
                        c_ins.execute(
                            "INSERT INTO editorial_news (created_at, rubrique, secteur_impacte, impact_type, titre, resume, auteur) VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"), rubrique, secteur.strip() or "Tous Secteurs", impact, titre.strip(), resume.strip(), auteur.strip() or "Rédaction")
                        )
                        c_ins.commit()
                        c_ins.close()
                        st.success("✅ Article publié dans le Point de Presse !")
                        st.rerun()
                    else:
                        st.warning("Veuillez saisir le titre et le résumé.")

    _opts_press_and_news_py = ["📰 Fil d'Actualités Récentes", "🗄️ Archives & Historique Complet"]
    _sel_press_and_news_py = st.selectbox("Rubrique Presse", _opts_press_and_news_py, key="mob_press_and_news_py")

    def _render_list(rows, tag):
        if not rows:
            st.info("Aucun article correspondant aux critères.")
            return
        for nid, created_at, rub, sec, imp, tit, res, aut in rows:
            with st.container(border=True):
                left, right = st.columns([0.86, 0.14])
                left.markdown(f"#### {tit}")
                left.caption(f"{imp} | 📁 **{rub}** | 🏷️ {sec} | 🕒 {created_at} | ✍️ {aut}")
                if is_admin and right.button("🗑️ Supprimer", key=f"del_ed_{tag}_{nid}"):
                    cd = sqlite3.connect(db_path, timeout=20.0)
                    cd.execute("DELETE FROM editorial_news WHERE id = ?", (nid,))
                    cd.commit()
                    cd.close()
                    st.rerun()
                st.markdown(res)

    conn_r = sqlite3.connect(db_path, timeout=20.0)
    if _opts_press_and_news_py.index(_sel_press_and_news_py) == 0:
        f1, f2 = st.columns([0.62, 0.38])
        kw = f1.text_input("🔍 Rechercher (valeur, secteur, mot-clé...)", key="ed_kw_rec")
        rub_f = f2.selectbox("Filtrer par rubrique", ["Toutes"] + [r for r in conn_r.execute("SELECT DISTINCT rubrique FROM editorial_news").fetchall() if r], key="ed_rub_rec")

        sql = "SELECT id, created_at, rubrique, secteur_impacte, impact_type, titre, resume, auteur FROM editorial_news WHERE 1=1"
        prm = []
        if rub_f != "Toutes":
            sql += " AND rubrique = ?"
            prm.append(rub_f)
        if kw.strip():
            sql += " AND (titre LIKE ? OR resume LIKE ? OR secteur_impacte LIKE ?)"
            lk = f"%{kw.strip()}%"
            prm.extend([lk, lk, lk])
        sql += " ORDER BY id DESC LIMIT 20"
        _render_list(conn_r.execute(sql, prm).fetchall(), "rec")

    if _opts_press_and_news_py.index(_sel_press_and_news_py) == 1:
        a1, a2, a3 = st.columns([0.28, 0.36, 0.36])
        yrs = [r for r in conn_r.execute("SELECT DISTINCT substr(created_at, 1, 4) FROM editorial_news ORDER BY 1 DESC").fetchall() if r]
        sel_y = a1.selectbox("Année", ["Toutes"] + yrs, key="ed_arch_y")
        sel_imp = a2.selectbox("Impact", ["Tous", "🟢 Positif", "🟡 Neutre", "🔴 Négatif"], key="ed_arch_imp")
        arch_kw = a3.text_input("Mot-clé / Secteur", key="ed_arch_kw")

        sql_a = "SELECT id, created_at, rubrique, secteur_impacte, impact_type, titre, resume, auteur FROM editorial_news WHERE 1=1"
        prm_a = []
        if sel_y != "Toutes":
            sql_a += " AND created_at LIKE ?"
            prm_a.append(f"{sel_y}%")
        if sel_imp != "Tous":
            sql_a += " AND impact_type = ?"
            prm_a.append(sel_imp)
        if arch_kw.strip():
            sql_a += " AND (titre LIKE ? OR resume LIKE ? OR secteur_impacte LIKE ?)"
            lk_a = f"%{arch_kw.strip()}%"
            prm_a.extend([lk_a, lk_a, lk_a])
        sql_a += " ORDER BY id DESC"
        rows_a = conn_r.execute(sql_a, prm_a).fetchall()
        st.caption(f"Total : **{len(rows_a)}** article(s) dans les archives.")
        _render_list(rows_a, "arch")
    conn_r.close()






