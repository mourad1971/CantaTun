from fastapi import Request, BackgroundTasks
import html, re, sqlite3
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel
from api.auth import current_user_id

router = APIRouter()
from pathlib import Path as _P
DB_PATH = str(_P(__file__).resolve().parent.parent / "data" / "bvmt.db")

def _conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE IF NOT EXISTS broker_chat_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, order_ref TEXT NOT NULL, sender_role TEXT NOT NULL, message TEXT NOT NULL, executed_amount REAL, is_confirmed INTEGER NOT NULL DEFAULT 0, is_read INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS support_tickets (id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_ref TEXT UNIQUE NOT NULL, user_id INTEGER NOT NULL, category TEXT NOT NULL, subject TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'OUVERT', updated_at TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS support_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_ref TEXT NOT NULL, sender_role TEXT NOT NULL, sender_name TEXT NOT NULL, message TEXT NOT NULL, is_read INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS trader_chat_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, exchange_code TEXT NOT NULL, user_id INTEGER NOT NULL, username TEXT NOT NULL, message TEXT NOT NULL, created_at TEXT NOT NULL)")
    for ddl in (
        "ALTER TABLE broker_chat_messages ADD COLUMN is_archived INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE broker_scheduled_orders ADD COLUMN chat_hidden INTEGER NOT NULL DEFAULT 0",
    ):
        try:
            c.execute(ddl)
        except Exception:
            pass
    c.commit()
    return c

@router.get("/broker-chat/{ref}", response_class=HTMLResponse)
def broker_web_portal(ref: str):
    clean_ref = ref.strip().upper()
    if not re.match(r"^BTAQ-\d{8}-[A-F0-9]{10}$", clean_ref):
        return HTMLResponse("<h3>Reference invalide</h3>", status_code=400)
    with _conn() as c:
        ord_row = c.execute("SELECT broker_email, order_body, status FROM broker_scheduled_orders WHERE auth_hash LIKE ?", (f"{clean_ref}|%",)).fetchone()
        if not ord_row:
            return HTMLResponse("<h3>Ordre introuvable</h3>", status_code=404)
        msgs = c.execute("SELECT sender_role, message, executed_amount, created_at FROM broker_chat_messages WHERE order_ref=? ORDER BY id ASC", (clean_ref,)).fetchall()
    bubbles = "".join([f"<div style='margin:8px 0;padding:10px;border-radius:10px;background:{'#0A192F' if m['sender_role']=='COURTIER' else '#E2E8F0'};color:{'#fff' if m['sender_role']=='COURTIER' else '#0A192F'}'><b>{html.escape(m['sender_role'])}</b> ({m['created_at']})<br>{html.escape(m['message'])}{('<br><b style=color:#D4AF37>Montant exact: ' + format(m['executed_amount'], '.3f') + '</b>') if m['executed_amount'] is not None else ''}</div>" for m in msgs])
    return HTMLResponse(f"<html><head><meta charset='utf-8'><title>Chat Courtier {clean_ref}</title></head><body style='font-family:sans-serif;max-width:640px;margin:20px auto;padding:16px;background:#F8FAFC'><div style='background:#0A192F;color:#fff;padding:14px;border-radius:12px'><b style='color:#D4AF37'>&beta;TAQ.AI &bull; Espace Courtier {clean_ref}</b><pre style='white-space:pre-wrap;font-size:12px;color:#CBD5E1'>{html.escape(ord_row['order_body'] or '')}</pre></div><div>{bubbles}</div><form method='post' action='/broker-chat/{clean_ref}/send' style='margin-top:12px;background:#fff;padding:12px;border-radius:12px'><textarea name='message' rows='3' style='width:100%' placeholder='Message au client...' required></textarea><br><label>Montant exact ex&eacute;cut&eacute; (optionnel pour confirmation) :</label><input type='number' step='0.001' name='executed_amount' style='width:100%;padding:6px;margin:6px 0'><button type='submit' style='background:#0A192F;color:#D4AF37;padding:10px 16px;border:none;border-radius:8px;font-weight:bold;cursor:pointer'>Envoyer / Notifier exécution</button></form></body></html>")

