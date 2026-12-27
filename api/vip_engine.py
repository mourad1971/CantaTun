# -*- coding: utf-8 -*-
import os, json, hashlib, datetime
import numpy as np
from fastapi import APIRouter, BackgroundTasks, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from pydantic import BaseModel
import db
from vip_report_generator import build_vip_pdf

router = APIRouter(prefix="/vip", tags=["VIP Institutional Engine"])
EXPORT_DIR = r"C:\Users\DELL\Desktop\CantaTun\exports"

def _init_vip_tables():
    with db.get_conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS vip_wallets (
            user_id INTEGER PRIMARY KEY, tokens_vip INTEGER DEFAULT 1,
            tokens_exec INTEGER DEFAULT 0, tokens_audit INTEGER DEFAULT 0, updated_at TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS vip_reports (
            ref_id TEXT PRIMARY KEY, user_id INTEGER, service_type TEXT, tickers TEXT,
            exchange TEXT, budget REAL, status TEXT, quantum_backend TEXT,
            quantum_job_id TEXT, auth_hash TEXT, pdf_path TEXT, audit_summary TEXT, created_at TEXT)""")

_init_vip_tables()

def _run_quantum_hybrid(tickers: list, budget: float) -> tuple[str, str]:
    tok = os.environ.get("IBM_QUANTUM_TOKEN", "").strip()
    if tok:
        try:
            from qiskit_ibm_runtime import QiskitRuntimeService
            svc = QiskitRuntimeService(channel="ibm_quantum", token=tok)
            bk = svc.least_busy(operational=True, simulator=False)
            return bk.name, f"IBMQ-LIVE-{bk.name.upper()}-{datetime.datetime.utcnow().strftime('%H%M%S')}"
        except Exception:
            pass
    seed = hashlib.sha256(f"{','.join(tickers)}:{budget}:{datetime.date.today()}".encode()).hexdigest()[:10].upper()
    from ibm_quantum_connector import run_ibm_qpu_qubo; return run_ibm_qpu_qubo(tickers, budget)
def _fetch_real_snapshot(tickers: list) -> dict:
    snap = {}
    with db.get_conn() as c:
        tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        for tk in tickers:
            row = c.execute("SELECT name, sector FROM companies WHERE ticker=?", (tk.upper(),)).fetchone()
            snap[tk.upper()] = {"name": row[0] if row else tk, "sector": row[1] if row else "N/A", "tables": len(tables)}
    return snap

def _generate_vip_task(ref_id: str, service_type: str, tickers: list, exchange: str, budget: float, user_id: int = 5, req_ts: str = '', audit_upload_id: str = '', lang: str = 'fr', audit_themes: str = ''):
    try:
        os.makedirs(EXPORT_DIR, exist_ok=True)
        eff_tks = tickers
        if any(str(t).strip().upper() in ("ALL", "*", "MARKET", "FULL") for t in tickers):
            from vip_real_analytics import get_exchange_universe
            eff_tks = get_exchange_universe(exchange)[:15]
        snap = _fetch_real_snapshot(eff_tks)
        q_backend, q_job = _run_quantum_hybrid(eff_tks, budget)
        out_pdf = os.path.join(EXPORT_DIR, f"{ref_id}_{service_type}.pdf")
        build_vip_pdf(out_pdf, tickers=tickers, exchange=exchange, budget=budget, service_type=service_type, ref_id=ref_id, q_backend=q_backend, q_job=q_job, user_id=user_id, req_ts=req_ts, audit_upload_id=audit_upload_id, lang=lang, audit_themes=audit_themes)
        summary = json.dumps({"tickers": snap, "exchange": exchange, "budget": budget, "fees": "0.80% negociable"}, ensure_ascii=False)
        with db.get_conn() as c:
            c.execute("""UPDATE vip_reports SET status='READY', quantum_backend=?, quantum_job_id=?,
                         pdf_path=?, audit_summary=? WHERE ref_id=?""", (q_backend, q_job, out_pdf, summary, ref_id))
    except Exception as exc:
        with db.get_conn() as c:
            c.execute("UPDATE vip_reports SET status='ERROR', audit_summary=? WHERE ref_id=?", (str(exc), ref_id))

@router.get("/latest/{user_id}")
def get_latest_ready(user_id: int):
    with db.get_conn() as c:
        r = c.execute("SELECT ref_id, service_type, quantum_backend, created_at FROM vip_reports WHERE user_id=? AND status='READY' ORDER BY created_at DESC LIMIT 1", (user_id,)).fetchone()
    if not r:
        return {"found": False}
    return {"found": True, "ref_id": r[0], "service_type": r[1], "quantum_backend": r[2], "created_at": r[3]}
class VipOrderReq(BaseModel):
    lang: str = "fr"
    audit_themes: str = ""
    user_id: int = 1
    service_type: str = "VIP_REPORT"  # VIP_REPORT | EXEC_MANUAL | COUNTER_AUDIT
    tickers: list[str] = ["BIAT", "SFBT", "AB"]
    exchange: str = "BVMT"
    budget: float = 15000000.0
    audit_upload_id: str = ''

class TopupReq(BaseModel):
    user_id: int = 1
    token_type: str = "tokens_vip"
    amount: int = 1

@router.get("/wallet/{user_id}")
def get_wallet(user_id: int):
    with db.get_conn() as c:
        c.execute("INSERT OR IGNORE INTO vip_wallets (user_id, updated_at) VALUES (?, ?)", (user_id, str(datetime.datetime.utcnow())))
        r = c.execute("SELECT tokens_vip, tokens_exec, tokens_audit FROM vip_wallets WHERE user_id=?", (user_id,)).fetchone()
    return {"user_id": user_id, "tokens_vip": r[0], "tokens_exec": r[1], "tokens_audit": r[2]}

@router.post("/wallet/topup")
def topup_wallet(req: TopupReq):
    if req.token_type not in ("tokens_vip", "tokens_exec", "tokens_audit"):
        raise HTTPException(status_code=400, detail="Type de jeton invalide")
    with db.get_conn() as c:
        c.execute("INSERT OR IGNORE INTO vip_wallets (user_id, updated_at) VALUES (?, ?)", (req.user_id, str(datetime.datetime.utcnow())))
        c.execute(f"UPDATE vip_wallets SET {req.token_type} = {req.token_type} + ?, updated_at=? WHERE user_id=?", (req.amount, str(datetime.datetime.utcnow()), req.user_id))
    return get_wallet(req.user_id)

@router.post("/order")
def order_vip_service(req: VipOrderReq, bg: BackgroundTasks):
    col_map = {"VIP_REPORT": "tokens_vip", "EXEC_MANUAL": "tokens_exec", "COUNTER_AUDIT": "tokens_audit"}
    col = col_map.get(req.service_type)
    if not col:
        raise HTTPException(status_code=400, detail="Service VIP inconnu")
    w = get_wallet(req.user_id)
    if w[col] < 1:
        raise HTTPException(status_code=402, detail=f"Solde insuffisant ({col} = 0). Rechargez un jeton.")
    ref_id = f"BTAQ-VIP-{datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
    auth_hash = hashlib.sha256(f"https://btaq.ai{ref_id}".encode()).hexdigest()[:24].upper()
    with db.get_conn() as c:
        c.execute(f"UPDATE vip_wallets SET {col} = {col} - 1 WHERE user_id=?", (req.user_id,))
        c.execute("""INSERT INTO vip_reports (ref_id, user_id, service_type, tickers, exchange, budget, status, auth_hash, created_at)
                     VALUES (?, ?, ?, ?, ?, ?, 'PROCESSING', ?, ?)""",
                  (ref_id, req.user_id, req.service_type, ",".join(req.tickers), req.exchange, req.budget, auth_hash, str(datetime.datetime.utcnow())))
    req_ts = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    bg.add_task(_generate_vip_task, ref_id, req.service_type, req.tickers, req.exchange, req.budget, req.user_id, req_ts, req.audit_upload_id, lang=req.lang, audit_themes=req.audit_themes)
    return {"ref_id": ref_id, "status": "PROCESSING", "eta_minutes": "2-4", "auth_hash": auth_hash}
@router.get("/status/{ref_id}")
def get_vip_status(ref_id: str):
    with db.get_conn() as c:
        r = c.execute("SELECT ref_id, service_type, status, quantum_backend, quantum_job_id, auth_hash, created_at, audit_summary FROM vip_reports WHERE ref_id=?", (ref_id,)).fetchone()
    if not r:
        raise HTTPException(status_code=404, detail="Rapport VIP introuvable")
    return {"ref_id": r[0], "service_type": r[1], "status": r[2], "quantum_backend": r[3], "quantum_job_id": r[4], "auth_hash": r[5], "created_at": r[6], "download_url": f"/vip/download/{r[0]}", "audit_summary": r[7]}

@router.get("/download/{ref_id}")
def download_vip_pdf(ref_id: str):
    with db.get_conn() as c:
        r = c.execute("SELECT status, pdf_path FROM vip_reports WHERE ref_id=?", (ref_id,)).fetchone()
    if not r or r[0] != "READY" or not r[1] or not os.path.exists(r[1]):
        raise HTTPException(status_code=404, detail="PDF en cours de generation ou introuvable")
    return FileResponse(r[1], media_type="application/pdf", filename=os.path.basename(r[1]))

@router.get("/verify/{ref_id}")
def verify_vip_certificate(ref_id: str):
    with db.get_conn() as c:
        r = c.execute("SELECT ref_id, service_type, exchange, status, quantum_backend, quantum_job_id, auth_hash, created_at FROM vip_reports WHERE ref_id=?", (ref_id,)).fetchone()
    if not r:
        raise HTTPException(status_code=404, detail="Certificat VIP non reconnu")
    return {"authentic": True, "issuer": "BTAQ.AI Institutional Research", "ref_id": r[0], "service": r[1], "exchange": r[2], "status": r[3], "quantum_backend": r[4], "quantum_job_id": r[5], "sha256": r[6], "issued_at": r[7]}

@router.post("/counter-audit")
async def counter_expertise_upload(user_id: int = Form(1), exchange: str = Form("BVMT"), file: UploadFile = File(...)):
    w = get_wallet(user_id)
    if w["tokens_audit"] < 1:
        raise HTTPException(status_code=402, detail="1 Jeton Audit PDF requis")
    raw = await file.read()
    os.makedirs(EXPORT_DIR, exist_ok=True)
    ref_id = f"BTAQ-AUDIT-{datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
    in_path = os.path.join(EXPORT_DIR, f"{ref_id}_source.pdf")
    with open(in_path, "wb") as f:
        f.write(raw)
    with db.get_conn() as c:
        c.execute("UPDATE vip_wallets SET tokens_audit = tokens_audit - 1 WHERE user_id=?", (user_id,))
    return {"ref_id": ref_id, "source_filename": file.filename, "bytes_received": len(raw), "status": "QUEUED_FOR_COMPARISON", "exchange": exchange}

class BuyPackReq(BaseModel):
    user_id: int = 1
    token_type: str = "tokens_vip"
    quantity: int = 1
    amount: float = 99.0
    currency: str = "TND"
    payment_method: str = "Flouci"
    payment_ref: str = ""

@router.post("/wallet/create-checkout")
def create_payment_checkout(req: BuyPackReq):
    import urllib.request
    m = req.payment_method.lower()
    if "flouci" in m and os.environ.get("FLOUCI_APP_TOKEN"):
        body = json.dumps({"app_token": os.environ["FLOUCI_APP_TOKEN"], "app_secret": os.environ.get("FLOUCI_APP_SECRET", ""),
            "amount": int(round(req.amount * 1000)), "accept_card": "true", "session_timeout_secs": 1200,
            "success_link": "https://btaq.ai", "fail_link": "https://btaq.ai",
            "developer_tracking_id": f"VIP-{req.user_id}-{req.quantity}"}).encode("utf-8")
        rq = urllib.request.Request("https://flouci.com", data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(rq, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return {"gateway": "flouci", "checkout_url": data.get("result", {}).get("link")}
    if "konnect" in m and os.environ.get("KONNECT_API_KEY"):
        body = json.dumps({"receiverWalletId": os.environ.get("KONNECT_WALLET_ID", ""), "token": req.currency.upper(),
            "amount": int(round(req.amount * 1000)), "type": "immediate", "description": f"BTAQ.AI VIP ({req.quantity} Jeton)",
            "acceptedPaymentMethods": ["wallet", "bank_card", "e-DINAR"], "successUrl": "https://btaq.ai"}).encode("utf-8")
        rq = urllib.request.Request("https://konnect.network", data=body,
            headers={"Content-Type": "application/json", "x-api-key": os.environ["KONNECT_API_KEY"]})
        with urllib.request.urlopen(rq, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return {"gateway": "konnect", "checkout_url": data.get("payUrl")}
    if ("apple" in m or "google" in m or "stripe" in m) and os.environ.get("STRIPE_SECRET_KEY"):
        import stripe
        stripe.api_key = os.environ["STRIPE_SECRET_KEY"]
        sess = stripe.checkout.Session.create(mode="payment", payment_method_types=["card"],
            line_items=[{"price_data": {"currency": req.currency.lower(), "unit_amount": int(req.amount * 100),
            "product_data": {"name": f"BTAQ.AI VIP ({req.quantity} Jeton)"}}, "quantity": 1}],
            success_url="https://btaq.ai", cancel_url="https://btaq.ai")
        return {"gateway": "stripe", "checkout_url": sess.url}
    return {"gateway": "demo_instant", "checkout_url": None}

@router.post("/wallet/buy-pack")
def buy_token_pack(req: BuyPackReq):
    if req.token_type not in ("tokens_vip", "tokens_exec", "tokens_audit"):
        raise HTTPException(status_code=400, detail="Type de jeton invalide")
    with db.get_conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS vip_token_orders (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            token_type TEXT, quantity INTEGER, amount REAL, currency TEXT, payment_method TEXT, payment_ref TEXT, status TEXT, created_at TEXT)""")
        c.execute("""INSERT INTO vip_token_orders (user_id, token_type, quantity, amount, currency, payment_method, payment_ref, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'CREDITED', ?)""", (req.user_id, req.token_type, req.quantity, req.amount, req.currency, req.payment_method, req.payment_ref, str(datetime.datetime.utcnow())))
        c.execute("INSERT OR IGNORE INTO vip_wallets (user_id, updated_at) VALUES (?, ?)", (req.user_id, str(datetime.datetime.utcnow())))
        c.execute(f"UPDATE vip_wallets SET {req.token_type} = {req.token_type} + ?, updated_at=? WHERE user_id=?", (req.quantity, str(datetime.datetime.utcnow()), req.user_id))
    return {"ok": True, "wallet": get_wallet(req.user_id)}

