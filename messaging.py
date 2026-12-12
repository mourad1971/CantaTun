import os
import sqlite3
from datetime import datetime
import pandas as pd
import streamlit as st

DB_PATH = "data/bvmt.db"
UPLOAD_DIR = "data/messaging_uploads"


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def init_messaging_db() -> None:
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    with _get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS support_threads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                user_name TEXT NOT NULL,
                category TEXT NOT NULL,
                priority TEXT DEFAULT 'Normale',
                ticker_ref TEXT DEFAULT '',
                subject TEXT NOT NULL,
                status TEXT DEFAULT 'Nouveau',
                unread_user INTEGER DEFAULT 0,
                unread_admin INTEGER DEFAULT 1,
                handled_by_name TEXT DEFAULT '',
                handled_by_role TEXT DEFAULT '',
                handled_at TEXT DEFAULT '',
                created_at TEXT DEFAULT '',
                updated_at TEXT NOT NULL
            )
            """
        )
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(support_threads)").fetchall()]
        for col_name, col_def in [
            ("priority", "TEXT DEFAULT 'Normale'"),
            ("ticker_ref", "TEXT DEFAULT ''"),
            ("handled_by_name", "TEXT DEFAULT ''"),
            ("handled_by_role", "TEXT DEFAULT ''"),
            ("handled_at", "TEXT DEFAULT ''"),
            ("created_at", "TEXT DEFAULT ''"),
        ]:
            if col_name not in cols:
                conn.execute(f"ALTER TABLE support_threads ADD COLUMN {col_name} {col_def}")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS support_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                thread_id INTEGER NOT NULL,
                sender_role TEXT NOT NULL,
                sender_name TEXT NOT NULL,
                body TEXT NOT NULL,
                attachment_path TEXT DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )
        m_cols = [r["name"] for r in conn.execute("PRAGMA table_info(support_messages)").fetchall()]
        if "attachment_path" not in m_cols:
            conn.execute("ALTER TABLE support_messages ADD COLUMN attachment_path TEXT DEFAULT ''")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS direct_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                user_name TEXT NOT NULL,
                sender_role TEXT NOT NULL,
                sender_name TEXT NOT NULL,
                body TEXT NOT NULL,
                is_read INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS platform_announcements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                category TEXT DEFAULT 'Marché BVMT',
                is_pinned INTEGER DEFAULT 0,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        a_cols = [r["name"] for r in conn.execute("PRAGMA table_info(platform_announcements)").fetchall()]
        if "category" not in a_cols:
            conn.execute("ALTER TABLE platform_announcements ADD COLUMN category TEXT DEFAULT 'Marché BVMT'")
        if "is_pinned" not in a_cols:
            conn.execute("ALTER TABLE platform_announcements ADD COLUMN is_pinned INTEGER DEFAULT 0")

        conn.execute("CREATE INDEX IF NOT EXISTS idx_threads_user ON support_threads(user_id, updated_at DESC)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_threads_status ON support_threads(status, unread_admin DESC)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_msg_thread ON support_messages(thread_id, id ASC)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_dm_user ON direct_messages(user_id, created_at ASC)")
        conn.commit()


def get_unread_count(user_id: int, role: str) -> int:
    try:
        init_messaging_db()
        uid = int(user_id)
        is_staff = str(role).lower() in ("admin", "moderator", "moderateur")
        with _get_conn() as conn:
            if is_staff:
                r1 = conn.execute("SELECT COALESCE(SUM(unread_admin), 0) AS c FROM support_threads").fetchone()["c"]
                r2 = conn.execute("SELECT COUNT(*) AS c FROM direct_messages WHERE sender_role NOT IN ('admin', 'moderator', 'moderateur') AND is_read = 0").fetchone()["c"]
            else:
                r1 = conn.execute("SELECT COALESCE(SUM(unread_user), 0) AS c FROM support_threads WHERE user_id = ?", (uid,)).fetchone()["c"]
                r2 = conn.execute("SELECT COUNT(*) AS c FROM direct_messages WHERE user_id = ? AND sender_role IN ('admin', 'moderator', 'moderateur') AND is_read = 0", (uid,)).fetchone()["c"]
        return int(r1 or 0) + int(r2 or 0)
    except Exception:
        return 0
@st.cache_data(ttl=120, show_spinner=False)
def generate_daily_recap_and_radar() -> dict:
    from datetime import datetime
    import market_sync
    today_str = datetime.now().strftime("%Y-%m-%d")
    time_str = datetime.now().strftime("%H:%M")

    try:
        # 1. Indice TUNINDEX en direct via MAC SA (macsa.com.tn)
        mac = market_sync.fetch_macro_indices() or {}
        tun_v = str(mac.get("tunindex") or "").strip()
        tun_var = str(mac.get("tunindex_var") or "").strip()

        # 2. Cotations intraday en direct (fetch_equities_quotes)
        eq_res = market_sync.fetch_equities_quotes() or {}
        items = eq_res if isinstance(eq_res, list) else next((v for v in eq_res.values() if isinstance(v, list)), [])
        name_map = {}
        try:
            with _get_conn() as _cn:
                name_map = dict(_cn.execute("SELECT ticker, name FROM companies").fetchall())
        except Exception:
            pass
        live_rows = []
        for info in items:
            if not isinstance(info, dict):
                continue
            tk = str(info.get("ticker") or info.get("code") or "").strip().upper()
            px = float(info.get("close") or info.get("last") or 0)
            var = float(info.get("change_pct") or info.get("var_pct") or 0)
            nm = str(info.get("name") or name_map.get(tk) or tk).strip()
            if tk and px > 0 and tk.upper() not in ("PX1", "TUNINDEX", "TUNINDEX20"):
                live_rows.append({"ticker": tk.upper(), "name": nm, "close": px, "var_pct": var})

        if len(live_rows) >= 5:
            df_live = pd.DataFrame(live_rows)
            gainers = df_live[df_live["var_pct"] > 0].sort_values("var_pct", ascending=False).head(3)
            losers = df_live[df_live["var_pct"] < 0].sort_values("var_pct", ascending=True).head(3)
            tun_txt = f"{tun_v} pts ({tun_var}) au {today_str} ({time_str} Tunis ? Flux Intraday MAC SA / BVMT)" if tun_v else f"S?ance du {today_str} ({time_str} Tunis)"
            g_lines = [f"• **{r['ticker']}** ({r['name']}) : `{r['close']:.3f} TND` ({r['var_pct']:+.2f}%)" for _, r in gainers.iterrows()]
            l_lines = [f"• **{r['ticker']}** ({r['name']}) : `{r['close']:.3f} TND` ({r['var_pct']:+.2f}%)" for _, r in losers.iterrows()]
            summary = (
                f"📊 **Radar Quotidien BVMT — {today_str} ({time_str})**\n"
                f"**Tunindex :** {tun_txt}\n\n"
                f"🟢 **Top Hausses (Temps Réel) :**\n" + ("\n".join(g_lines) if g_lines else "• N/A") + "\n\n"
                f"🔴 **Top Baisses (Temps Réel) :**\n" + ("\n".join(l_lines) if l_lines else "• N/A")
            )
            return {"date": today_str, "tunindex": tun_txt, "top_gainers": gainers.to_dict("records"), "top_losers": losers.to_dict("records"), "summary": summary}
    except Exception:
        pass

    # 3. Repli automatique sur la base SQLite si marche ferme
    try:
        with _get_conn() as conn:
            last_d_row = conn.execute("SELECT MAX(date) FROM prices").fetchone()
            last_date = last_d_row[0] if (last_d_row and last_d_row[0]) else today_str
            s_row = conn.execute("SELECT value FROM app_settings WHERE key='last_tunindex'").fetchone()
            v_row = conn.execute("SELECT value FROM app_settings WHERE key='last_tunindex_var'").fetchone()
            tun_txt = f"{s_row[0] if s_row else 'N/A'} pts ({v_row[0] if v_row else ''}) au {last_date}"
            has_ref = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='intraday_ref'").fetchone()
            if has_ref:
                df_ref = pd.read_sql_query("SELECT r.ticker, c.name, r.close, r.change_pct AS var_pct FROM intraday_ref r LEFT JOIN companies c ON r.ticker = c.ticker WHERE r.date = ? AND r.close > 0 AND COALESCE(r.volume, 0) > 0", conn, params=(last_date,))
            else:
                df_ref = pd.DataFrame()
            df_p = pd.read_sql_query("""
                SELECT p.ticker, c.name, p.date, p.close
                FROM prices p LEFT JOIN companies c ON p.ticker = c.ticker
                WHERE p.date >= (SELECT date FROM prices GROUP BY date ORDER BY date DESC LIMIT 1 OFFSET 1)
                ORDER BY p.ticker, p.date ASC
            """, conn)
        if df_p.empty:
            return {"date": last_date, "tunindex": tun_txt, "top_gainers": [], "top_losers": [], "summary": f"📊 Radar BVMT ({last_date}) — Tunindex : {tun_txt}"}
        if not df_ref.empty:
            latest = df_ref.copy()
        else:
            df_p["prev_close"] = df_p.groupby("ticker")["close"].shift(1)
            latest = df_p.groupby("ticker").tail(1).copy()
            latest = latest[latest["prev_close"].notna() & (latest["prev_close"] > 0)].copy()
            latest["var_pct"] = ((latest["close"] - latest["prev_close"]) / latest["prev_close"]) * 100.0
        gainers = latest.sort_values("var_pct", ascending=False).head(3)
        losers = latest.sort_values("var_pct", ascending=True).head(3)
        g_lines = [f"• **{r['ticker']}** ({r['name'] or r['ticker']}) : `{r['close']:.3f} TND` ({r['var_pct']:+.2f}%)" for _, r in gainers.iterrows()]
        l_lines = [f"• **{r['ticker']}** ({r['name'] or r['ticker']}) : `{r['close']:.3f} TND` ({r['var_pct']:+.2f}%)" for _, r in losers.iterrows()]
        summary = f"📊 **Radar Quotidien BVMT — {last_date}**\n**Tunindex :** {tun_txt}\n\n🟢 **Top Hausses :**\n" + ("\n".join(g_lines) if g_lines else "• N/A") + "\n\n🔴 **Top Baisses :**\n" + ("\n".join(l_lines) if l_lines else "• N/A")
        return {"date": last_date, "tunindex": tun_txt, "top_gainers": gainers.to_dict("records"), "top_losers": losers.to_dict("records"), "summary": summary}
    except Exception as exc:
        return {"date": today_str, "tunindex": "Indisponible", "top_gainers": [], "top_losers": [], "summary": f"Radar indisponible ({exc})."}


def _save_attachment(uploaded_file) -> str:
    if uploaded_file is None:
        return ""
    safe_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{os.path.basename(uploaded_file.name)}"
    dest = os.path.join(UPLOAD_DIR, safe_name)
    with open(dest, "wb") as f:
        f.write(uploaded_file.getbuffer())
    return dest


def _status_badge(status: str) -> str:
    return {"Nouveau": "🔵 Nouveau", "En cours": "🟠 En cours", "Résolu": "🟢 Résolu", "Fermé": "⚪ Fermé"}.get(status, status)


ADMIN_MACROS = {
    "— Choisir un modèle de réponse rapide —": "",
    "Exécution d'ordre BVMT (T+2)": "Bonjour,\nVotre ordre a bien été transmis au carnet central de la BVMT. Le règlement-livraison interviendra à J+2 ouvrés conformément aux règles de marché.\nCordialement, L'équipe CantaTun.",
    "Demande de justificatif / KYC": "Bonjour,\nAfin de finaliser le traitement de votre demande, merci de nous joindre une copie lisible de votre pièce d'identité ou de votre relevé d'identité bancaire (RIB) directement dans ce fil.\nCordialement.",
    "Clôture après résolution": "Bonjour,\nL'opération a été régularisée sur votre compte. Nous passons ce ticket en statut Résolu. N'hésitez pas à le rouvrir si besoin.\nBonne séance sur CantaTun.",
}


def render_messaging_page(user_id: int, user_name: str, user_role: str) -> None:
    init_messaging_db()
    uid = int(user_id)
    role_clean = str(user_role).lower()
    is_admin = role_clean == "admin"
    is_staff = role_clean in ("admin", "moderator", "moderateur")
    staff_title = "Administrateur" if is_admin else "Modérateur"

    with _get_conn() as conn:
        if is_staff:
            open_tickets = conn.execute("SELECT COUNT(*) AS c FROM support_threads WHERE status IN ('Nouveau', 'En cours')").fetchone()["c"]
            unread_t = conn.execute("SELECT COALESCE(SUM(unread_admin), 0) AS c FROM support_threads").fetchone()["c"]
            unread_dm = conn.execute("SELECT COUNT(*) AS c FROM direct_messages WHERE sender_role NOT IN ('admin', 'moderator', 'moderateur') AND is_read = 0").fetchone()["c"]
        else:
            open_tickets = conn.execute("SELECT COUNT(*) AS c FROM support_threads WHERE user_id = ? AND status IN ('Nouveau', 'En cours')", (uid,)).fetchone()["c"]
            unread_t = conn.execute("SELECT COALESCE(SUM(unread_user), 0) AS c FROM support_threads WHERE user_id = ?", (uid,)).fetchone()["c"]
            unread_dm = conn.execute("SELECT COUNT(*) AS c FROM direct_messages WHERE user_id = ? AND sender_role IN ('admin', 'moderator', 'moderateur') AND is_read = 0", (uid,)).fetchone()["c"]

    k1, k2, k3 = st.columns(3)
    k1.metric("🎫 Tickets actifs", int(open_tickets or 0))
    k2.metric("🔔 Réponses tickets non lues", int(unread_t or 0))
    k3.metric("✉️ Messages directs non lus", int(unread_dm or 0))

    _opts_messaging_py = [f"🎫 Support & Réclamations ({int(unread_t or 0)})", f"✉️ Chat Direct ({int(unread_dm or 0)})", "📢 Annonces & Radar BVMT"]
    _sel_messaging_py = st.selectbox("Messagerie", _opts_messaging_py, key="mob_messaging_py")

    if _opts_messaging_py.index(_sel_messaging_py) == 0:
        if not is_staff:
            with st.expander("➕ Ouvrir une nouvelle demande d'assistance", expanded=False):
                with st.form("new_ticket_form", clear_on_submit=True):
                    c1, c2, c3 = st.columns([2, 1, 1])
                    category = c1.selectbox("Catégorie", ["Passage & Exécution d'ordres", "Portefeuille, Soldes & Dividendes", "Cotations & Données BVMT", "Sécurité & Accès Compte", "Autre demande"])
                    priority = c2.selectbox("Priorité", ["Normale", "Haute", "Urgente"])
                    ticker_ref = c3.text_input("Valeur / Ticker (optionnel)", placeholder="ex: BIAT, SFBT").upper()
                    subject = st.text_input("Objet précis", max_chars=120)
                    body = st.text_area("Décrivez votre demande", height=110)
                    up_file = st.file_uploader("Pièce jointe (PNG, JPG, PDF)", type=["png", "jpg", "jpeg", "pdf"])
                    if st.form_submit_button("Transmettre au desk support", use_container_width=True):
                        if not subject.strip() or not body.strip():
                            st.warning("Veuillez remplir l'objet et le message.")
                        else:
                            now = _now_str()
                            att_path = _save_attachment(up_file)
                            with _get_conn() as conn:
                                cur = conn.execute(
                                    "INSERT INTO support_threads (user_id, user_name, category, priority, ticker_ref, subject, status, unread_user, unread_admin, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, 'Nouveau', 0, 1, ?, ?)",
                                    (uid, user_name, category, priority, ticker_ref.strip(), subject.strip(), now, now),
                                )
                                conn.execute(
                                    "INSERT INTO support_messages (thread_id, sender_role, sender_name, body, attachment_path, created_at) VALUES (?, 'user', ?, ?, ?, ?)",
                                    (cur.lastrowid, user_name, body.strip(), att_path, now),
                                )
                                conn.commit()
                            try:
                                import company_accounting as _ca
                                _cc = _ca.resolve_actor_code(uid, "data/bvmt.db", "CLI")
                                _ca.register_indexed_act("TKT", "SUPPORT", _cc, "SYS-0000", 0.0, "support_threads", str(cur.lastrowid), f"{category}: {subject.strip()}", "nouveau")
                            except Exception:
                                pass
                            st.success("Votre ticket a été enregistré avec succès.")
                            st.rerun()

        f1, f2, f3 = st.columns([2, 1, 1])
        search_q = f1.text_input("🔍 Rechercher (objet, client, ticker, agent...)", key="ticket_search").strip().lower()
        status_filter = f2.selectbox("Statut", ["Tous", "Nouveau", "En cours", "Résolu", "Fermé"], key="ticket_st")
        prio_filter = f3.selectbox("Priorité", ["Toutes", "Urgente", "Haute", "Normale"], key="ticket_pr")

        with _get_conn() as conn:
            threads = conn.execute("SELECT * FROM support_threads ORDER BY unread_admin DESC, updated_at DESC").fetchall() if is_staff else conn.execute("SELECT * FROM support_threads WHERE user_id = ? ORDER BY updated_at DESC", (uid,)).fetchall()

        filtered = [
            t for t in threads
            if (status_filter == "Tous" or t["status"] == status_filter)
            and (prio_filter == "Toutes" or t["priority"] == prio_filter)
            and (not search_q or search_q in f"{t['id']} {t['subject']} {t['user_name']} {t['ticker_ref']} {t['category']} {t['handled_by_name']}".lower())
        ]
        if not filtered:
            st.info("Aucun ticket ne correspond à vos critères.")
        else:
            options = {}
            for t in filtered:
                unread_flag = "🔴 " if ((is_staff and t["unread_admin"] > 0) or (not is_staff and t["unread_user"] > 0)) else ""
                tk_tag = f"[{t['ticker_ref']}] " if t["ticker_ref"] else ""
                handler_tag = f" · Traité par {t['handled_by_name']} ({t['handled_by_role']})" if t["handled_by_name"] else ""
                label = f"{unread_flag}#{t['id']} · {_status_badge(t['status'])} · {tk_tag}{t['subject']} ({t['user_name']} — {t['updated_at']}){handler_tag}"
                options[label] = t["id"]

            selected_tid = options[st.selectbox("Fil de discussion", list(options.keys()))]

            with _get_conn() as conn:
                thread = conn.execute("SELECT * FROM support_threads WHERE id = ?", (selected_tid,)).fetchone()
                msgs = conn.execute("SELECT * FROM support_messages WHERE thread_id = ? ORDER BY id ASC", (selected_tid,)).fetchall()
                if is_staff and thread["unread_admin"] > 0:
                    conn.execute("UPDATE support_threads SET unread_admin = 0 WHERE id = ?", (selected_tid,))
                    conn.commit()
                elif not is_staff and thread["unread_user"] > 0:
                    conn.execute("UPDATE support_threads SET unread_user = 0 WHERE id = ?", (selected_tid,))
                    conn.commit()

            handler_info = (
                f"  \n🛡️ **Traité par :** `{thread['handled_by_name']}` (**{thread['handled_by_role']}**) · _{thread['handled_at']}_"
                if thread["handled_by_name"]
                else "  \n⏳ **Traitement :** _En attente d'affectation à un administrateur ou modérateur_"
            )
            tk_info = f" | Valeur : `{thread['ticker_ref']}`" if thread["ticker_ref"] else ""

            with st.container(border=True):
                st.markdown(
                    f"**Ticket #{thread['id']} — {thread['subject']}**  \n"
                    f"Client : `{thread['user_name']}` | Catégorie : `{thread['category']}` | "
                    f"Priorité : `{thread['priority']}` | Statut : **{_status_badge(thread['status'])}**{tk_info}{handler_info}"
                )

            for m in msgs:
                is_msg_staff = m["sender_role"] in ("admin", "moderator", "moderateur")
                with st.chat_message("assistant" if is_msg_staff else "user"):
                    st.markdown(f"**{'🛡️ Staff βTAQ.AI' if is_msg_staff else '👤 Client'} ({m['sender_name']})** · _{m['created_at']}_")
                    st.write(m["body"])
                    if m["attachment_path"] and os.path.exists(m["attachment_path"]):
                        fname = os.path.basename(m["attachment_path"])
                        with open(m["attachment_path"], "rb") as fp:
                            st.download_button(label=f"📎 Télécharger ({fname})", data=fp.read(), file_name=fname, key=f"dl_{m['id']}")

            macro_text = ADMIN_MACROS[st.selectbox("⚡ Réponse rapide (Macro Staff)", list(ADMIN_MACROS.keys()), key=f"mac_{selected_tid}")] if is_staff else ""

            with st.form(f"reply_ticket_{selected_tid}", clear_on_submit=True):
                reply_txt = st.text_area("Votre réponse", value=macro_text, height=100)
                col_r1, col_r2 = st.columns([2, 1])
                reply_file = col_r1.file_uploader("Joindre un fichier (optionnel)", type=["png", "jpg", "jpeg", "pdf"], key=f"up_rep_{selected_tid}")
                new_status = thread["status"]
                if is_staff:
                    statuses = ["Nouveau", "En cours", "Résolu", "Fermé"]
                    new_status = col_r2.selectbox("Statut après envoi", statuses, index=statuses.index(thread["status"]) if thread["status"] in statuses else 0)

                if st.form_submit_button("Envoyer la réponse", use_container_width=True) and reply_txt.strip():
                    now = _now_str()
                    att_path = _save_attachment(reply_file)
                    with _get_conn() as conn:
                        conn.execute(
                            "INSERT INTO support_messages (thread_id, sender_role, sender_name, body, attachment_path, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                            (selected_tid, role_clean if is_staff else "user", user_name, reply_txt.strip(), att_path, now),
                        )
                        if is_staff:
                            conn.execute(
                                "UPDATE support_threads SET status = ?, unread_user = unread_user + 1, handled_by_name = ?, handled_by_role = ?, handled_at = ?, updated_at = ? WHERE id = ?",
                                (new_status, user_name, staff_title, now, now, selected_tid),
                            )
                        else:
                            conn.execute(
                                "UPDATE support_threads SET status = CASE WHEN status = 'Fermé' THEN 'En cours' ELSE status END, unread_admin = unread_admin + 1, updated_at = ? WHERE id = ?",
                                (now, selected_tid),
                            )
                        conn.commit()
                    st.rerun()

            if is_admin:
                with st.expander("🔒 Administration privée (Admins uniquement) — Purge & Suppression", expanded=False):
                    c_p1, c_p2 = st.columns(2)
                    if c_p1.button("🧹 Purger tous les tickets fermés", use_container_width=True):
                        with _get_conn() as conn:
                            closed_ids = [r["id"] for r in conn.execute("SELECT id FROM support_threads WHERE status = 'Fermé'").fetchall()]
                            if closed_ids:
                                ph = ",".join("?" * len(closed_ids))
                                conn.execute(f"DELETE FROM support_messages WHERE thread_id IN ({ph})", closed_ids)
                                conn.execute(f"DELETE FROM support_threads WHERE id IN ({ph})", closed_ids)
                                conn.commit()
                        st.success(f"{len(closed_ids)} ticket(s) fermé(s) purgé(s).")
                        st.rerun()
                    if c_p2.button("🗑️ Supprimer le ticket sélectionné", use_container_width=True):
                        with _get_conn() as conn:
                            conn.execute("DELETE FROM support_messages WHERE thread_id = ?", (selected_tid,))
                            conn.execute("DELETE FROM support_threads WHERE id = ?", (selected_tid,))
                            conn.commit()
                        st.success(f"Ticket #{selected_tid} supprimé définitivement.")
                        st.rerun()
    if _opts_messaging_py.index(_sel_messaging_py) == 1:
        target_uid, target_uname = uid, user_name
        if is_staff:
            with _get_conn() as conn:
                users_rows = conn.execute(
                    """
                    SELECT u.user_id, u.user_name,
                           COALESCE(SUM(CASE WHEN d.sender_role NOT IN ('admin', 'moderator', 'moderateur') AND d.is_read = 0 THEN 1 ELSE 0 END), 0) AS unread_cnt
                    FROM (SELECT DISTINCT user_id, user_name FROM direct_messages UNION SELECT DISTINCT user_id, user_name FROM support_threads) u
                    LEFT JOIN direct_messages d ON u.user_id = d.user_id
                    GROUP BY u.user_id, u.user_name ORDER BY unread_cnt DESC, u.user_name ASC
                    """
                ).fetchall()
            if not users_rows:
                st.info("Aucun client actif dans la messagerie directe.")
                target_uid = None
            else:
                u_map = {f"{'🔴 ' if r['unread_cnt'] > 0 else ''}{r['user_name']} (ID #{r['user_id']})": (r["user_id"], r["user_name"]) for r in users_rows}
                target_uid, target_uname = u_map[st.selectbox("Sélectionner un client", list(u_map.keys()))]

        if target_uid is not None:
            with _get_conn() as conn:
                dm_rows = conn.execute("SELECT * FROM direct_messages WHERE user_id = ? ORDER BY id ASC LIMIT 100", (int(target_uid),)).fetchall()
                if is_staff:
                    conn.execute("UPDATE direct_messages SET is_read = 1 WHERE user_id = ? AND sender_role NOT IN ('admin', 'moderator', 'moderateur') AND is_read = 0", (int(target_uid),))
                else:
                    conn.execute("UPDATE direct_messages SET is_read = 1 WHERE user_id = ? AND sender_role IN ('admin', 'moderator', 'moderateur') AND is_read = 0", (int(target_uid),))
                conn.commit()

            with st.container(height=360, border=True):
                if not dm_rows:
                    st.caption("Démarrez une conversation instantanée avec le desk βTAQ.AI (contact@btaq.tn).")
                else:
                    for dm in dm_rows:
                        is_from_staff = dm["sender_role"] in ("admin", "moderator", "moderateur")
                        with st.chat_message("assistant" if is_from_staff else "user"):
                            st.markdown(f"**{dm['sender_name']}** · _{dm['created_at']}_")
                            st.write(dm["body"])

            prompt = st.chat_input(f"Écrire à {target_uname if is_staff else 'Support βTAQ.AI'}...")
            if prompt and prompt.strip():
                with _get_conn() as conn:
                    conn.execute(
                        "INSERT INTO direct_messages (user_id, user_name, sender_role, sender_name, body, is_read, created_at) VALUES (?, ?, ?, ?, ?, 0, ?)",
                        (int(target_uid), target_uname, role_clean if is_staff else "user", user_name, prompt.strip(), _now_str()),
                    )
                    conn.commit()
                st.rerun()

            if is_admin and dm_rows:
                with st.expander("🔒 Administration privée (Admins uniquement) — Supprimer ou purger le Chat Direct", expanded=False):
                    c_d1, c_d2 = st.columns([2, 1])
                    msg_map = {f"#{d['id']} [{d['created_at']}] {d['sender_name']} : {d['body'][:45]}...": d["id"] for d in dm_rows}
                    sel_msg_id = msg_map[c_d1.selectbox("Choisir un message à supprimer", list(msg_map.keys()), key=f"del_dm_sel_{target_uid}")]
                    if c_d1.button("🗑️ Supprimer ce message", use_container_width=True, key=f"btn_del_dm_{target_uid}"):
                        with _get_conn() as conn:
                            conn.execute("DELETE FROM direct_messages WHERE id = ?", (sel_msg_id,))
                            conn.commit()
                        st.success("Message supprimé.")
                        st.rerun()
                    if c_d2.button(f"🧹 Purger tout le chat ({target_uname})", use_container_width=True, key=f"btn_purge_dm_{target_uid}"):
                        with _get_conn() as conn:
                            conn.execute("DELETE FROM direct_messages WHERE user_id = ?", (int(target_uid),))
                            conn.commit()
                        st.success(f"Conversation avec {target_uname} purgée.")
                        st.rerun()

    if _opts_messaging_py.index(_sel_messaging_py) == 2:
        if is_staff:
            with st.expander("📣 Diffuser une note de marché ou le Radar BVMT", expanded=True):
                c_btn1, c_btn2 = st.columns(2)
                if c_btn1.button("⚡ Générer le Radar BVMT du jour", use_container_width=True):
                    radar = generate_daily_recap_and_radar()
                    st.session_state["draft_ann_title"] = f"Radar BVMT — {radar['date']}"
                    st.session_state["draft_ann_body"] = radar["summary"]
                if c_btn2.button("🧹 Vider le brouillon", use_container_width=True):
                    st.session_state.pop("draft_ann_title", None)
                    st.session_state.pop("draft_ann_body", None)

                with st.form("publish_announcement_form", clear_on_submit=True):
                    ca1, ca2, ca3 = st.columns([2, 1, 1])
                    ann_title = ca1.text_input("Titre", value=st.session_state.get("draft_ann_title", ""))
                    ann_cat = ca2.selectbox("Rubrique", ["Radar Quotidien", "Marché BVMT", "Dividendes & OST", "Maintenance"])
                    ann_pin = ca3.checkbox("Épingler en haut", value=True)
                    ann_body = st.text_area("Contenu (Markdown supporté)", value=st.session_state.get("draft_ann_body", ""), height=150)
                    if st.form_submit_button("Publier à tous les investisseurs", use_container_width=True) and ann_title.strip() and ann_body.strip():
                        with _get_conn() as conn:
                            conn.execute(
                                "INSERT INTO platform_announcements (title, category, is_pinned, body, created_at) VALUES (?, ?, ?, ?, ?)",
                                (ann_title.strip(), ann_cat, 1 if ann_pin else 0, ann_body.strip(), _now_str()),
                            )
                            conn.commit()
                        st.session_state.pop("draft_ann_title", None)
                        st.session_state.pop("draft_ann_body", None)
                        st.success("Note publiée sur le fil officiel.")
                        st.rerun()

        with _get_conn() as conn:
            anns = conn.execute("SELECT * FROM platform_announcements ORDER BY is_pinned DESC, id DESC LIMIT 25").fetchall()

        if not anns:
            st.info("Aucune note de marché ou annonce publiée.")
        else:
            for a in anns:
                with st.container(border=True):
                    st.markdown(f"#### {'📌 Épinglé · ' if a['is_pinned'] else ''}[{a['category']}] {a['title']}")
                    st.caption(f"Publié le {a['created_at']}")
                    st.markdown(a["body"])

