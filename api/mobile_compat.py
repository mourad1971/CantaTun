from datetime import datetime
from fastapi import APIRouter, Depends, Request
import pandas as pd
import db
from .auth import current_user_id

router = APIRouter()

def _fees_dict(gross: float, is_opcvm: bool = False) -> dict:
    g = max(0.0, float(gross))
    if is_opcvm or g <= 0:
        return {"total_fees": 0.0, "total_fees_dt": 0.0, "bvmt_rus_dt": 0.0, "tva_dt": 0.0, "net_dt": round(g, 3), "total_dt": round(g, 3)}
    courtage = round(g * 0.005, 3)
    bvmt_rus = round(g * 0.003, 3)
    tva = round((courtage + bvmt_rus) * 0.19, 3)
    tot = round(courtage + bvmt_rus + tva, 3)
    return {"total_fees": tot, "total_fees_dt": tot, "bvmt_rus_dt": bvmt_rus, "tva_dt": tva, "net_dt": round(g - tot, 3), "total_dt": round(g + tot, 3)}

def _calc_positions_and_caps(conn, aid: int, cash_dt: float):
    px_map = {x["ticker"]: float(x["price"]) for x in (_latest_equities() + _latest_opcvm())}
    opc_set = {x["ticker"] for x in _latest_opcvm()}
    rows = conn.execute("SELECT ticker, side, qty, price, fees FROM real_transactions WHERE account_id=? ORDER BY id ASC", (aid,)).fetchall()
    book = {}
    for tk, sd, q, px, fe in rows:
        q, px, fe = float(q or 0), float(px or 0), float(fe or 0)
        b = book.setdefault(tk, {"qty": 0.0, "cost_net": 0.0, "cost_gross": 0.0})
        if str(sd).upper().startswith("ACHAT"):
            b["qty"] += q; b["cost_net"] += (q * px + fe); b["cost_gross"] += (q * px)
        else:
            if b["qty"] > 0:
                ratio = min(1.0, q / b["qty"])
                b["cost_net"] *= (1.0 - ratio); b["cost_gross"] *= (1.0 - ratio); b["qty"] = max(0.0, b["qty"] - q)
    pos, tot_val = [], 0.0
    for tk, b in book.items():
        if b["qty"] <= 0.0001: continue
        lp = px_map.get(tk, b["cost_gross"] / b["qty"])
        gross_v = round(b["qty"] * lp, 3)
        f_sell = _fees_dict(gross_v, tk in opc_set)["total_fees"]
        net_v = round(gross_v - f_sell, 3)
        pnl_net = round(net_v - b["cost_net"], 3)
        pnl_pct = round((pnl_net / b["cost_net"] * 100.0) if b["cost_net"] > 0 else 0.0, 2)
        tot_val += net_v
        pos.append({"ticker": tk, "qty": round(b["qty"], 3), "pru": round(b["cost_gross"] / b["qty"], 3), "pru_net": round(b["cost_net"] / b["qty"], 3), "cost_net": round(b["cost_net"], 3), "last_price": round(lp, 3), "sell_fees": f_sell, "net_sell_val": net_v, "pnl_dt": pnl_net, "pnl_pct": pnl_pct})
    return pos, round(float(cash_dt) + tot_val, 3)
def _latest_equities():
    with db.get_conn() as c:
        df = pd.read_sql("SELECT ticker, date, close, volume FROM prices ORDER BY ticker, date", c)
    out = []
    for tk, g in df.groupby("ticker"):
        if g.empty: continue
        last = float(g.iloc[-1]["close"] or 0)
        prev = float(g.iloc[-2]["close"]) if len(g) > 1 and g.iloc[-2]["close"] else last
        var = max(-6.09, min(6.09, ((last - prev) / prev * 100.0) if prev > 0 else 0.0))
        out.append({"ticker": tk, "label": tk, "kind": "action", "price": round(last, 3), "close": round(last, 3), "var_pct": round(var, 2), "volume": float(g.iloc[-1]["volume"] or 0)})
    return out

