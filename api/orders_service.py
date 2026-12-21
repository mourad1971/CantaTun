import db as _core_db
def _ex_db(uid=None, ex='BVMT'):
    tag = str(uid).split(':')[-1] if (uid and ':' in str(uid)) else ex
    return str(_core_db.resolve_exchange_db(tag))
"""Service complet du Module Portefeuille Reel BVMT pour mobile."""
import sqlite3, hashlib, html as _ht
from datetime import datetime, timezone, timedelta
import alert_dispatcher, analytics as an, market_sync
from api.helpers import clean

DB_PATH = "data/bvmt.db"

def _now_tn() -> datetime:
    return datetime.now(timezone(timedelta(hours=1)))

def _session_status() -> dict:
    n = _now_tn()
    open_ok = (n.weekday() < 5) and ((9, 0) <= (n.hour, n.minute) <= (14, 10))
    return {"open": open_ok, "time_tunis": n.strftime("%H:%M"), "label": f"Seance BVMT : {'OUVERTE' if open_ok else 'FERMEE'} ({n.strftime('%H:%M')} Tunis)"}

def _last_prices() -> dict:
    px = {}
    for x in market_sync.fetch_optiq_market_snapshot():
        tk = str(x.get("ticker") or (x.get("referentiel") or {}).get("ticker") or "").upper()
        val = float(x.get("last") or x.get("close") or 0)
        if tk and val > 0: px[tk] = val
    return px

def get_portfolio_dashboard(user_id: int) -> dict:
    con = sqlite3.connect(_ex_db(locals().get('user_id')))
    accs = con.execute("SELECT id, account_name, envelope, broker, cash_dt FROM real_accounts WHERE user_id=?", (user_id,)).fetchall()
    lpx, out_accs = _last_prices(), []
    for aid, name, env, brk, cash in accs:
        txs = con.execute("SELECT id, tx_date, ticker, side, qty, price, fees, note FROM real_transactions WHERE account_id=? ORDER BY tx_date DESC, id DESC", (aid,)).fetchall()
        pos_q, pos_cost = {}, {}
        for _, _, tk, side, q, px, fe, _ in reversed(txs):
            q, px, fe = float(q), float(px), float(fe or 0)
            if side == "ACHAT":
                pos_cost[tk] = pos_cost.get(tk, 0.0) + q * px + fe; pos_q[tk] = pos_q.get(tk, 0.0) + q
            elif pos_q.get(tk, 0.0) > 0:
                pru = pos_cost[tk] / pos_q[tk]; pos_q[tk] = max(0.0, pos_q[tk] - q); pos_cost[tk] = pos_q[tk] * pru
        positions, val_titres, cost_total = [], 0.0, 0.0
        for tk, q in pos_q.items():
            if q <= 1e-6: continue
            pru = pos_cost[tk] / q
            cur = lpx.get(tk) or (float(an.load_prices(tk)["close"].iloc[-1]) if not an.load_prices(tk).empty else pru)
            val, cst = q * cur, pos_cost[tk]; pnl = val - cst; val_titres += val; cost_total += cst
            positions.append({"ticker": tk, "qty": round(q, 2), "pru": round(pru, 3), "price": round(cur, 3), "value_dt": round(val, 3), "pnl_dt": round(pnl, 3), "pnl_pct": round((pnl / cst * 100.0) if cst > 0 else 0.0, 2)})
        orders = [{"id": r[0], "ref_code": r[1], "created_at": r[2], "ticker": r[3], "side": r[4], "modality": r[5], "validity": r[6], "qty": r[7], "price": r[8], "gross_dt": r[9], "fees_ttc_dt": r[10], "net_dt": r[11], "broker_email": r[12], "status": r[13]} for r in con.execute("SELECT id, ref_code, created_at, ticker, side, modality, validity, qty, price, gross_dt, fees_ttc_dt, net_dt, broker_email, status FROM rp_order_blotter WHERE account_id=? ORDER BY id DESC LIMIT 40", (aid,)).fetchall()]
        sched = [{"id": r[0], "broker_email": r[1], "send_at": r[2], "auth_hash": r[3], "status": r[4], "order_body": r[5]} for r in con.execute("SELECT id, broker_email, send_at, auth_hash, status, order_body FROM broker_scheduled_orders WHERE account_id=? ORDER BY id DESC LIMIT 20", (aid,)).fetchall()]
        cash_mvs = [{"id": r[0], "ref_index": r[1], "mv_date": r[2], "mv_type": r[3], "amount": r[4], "cash_after": r[5]} for r in con.execute("SELECT id, ref_index, mv_date, mv_type, amount, cash_after FROM real_cash_movements WHERE account_id=? ORDER BY id DESC LIMIT 30", (aid,)).fetchall()]
        cash_v = round(float(cash or 0), 3)
        out_accs.append({"id": aid, "account_name": name, "envelope": env, "broker": brk, "cash_dt": cash_v, "titres_dt": round(val_titres, 3), "total_dt": round(cash_v + val_titres, 3), "pnl_dt": round(val_titres - cost_total, 3), "positions": positions, "orders": orders, "scheduled": sched, "cash_movements": cash_mvs})
    con.close()
    return clean({"session": _session_status(), "accounts": out_accs})

