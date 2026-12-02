import sqlite3
from datetime import datetime
import pandas as pd
import streamlit as st

DB_PATH = "data/bvmt.db"

def init_messaging_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS support_threads (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, user_name TEXT NOT NULL, category TEXT NOT NULL, priority TEXT DEFAULT 'Normale', subject TEXT NOT NULL, status TEXT DEFAULT 'Nouveau', unread_user INTEGER DEFAULT 0, unread_admin INTEGER DEFAULT 1, updated_at TEXT NOT NULL)")
    try:
        conn.execute("ALTER TABLE support_threads ADD COLUMN priority TEXT DEFAULT 'Normale'")
    except Exception:
        pass
    conn.execute("CREATE TABLE IF NOT EXISTS support_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, thread_id INTEGER NOT NULL, sender_role TEXT NOT NULL, sender_name TEXT NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS direct_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, user_name TEXT NOT NULL, sender_role TEXT NOT NULL, sender_name TEXT NOT NULL, body TEXT NOT NULL, is_read INTEGER DEFAULT 0, created_at TEXT NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS platform_announcements (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL)")
    conn.commit()
    conn.close()

def get_unread_count(user_id: int, role: str) -> int:
    try:
        init_messaging_db()
        conn = sqlite3.connect(DB_PATH)
        if role == "admin":
            r1 = conn.execute("SELECT COALESCE(SUM(unread_admin), 0) FROM support_threads").fetchone()
            r2 = conn.execute("SELECT COUNT(*) FROM direct_messages WHERE sender_role != 'admin' AND is_read = 0").fetchone()
        else:
            r1 = conn.execute("SELECT COALESCE(SUM(unread_user), 0) FROM support_threads WHERE user_id = ?", (int(user_id),)).fetchone()
            r2 = conn.execute("SELECT COUNT(*) FROM direct_messages WHERE user_id = ? AND sender_role = 'admin' AND is_read = 0", (int(user_id),)).fetchone()
        conn.close()
        return (int(next(iter(r1))) if r1 else 0) + (int(next(iter(r2))) if r2 else 0)
    except Exception:
        return 0