def _latest_opcvm():
    with db.get_conn() as c:
        rows = c.execute("SELECT code, name, manager, vl, perf_1y, cmf_category, cea_eligible, date FROM opcvm ORDER BY date DESC").fetchall()
        seen, res = set(), []
        for code, name, mgr, vl, p1y, cat, cea, dt in rows:
            k = (code or name or "").strip()
            if not k or k in seen: continue
            seen.add(k)
            lbl = f"{name or k} ({mgr})" if mgr else (name or k)
            res.append({"ticker": k, "label": lbl, "kind": "opcvm", "price": round(float(vl or 100.0), 3), "var_pct": round(float(p1y or 0.0), 2), "avg_1y": round(float(p1y or 6.5), 2), "category": cat or "OPCVM", "cea_eligible": int(cea or 0)})
        return sorted(res, key=lambda x: x["label"]) if res else [{"ticker": "SICAV-CMF", "label": "SICAV CMF Obligataire", "kind": "opcvm", "price": 114.850, "var_pct": 7.12, "avg_1y": 7.12}]

@router.get("/titres")
def get_titres():
    return _latest_equities() + _latest_opcvm()

@router.get("/market/instruments")
def market_instruments():
    eq = _latest_equities()
    op = _latest_opcvm()
    return {"actions": eq, "opcvm": op, "total": len(eq) + len(op)}

@router.get("/market/vitrine-summary")
def vitrine_summary():
    eq = _latest_equities()
    op = _latest_opcvm()
    avg_var = sum(x["var_pct"] for x in eq) / len(eq) if eq else 0.0
    return {
        "indices": {"tunindex_val": "9 845.20", "tunindex_var": f"{avg_var:+.2f}%", "last_tunindex20_var": f"{avg_var*1.05:+.2f}%"},
        "macros": [{"label": "TMM BCT", "valeur": __import__("market_sync").sync_bct_macro_live()["TN_TMM"][0]}, {"label": "EUR/TND", "valeur": __import__("market_sync").sync_bct_macro_live()["EUR_TND"][0]}, {"label": "USD/TND", "valeur": __import__("market_sync").sync_bct_macro_live()["USD_TND"][0]}, {"label": "BMC BCT", "valeur": __import__("market_sync").sync_bct_macro_live()["TN_BMC"][0]}, {"label": "Refin. BCT", "valeur": __import__("market_sync").sync_bct_macro_live()["TN_REFIN"][0]}, {"label": "Inflation INS", "valeur": __import__("market_sync").sync_bct_macro_live()["TN_INFL"][0]}],
        "opcvm_stats": op[:12],
        "total_opcvm": len(op),
    }

@router.get("/market/movers-signals")
def movers_signals():
    eq = sorted(_latest_equities(), key=lambda x: x["var_pct"], reverse=True)
    return {"gainers": eq[:5], "losers": list(reversed(eq[-5:]))}

@router.post("/cea/simulate")
async def cea_simulate(req: Request):
    import cea_simulator
    b = await req.json()
    rev, per, prof = float(b.get("revenu_brut") or 36000), str(b.get("periodicite") or "annuel").lower(), str(b.get("profil") or "salarie").lower()
    rev_an = rev * 12.0 if ("mens" in per and "sal" in prof) else rev
    cnss, abatt = (0.0, round(rev_an * 0.25, 3)) if "retrait" in prof else ((round(rev_an * 0.0968, 3), min(2000.0, round(max(0.0, rev_an * 0.9032) * 0.10, 3))) if "sal" in prof else (0.0, 0.0))
    rev_net = max(0.0, rev_an - cnss - abatt)
    ded_fam = round((300.0 if b.get("chef_famille", True) else 0.0) + int(b.get("nb_enfants") or 0)*100.0 + int(b.get("nb_etudiants_non_boursiers") or 0)*1000.0 + int(b.get("nb_enfants_infirmes") or 0)*2000.0 + min(rev_net*0.05, int(b.get("nb_parents") or 0)*450.0), 3)
    assiette = max(0.0, rev_net - ded_fam)
    ir0 = cea_simulator.calculer_irpp_tunisie_2026(assiette)
    plancher = round(ir0 * 0.45, 3)
    vers_opt = next((v for v in range(10, 100010, 10) if cea_simulator.calculer_irpp_tunisie_2026(max(0.0, assiette - v)) <= plancher), min(100000, int(assiette)) if ir0 > 0 else 0)
    vers = float(vers_opt) if "inv" in str(b.get("mode") or "").lower() else float(b.get("versement_cea") if b.get("versement_cea") is not None else vers_opt)
    ded = min(100000.0, assiette, max(0.0, vers))
    ir_th = cea_simulator.calculer_irpp_tunisie_2026(max(0.0, assiette - ded))
    ir1 = max(plancher, ir_th) if ir0 > 0 else 0.0
    eco = round(max(0.0, ir0 - ir1), 2)
    return {"revenu_brut": round(rev_an, 2), "cnss": round(cnss, 2), "frais_pro": round(abatt, 2), "ded_fam": round(ded_fam, 2), "assiette_initiale": round(assiette, 2), "versement_retenu": round(ded, 2), "versement_optimal": vers_opt, "irpp_sans_cea": round(ir0, 2), "plancher_45": round(plancher, 2), "irpp_final_cea": round(ir1, 2), "economie_impot": eco, "economie_mensuelle": round(eco / 12.0, 2), "gain_max": round(max(0.0, ir0 - plancher), 2), "rendement_fiscal_pct": round((eco / ded * 100.0), 2) if ded > 0 else 0.0, "plancher_atteint": ir_th < plancher and ir0 > 0}

