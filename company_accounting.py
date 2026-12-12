import hashlib, hmac, os, json, os, sqlite3
from datetime import datetime

DB_DEFAULT = "data/bvmt.db"

PLAN_COMPTABLE_TUNISIE = [
    ("411000", "Clients - Abonnements & Prestations", "Tiers", "Actif"),
    ("419100", "Clients - Avances et acomptes reçus", "Tiers", "Passif"),
    ("401000", "Fournisseurs d'exploitation", "Tiers", "Passif"),
    ("436700", "État - TVA collectée (19%)", "État", "Passif"),
    ("436600", "État - TVA déductible", "État", "Actif"),
    ("437000", "État - Droit de timbre fiscal (1,000 TND)", "État", "Passif"),
    ("531000", "Monnaie électronique (D17 / Flouci / Carte)", "Trésorerie", "Actif"),
    ("532000", "Banques (Virements TND)", "Trésorerie", "Actif"),
    ("540000", "Caisse", "Trésorerie", "Actif"),
    ("606000", "Achats non stockés (Cloud, VPS, API)", "Charges", "Charge"),
    ("622000", "Rémunérations d'intermédiaires et honoraires", "Charges", "Charge"),
    ("627000", "Services bancaires et commissions monétiques", "Charges", "Charge"),
    ("706000", "Prestations de services - Abonnements SaaS", "Produits", "Produit"),
    ("709000", "Rabais, remises et ristournes accordés", "Produits", "Produit"),
]