@router.post("/broker-chat/{ref}/send")
def broker_web_send(ref: str, message: str = Form(...), executed_amount: str = Form("")):
    clean_ref = ref.strip().upper()
    amt = float(executed_amount) if executed_amount.strip() else None
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    with _conn() as c:
        c.execute("DELETE FROM broker_chat_messages WHERE order_ref=? AND message LIKE ?", (clean_ref, "[RAPPEL PRIORITAIRE]%"))
        c.execute("INSERT INTO broker_chat_messages (order_ref, sender_role, message, executed_amount, created_at) VALUES (?,?,?,?,?)", (clean_ref, "COURTIER", message.strip()[:600], amt, now))
        if amt is not None:
            c.execute("UPDATE broker_scheduled_orders SET status='EXECUTE_COURTIER' WHERE auth_hash LIKE ?", (f"{clean_ref}|%",))
        c.commit()
    return HTMLResponse(f"<html><head><meta charset='utf-8'></head><body style='font-family:sans-serif;background:#0A192F;color:#fff;padding:24px'><h3>R?ponse envoy?e au client ({clean_ref}).</h3><script>window.close();</script></body></html>", media_type="text/html; charset=utf-8")
class ChatIn(BaseModel):
    message: str

class ConfirmExecIn(BaseModel):
    message_id: int
    executed_amount: float

class SupportCreateIn(BaseModel):
    category: str
    subject: str
    message: str

class TraderMsgIn(BaseModel):
    exchange_code: str = "BVMT"
    message: str

@router.get("/messaging/overview")
def messaging_overview(exchange: str = "BVMT", uid: int = Depends(current_user_id)):
    with _conn() as c:
        u = c.execute("SELECT username, role FROM users WHERE id=?", (uid,)).fetchone()
        is_staff = bool(u and (u["role"] or "").lower() in ("admin", "moderateur", "moderator"))
        orders = c.execute("SELECT id, account_id, broker_email, send_at, order_body, auth_hash, status FROM broker_scheduled_orders WHERE COALESCE(chat_hidden,0)=0 ORDER BY id DESC LIMIT 40" if is_staff else "SELECT id, account_id, broker_email, send_at, order_body, auth_hash, status FROM broker_scheduled_orders WHERE user_id=? AND COALESCE(chat_hidden,0)=0 ORDER BY id DESC LIMIT 30", () if is_staff else (uid,)).fetchall()
        b_threads = []
        unread_b = 0
        for o in orders:
            ref = (o["auth_hash"] or "").split("|")[0]
            if not ref: continue
            msgs = [dict(x) for x in c.execute("SELECT id, sender_role, message, executed_amount, is_confirmed, is_read, COALESCE(is_archived,0) AS is_archived, created_at FROM broker_chat_messages WHERE order_ref=? AND COALESCE(is_archived,0)=0 ORDER BY id ASC", (ref,)).fetchall()]
            ur = sum(1 for m in msgs if m["sender_role"] == "COURTIER" and not m["is_read"] and not m.get("is_archived") and not m.get("is_confirmed"))
            unread_b += ur
            b_threads.append({"ref": ref, "account_id": o["account_id"], "broker_email": o["broker_email"], "status": o["status"], "order_body": o["order_body"] or "", "unread": ur, "messages": msgs})
        t_rows = c.execute("SELECT * FROM support_tickets ORDER BY id DESC LIMIT 50" if is_staff else "SELECT * FROM support_tickets WHERE user_id=? ORDER BY id DESC LIMIT 30", () if is_staff else (uid,)).fetchall()
        tickets = []
        unread_s = 0
        for t in t_rows:
            smsgs = [dict(x) for x in c.execute("SELECT id, sender_role, sender_name, message, is_read, created_at FROM support_messages WHERE ticket_ref=? ORDER BY id ASC", (t["ticket_ref"],)).fetchall()]
            ur = sum(1 for m in smsgs if (m["sender_role"] == "CLIENT" if is_staff else m["sender_role"] != "CLIENT") and not m["is_read"])
            unread_s += ur
            tickets.append({**dict(t), "unread": ur, "messages": smsgs})
        traders = [dict(x) for x in c.execute("SELECT id, exchange_code, username, message, created_at FROM trader_chat_messages WHERE exchange_code=? ORDER BY id DESC LIMIT 40", (exchange.upper(),)).fetchall()][::-1]
    return {"unread_total": unread_b + unread_s, "broker_threads": b_threads, "support_tickets": tickets, "trader_messages": traders}

