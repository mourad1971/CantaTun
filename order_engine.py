from compliance_footer import render_pedagogical_notice as _render_ped_notice
import sqlite3
from datetime import datetime, timedelta
import streamlit as st

ORDER_DEFINITIONS = {
    "MARCHE": {
        "titre": "Ordre au Marché (ATP — À Tout Prix)",
        "definition": "Ordre exécuté immédiatement au meilleur cours disponible sur la BVMT au moment de sa saisie.",
        "avantage": "Garantit l'exécution immédiate de la transaction.",
        "risque": "Prix d'exécution non maîtrisé sur les valeurs peu liquides.",
        "exemple": "Achat de 50 actions SFBT au marché : exécution immédiate au dernier cours coté."
    },
    "LIMITE": {
        "titre": "Ordre à Cours Limité",
        "definition": "Ordre avec un prix maximum à l'achat ou minimum à la vente. Reste en attente tant que ce seuil n'est pas atteint.",
        "avantage": "Maîtrise totale du prix d'entrée ou de sortie.",
        "risque": "Exécution non garantie si le cours n'atteint pas le seuil fixé.",
        "exemple": "BIAT à 98,000 DT : achat limité à 95,000 DT exécuté uniquement si le cours descend à 95,000 DT ou moins."
    },
    "STOP_LOSS": {
        "titre": "Ordre Stop-Loss (Seuil de déclenchement)",
        "definition": "Ordre de protection qui déclenche automatiquement la vente si le cours franchit à la baisse un seuil critique.",
        "avantage": "Limite automatiquement les pertes en cas de chute brutale.",
        "risque": "Peut se déclencher sur une baisse passagère avant un rebond.",
        "exemple": "Action achetée à 14,000 DT avec un Stop-Loss à 12,800 DT pour plafonner la perte."
    },
    "TRAILING_STOP": {
        "titre": "Ordre Évolutif (Trailing Stop)",
        "definition": "Stop-Loss intelligent qui remonte automatiquement avec le cours en gardant un écart fixe (%). Si le cours baisse, le seuil reste figé et déclenche la vente s'il est touché.",
        "avantage": "Laisse courir les gains tout en sécurisant automatiquement les bénéfices.",
        "risque": "Une respiration normale du cours peut déclencher la vente si l'écart (%) est trop serré.",
        "exemple": "Action à 20,000 DT, écart 5 % (seuil 19,000 DT). Si elle monte à 24,000 DT, le seuil remonte à 22,800 DT."
    },
    "DCA": {
        "titre": "DCA (Investissement Programmé)",
        "definition": "Stratégie consistant à investir automatiquement un montant fixe en Dinars Tunisiens (DT) à intervalle régulier, quel que soit le cours.",
        "avantage": "Élimine le stress et lisse le prix d'achat moyen (PRU).",
        "risque": "Moins performant qu'un achat en une fois si le marché monte en ligne droite.",
        "exemple": "300 DT investis chaque mois sur Poulina : plus d'actions achetées quand le cours baisse, moins quand il monte."
    }
}

@st.dialog("Comprendre ce type d'ordre", width="large")
def show_order_help_modal(order_key: str):
    info = ORDER_DEFINITIONS.get(order_key)
    if not info:
        return
    st.subheader(f"📘 {info['titre']}")
    st.markdown(f"**Définition :** {info['definition']}")
    c1, c2 = st.columns(2)
    c1.success(f"**✅ Point fort :**\n\n{info['avantage']}")
    c2.warning(f"**⚠️ Vigilance :**\n\n{info['risque']}")
    st.info(f"**💡 Exemple BVMT :**\n\n{info['exemple']}")

def compute_tunisian_fees(gross_amount: float, broker_fee_pct: float = 0.80, bvmt_pct: float = 0.15):
    fees_ib = round(gross_amount * (broker_fee_pct / 100.0), 3)
    fees_bvmt = round(gross_amount * (bvmt_pct / 100.0), 3)
    tva_19 = round((fees_ib + fees_bvmt) * 0.19, 3)
    total_fees = round(fees_ib + fees_bvmt + tva_19, 3)
    return {
        "gross": round(gross_amount, 3), "ib": fees_ib, "bvmt": fees_bvmt, "tva": tva_19,
        "total_fees": total_fees, "net_buy": round(gross_amount + total_fees, 3), "net_sell": round(gross_amount - total_fees, 3)
    }