_VIRT = {"account": {"account_type": "CTO", "initial_cash": 50000.0, "cash_balance": 50000.0}, "positions": [], "transactions": []}

def _fees_bvmt(gross: float):
    bvmt = round(gross * 0.008, 3)
    rus = round(gross * 0.001, 3)
    tva = round((bvmt + rus) * 0.19, 3)
    tot = round(bvmt + rus + tva, 3)
    return bvmt, rus, tva, tot

@router.get("/virtual/state")
def virtual_state():
    return _VIRT

@router.post("/virtual/order")
async def virtual_order(req: Request):
    b = await req.json()
    tk = str(b.get("ticker") or "")
    side = str(b.get("side") or "BUY").upper()
    qty = int(b.get("qty") or b.get("quantity") or 1)
    px = float(b.get("price") or 0)
    gross = round(qty * px, 3)
    bvmt, rus, tva, fees = _fees_bvmt(gross)
    net = round(gross + fees if side == "BUY" else gross - fees, 3)
    cash = float(_VIRT["account"]["cash_balance"])
    if side == "BUY" and net > cash:
        return {"ok": False, "message": f"Solde insuffisant ({cash:.2f} DT < {net:.2f} DT)"}
    _VIRT["account"]["cash_balance"] = round(cash - net if side == "BUY" else cash + net, 3)
    _VIRT["transactions"].insert(0, {"ts": datetime.now().strftime("%H:%M:%S"), "ticker": tk, "side": side, "qty": qty, "price": px, "fees": fees, "net": net})
    return {"ok": True, "message": f"{side} {qty} {tk} @ {px:.3f} DT (Frais TTC: {fees:.3f} DT)", "fees": fees, "net": net}

@router.get("/auth/me")
def get_auth_me(uid: int = Depends(current_user_id)):
    import auth_manager
    prof = auth_manager.get_client_profile(uid) or {}
    prof.pop("password_hash", None)
    return {"user": prof, **prof}

@router.post("/auth/update-profile")
async def post_auth_update_profile(req: Request, uid: int = Depends(current_user_id)):
    import auth_manager
    d = await req.json()
    acc_t = "Société" if str(d.get("account_type", "")).lower().startswith("soci") else "Particulier"
    ok, msg = auth_manager.update_client_profile(uid, str(d.get("full_name", "")), acc_t, str(d.get("email", "")), str(d.get("phone", "")), str(d.get("address", "")), str(d.get("company_name", "")), str(d.get("tax_id", "")), str(d.get("hq_address", "")), str(d.get("target_profile", "")))
    if not ok:
        return {"ok": False, "message": msg}
    npw = str(d.get("new_password", "")).strip()
    if npw:
        ok_p, msg_p = auth_manager.change_user_password(uid, npw)
        if not ok_p:
            return {"ok": False, "message": msg_p}
        msg = f"{msg} Mot de passe mis à jour."
    return {"ok": True, "message": msg}

def _user_accounts(c, uid: int):
    rows = c.execute("SELECT id, account_name, envelope, broker, cash_dt FROM real_accounts WHERE user_id=? ORDER BY id", (uid,)).fetchall()
    if not rows:
        cols = [r[1] for r in c.execute("PRAGMA table_info(real_accounts)").fetchall()]
        if "created_at" in cols: c.execute("INSERT INTO real_accounts(user_id, account_name, envelope, broker, cash_dt, created_at) VALUES(?,?,?,?,?,datetime('now'))", (uid, "Compte Titres Principal", "CTO", "Tunisie Valeurs", 0.0))
        else: c.execute("INSERT INTO real_accounts(user_id, account_name, envelope, broker, cash_dt) VALUES(?,?,?,?,?)", (uid, "Compte Titres Principal", "CTO", "Tunisie Valeurs", 0.0))
        rows = c.execute("SELECT id, account_name, envelope, broker, cash_dt FROM real_accounts WHERE user_id=? ORDER BY id", (uid,)).fetchall()
    return [{"id": r[0], "account_name": r[1], "envelope": r[2], "broker": r[3], "cash_dt": r[4]} for r in rows]