@router.post("/messaging/broker/{ref}/reply")
def client_broker_reply(ref: str, body: ChatIn, req: Request, bg: BackgroundTasks, uid: int = Depends(current_user_id)):
    clean_ref = ref.strip().upper()
    if not re.match(r"^(BTAQ|SOLDE)-\d{8}-[A-F0-9]{8,10}$", clean_ref):
        raise HTTPException(400, "Reference invalide")
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    txt_msg = re.sub(r"[\r\n]+", " ", body.message).strip()[:600]
    if not txt_msg:
        raise HTTPException(400, "Message vide")
    with _conn() as c:
        b_row = c.execute("SELECT broker_email FROM broker_scheduled_orders WHERE user_id=? AND auth_hash LIKE ?", (uid, f"{clean_ref}|%")).fetchone()
        if not b_row:
            raise HTTPException(404, "Fil courtier introuvable")
        b_mail = (b_row[0] or "").strip()
        c.execute("UPDATE broker_chat_messages SET is_read=1 WHERE order_ref=? AND sender_role='COURTIER'", (clean_ref,))
        c.execute("INSERT INTO broker_chat_messages (order_ref, sender_role, message, is_read, created_at) VALUES (?,?,?,1,?)", (clean_ref, "CLIENT", txt_msg, now))
        c.commit()
    if b_mail:
        from api.mobile_compat import _send_real_email_otp
        portal = f"{str(req.base_url).rstrip('/')}/broker-chat/{clean_ref}"
        bg.add_task(_send_real_email_otp, b_mail, f"NOUVEAU MESSAGE CLIENT bTAQ.AI - {clean_ref}\nDate: {now}\nMessage du client : {txt_msg}\n\nRepondre sur le Terminal Courtier : {portal}")
    return {"ok": True, "email_sent": bool(b_mail), "broker_email": b_mail, "smtp_error": ""}