def generate_daily_recap_and_radar() -> dict:
    conn = sqlite3.connect(DB_PATH)
    df_p = pd.read_sql_query("SELECT p.ticker, p.date, p.close, p.volume, c.name FROM prices p LEFT JOIN companies c ON p.ticker = c.ticker WHERE p.ticker NOT IN ('PX1', 'PX20', 'UNIM') AND p.close IS NOT NULL ORDER BY p.ticker, p.date ASC", conn)
    idx_rows = conn.execute("SELECT date, close FROM prices WHERE ticker = 'PX1' ORDER BY date DESC LIMIT 2").fetchall()
    conn.close()

    tun_txt = "N/A"
    if len(idx_rows) >= 1:
        r_top = list(idx_rows[0])
        d0, c0 = r_top[0], float(r_top[1])
        if len(idx_rows) >= 2:
            r_prev = list(idx_rows[1])
            if float(r_prev[1]) > 0:
                chg = (c0 / float(r_prev[1]) - 1.0) * 100.0
                tun_txt = f"{c0:,.2f} pts ({chg:+.2f} %) au {d0}"
            else:
                tun_txt = f"{c0:,.2f} pts au {d0}"
        else:
            tun_txt = f"{c0:,.2f} pts au {d0}"

    movers, anomalies, opps = [], [], []
    for tk, grp in df_p.groupby("ticker"):
        grp = grp.dropna(subset=["close"]).sort_values("date")
        if len(grp) < 2:
            continue
        r1, r0 = grp.iloc[-1], grp.iloc[-2]
        c1, c0_p = float(r1["close"]), float(r0["close"])
        if c0_p <= 0:
            continue
        var_pct = (c1 / c0_p - 1.0) * 100.0
        v1 = float(r1["volume"]) if pd.notna(r1["volume"]) else 0.0
        v_avg = float(grp["volume"].tail(21).iloc[:-1].mean()) if len(grp) > 2 else v1
        v_rat = (v1 / v_avg) if v_avg > 0 else 1.0
        movers.append({"Valeur": tk, "Cours": round(c1, 3), "Var %": round(var_pct, 2)})

        reasons = []
        if abs(var_pct) >= 5.0:
            reasons.append(f"Variation extr\u00eame ({var_pct:+.2f} %)")
        if v_rat >= 3.0 and v1 > 500:
            reasons.append(f"Pic de volume ({v_rat:.1f}x moy. 20j)")
        if abs(var_pct) >= 3.5 and 0 < v1 < 200:
            reasons.append(f"D\u00e9calage micro-volume ({int(v1)} titres)")
        if reasons:
            anomalies.append({"Valeur": tk, "Cours (DT)": round(c1, 3), "Var %": round(var_pct, 2), "Signal Radar": " | ".join(reasons)})

    try:
        import screening as _sc_r
        uni = _sc_r.build_universe()
        if not uni.empty and "PER" in uni.columns and "ROE %" in uni.columns:
            odf = uni[(uni["PER"] > 0) & (uni["PER"] <= 12.0) & (uni["ROE %"] >= 10.0)]
            for tk_o, ro in odf.head(8).iterrows():
                opps.append({"Valeur": tk_o, "Cours (DT)": round(float(ro["Dernier cours"]), 3) if pd.notna(ro.get("Dernier cours")) else "\u2014", "PER": round(float(ro["PER"]), 2), "ROE %": round(float(ro["ROE %"]), 1)})
    except Exception:
        pass

    mdf = pd.DataFrame(movers)
    hausses = int((mdf["Var %"] > 0).sum()) if not mdf.empty else 0
    baisses = int((mdf["Var %"] < 0).sum()) if not mdf.empty else 0
    up_s = ", ".join(f"{r['Valeur']} ({r['Var %']:+.2f}%)" for _, r in mdf.sort_values("Var %", ascending=False).head(3).iterrows()) if not mdf.empty else "N/A"
    dn_s = ", ".join(f"{r['Valeur']} ({r['Var %']:+.2f}%)" for _, r in mdf.sort_values("Var %", ascending=True).head(3).iterrows()) if not mdf.empty else "N/A"

    summary_md = f"**TUNINDEX :** {tun_txt} | **Bilan s\u00e9ance :** {hausses} hausses / {baisses} baisses\n\n- **Top 3 Hausses :** {up_s}\n- **Top 3 Baisses :** {dn_s}\n- **Alertes Radar (Anomalies / Volumes) :** {len(anomalies)} valeur(s) sous surveillance\n- **Opportunit\u00e9s Fondamentales :** {len(opps)} valeur(s) attractive(s)"
    return {"summary_md": summary_md, "anomalies": anomalies, "opportunities": opps}