def init_company_accounting_db(db_path: str = DB_DEFAULT):
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS company_chart_of_accounts (
        code TEXT PRIMARY KEY, libelle TEXT NOT NULL, classe TEXT, sens TEXT)""")
    extra = [
        ("706100", "Prestations SaaS - Abonnements & Licences", "Produits", "Produit"),
        ("706200", "Location d'espaces publicitaires & Bannières", "Produits", "Produit"),
    ]
    for code, lib, cls, sens in PLAN_COMPTABLE_TUNISIE + extra:
        cur.execute("INSERT OR IGNORE INTO company_chart_of_accounts VALUES (?,?,?,?)", (code, lib, cls, sens))
    cur.execute("""CREATE TABLE IF NOT EXISTS document_index (
        id INTEGER PRIMARY KEY AUTOINCREMENT, doc_code TEXT UNIQUE NOT NULL,
        doc_type TEXT NOT NULL, category TEXT NOT NULL, ref_table TEXT, ref_id TEXT,
        orderer_code TEXT NOT NULL, executor_code TEXT NOT NULL,
        amount_ttc REAL DEFAULT 0.0, status TEXT DEFAULT 'actif',
        details TEXT, created_at TEXT NOT NULL, prev_hash TEXT, row_hash TEXT)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS billing_documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT, doc_code TEXT UNIQUE NOT NULL,
        doc_type TEXT NOT NULL, client_segment TEXT NOT NULL,
        user_id INTEGER, client_code TEXT NOT NULL, client_name TEXT NOT NULL,
        client_tax_id TEXT, client_address TEXT, source_type TEXT NOT NULL,
        description TEXT NOT NULL, period_start TEXT, period_end TEXT,
        amount_ht REAL NOT NULL, tva_rate REAL DEFAULT 19.0, amount_tva REAL NOT NULL,
        timbre_tnd REAL DEFAULT 0.0, amount_ttc REAL NOT NULL, payment_method TEXT,
        status TEXT DEFAULT 'brouillon', linked_doc_code TEXT,
        orderer_code TEXT NOT NULL, executor_code TEXT NOT NULL, created_at TEXT NOT NULL)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS company_accounting_journal (
        id INTEGER PRIMARY KEY AUTOINCREMENT, entry_seq INTEGER UNIQUE NOT NULL,
        journal_code TEXT NOT NULL, date_op TEXT NOT NULL, piece_code TEXT NOT NULL,
        compte_code TEXT NOT NULL, compte_libelle TEXT NOT NULL, tiers_code TEXT,
        libelle TEXT NOT NULL, debit REAL DEFAULT 0.0, credit REAL DEFAULT 0.0,
        orderer_code TEXT NOT NULL, executor_code TEXT NOT NULL,
        created_at TEXT NOT NULL, prev_hash TEXT, entry_hash TEXT)""")
    cols_u = [r[1] for r in cur.execute("PRAGMA table_info(users)").fetchall()]
    if "matricule_code" not in cols_u:
        cur.execute("ALTER TABLE users ADD COLUMN matricule_code TEXT")
    conn.commit()
    conn.close()

def sync_actor_matricules(db_path: str = DB_DEFAULT):
    init_company_accounting_db(db_path)
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    rows = cur.execute("SELECT id, role, account_type, tax_id, matricule_code FROM users ORDER BY id ASC").fetchall()
    for uid, role, acc_type, tax_id, mcode in rows:
        if mcode and str(mcode).strip():
            continue
        r_low = str(role or "").lower()
        a_low = str(acc_type or "").lower()
        if r_low == "admin":
            prefix = "ADM"
        elif tax_id or "inst" in a_low or "soc" in a_low or "ent" in a_low:
            prefix = "INST"
        else:
            prefix = "CLI"
        cur.execute("UPDATE users SET matricule_code = ? WHERE id = ?", (f"{prefix}-{int(uid):04d}", uid))
    conn.commit()
    conn.close()

def resolve_actor_code(identifier, db_path: str = DB_DEFAULT, fallback_prefix: str = "SYS") -> str:
    if not identifier:
        return f"{fallback_prefix}-0000"
    s = str(identifier).strip()
    if s.startswith(("ADM-", "CLI-", "INST-", "SYS-")):
        return s
    sync_actor_matricules(db_path)
    conn = sqlite3.connect(db_path)
    row = conn.execute(
        "SELECT matricule_code FROM users WHERE LOWER(username)=LOWER(?) OR LOWER(full_name)=LOWER(?) OR CAST(id AS TEXT)=?",
        (s, s, s)
    ).fetchone()
    conn.close()
    return row[0] if (row and row[0]) else f"{fallback_prefix}-{s[:16]}"

def next_doc_code(prefix: str, cur: sqlite3.Cursor) -> str:
    yr = datetime.now().strftime("%Y")
    pat = f"{prefix}-{yr}-%"
    row = cur.execute("SELECT doc_code FROM document_index WHERE doc_code LIKE ? ORDER BY id DESC LIMIT 1", (pat,)).fetchone()
    seq = (int(row[0].split("-")[-1]) + 1) if row else 1
    return f"{prefix}-{yr}-{seq:06d}"

def register_indexed_act(doc_type: str, category: str, orderer_code: str, executor_code: str,
                       amount_ttc: float = 0.0, ref_table: str = "", ref_id: str = "",
                       details: str = "", status: str = "actif", forced_code: str = None,
                       db_path: str = DB_DEFAULT) -> str:
    init_company_accounting_db(db_path)
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    code = forced_code or next_doc_code(doc_type, cur)
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    prev = cur.execute("SELECT row_hash FROM document_index ORDER BY id DESC LIMIT 1").fetchone()
    prev_h = prev[0] if (prev and prev[0]) else "GENESIS_BTAQ"
    raw = f"{prev_h}|{code}|{doc_type}|{orderer_code}|{executor_code}|{amount_ttc:.3f}|{now_s}|{details}"
    row_h = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    cur.execute("""INSERT INTO document_index
        (doc_code, doc_type, category, ref_table, ref_id, orderer_code, executor_code, amount_ttc, status, details, created_at, prev_hash, row_hash)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (code, doc_type, category, ref_table, str(ref_id), orderer_code, executor_code, round(float(amount_ttc), 3), status, details, now_s, prev_h, row_h))
    conn.commit()
    conn.close()
    return code