@router.post("/messaging/broker/{ref}/confirm")
def client_confirm_execution(ref: str, body: ConfirmExecIn, uid: int = Depends(current_user_id)):
    clean_ref = ref.strip().upper()
    with _conn() as c:
        ord_row = c.execute("SELECT account_id, order_body, status FROM broker_scheduled_orders WHERE user_id=? AND auth_hash LIKE ?", (uid, f"{clean_ref}|%")).fetchone()
        if not ord_row: raise HTTPException(404, "Ordre introuvable")
        if ord_row["status"] == "CONFIRME_CLIENT": return {"ok": True, "already_confirmed": True}
        m_est = re.search(r"Net TTC:\s*([0-9.]+)", ord_row["order_body"] or "")
        est = float(m_est.group(1)) if m_est else body.executed_amount
        if clean_ref.startswith("SOLDE-") or "AJUSTEMENT" in (ord_row["order_body"] or ""):
            cur_cash = float(c.execute("SELECT COALESCE(cash_dt,0) FROM real_accounts WHERE id=?", (ord_row["account_id"],)).fetchone()[0])
            delta = round(body.executed_amount - cur_cash, 3)
        else:
            is_buy = "ACHAT" in (ord_row["order_body"] or "")
            delta = round((est - body.executed_amount) if is_buy else (body.executed_amount - est), 3)
        cur = c.execute("UPDATE broker_scheduled_orders SET status='CONFIRME_CLIENT' WHERE auth_hash LIKE ? AND COALESCE(status,'') != 'CONFIRME_CLIENT'", (f"{clean_ref}%",))
        if cur.rowcount == 0: return {"ok": True, "already_confirmed": True}
        c.execute("DELETE FROM broker_chat_messages WHERE order_ref=? AND message LIKE ?", (clean_ref, "[RAPPEL PRIORITAIRE]%"))
        c.execute("UPDATE real_accounts SET cash_dt = ROUND(COALESCE(cash_dt,0) + ?, 3) WHERE id=?", (delta, ord_row["account_id"]))
        c.execute("UPDATE broker_chat_messages SET is_confirmed=1, is_read=1, is_archived=1 WHERE id=?", (body.message_id,))
        new_cash = c.execute("SELECT cash_dt FROM real_accounts WHERE id=?", (ord_row["account_id"],)).fetchone()[0]
        if abs(delta) > 1e-6:
            mtype = f"AJUST_COURTIER_{clean_ref}"
            c.execute("INSERT INTO real_cash_movements(account_id, mv_date, mv_type, amount, cash_after) VALUES(?,date('now'),?,?,?)", (ord_row["account_id"], mtype, round(abs(delta), 3), new_cash))
            sens_txt = "Restitution" if delta > 0 else "Complement debite"
            c.execute("INSERT INTO broker_chat_messages(order_ref, sender_role, message, is_read, created_at) VALUES(?,?,?,?,?)", (clean_ref, "SYSTEME", f"Tresorerie ajustee : {sens_txt} de {abs(delta):.3f} DT (Solde : {new_cash:.3f} DT).", 1, datetime.now().strftime("%Y-%m-%d %H:%M")))
        c.commit()
    return {"ok": True, "delta_cash": delta, "cash_dt": new_cash}

@router.post("/messaging/support/create")
def support_create(body: SupportCreateIn, uid: int = Depends(current_user_id)):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    tref = f"SUP-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    with _conn() as c:
        u = c.execute("SELECT username FROM users WHERE id=?", (uid,)).fetchone()
        uname = u["username"] if u else f"Client#{uid}"
        c.execute("INSERT INTO support_tickets (ticket_ref, user_id, category, subject, status, updated_at) VALUES (?,?,?,?, 'OUVERT', ?)", (tref, uid, body.category[:60], body.subject[:120], now))
        c.execute("INSERT INTO support_messages (ticket_ref, sender_role, sender_name, message, is_read, created_at) VALUES (?,?,?,?,0,?)", (tref, "CLIENT", uname, body.message.strip()[:800], now))
        c.commit()
    return {"ok": True, "ticket_ref": tref}

@router.post("/messaging/support/{tref}/reply")
def support_reply(tref: str, body: ChatIn, uid: int = Depends(current_user_id)):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    with _conn() as c:
        u = c.execute("SELECT username, role FROM users WHERE id=?", (uid,)).fetchone()
        role = "STAFF" if (u and u["role"] in ("admin", "moderateur")) else "CLIENT"
        uname = u["username"] if u else f"Client#{uid}"
        c.execute("UPDATE support_messages SET is_read=1 WHERE ticket_ref=? AND sender_role!=?", (tref, role))
        c.execute("INSERT INTO support_messages (ticket_ref, sender_role, sender_name, message, is_read, created_at) VALUES (?,?,?,?,0,?)", (tref, role, uname, body.message.strip()[:800], now))
        c.execute("UPDATE support_tickets SET status=?, updated_at=? WHERE ticket_ref=?", ("REPONDU" if role == "STAFF" else "OUVERT", now, tref))
        c.commit()
    return {"ok": True}