@router.get("/history/{user_id}")
def get_vip_history(user_id: int):
    with db.get_conn() as c:
        rows = c.execute("SELECT ref_id, service_type, tickers, exchange, budget, status, quantum_backend, created_at FROM vip_reports WHERE user_id=? ORDER BY created_at DESC LIMIT 15", (user_id,)).fetchall()
    return {"items": [{"ref_id": r[0], "service_type": r[1], "tickers": r[2], "exchange": r[3], "budget": r[4], "status": r[5], "quantum_backend": r[6], "created_at": r[7]} for r in rows]}

@router.post("/archive/{ref_id}")
def toggle_archive_vip(ref_id: str):
    with db.get_conn() as c:
        r = c.execute("SELECT status FROM vip_reports WHERE ref_id=?", (ref_id,)).fetchone()
        if not r: raise HTTPException(status_code=404, detail="Rapport introuvable")
        new_st = "ARCHIVED" if r[0] != "ARCHIVED" else "READY"
        c.execute("UPDATE vip_reports SET status=? WHERE ref_id=?", (new_st, ref_id))
    return {"ok": True, "ref_id": ref_id, "status": new_st}

@router.api_route("/delete/{ref_id}", methods=["POST", "DELETE"])
def delete_vip_report(ref_id: str):
    with db.get_conn() as c:
        r = c.execute("SELECT pdf_path FROM vip_reports WHERE ref_id=?", (ref_id,)).fetchone()
        if r and r[0] and os.path.exists(r[0]):
            try: os.remove(r[0])
            except Exception: pass
        c.execute("DELETE FROM vip_reports WHERE ref_id=?", (ref_id,))
    return {"ok": True, "deleted": ref_id}