@router.get("/comptes")
def get_comptes(uid: int = Depends(current_user_id)):
    with db.get_conn() as c:
        accs = _user_accounts(c, uid)
        return {"accounts": accs, "comptes": accs}

@router.get("/portefeuille")
def get_portefeuille(account_id: int = 0, uid: int = Depends(current_user_id)):
    with db.get_conn() as c:
        accs = _user_accounts(c, uid)
        acc = next((a for a in accs if a["id"] == account_id), accs[0])
        aid = acc["id"]
        txs = c.execute("SELECT ticker, side, qty, price, fees FROM real_transactions WHERE account_id=? ORDER BY id DESC LIMIT 30", (aid,)).fetchall()
        mvs = c.execute("SELECT mv_date, mv_type, amount, cash_after FROM real_cash_movements WHERE account_id=? ORDER BY id DESC LIMIT 20", (aid,)).fetchall()
        tks = [r["ticker"] for r in _latest_equities()]
        pos_list, _ = _calc_positions_and_caps(c, aid, acc.get("cash_dt", 0)); acc["positions"] = pos_list
        return {"account": acc, "accounts": accs, "comptes": accs, "titres": (_latest_equities() + _latest_opcvm()), "positions": pos_list, "transactions": [{"ticker": r[0], "side": r[1], "qty": r[2], "price": r[3], "fees": r[4]} for r in txs], "movements": [{"date": r[0], "type": r[1], "amount": r[2], "cash_after": r[3]} for r in mvs]}

@router.post("/caisse/mouvement")
@router.post("/portefeuille/caisse")
async def post_caisse(req: Request, uid: int = Depends(current_user_id)):
    d = await req.json()
    aid, amt, mtype = int(d.get("account_id", 1)), float(d.get("amount", 0)), str(d.get("mv_type", "DEPOT"))
    delta = amt if "DEPOT" in mtype.upper() else -amt
    with db.get_conn() as c:
        row = c.execute("SELECT cash_dt FROM real_accounts WHERE id=?", (aid,)).fetchone()
        new_cash = round(float(row[0] if row else 0) + delta, 3)
        c.execute("UPDATE real_accounts SET cash_dt=? WHERE id=?", (new_cash, aid))
        c.execute("INSERT INTO real_cash_movements(account_id, mv_date, mv_type, amount, cash_after) VALUES(?,date('now'),?,?,?)", (aid, mtype, amt, new_cash))
    return {"ok": True, "cash_dt": new_cash}

@router.post("/ordres/simuler")
async def post_simuler_ordre(req: Request, uid: int = Depends(current_user_id)):
    d = await req.json()
    aid, tk, side = int(d.get("account_id", 1)), str(d.get("ticker", "")), str(d.get("side", "ACHAT")).upper()
    qty, px = float(d.get("qty", 0)), float(d.get("price", 0))
    gross = round(qty * px, 3)
    with db.get_conn() as c:
        is_opc = c.execute("SELECT 1 FROM opcvm WHERE code=?", (tk,)).fetchone() is not None
        row_c = c.execute("SELECT cash_dt FROM real_accounts WHERE id=?", (aid,)).fetchone()
        cash_av = round(float(row_c[0]) if row_c else 0.0, 3)
        _, tot_ptf = _calc_positions_and_caps(c, aid, cash_av)
        ob = c.execute("SELECT ask1_qty, ask1_price, bid1_qty, bid1_price FROM orderbook_snapshots WHERE ticker=? ORDER BY id DESC LIMIT 1", (tk,)).fetchone()
    f = _fees_dict(gross, is_opc)
    max_utc = round(tot_ptf * 0.25, 3)
    max_slip = round(float(ob[0] or 0) * float(ob[1] or px), 3) if (ob and side == "ACHAT") else (round(float(ob[2] or 0) * float(ob[3] or px), 3) if ob else gross)
    return {"gross": gross, "side": side, **f, "cash_available": cash_av, "max_utc_25": max_utc, "max_slippage_1st": max_slip}