@router.post("/messaging/traders/send")
def traders_send(body: TraderMsgIn, uid: int = Depends(current_user_id)):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    with _conn() as c:
        u = c.execute("SELECT username FROM users WHERE id=?", (uid,)).fetchone()
        uname = u["username"] if u else f"Trader#{uid}"
        c.execute("INSERT INTO trader_chat_messages (exchange_code, user_id, username, message, created_at) VALUES (?,?,?,?,?)", (body.exchange_code.upper(), uid, uname, body.message.strip()[:400], now))
        c.commit()
    return {"ok": True}

@router.post("/broker-chat/{ref}/close", response_class=HTMLResponse)
def broker_web_close(ref: str):
    clean_ref = ref.strip().upper()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    with _conn() as c:
        c.execute("INSERT INTO broker_chat_messages (order_ref, sender_role, message, is_read, created_at) VALUES (?,?,?,?,?)", (clean_ref, "COURTIER", "Chat clôturé par le courtier.", 0, now))
        c.commit()
    return HTMLResponse(f"<html><body style='font-family:sans-serif;max-width:520px;margin:40px auto;padding:24px;background:#0A192F;color:#fff;border-radius:12px;text-align:center'><h3 style='color:#D4AF37'>Chat {clean_ref} ferm&eacute;</h3><p>La notification de cl&ocirc;ture a &eacute;t&eacute; transmise au client.</p><a href='/broker-portal' style='color:#93C5FD'>Retour au portail courtier</a></body></html>")
@router.post("/messaging/broker/{ref}/remind")
def client_broker_remind(ref: str, req: Request, uid: int = Depends(current_user_id)):
    clean_ref = ref.strip().upper()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    with _conn() as c:
        ord_row = c.execute("SELECT broker_email, order_body, status FROM broker_scheduled_orders WHERE user_id=? AND auth_hash LIKE ?", (uid, f"{clean_ref}|%")).fetchone()
        if not ord_row:
            raise HTTPException(404, "Ordre introuvable")
        if any(k in (ord_row["status"] or "").upper() for k in ("EXECUT", "CONFIRM", "ANNUL", "REJET")): raise HTTPException(400, "Ordre déjà traité")
        c.execute("DELETE FROM broker_chat_messages WHERE order_ref=? AND message LIKE ?", (clean_ref, "[RAPPEL PRIORITAIRE]%"))
        msg = "[RAPPEL PRIORITAIRE] Demande de traitement prioritaire par le client."
        c.execute("INSERT INTO broker_chat_messages (order_ref, sender_role, message, is_read, created_at) VALUES (?,?,?,?,?)", (clean_ref, "CLIENT", msg, 1, now))
        c.commit()
    try:
        from api.mobile_compat import _send_real_email_otp
        chat_url = f"{str(req.base_url).rstrip('/')}/broker-chat/{clean_ref}"
        _send_real_email_otp(ord_row["broker_email"], f"RAPPEL PRIORITAIRE BVMT — {clean_ref}\n\n{ord_row['order_body']}\n\nLien d'exécution : {chat_url}")
    except Exception:
        pass
    return {"ok": True, "broker_email": ord_row["broker_email"]}

@router.post("/messaging/alerts/archive-executed")
def archive_executed_alerts(uid: int = Depends(current_user_id)):
    with _conn() as c:
        c.execute("UPDATE broker_chat_messages SET is_archived=1, is_read=1 WHERE is_confirmed=1 OR order_ref IN (SELECT substr(auth_hash,1,instr(auth_hash,'|')-1) FROM broker_scheduled_orders WHERE status IN ('EXECUTE_COURTIER','CONFIRME_CLIENT','EXECUTE'))")
        c.execute("DELETE FROM price_alerts WHERE user_id=? AND UPPER(COALESCE(status,'')) IN ('TRIGGERED','EXECUTED','DONE','ARCHIVED')", (uid,))
        c.commit()
    return {"ok": True}