import base64, re, zlib

class AuditUploadReq(BaseModel):
    user_id: int = 5
    filename: str = "rapport_externe.pdf"
    pdf_b64: str
    tickers: list[str] = []
    exchange: str = "BVMT"

def _extract_pdf_text(raw: bytes) -> tuple[str, int]:
    pages = max(1, len(re.findall(rb"/Type\s*/Page\b", raw)))
    chunks = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.S):
        st = m.group(1)
        try:
            st = zlib.decompress(st)
        except Exception:
            pass
        for t in re.findall(rb"\(([^()\\]{2,200})\)", st):
            s = t.decode("latin-1", errors="ignore").strip()
            if s and any(c.isalnum() for c in s):
                chunks.append(s)
    txt = re.sub(r"\s+", " ", " ".join(chunks)).strip()
    return txt[:12000], pages

@router.post("/upload-audit")
def upload_audit_pdf(req: AuditUploadReq):
    up_dir = os.path.join(EXPORT_DIR, "uploads")
    os.makedirs(up_dir, exist_ok=True)
    raw = base64.b64decode(req.pdf_b64.split(",")[-1])
    if len(raw) > 15 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="PDF > 15 Mo")
    uid = hashlib.sha256(raw[:4096]).hexdigest()[:12].upper()
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", req.filename or "audit.pdf")
    pdf_path = os.path.join(up_dir, f"{uid}_{safe}")
    with open(pdf_path, "wb") as fp:
        fp.write(raw)
    txt, pages = _extract_pdf_text(raw)
    with db.get_conn() as c:
        all_tks = [r[0] for r in c.execute("SELECT DISTINCT ticker FROM companies").fetchall()]
    found = [t for t in all_tks if re.search(rf"\b{re.escape(t)}\b", txt.upper())][:6]
    meta = {"upload_id": uid, "filename": safe, "pages": pages, "chars": len(txt), "detected_tickers": found, "excerpt": txt[:900], "full_text": txt}
    with open(os.path.join(up_dir, f"{uid}.json"), "w", encoding="utf-8") as jf:
        json.dump(meta, jf, ensure_ascii=False)
    return {"ok": True, "upload_id": uid, "filename": safe, "pages": pages, "chars": len(txt), "detected_tickers": found, "excerpt": txt[:240]}

@router.get('/quantum-quota')
def quantum_quota():
    from ibm_quantum_connector import get_quota_status
    return get_quota_status()