def render_messaging_page(user_id: int, user_name: str, user_role: str):
    init_messaging_db()
    st.subheader("\U0001f4e9 Centre de Communication, Tickets & Radar \u2014 CantaTun")

    conn = sqlite3.connect(DB_PATH)
    ann_df = pd.read_sql_query("SELECT title, body, created_at FROM platform_announcements ORDER BY id DESC LIMIT 5", conn)
    conn.close()
    if not ann_df.empty and user_role == "free":
        ann_df = ann_df[~ann_df["title"].str.contains("Radar|Récap|Quotidien|Pro", case=False, na=False)]
    if not ann_df.empty:
        with st.expander("\U0001f4e2 Annonces & Bulletins Officiels", expanded=False):
            for _, a in ann_df.iterrows():
                st.info(f"**{a['title']}** *({a['created_at']})*\n\n{a['body']}")

    tab_tickets, tab_dm, tab_radar = st.tabs([
        "\U0001f3ab Tickets de Support",
        "\U0001f4ac Messages Directs (Priv\u00e9)",
        "\U0001f4e1 R\u00e9cap Quotidien & Radar (Abonn\u00e9s Pro)",
    ])

    with tab_tickets:
        if user_role == "admin":
            conn = sqlite3.connect(DB_PATH)
            all_t = pd.read_sql_query("SELECT * FROM support_threads ORDER BY unread_admin DESC, id DESC", conn)
            conn.close()
            k1, k2, k3 = st.columns(3)
            k1.metric("\U0001f534 Non lus", int(all_t["unread_admin"].sum()) if not all_t.empty else 0)
            k2.metric("\U0001f7e1 En cours", int((all_t["status"] == "En cours").sum()) if not all_t.empty else 0)
            k3.metric("\u2705 R\u00e9solus", int((all_t["status"] == "R\u00e9solu").sum()) if not all_t.empty else 0)
            st_f = st.selectbox("Filtrer par statut", ["Tous", "Nouveau", "En cours", "R\u00e9solu"], key="tk_adm_st")
            df_t = all_t if st_f == "Tous" or all_t.empty else all_t[all_t["status"] == st_f]
            if df_t.empty:
                st.info("Aucun ticket.")
            for _, th in df_t.iterrows():
                prio = th.get("priority") or "Normale"
                badge = "\U0001f534 NON LU" if int(th["unread_admin"]) > 0 else th["status"]
                with st.expander(f"[{badge}] Ticket #{th['id']:03d} ({prio}) \u2014 {th['subject']} | {th['user_name']}"):
                    conn = sqlite3.connect(DB_PATH)
                    conn.execute("UPDATE support_threads SET unread_admin = 0 WHERE id = ?", (int(th["id"]),)); conn.commit()
                    msgs = pd.read_sql_query("SELECT sender_role, sender_name, body, created_at FROM support_messages WHERE thread_id = ? ORDER BY id ASC", conn, params=(int(th["id"]),))
                    conn.close()
                    for _, m in msgs.iterrows():
                        st.markdown(f"**{'\U0001f6e1\ufe0f Administration' if m['sender_role']=='admin' else m['sender_name']}** *({m['created_at']})* :\n> {m['body']}")
                    rep = st.text_area("R\u00e9ponse", key=f"tk_ar_{th['id']}", height=70)
                    nst = st.selectbox("Statut", ["Nouveau", "En cours", "R\u00e9solu"], index=1, key=f"tk_as_{th['id']}")
                    if st.button("\U0001f4e8 Envoyer & Mettre \u00e0 jour", type="primary", key=f"tk_ab_{th['id']}"):
                        now = datetime.now().strftime("%Y-%m-%d %H:%M")
                        conn = sqlite3.connect(DB_PATH)
                        if rep.strip():
                            conn.execute("INSERT INTO support_messages (thread_id, sender_role, sender_name, body, created_at) VALUES (?, 'admin', ?, ?, ?)", (int(th["id"]), user_name, rep.strip(), now))
                            conn.execute("UPDATE support_threads SET status = ?, unread_user = 1, updated_at = ? WHERE id = ?", (nst, now, int(th["id"])))
                        else:
                            conn.execute("UPDATE support_threads SET status = ?, updated_at = ? WHERE id = ?", (nst, now, int(th["id"])))
                        conn.commit(); conn.close(); st.rerun()
        else:
            with st.expander("\u2795 Ouvrir un Ticket d'Assistance", expanded=True):
                c1, c2, c3 = st.columns([1.2, 1, 2])
                cat = c1.selectbox("Cat\u00e9gorie", ["Support technique", "Abonnement & Paiement", "Question Bourse / CTO-CEA", "R\u00e9clamation"], key="tk_ucat")
                prio = c2.selectbox("Priorit\u00e9", ["Normale", "Urgente"], key="tk_uprio")
                subj = c3.text_input("Objet", key="tk_usubj")
                body = st.text_area("Description", key="tk_ubody", height=80)
                if st.button("\U0001f3ab Cr\u00e9er le ticket", type="primary", key="tk_usend"):
                    if subj.strip() and body.strip():
                        now = datetime.now().strftime("%Y-%m-%d %H:%M")
                        conn = sqlite3.connect(DB_PATH)
                        dup = conn.execute("SELECT id FROM support_threads WHERE user_id = ? AND LOWER(TRIM(subject)) = LOWER(TRIM(?)) AND status != 'Fermé'", (int(user_id), subj.strip())).fetchone()
                        if dup:
                            conn.close()
                            st.warning("Un ticket avec ce même objet est déjà ouvert. Répondez directement à l'intérieur de celui-ci ci-dessous.")
                            st.stop()
                        cur = conn.execute("INSERT INTO support_threads (user_id, user_name, category, priority, subject, status, unread_user, unread_admin, updated_at) VALUES (?, ?, ?, ?, ?, 'Nouveau', 0, 1, ?)", (int(user_id), user_name, cat, prio, subj.strip(), now))
                        conn.execute("INSERT INTO support_messages (thread_id, sender_role, sender_name, body, created_at) VALUES (?, ?, ?, ?, ?)", (cur.lastrowid, user_role, user_name, body.strip(), now))
                        conn.commit(); conn.close()
                        try:
                            import cloud_sync
                            cloud_sync.push_db_to_github(f"Ticket support {user_name}")
                        except Exception:
                            pass
                        st.rerun()
            conn = sqlite3.connect(DB_PATH)
            my_t = pd.read_sql_query("SELECT * FROM support_threads WHERE user_id = ? ORDER BY unread_user DESC, id DESC", conn, params=(int(user_id),))
            conn.close()
            for _, th in my_t.iterrows():
                badge = "\U0001f514 R\u00c9PONSE" if int(th["unread_user"]) > 0 else th["status"]
                with st.expander(f"[{badge}] Ticket #{th['id']:03d} \u2014 {th['subject']}"):
                    conn = sqlite3.connect(DB_PATH)
                    conn.execute("UPDATE support_threads SET unread_user = 0 WHERE id = ?", (int(th["id"]),)); conn.commit()
                    msgs = pd.read_sql_query("SELECT sender_role, sender_name, body, created_at FROM support_messages WHERE thread_id = ? ORDER BY id ASC", conn, params=(int(th["id"]),))
                    conn.close()
                    for _, m in msgs.iterrows():
                        st.markdown(f"**{'\U0001f6e1\ufe0f Support' if m['sender_role']=='admin' else m['sender_name']}** *({m['created_at']})* :\n> {m['body']}")
    with tab_dm:
        if user_role == "admin":
            conn = sqlite3.connect(DB_PATH)
            users_df = pd.read_sql_query("SELECT id, COALESCE(NULLIF(TRIM(full_name), ''), username) AS nom, role FROM users WHERE role != 'admin' ORDER BY nom ASC", conn)
            conn.close()
            if users_df.empty:
                st.info("Aucun client inscrit.")
            else:
                u_opts = {f"{r['nom']} (ID #{r['id']} \u2014 {r['role']})": (int(r["id"]), str(r["nom"])) for _, r in users_df.iterrows()}
                sel_u_lbl = st.selectbox("Client destinataire", list(u_opts.keys()), key="dm_adm_sel")
                t_uid, t_uname = u_opts[sel_u_lbl]
                conn = sqlite3.connect(DB_PATH)
                conn.execute("UPDATE direct_messages SET is_read = 1 WHERE user_id = ? AND sender_role != 'admin'", (t_uid,)); conn.commit()
                dm_hist = pd.read_sql_query("SELECT sender_role, sender_name, body, created_at FROM direct_messages WHERE user_id = ? ORDER BY id ASC", conn, params=(t_uid,))
                conn.close()
                for _, dm in dm_hist.iterrows():
                    st.markdown(f"**{'\U0001f6e1\ufe0f Admin' if dm['sender_role']=='admin' else dm['sender_name']}** *({dm['created_at']})* :\n> {dm['body']}")
                dm_txt = st.text_area(f"Message direct \u00e0 {t_uname}", key="dm_adm_txt", height=75)
                if st.button("\U0001f4ac Envoyer en direct", type="primary", key="dm_adm_send"):
                    if dm_txt.strip():
                        conn = sqlite3.connect(DB_PATH)
                        conn.execute("INSERT INTO direct_messages (user_id, user_name, sender_role, sender_name, body, is_read, created_at) VALUES (?, ?, 'admin', ?, ?, 0, ?)", (t_uid, t_uname, user_name, dm_txt.strip(), datetime.now().strftime("%Y-%m-%d %H:%M")))
                        conn.commit(); conn.close(); st.rerun()
        else:
            conn = sqlite3.connect(DB_PATH)
            conn.execute("UPDATE direct_messages SET is_read = 1 WHERE user_id = ? AND sender_role = 'admin'", (int(user_id),)); conn.commit()
            dm_hist = pd.read_sql_query("SELECT sender_role, sender_name, body, created_at FROM direct_messages WHERE user_id = ? ORDER BY id ASC", conn, params=(int(user_id),))
            conn.close()
            for _, dm in dm_hist.iterrows():
                st.markdown(f"**{'\U0001f6e1\ufe0f \u00c9quipe CantaTun' if dm['sender_role']=='admin' else 'Vous'}** *({dm['created_at']})* :\n> {dm['body']}")
            u_dm = st.text_area("Message direct \u00e0 l'\u00e9quipe", key="dm_usr_txt", height=75)
            if st.button("\U0001f4ac Envoyer", type="primary", key="dm_usr_send"):
                if u_dm.strip():
                    conn = sqlite3.connect(DB_PATH)
                    conn.execute("INSERT INTO direct_messages (user_id, user_name, sender_role, sender_name, body, is_read, created_at) VALUES (?, ?, ?, ?, ?, 0, ?)", (int(user_id), user_name, user_role, user_name, u_dm.strip(), datetime.now().strftime("%Y-%m-%d %H:%M")))
                    conn.commit(); conn.close(); st.rerun()

    with tab_radar:
        if user_role in ("pro", "moderator", "admin"):
            rd = generate_daily_recap_and_radar()
            st.markdown(rd["summary_md"])
            rc1, rc2 = st.columns(2)
            with rc1:
                st.markdown("#### \U0001f6a8 Vigilance Anomalies & Manipulations")
                if rd["anomalies"]:
                    st.dataframe(pd.DataFrame(rd["anomalies"]), use_container_width=True, hide_index=True)
                else:
                    st.success("Aucune anomalie extr\u00eame d\u00e9tect\u00e9e.")
            with rc2:
                st.markdown("#### \U0001f916 Top 3 Signaux IA Calibrés BVMT (Net de frais & Cible +7%)")
                try:
                    import ai_engine as _ai_m
                    _conn_m = sqlite3.connect(DB_PATH)
                    _tks_m = [r[0] for r in _conn_m.execute("SELECT DISTINCT ticker FROM prices WHERE ticker NOT IN ('PX1','PX2','TUNINDEX','TUNINDEX20') LIMIT 25").fetchall()]
                    _conn_m.close()
                    _df_ai_m = _ai_m.scan_bvmt_opportunities(_tks_m, horizon_days=15, db_path=DB_PATH)
                    if not _df_ai_m.empty:
                        _cols_m = [col for col in ["Valeur BVMT", "Signal IA", "Score IA (/100)", "Gain Net Frais (%)", "Cible +7% Net (TND)", "Liquidité BVMT"] if col in _df_ai_m.columns]
                        st.dataframe(_df_ai_m[_cols_m].head(3), use_container_width=True, hide_index=True)
                except Exception:
                    pass
                st.markdown("#### \U0001f48e Radar Fondamental (PER \u2264 12 & ROE \u2265 10%)")
                if rd["opportunities"]:
                    st.dataframe(pd.DataFrame(rd["opportunities"]), use_container_width=True, hide_index=True)
                else:
                    st.info("Aucune opportunit\u00e9 selon les crit\u00e8res actuels.")
            if user_role == "admin":
                if st.button("\U0001f4e4 Diffuser ce R\u00e9cap & Radar aux abonn\u00e9s Pro", key="msg_pub_radar"):
                    conn = sqlite3.connect(DB_PATH)
                    conn.execute("INSERT INTO platform_announcements (title, body, created_at) VALUES (?, ?, ?)", (f"\U0001f4e1 R\u00e9cap Quotidien & Radar ({datetime.now().strftime('%d/%m/%Y')})", rd["summary_md"], datetime.now().strftime("%Y-%m-%d %H:%M")))
                    conn.commit(); conn.close(); st.rerun()
        else:
            st.warning("\U0001f512 **Accès Réservé aux Abonnés Investisseur Pro** — Les comptes Gratuits / Invités sont exclus de la diffusion quotidienne.")
            st.info("Passez à l'offre **Investisseur Pro** (onglet *Abonnement & Paiement*) pour recevoir chaque jour :\n- Le **Top 3 des Signaux IA calibrés BVMT** (gain net de frais & cible +7 % net)\n- Les alertes d'anomalies de volume et de volatilité\n- Le radar des valeurs sous-évaluées (PER <= 12 & ROE >= 10 %)")