@router.post("/messaging/broker/{ref}/archive")
def archive_broker_thread(ref: str, uid: int = Depends(current_user_id)):
    clean_ref = ref.strip().upper()
    with _conn() as c:
        c.execute("UPDATE broker_chat_messages SET is_archived=1, is_read=1 WHERE order_ref=?", (clean_ref,))
        c.execute("UPDATE broker_scheduled_orders SET chat_hidden=1 WHERE auth_hash LIKE ?", (f"{clean_ref}%",))
        c.commit()
    return {"ok": True}

def _revert_pending_ticket_tx(c, clean_ref: str, account_id: int, order_body: str):
    import re
    tx = c.execute("SELECT id, side, qty, price, fees FROM real_transactions WHERE account_id=? AND note LIKE ? ORDER BY id DESC LIMIT 1", (account_id, f"%[{clean_ref}]%")).fetchone()
    if not tx and order_body:
        m = re.search(r"Op\S+ration:\s*(ACHAT|VENTE)\s+([0-9.]+)\s+([A-Z0-9._-]+)\s+@\s+([0-9.]+)\s+DT", order_body)
        if m:
            tx = c.execute("SELECT id, side, qty, price, fees FROM real_transactions WHERE account_id=? AND side=? AND ticker=? AND qty=? AND ABS(price-?)<0.002 AND note LIKE 'Ticket courtier%' ORDER BY id DESC LIMIT 1", (account_id, m.group(1), m.group(3), float(m.group(2)), float(m.group(4)))).fetchone()
    if tx:
        delta = round(tx[2] * tx[3] + tx[4], 3) if tx[1] == "ACHAT" else -round(tx[2] * tx[3] - tx[4], 3)
        c.execute("DELETE FROM real_transactions WHERE id=?", (tx[0],))
        c.execute("UPDATE real_accounts SET cash_dt = ROUND(COALESCE(cash_dt,0) + ?, 3) WHERE id=?", (delta, account_id))

@router.post("/messaging/broker/{ref}/delete")
@router.delete("/messaging/broker/{ref}")
def delete_broker_thread(ref: str, uid: int = Depends(current_user_id)):
    clean_ref = ref.strip().upper()
    with _conn() as c:
        row = c.execute("SELECT id, account_id, order_body, status FROM broker_scheduled_orders WHERE auth_hash LIKE ?", (f"{clean_ref}|%",)).fetchone()
        if row and (row[3] or "").upper() in ("ENVOYE_COURTIER", "EN_ATTENTE_BROKER"):
            c.execute("UPDATE broker_scheduled_orders SET status='ANNULE' WHERE id=?", (row[0],))
            _revert_pending_ticket_tx(c, clean_ref, row[1], row[2])
        c.execute("DELETE FROM broker_chat_messages WHERE order_ref=?", (clean_ref,))
        c.execute("UPDATE broker_scheduled_orders SET chat_hidden=1 WHERE auth_hash LIKE ?", (f"{clean_ref}%",))
        c.commit()
    return {"ok": True}

@router.post("/messaging/chat/clear")
def clear_chat_messages(mode: str = "executed", uid: int = Depends(current_user_id)):
    with _conn() as c:
        if mode == "all":
            c.execute("DELETE FROM broker_chat_messages")
            c.execute("DELETE FROM support_messages")
            c.execute("DELETE FROM trader_chat_messages")
            c.execute("UPDATE broker_scheduled_orders SET chat_hidden=1")
        else:
            c.execute("UPDATE broker_chat_messages SET is_archived=1, is_read=1 WHERE is_confirmed=1 OR order_ref IN (SELECT substr(auth_hash,1,instr(auth_hash,'|')-1) FROM broker_scheduled_orders WHERE status IN ('EXECUTE_COURTIER','CONFIRME_CLIENT','EXECUTE'))")
            c.execute("UPDATE broker_scheduled_orders SET chat_hidden=1 WHERE status IN ('EXECUTE_COURTIER','CONFIRME_CLIENT','EXECUTE')")
        c.commit()
    return {"ok": True}