def simulate_order(ticker: str, side: str, qty: float, price: float, modality: str = "LIMITE") -> dict:
    tk, sd = ticker.strip().upper(), side.strip().upper()
    if price <= 0 or modality.upper().startswith("ATP"):
        lpx = _last_prices()
        price = lpx.get(tk) or (float(an.load_prices(tk)["close"].iloc[-1]) if not an.load_prices(tk).empty else 0.0)
    brut = round(float(qty) * float(price), 3)
    broker_bvmt = round(max(1.0, brut * 0.0055), 3); tva = round(broker_bvmt * 0.19, 3); fees_ttc = round(broker_bvmt + tva, 3)
    net = round(-(brut + fees_ttc) if sd == "ACHAT" else max(0.0, brut - fees_ttc), 3)
    return clean({"ticker": tk, "side": sd, "modality": modality, "qty": qty, "price": round(price, 3), "gross_dt": brut, "broker_bvmt_dt": broker_bvmt, "tva_dt": tva, "fees_ttc_dt": fees_ttc, "net_dt": net})

def create_or_send_order(user_id: int, account_id: int, ticker: str, side: str, qty: float, price: float, modality: str, validity: str, broker_email: str, send_at: str | None = None) -> dict:
    sim = simulate_order(ticker, side, qty, price, modality); now = _now_tn(); con = sqlite3.connect(_ex_db(locals().get('user_id')), timeout=15)
    acc = con.execute("SELECT account_name, broker, cash_dt FROM real_accounts WHERE id=? AND user_id=?", (account_id, user_id)).fetchone()
    if not acc: con.close(); raise ValueError("Compte reel introuvable.")
    if sim["side"] == "ACHAT" and float(acc[2] or 0) < abs(sim["net_dt"]): con.close(); raise ValueError("Provision especes insuffisante.")
    nid = (con.execute("SELECT COALESCE(MAX(id),0) FROM rp_order_blotter").fetchone()[0] or 0) + 1
    ref = f"ORD-{now.year}-{nid:04d}"
    ah = hashlib.sha256(f"{ref}|{sim['ticker']}|{sim['qty']}|{sim['price']}|{now.isoformat()}".encode()).hexdigest()[:12].upper()
    slip = f"ORDRE BVMT {ref} | {sim['side']} {sim['qty']} {sim['ticker']} @ {sim['price']:.3f} DT ({modality} / {validity}) | Net: {sim['net_dt']:+.3f} DT | Certificat: AUTH-BTAQ-{ah} | Verif: https://btaq.tn{ah}&ref={ref}"
    is_sched = bool(send_at and send_at.strip() > now.strftime("%Y-%m-%d %H:%M"))
    status = "PLANIFIE" if is_sched else "ENVOYE"
    con.execute("INSERT INTO rp_order_blotter (account_id, ref_code, created_at, sent_at, broker_dest, broker_email, side, ticker, label, qty, price, modality, validity, gross_dt, broker_bvmt_dt, tva_dt, fees_ttc_dt, net_dt, status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (account_id, ref, now.strftime("%Y-%m-%d %H:%M:%S"), now.strftime("%Y-%m-%d %H:%M:%S"), acc[1], broker_email.strip(), sim["side"], sim["ticker"], sim["ticker"], sim["qty"], sim["price"], modality, validity, sim["gross_dt"], sim["broker_bvmt_dt"], sim["tva_dt"], sim["fees_ttc_dt"], sim["net_dt"], status))
    if is_sched:
        con.execute("INSERT INTO broker_scheduled_orders (user_id, account_id, broker_email, send_at, order_body, auth_hash, status) VALUES (?,?,?,?,?,?,?)", (user_id, account_id, broker_email.strip(), send_at.strip(), slip, ah, "PLANIFIE"))
        con.commit(); con.close(); return {"ok": True, "ref_code": ref, "status": "PLANIFIE", "send_at": send_at.strip(), "auth_hash": ah}
    ok, msg = alert_dispatcher.send_alert_email(broker_email.strip(), f"[ORDRE BVMT {ref} #{ah}] {sim['side']} {sim['ticker']}", f"<pre style='font-family:monospace;white-space:pre-wrap;background:#F8FAFC;padding:12px;border-left:4px solid #D4AF37;'>{_ht.escape(slip)}</pre>")
    if ok:
        con.execute("INSERT INTO real_transactions (account_id, tx_date, ticker, side, qty, price, fees, note, created_at) VALUES (?,?,?,?,?,?,?,?,?)", (account_id, now.strftime("%Y-%m-%d"), sim["ticker"], sim["side"], sim["qty"], sim["price"], sim["fees_ttc_dt"], f"Ordre {ref} #{ah}", now.strftime("%Y-%m-%d %H:%M:%S")))
        con.execute("UPDATE real_accounts SET cash_dt = cash_dt + ? WHERE id=?", (-abs(sim["net_dt"]) if sim["side"] == "ACHAT" else abs(sim["net_dt"]), account_id))
    else: con.execute("UPDATE rp_order_blotter SET status='ERREUR' WHERE ref_code=?", (ref,))
    con.commit(); con.close(); return {"ok": ok, "ref_code": ref, "status": "ENVOYE" if ok else "ERREUR", "message": msg, "auth_hash": ah}

def cancel_scheduled_order(user_id: int, sched_id: int) -> dict:
    con = sqlite3.connect(_ex_db(locals().get('user_id')), timeout=15)
    cur = con.execute("UPDATE broker_scheduled_orders SET status='ANNULE' WHERE id=? AND user_id=? AND status='PLANIFIE'", (sched_id, user_id))
    con.commit(); con.close(); return {"ok": cur.rowcount == 1}

def add_cash_movement(user_id: int, account_id: int, mv_type: str, amount: float) -> dict:
    now = _now_tn(); con = sqlite3.connect(_ex_db(locals().get('user_id')), timeout=15)
    acc = con.execute("SELECT broker, cash_dt FROM real_accounts WHERE id=? AND user_id=?", (account_id, user_id)).fetchone()
    if not acc: con.close(); raise ValueError("Compte introuvable.")
    before = float(acc[1] or 0); delta = abs(float(amount)) if mv_type.upper() in ("VERSEMENT", "DIVIDENDE") else -abs(float(amount))
    if before + delta < 0: con.close(); raise ValueError("Solde especes insuffisant.")
    after = round(before + delta, 3); nid = (con.execute("SELECT COALESCE(MAX(id),0) FROM real_cash_movements").fetchone()[0] or 0) + 1; ref = f"CAISSE-{now.year}-{nid:04d}"
    con.execute("INSERT INTO real_cash_movements (account_id, ref_index, mv_date, mv_type, amount, cash_before, cash_after, broker) VALUES (?,?,?,?,?,?,?,?)", (account_id, ref, now.strftime("%Y-%m-%d"), mv_type.upper(), round(delta, 3), before, after, acc[0]))
    con.execute("UPDATE real_accounts SET cash_dt=? WHERE id=?", (after, account_id))
    con.commit(); con.close(); return {"ok": True, "ref_index": ref, "cash_after": after}