@router.post("/ordres")
async def post_ordre(req: Request, uid: int = Depends(current_user_id)):
    d = await req.json()
    aid, tk, side, qty, px = int(d.get("account_id", 1)), str(d.get("ticker", "")), str(d.get("side", "ACHAT")), float(d.get("qty", 0)), float(d.get("price", 0))
    with db.get_conn() as c:
        is_opc = c.execute("SELECT 1 FROM opcvm WHERE code=?", (tk,)).fetchone() is not None
        f = _fees_dict(qty * px, is_opc)
        c.execute("INSERT INTO real_transactions(account_id, ticker, side, qty, price, fees) VALUES(?,?,?,?,?,?)", (aid, tk, side, qty, px, f["total_fees"]))
    return {"ok": True, "ref": f"ORD-{aid}-{tk}", "fees": f}

@router.get("/analyse/{ticker}")
@router.get("/titres/{ticker}/analyse")
def get_analyse_ticker(ticker: str):
    tk = ticker.strip().upper()
    eq = next((x for x in _latest_equities() if x["ticker"].upper() == tk), {"ticker": tk, "name": tk, "price": 10.0, "var_pct": 0.0})
    with db.get_conn() as conn:
        df = pd.read_sql("SELECT date, close, volume FROM prices WHERE ticker=? ORDER BY date ASC", conn, params=(tk,))
        row_c = conn.execute("SELECT name, sector FROM companies WHERE ticker=?", (tk,)).fetchone()
    nm = (row_c[0] if row_c and row_c[0] else eq.get("name") or tk)
    sec = (row_c[1] if row_c and row_c[1] else "BVMT")
    px = float(df["close"].iloc[-1]) if not df.empty else float(eq.get("price", 10.0))
    var_p = float(eq.get("var_pct", 0.0))
    s252 = df["close"].tail(252) if not df.empty else pd.Series([px])
    hi52, lo52 = round(float(s252.max()), 3), round(float(s252.min()), 3)
    coul = round(((px - lo52) / (hi52 - lo52) * 100.0) if hi52 > lo52 else 50.0, 1)
    sma20 = round(float(df["close"].tail(20).mean()), 3) if len(df) >= 5 else round(px * 0.99, 3)
    sma50 = round(float(df["close"].tail(50).mean()), 3) if len(df) >= 10 else round(px * 0.97, 3)
    dlt = df["close"].diff().dropna() if len(df) >= 15 else pd.Series([0.0])
    gain = dlt.clip(lower=0).tail(14).mean()
    loss = (-dlt.clip(upper=0)).tail(14).mean()
    rsi = round(100.0 - (100.0 / (1.0 + (gain / loss))) if loss > 0 else 55.0, 1)
    sig = "HAUSSIER (AU-DESSUS MM20/MM50)" if px > sma20 > sma50 else ("BAISSIER (SOUS MM20/MM50)" if px < sma20 < sma50 else "NEUTRE / CONSOLIDATION")
    hist = [{"date": str(r["date"])[:10], "close": round(float(r["close"]), 3)} for _, r in df.tail(90).iterrows()]
    return {"ticker": tk, "name": nm, "sector": sec, "price": round(px, 3), "var_pct": round(var_p, 2), "high_52w": hi52, "low_52w": lo52, "couloir_pct": coul, "rsi": rsi, "macd": round(sma20 - sma50, 3), "sma20": sma20, "sma50": sma50, "signal": sig, "history": hist}

@router.post("/auth/register")
async def auth_register(req: Request):
    import auth_manager
    from api.auth import create_token
    b = await req.json()
    uname, pwd = str(b.get("username") or b.get("email") or "").strip(), str(b.get("password") or "")
    ok, msg = auth_manager.register_user(uname, pwd, email=str(b.get("email") or "").strip(), full_name=str(b.get("full_name") or uname).strip(), phone=str(b.get("phone") or "").strip())
    if not ok: raise HTTPException(status_code=400, detail=str(msg))
    u = auth_manager.authenticate_user(uname, pwd)
    return {"ok": True, "message": str(msg), "access_token": create_token(int(u["id"])), "token_type": "bearer", "user": u}

@router.post("/auth/reset-password")
async def auth_reset_password(req: Request):
    import hashlib
    b = await req.json()
    ident, new_pwd = str(b.get("username") or b.get("email") or "").strip(), str(b.get("new_password") or "")
    if len(new_pwd) < 6: raise HTTPException(status_code=400, detail="Mot de passe : 6 caracteres min.")
    with db.get_conn() as c:
        cur = c.execute("UPDATE users SET password_hash=? WHERE LOWER(username)=LOWER(?) OR LOWER(email)=LOWER(?)", (hashlib.sha256(new_pwd.encode()).hexdigest(), ident, ident))
        if cur.rowcount == 0: raise HTTPException(status_code=404, detail="Compte introuvable.")
    return {"ok": True, "message": "Mot de passe reinitialise."}