class SoldeSyncIn(BaseModel):
    account_id: int
    declared_cash_dt: float
    broker_email: str = ""
    note: str = ""

@router.post("/messaging/broker/confirm-solde")
def broker_confirm_solde(body: SoldeSyncIn, req: Request, uid: int = Depends(current_user_id)):
    import hashlib, hmac, json, os
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _conn() as c:
        if not (0 <= body.declared_cash_dt <= 10000000):
            raise HTTPException(400, "Montant hors limites")
        acc = c.execute("SELECT account_name, broker, broker_client_ref, broker_email FROM real_accounts WHERE id=? AND user_id=?", (body.account_id, uid)).fetchone()
        if not acc:
            raise HTTPException(404, "Compte introuvable")
        usr = c.execute("SELECT full_name, username FROM users WHERE id=?", (uid,)).fetchone()
        holder = re.sub(r"[\r\n]+", " ", (usr[0] or usr[1] or f"Client #{uid}")) if usr else f"Client #{uid}"
        broker = re.sub(r"[\r\n]+", " ", (acc[1] or "COURTIER BVMT"))
        cref = re.sub(r"[\r\n]+", " ", (acc[2] or "N/A"))
        b_mail = (body.broker_email.strip() or (acc[3] or "contact@btaq.tn").strip()).lower()
        if not re.match(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$", b_mail):
            raise HTTPException(400, "Email courtier invalide")
        raw = json.dumps({"uid": uid, "aid": body.account_id, "type": "SOLDE_ESPECES", "cash": round(body.declared_cash_dt, 3), "ts": now_s}, sort_keys=True)
        sec = os.getenv("BTAQ_JWT_SECRET", "btaq-bvmt-seal").encode()
        sha = hashlib.sha256(raw.encode()).hexdigest().upper()
        ref = "BTAQ-" + datetime.now().strftime("%Y%m%d") + "-" + hmac.new(sec, raw.encode(), hashlib.sha256).hexdigest()[:10].upper()
        verify_url = f"{str(req.base_url).rstrip('/')}/verify-order/{ref}"
        chat_url = f"{str(req.base_url).rstrip('/')}/broker-chat/{ref}"
        note_s = f" | Note: {re.sub(r"[\r\n]+", " ", body.note).strip()[:120]}" if re.sub(r"[\r\n]+", " ", body.note).strip()[:120] else ""
        txt = f"TICKET D'AJUSTEMENT TRESORERIE BVMT - {ref}\nDate: {now_s}\nDonneur d'ordre: {holder} (Ref. Client: {cref})\nIntermediaire: {broker} ({b_mail})\nOperation: RAPPROCHEMENT SOLDE ESPECES | Solde declare client: {body.declared_cash_dt:.3f} DT{note_s}\nEmpreinte SHA-256: {sha}\nVerification: {verify_url}\nChat & Confirmation execution: {chat_url}"
        c.execute("INSERT INTO broker_scheduled_orders(user_id,account_id,broker_email,send_at,order_body,auth_hash,status) VALUES(?,?,?,datetime('now'),?,?,'ENVOYE_COURTIER')", (uid, body.account_id, b_mail, txt, f"{ref}|{sha}"))
        c.execute("INSERT INTO broker_chat_messages(order_ref,sender_role,message,is_read,created_at) VALUES(?,'CLIENT',?,1,?)", (ref, f"Demande de confirmation du solde especes exact : {body.declared_cash_dt:.3f} DT.{note_s}", now_s[:16]))
    email_sent, smtp_err = False, ""
    try:
        from api.mobile_compat import _send_real_email_otp
        _send_real_email_otp(b_mail, txt)
        email_sent = True
    except Exception as ex:
        smtp_err = str(ex)
    return {"ok": True, "ref": ref, "sha256": sha, "verify_url": verify_url, "broker_email": b_mail, "portal_url": chat_url, "email_sent": email_sent, "smtp_error": smtp_err}