def init_order_tables(db_path: str):
    conn = sqlite3.connect(db_path, timeout=20.0)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS virtual_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, ticker TEXT NOT NULL,
            side TEXT NOT NULL, order_type TEXT NOT NULL, quantity INTEGER, limit_price REAL,
            trailing_pct REAL, highest_price REAL, dca_amount_tnd REAL, dca_frequency_days INTEGER,
            next_execution_date TEXT, executed_price REAL, total_fees REAL DEFAULT 0,
            status TEXT DEFAULT 'PENDING', created_at TEXT NOT NULL, executed_at TEXT
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_vo_user_status ON virtual_orders(account_id, status)")
    conn.execute("DELETE FROM virtual_orders WHERE status = 'CANCELLED'")
    conn.execute("""
        DELETE FROM virtual_orders WHERE status = 'EXECUTED' AND id NOT IN (
            SELECT id FROM virtual_orders v2 WHERE v2.account_id = virtual_orders.account_id AND v2.status = 'EXECUTED' ORDER BY id DESC LIMIT 5
        )
    """)
    conn.commit()
    conn.close()

def _book_transaction_to_virtual_account(conn, user_id: int, ticker: str, side: str, qty: int, price: float, broker_pct: float) -> bool:
    """Débite/crédite réellement virtual_accounts et insère dans virtual_transactions."""
    acc = conn.execute("SELECT cash_balance FROM virtual_accounts WHERE user_id = ?", (user_id,)).fetchone()
    if not acc:
        return False
    cash = float(acc[0])
    f = compute_tunisian_fees(qty * price, broker_pct)
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    db_side = "ACHAT" if side == "BUY" else "VENTE"

    if side == "BUY":
        if cash < f["net_buy"]:
            return False
        new_cash = round(cash - f["net_buy"], 3)
        net_amt = f["net_buy"]
    else:
        pos_row = conn.execute("SELECT COALESCE(SUM(CASE WHEN side='ACHAT' THEN qty ELSE -qty END), 0) FROM virtual_transactions WHERE user_id = ? AND ticker = ?", (user_id, ticker)).fetchone()
        held = int(pos_row[0] or 0)
        if held < qty:
            return False
        new_cash = round(cash + f["net_sell"], 3)
        net_amt = f["net_sell"]

    conn.execute("UPDATE virtual_accounts SET cash_balance = ?, updated_at = ? WHERE user_id = ?", (new_cash, now_s, user_id))
    conn.execute("""
        INSERT INTO virtual_transactions (user_id, exec_date, ticker, side, qty, price, gross_amount, total_fees, net_amount)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (user_id, now_s, ticker, db_side, qty, price, f["gross"], f["total_fees"], net_amt))
    return True

def run_auto_execution_engine(db_path: str, current_prices: dict):
    init_order_tables(db_path)
    conn = sqlite3.connect(db_path, timeout=20.0)
    conn.row_factory = sqlite3.Row; cur = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    today_date = datetime.now().date()
    executed_count = 0

    cur.execute("SELECT * FROM virtual_orders WHERE status IN ('PENDING', 'ACTIVE_DCA')")
    
    orders = [dict(r) for r in cur.fetchall()]

    for o in orders:
        price = current_prices.get(o["ticker"])
        if not price:
            continue
        acc_row = cur.execute("SELECT broker_fee_pct FROM virtual_accounts WHERE user_id = ?", (o.get("user_id") or o.get("account_id") or 1,)).fetchone()
        broker_pct = float(acc_row[0]) if (acc_row and acc_row[0] is not None) else 0.80
        otype, side, should_exec = o["order_type"], o["side"], False

        if otype == "LIMITE" and ((side == "BUY" and price <= o["limit_price"]) or (side == "SELL" and price >= o["limit_price"])):
            should_exec = True
        elif otype == "STOP_LOSS" and side == "SELL" and price <= o["limit_price"]:
            should_exec = True
        elif otype == "TRAILING_STOP":
            highest = max(o["highest_price"] or price, price)
            new_stop = round(highest * (1 - o["trailing_pct"] / 100.0), 3)
            cur.execute("UPDATE virtual_orders SET highest_price = ?, limit_price = ? WHERE id = ?", (highest, new_stop, o["id"]))
            if price <= new_stop:
                should_exec = True
        elif otype == "DCA" and o["next_execution_date"]:
            if today_date >= datetime.strptime(o["next_execution_date"], "%Y-%m-%d").date():
                qty = int(o["dca_amount_tnd"] // price)
                if qty > 0 and _book_transaction_to_virtual_account(conn, o.get("user_id") or o.get("account_id") or 1, o["ticker"], "BUY", qty, price, broker_pct):
                    fees = compute_tunisian_fees(qty * price, broker_pct)["total_fees"]
                    next_c = (today_date + timedelta(days=o["dca_frequency_days"])).strftime("%Y-%m-%d")
                    cur.execute("INSERT INTO virtual_orders (account_id, ticker, side, order_type, quantity, executed_price, total_fees, status, created_at, executed_at) VALUES (?, ?, 'BUY', 'DCA_EXEC', ?, ?, ?, 'EXECUTED', ?, ?)", (o.get("user_id") or o.get("account_id") or 1, o["ticker"], qty, price, fees, now_str, now_str))
                    cur.execute("UPDATE virtual_orders SET next_execution_date = ? WHERE id = ?", (next_c, o["id"]))
                    executed_count += 1

        if should_exec:
            if _book_transaction_to_virtual_account(conn, o.get("user_id") or o.get("account_id") or 1, o["ticker"], side, o["quantity"], price, broker_pct):
                fees = compute_tunisian_fees(o["quantity"] * price, broker_pct)["total_fees"]
                cur.execute("UPDATE virtual_orders SET status = 'EXECUTED', executed_price = ?, total_fees = ?, executed_at = ? WHERE id = ?", (price, fees, now_str, o["id"]))
                executed_count += 1

    conn.commit()
    conn.close()
    return executed_count

def render_advanced_order_ticket(db_path: str, user_id: int, tickers_list: list):
    init_order_tables(db_path)
    conn = sqlite3.connect(db_path, timeout=20.0)
    prices = {}
    for t in tickers_list:
        r = conn.execute("SELECT close FROM prices WHERE ticker = ? ORDER BY date DESC LIMIT 1", (t,)).fetchone()
        if r and r[0] is not None:
            prices[t] = float(r[0])
    acc = conn.execute("SELECT cash_balance, broker_fee_pct FROM virtual_accounts WHERE user_id = ?", (user_id,)).fetchone()
    conn.close()
    if not prices:
        prices = {t: 15.0 for t in tickers_list}
    cash_avail = float(acc[0]) if (acc and acc[0] is not None) else 50000.0
    broker_pct = float(acc[1]) if (acc and len(acc) > 1 and acc[1] is not None) else 0.80

    run_auto_execution_engine(db_path, prices)
    if False:
        st.toast("⚡ Ordre(s) programmé(s) exécuté(s) et comptabilisé(s) !", icon="✅")

    st.subheader("⚡ Ordres Avancés, Évolutifs (Trailing Stop) & DCA Programmé")
    st.caption(f"Liquidités disponibles sur votre Compte Virtuel : **{cash_avail:,.3f} DT** | Courtage : **{broker_pct:.2f} %**")

    c1, c2 = st.columns(2)
    sorted_t = sorted(list(prices.keys()))
    ticker = c1.selectbox("Valeur cotée (BVMT)", sorted_t, index=sorted_t.index("BIAT") if "BIAT" in sorted_t else 0, key="adv_tk")
    current_price = prices[ticker]
    side = c2.radio("Sens", ["BUY", "SELL"], format_func=lambda x: "🟢 Achat" if x == "BUY" else "🔴 Vente", horizontal=True, key="adv_sd")
    st.caption(f"Dernier cours **{ticker}** : **{current_price:.3f} DT**")

    labels = {"MARCHE": "Marché", "LIMITE": "Limite", "STOP_LOSS": "Stop-Loss", "TRAILING_STOP": "Évolutif", "DCA": "DCA"}
    st.markdown("**Type d'ordre**")
    st.session_state.setdefault("sel_ord_type", "TRAILING_STOP")
    col_seg, col_help = st.columns([0.75, 0.25], vertical_alignment="center")
    with col_seg:
        choix = st.segmented_control(
            "Type d'ordre",
            options=list(labels.keys()),
            default=st.session_state["sel_ord_type"],
            format_func=lambda k: labels[k],
            label_visibility="collapsed",
            key="seg_order_type"
        )
        if choix:
            st.session_state["sel_ord_type"] = choix
    with col_help:
        if st.button("ℹ️ Définition de l'ordre", type="secondary", width='stretch', key="btn_def_sober"):
            show_order_help_modal(st.session_state["sel_ord_type"])
    stype = st.session_state["sel_ord_type"]
    qty, lprice, tpct, dca_amt, dca_frq = 0, current_price, 0.0, 0.0, 30

    if stype == "MARCHE":
        qty = st.number_input("Quantité", min_value=1, value=10, step=1, key="qm")
        gross = qty * current_price
    elif stype == "LIMITE":
        cq, cp = st.columns(2)
        qty = cq.number_input("Quantité", min_value=1, value=10, step=1, key="ql")
        lprice = cp.number_input("Cours limite (DT)", min_value=0.010, value=float(current_price), step=0.010, format="%.3f", key="pl")
        gross = qty * lprice
    elif stype == "STOP_LOSS":
        cq, cp = st.columns(2)
        qty = cq.number_input("Quantité à protéger", min_value=1, value=10, step=1, key="qs")
        lprice = cp.number_input("Seuil Stop (DT)", min_value=0.010, value=round(current_price * 0.95, 3), step=0.010, format="%.3f", key="ps")
        gross = qty * lprice
    elif stype == "TRAILING_STOP":
        cq, ct = st.columns(2)
        qty = cq.number_input("Quantité à suivre", min_value=1, value=10, step=1, key="qt")
        tpct = ct.slider("Écart suiveur (%)", 1.0, 20.0, 5.0, 0.5, key="pct")
        lprice = round(current_price * (1 - tpct / 100.0), 3)
        st.info(f"Seuil de protection initial : **{lprice:.3f} DT** (remontera automatiquement si {ticker} progresse).")
        gross = qty * current_price
    elif stype == "DCA":
        if side == "SELL":
            st.warning("Le DCA s'utilise uniquement à l'achat.")
        cm, cf = st.columns(2)
        dca_amt = cm.number_input("Budget périodique (DT)", min_value=50.0, value=300.0, step=50.0, key="adca")
        dca_frq = cf.selectbox("Fréquence", [7, 14, 30], format_func=lambda d: {7: "Chaque semaine", 14: "Toutes les 2 semaines", 30: "Chaque mois"}[d], key="fdca")
        qty = int(dca_amt // current_price)
        gross = qty * current_price
        st.caption(f"Au cours actuel, cela achètera environ **{qty} actions** par échéance.")

    if gross > 0:
        fees = compute_tunisian_fees(gross, broker_pct)
        net_val = fees["net_buy"] if side == "BUY" else fees["net_sell"]
        st.caption(f"Brut : **{fees['gross']:.3f} DT** | Courtage ({broker_pct:.2f}%) : **{fees['ib']:.3f} DT** + BVMT : **{fees['bvmt']:.3f} DT** + TVA (19%) : **{fees['tva']:.3f} DT** → **Net : {net_val:.3f} DT**")

    if st.button("✅ Valider et transmettre l'ordre", type="primary", width='stretch', key="sub_adv"):
        conn = sqlite3.connect(db_path, timeout=20.0)
        now_s, tod_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S"), datetime.now().strftime("%Y-%m-%d")
        if stype == "MARCHE":
            if _book_transaction_to_virtual_account(conn, user_id, ticker, side, qty, current_price, broker_pct):
                fees = compute_tunisian_fees(qty * current_price, broker_pct)["total_fees"]
                conn.execute("INSERT INTO virtual_orders (account_id, ticker, side, order_type, quantity, executed_price, total_fees, status, created_at, executed_at) VALUES (?, ?, ?, 'MARCHE', ?, ?, ?, 'EXECUTED', ?, ?)", (user_id, ticker, side, qty, current_price, fees, now_s, now_s))
                st.success("Ordre exécuté et comptabilisé dans votre portefeuille !")
            else:
                st.error("Solde liquidités ou quantité détenue insuffisante.")
        elif stype == "DCA":
            conn.execute("INSERT INTO virtual_orders (account_id, ticker, side, order_type, dca_amount_tnd, dca_frequency_days, next_execution_date, status, created_at) VALUES (?, ?, 'BUY', 'DCA', ?, ?, ?, 'ACTIVE_DCA', ?)", (user_id, ticker, dca_amt, dca_frq, tod_s, now_s))
            st.success(f"Plan DCA activé sur {ticker}.")
        else:
            conn.execute("INSERT INTO virtual_orders (account_id, ticker, side, order_type, quantity, limit_price, trailing_pct, highest_price, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?)", (user_id, ticker, side, stype, qty, lprice, tpct, current_price, now_s))
            st.success("Ordre placé sous surveillance automatique.")
        conn.commit()
        conn.close()
        pass

    st.markdown("### 📋 Carnet d'Ordres Programmés")
    _opts_order_engine_py = ["🟡 Ordres Actifs (En surveillance)", "📜 Historique des Exécutions"]
    _sel_order_engine_py = st.selectbox("Carnet d'Ordres", _opts_order_engine_py, key="mob_order_engine_py")
    conn = sqlite3.connect(db_path, timeout=20.0)
    actifs = conn.execute("SELECT id, ticker, side, order_type, quantity, limit_price, dca_amount_tnd, next_execution_date, status FROM virtual_orders WHERE account_id = ? AND status IN ('PENDING', 'ACTIVE_DCA') ORDER BY id DESC", (user_id,)).fetchall()
    hist = conn.execute("SELECT id, ticker, side, order_type, quantity, executed_price, total_fees, status FROM virtual_orders WHERE account_id = ? AND status IN ('EXECUTED', 'CANCELLED') ORDER BY id DESC LIMIT 15", (user_id,)).fetchall()
    conn.close()

    if _opts_order_engine_py.index(_sel_order_engine_py) == 0:
        if not actifs:
            st.info("Aucun ordre actif en attente.")
        else:
            for oid, tk, sd, ot, qt, lp, dca_a, dca_d, stt in actifs:
                badge = "🔵 DCA ACTIF" if stt == "ACTIVE_DCA" else "🟡 EN ATTENTE"
                det = f"Seuil: {lp:.3f} DT" if lp else f"DCA: {dca_a:.0f} DT (Prochain: {dca_d})"
                cr, ca = st.columns([4, 1])
                cr.markdown(f"**#{oid}** | {badge} | **{tk}** ({sd} - {ot}) | Qté: {qt or '-'} | {det}")
                if ca.button("Supprimer", key=f"can_{oid}"):
                    conn = sqlite3.connect(db_path, timeout=20.0)
                    conn.execute("DELETE FROM virtual_orders WHERE id = ?", (oid,))
                    conn.commit()
                    conn.close()
                    pass

    if _opts_order_engine_py.index(_sel_order_engine_py) == 1:
        if not hist:
            st.caption("Aucun ordre exécuté récemment.")
        else:
            for oid, tk, sd, ot, qt, ep, tf, stt in hist:
                px = f"à {ep:.3f} DT" if ep else ""
                st.markdown(f"**#{oid}** | 🟢 EXÉCUTÉ | **{tk}** ({sd} - {ot}) | Qté: {qt or '-'} {px} | Frais: {tf:.3f} DT")




    _render_ped_notice()

def process_due_scheduled_orders(db_path: str = "data/bvmt.db") -> int:
    import sqlite3, html as _ht
    from datetime import datetime, timezone, timedelta
    import alert_dispatcher as _ad
    now_tn = datetime.now(timezone(timedelta(hours=1))).strftime("%Y-%m-%d %H:%M")
    con = sqlite3.connect(db_path, timeout=15)
    con.execute("CREATE TABLE IF NOT EXISTS broker_scheduled_orders (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, account_id INTEGER, broker_email TEXT, sent_at TEXT, send_at TEXT, order_body TEXT, auth_hash TEXT, status TEXT)")
    due = con.execute("SELECT id, user_id, broker_email, order_body, auth_hash FROM broker_scheduled_orders WHERE status='PLANIFIE' AND send_at<=?", (now_tn,)).fetchall()
    sent_cnt = 0
    for oid, uid, bmail, obody, ahash in due:
        cur = con.execute("UPDATE broker_scheduled_orders SET status='EN_COURS' WHERE id=? AND status='PLANIFIE'", (oid,))
        con.commit()
        if cur.rowcount != 1:
            continue
        u = con.execute("SELECT username FROM users WHERE id=?", (uid,)).fetchone()
        uname = u[0] if u else "Client"
        ok, _ = _ad.send_alert_email(bmail, f"[ORDRE BVMT AUTHENTIFIE #{ahash}] {uname}", f"<pre style='font-family:monospace;white-space:pre-wrap;background:#F8FAFC;padding:12px;border-left:4px solid #D4AF37;'>{_ht.escape(str(obody))}</pre>")
        con.execute("UPDATE broker_scheduled_orders SET status=? WHERE id=?", ("ENVOYE" if ok else "ERREUR", oid))
        con.commit()
        if ok: sent_cnt += 1
    con.close()
    return sent_cnt