def compute_tax_breakdown(amount: float, client_segment: str, is_ttc_input: bool = True,
                          tva_rate: float = 19.0, include_timbre: bool = None) -> dict:
    seg = str(client_segment or "B2C").upper()
    if include_timbre is None:
        include_timbre = (seg == "B2B")
    timbre = 1.000 if include_timbre else 0.000
    rate = float(tva_rate or 0.0) / 100.0
    if is_ttc_input:
        base_ttc = max(0.0, float(amount) - timbre)
        ht = round(base_ttc / (1.0 + rate), 3) if rate > 0 else round(base_ttc, 3)
        tva = round(base_ttc - ht, 3)
        ttc = round(ht + tva + timbre, 3)
    else:
        ht = round(float(amount), 3)
        tva = round(ht * rate, 3)
        ttc = round(ht + tva + timbre, 3)
    return {"ht": ht, "tva": tva, "timbre": timbre, "ttc": ttc, "tva_rate": float(tva_rate or 0.0)}

def post_accounting_entries(journal_code: str, date_op: str, piece_code: str, lines: list,
                            orderer_code: str, executor_code: str, db_path: str = DB_DEFAULT) -> int:
    init_company_accounting_db(db_path)
    tot_d = round(sum(float(x.get("debit", 0.0)) for x in lines), 3)
    tot_c = round(sum(float(x.get("credit", 0.0)) for x in lines), 3)
    if abs(tot_d - tot_c) > 0.001 or tot_d <= 0:
        raise ValueError(f"Écriture déséquilibrée Débit={tot_d} vs Crédit={tot_c}")
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    last = cur.execute("SELECT entry_seq, entry_hash FROM company_accounting_journal ORDER BY entry_seq DESC LIMIT 1").fetchone()
    seq = (int(last[0]) + 1) if last else 1
    prev_h = last[1] if (last and last[1]) else "GENESIS_JOURNAL_BTAQ"
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for item in lines:
        c_code = str(item["compte"])
        c_lib = (cur.execute("SELECT libelle FROM company_chart_of_accounts WHERE code=?", (c_code,)).fetchone() or [item.get("compte_libelle", c_code)])[0]
        d_val, c_val = round(float(item.get("debit", 0.0)), 3), round(float(item.get("credit", 0.0)), 3)
        raw = f"{prev_h}|{seq}|{journal_code}|{date_op}|{piece_code}|{c_code}|{d_val:.3f}|{c_val:.3f}|{orderer_code}|{executor_code}"
        e_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        cur.execute("""INSERT INTO company_accounting_journal
            (entry_seq, journal_code, date_op, piece_code, compte_code, compte_libelle, tiers_code, libelle, debit, credit, orderer_code, executor_code, created_at, prev_hash, entry_hash)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (seq, journal_code, date_op, piece_code, c_code, c_lib, item.get("tiers", ""), item["libelle"], d_val, c_val, orderer_code, executor_code, now_s, prev_h, e_hash))
        prev_h = e_hash
        seq += 1
    conn.commit()
    conn.close()
    return seq - 1

def issue_billing_document(doc_type: str, client_segment: str, client_code: str, client_name: str,
                           source_type: str, description: str, amount: float, executor_code: str,
                           orderer_code: str = None, user_id: int = None, client_tax_id: str = "",
                           client_address: str = "", period_start: str = "", period_end: str = "",
                           is_ttc_input: bool = True, tva_rate: float = 19.0,
                           payment_method: str = "", linked_doc_code: str = "",
                           db_path: str = DB_DEFAULT) -> dict:
    init_company_accounting_db(db_path)
    ord_c = resolve_actor_code(orderer_code or client_code, db_path, "CLI")
    exe_c = resolve_actor_code(executor_code, db_path, "ADM")
    seg = "B2B" if (str(client_segment or "").upper() == "B2B" or str(client_tax_id or "").strip()) else "B2C"
    tax = compute_tax_breakdown(amount, seg, is_ttc_input=is_ttc_input, tva_rate=tva_rate)
    code = register_indexed_act(doc_type, source_type, ord_c, exe_c, tax["ttc"], "billing_documents", "", description, "valide", db_path=db_path)
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    date_op = now_s[:10]
    conn = sqlite3.connect(db_path)
    conn.execute("""INSERT INTO billing_documents
        (doc_code, doc_type, client_segment, user_id, client_code, client_name, client_tax_id, client_address,
         source_type, description, period_start, period_end, amount_ht, tva_rate, amount_tva, timbre_tnd,
         amount_ttc, payment_method, status, linked_doc_code, orderer_code, executor_code, created_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (code, doc_type, seg, user_id, ord_c, client_name, client_tax_id, client_address, source_type, description,
         period_start, period_end, tax["ht"], tax["tva_rate"], tax["tva"], tax["timbre"], tax["ttc"],
         payment_method, "valide", linked_doc_code, ord_c, exe_c, now_s))
    conn.commit()
    conn.close()
    if doc_type in ("FAC", "TCK", "AVR") and source_type != "ABONNEMENT_FACTURE_B2C":
        c_prod = "706200" if "PUB" in str(source_type).upper() else "706100"
        inv = -1.0 if doc_type == "AVR" else 1.0
        lines = [
            {"compte": "411000", "tiers": ord_c, "libelle": f"{code} - {client_name}", "debit": tax["ttc"] if inv > 0 else 0.0, "credit": tax["ttc"] if inv < 0 else 0.0},
            {"compte": c_prod, "tiers": ord_c, "libelle": f"{code} - HT {description}", "debit": tax["ht"] if inv < 0 else 0.0, "credit": tax["ht"] if inv > 0 else 0.0},
        ]
        if tax["tva"] > 0:
            lines.append({"compte": "436700", "libelle": f"{code} - TVA {tax['tva_rate']}%", "debit": tax["tva"] if inv < 0 else 0.0, "credit": tax["tva"] if inv > 0 else 0.0})
        if tax["timbre"] > 0:
            lines.append({"compte": "437000", "libelle": f"{code} - Droit de timbre", "debit": tax["timbre"] if inv < 0 else 0.0, "credit": tax["timbre"] if inv > 0 else 0.0})
        post_accounting_entries("VTE", date_op, code, lines, ord_c, exe_c, db_path)
        if payment_method and doc_type in ("FAC", "TCK"):
            c_tres = "532000" if "vir" in payment_method.lower() else ("540000" if "esp" in payment_method.lower() else "531000")
            post_accounting_entries("TRES", date_op, code, [
                {"compte": c_tres, "libelle": f"Encaissement {code} ({payment_method})", "debit": tax["ttc"], "credit": 0.0},
                {"compte": "411000", "tiers": ord_c, "libelle": f"Règlement client {code}", "debit": 0.0, "credit": tax["ttc"]},
            ], ord_c, exe_c, db_path)
    return {"doc_code": code, "segment": seg, **tax}

def _get_qr_secret() -> bytes:
    return os.environ.get("BTAQ_QR_SECRET", "BTAQ_AI_SCE_TUNIS_2026_HMAC_KEY").encode("utf-8")

def compute_document_hmac(raw_payload: str) -> str:
    return hmac.new(_get_qr_secret(), raw_payload.encode("utf-8"), hashlib.sha256).hexdigest()[:16].upper()

def verify_document_authenticity(doc_code: str, provided_sig: str = "", db_path: str = DB_DEFAULT) -> dict:
    conn = sqlite3.connect(db_path)
    doc = conn.execute("SELECT doc_code, doc_type, client_code, client_name, client_tax_id, amount_ttc, orderer_code, executor_code, created_at FROM billing_documents WHERE doc_code=?", (doc_code,)).fetchone()
    idx = conn.execute("SELECT doc_code, doc_type, orderer_code, executor_code, amount_ttc, row_hash, created_at FROM document_index WHERE doc_code=?", (doc_code,)).fetchone()
    conn.close()
    if not doc and not idx:
        return {"valid": False, "reason": "Pièce introuvable dans l'index ou la facturation."}
    if doc:
        rhash = idx[5] if idx else "NO_IDX"
        canonical = f"{doc[0]}|{doc[1]}|{doc[2]}|{doc[4] or 'PARTICULIER'}|{doc[5]:.3f}|{doc[6]}|{doc[7]}|{doc[8]}|{rhash}"
        info = {"doc_code": doc[0], "doc_type": doc[1], "client": ("" if str(doc[3]).strip().lower() in ("","nan","none") else str(doc[3]).strip()) or doc[2], "mf": ("" if str(doc[4]).strip().lower() in ("","nan","none") else str(doc[4]).strip()) or "Particulier (B2C)", "ttc": doc[5], "orderer": doc[6], "executor": doc[7], "date": doc[8]}
    else:
        canonical = f"{idx[0]}|{idx[1]}|INDEX|{idx[4]:.3f}|{idx[2]}|{idx[3]}|{idx[6]}|{idx[5]}"
        info = {"doc_code": idx[0], "doc_type": idx[1], "client": "Interne / Pub", "mf": "N/A", "ttc": idx[4], "orderer": idx[2], "executor": idx[3], "date": idx[6]}
    expected_sig = compute_document_hmac(canonical)
    clean_sig = (provided_sig or "").strip().upper()
    is_ok = (clean_sig == expected_sig) if clean_sig else True
    return {"valid": is_ok, "expected_sig": expected_sig, "provided_sig": clean_sig, "reason": "Signature HMAC-SHA256 authentique" if is_ok else "Signature invalide ou document altéré", **info}

def generate_document_qr_base64(doc_code: str, db_path: str = DB_DEFAULT) -> tuple:
    import base64, io
    res = verify_document_authenticity(doc_code, "", db_path)
    if not res.get("valid"):
        return "", ""
    sig = res["expected_sig"]
    payload = "https://btaq.tn?" + "verify" + "_doc=" + f"{doc_code}&sig={sig}"
    try:
        import qrcode
        qr = qrcode.QRCode(box_size=4, border=2)
        qr.add_data(payload)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#0B192C", back_color="#FFFFFF")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii"), sig
    except Exception:
        try:
            import segno
            buf = io.BytesIO()
            segno.make(payload, error="m").save(buf, kind="png", scale=4, border=2, dark="#0B192C", light="#FFFFFF")
            return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii"), sig
        except Exception:
            import urllib.parse
            q_url = "https://api.qrserver.com/v1/create-qr-code/?size=120x120&data=" + urllib.parse.quote(payload)
            return q_url, sig


def render_signed_document_html(doc_code: str, db_path: str = DB_DEFAULT) -> str:
    conn = sqlite3.connect(db_path)
    d = conn.execute("SELECT * FROM billing_documents WHERE doc_code=?", (doc_code,)).fetchone()
    cols = [r[1] for r in conn.execute("PRAGMA table_info(billing_documents)").fetchall()]
    conn.close()
    if not d:
        return "<p>Document introuvable.</p>"
    rec = dict(zip(cols, d))
    qr_uri, sig = generate_document_qr_base64(doc_code, db_path)
    titles = {"DEV": "DEVIS COMMERCIAL", "PRF": "FACTURE PROFORMA", "TCK": "TICKET DE CAISSE", "FAC": "FACTURE DÉFINITIVE", "AVR": "FACTURE D'AVOIR"}
    t_lbl = titles.get(rec["doc_type"], "PIÈCE COMPTABLE")
    _c = lambda v: "" if v is None or str(v).strip().lower() in ("","nan","none","null") else str(v).strip()
    rec["client_name"] = _c(rec.get("client_name")) or _c(rec.get("client_code")) or "Client"
    rec["client_tax_id"] = _c(rec.get("client_tax_id"))
    rec["client_address"] = _c(rec.get("client_address"))
    mf_html = f"Matricule Fiscal : {rec['client_tax_id']}<br>" if rec["client_tax_id"] else "Client Particulier (B2C)<br>"
    qr_img = f'<img src="{qr_uri}" style="width:105px;height:105px;border:1px solid #cbd5e1;padding:3px;border-radius:6px;"/>' if qr_uri else ""
    return f"""<div style="font-family:Segoe UI,Arial,sans-serif;max-width:760px;margin:auto;padding:24px;border:1px solid #cbd5e1;border-radius:10px;background:#fff;color:#0f172a;">
      <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:2px solid #0B192C;padding-bottom:12px;">
        <div><h2 style="margin:0;color:#0B192C;">βTAQ.AI</h2><div style="font-size:12px;color:#475569;">Plateforme d'Analyse Financière BVMT • Tunis, Tunisie<br>Web : btaq.tn • Email : contact@btaq.tn</div></div>
        <div style="text-align:right;"><div style="font-size:18px;font-weight:700;color:#0B192C;">{t_lbl}</div><div style="font-size:13px;font-weight:600;color:#0284c7;">N° {rec['doc_code']}</div><div style="font-size:12px;color:#64748b;">Date : {rec['created_at']}</div></div>
      </div>
      <div style="display:flex;justify-content:space-between;margin:16px 0;padding:12px;background:#f8fafc;border-radius:8px;font-size:13px;">
        <div><b>Client ({rec['client_code']}) :</b> {rec['client_name']}<br>{mf_html}<div>{rec.get('client_address') or ''}</div></div>
        <div style="text-align:right;"><b>Donneur d'ordre :</b> {rec['orderer_code']}<br><b>Exécuteur / Émetteur :</b> {rec['executor_code']}<br><b>Règlement :</b> {rec.get('payment_method') or 'À réception'}</div>
      </div>
      <table style="width:100%;border-collapse:collapse;font-size:13px;margin:14px 0;">
        <thead><tr style="background:#0B192C;color:#fff;"><th style="padding:8px;text-align:left;">Désignation ({rec['source_type']})</th><th style="padding:8px;text-align:right;">Montant HT</th><th style="padding:8px;text-align:right;">TVA ({rec['tva_rate']}%)</th><th style="padding:8px;text-align:right;">Timbre</th><th style="padding:8px;text-align:right;">Total TTC</th></tr></thead>
        <tbody><tr style="border-bottom:1px solid #e2e8f0;"><td style="padding:10px;">{rec['description']}</td><td style="padding:10px;text-align:right;">{rec['amount_ht']:.3f} TND</td><td style="padding:10px;text-align:right;">{rec['amount_tva']:.3f} TND</td><td style="padding:10px;text-align:right;">{rec['timbre_tnd']:.3f} TND</td><td style="padding:10px;text-align:right;font-weight:700;">{rec['amount_ttc']:.3f} TND</td></tr></tbody>
      </table>
      <div style="display:flex;justify-content:space-between;align-items:center;margin-top:18px;padding-top:12px;border-top:1px dashed #94a3b8;">
        <div style="font-size:11px;color:#475569;max-width:560px;"><b>Signature Électronique & Traçabilité βTAQ.AI</b><br>Empreinte SHA-256 : <code>{sig}</code><br>Document généré automatiquement et horodaté. Scannez le QR Code pour vérifier l'authenticité de la pièce, du donneur d'ordre et de l'exécuteur.</div>
        <div style="flex-shrink:0;width:96px;height:96px;display:flex;align-items:center;justify-content:center;">{qr_img}</div>
      </div>
    </div>"""
