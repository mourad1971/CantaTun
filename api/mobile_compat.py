try:
    from api import virtual_portfolio_service as _vps_boot
except Exception:
    pass
import hmac, hashlib, os, json, time
import math
from datetime import datetime
from fastapi import APIRouter, Depends, Body, HTTPException, Request
import pandas as pd
import db
from .auth import current_user_id

router = APIRouter()

def _fees_dict(gross: float, is_opcvm: bool = False) -> dict:
    g = max(0.0, float(gross))
    if is_opcvm or g <= 0:
        return {"total_fees": 0.0, "total_fees_dt": 0.0, "bvmt_rus_dt": 0.0, "tva_dt": 0.0, "net_dt": round(g, 3), "total_dt": round(g, 3)}
    bvmt_rus = round(g * 0.001042, 3)
    courtage = round(g * 0.004, 3)
    tva = round(g * 0.006 - courtage - bvmt_rus, 3)
    tot = round(courtage + bvmt_rus + tva, 3)
    return {"total_fees": tot, "total_fees_dt": tot, "bvmt_rus_dt": bvmt_rus, "tva_dt": tva, "net_dt": round(g - tot, 3), "total_dt": round(g + tot, 3)}

def _calc_positions_and_caps(conn, aid: int, cash_dt: float):
    px_map = {x["ticker"]: float(x["price"]) for x in (_latest_equities() + _latest_opcvm())}
    opc_map = {x["ticker"]: x for x in _latest_opcvm()}; opc_set = set(opc_map.keys())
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
        cat = ("FCP" if "FCP" in str(opc_map[tk].get("label", "")).upper() else "SICAV / OPCVM") if tk in opc_map else "ACTION"
        lbl = opc_map[tk]["label"] if tk in opc_map else tk
        pos.append({"ticker": tk, "label": lbl, "kind": cat, "qty": round(b["qty"], 3), "pru": round(b["cost_gross"] / b["qty"], 3), "pru_net": round(b["cost_net"] / b["qty"], 3), "cost_net": round(b["cost_net"], 3), "last_price": round(lp, 3), "sell_fees": f_sell, "net_sell_val": net_v, "pnl_dt": pnl_net, "pnl_pct": pnl_pct})
    return pos, round(float(cash_dt) + tot_val, 3)
def _latest_equities(ex='BVMT'):
    with db.get_conn(ex) as c:
        names = {r[0]: (r[1] or r[0], r[2] or "") for r in c.execute("SELECT ticker, name, sector FROM companies").fetchall()}
        df = pd.read_sql("SELECT ticker, date, close, volume FROM prices ORDER BY ticker, date", c)
    out = []
    for tk, g in df.groupby("ticker"):
        if g.empty: continue
        last = float(g.iloc[-1]["close"] or 0)
        prev = float(g.iloc[-2]["close"]) if len(g) > 1 and g.iloc[-2]["close"] else last
        var = max(-6.09, min(6.09, ((last - prev) / prev * 100.0) if prev > 0 else 0.0))
        nm, sec = names.get(tk, (tk, ""))
        out.append({"ticker": tk, "label": nm, "name": nm, "sector": sec, "kind": "action", "price": round(last, 3), "close": round(last, 3), "var_pct": round(var, 2), "volume": float(g.iloc[-1]["volume"] or 0)})
    from api.live_quotes_sync import sync_bvmt_live
    return sync_bvmt_live(out)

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
def get_titres(req: Request, exchange: str = ''):
    ex = (exchange or req.headers.get('X-Exchange') or 'BVMT').strip().upper()
    return _latest_equities(ex) + (_latest_opcvm() if ex == 'BVMT' else [])

@router.get("/market/orderbook")
def market_orderbook(req: Request, ticker: str):
    import market_sync
    ex = req.headers.get("X-Exchange", "BVMT").strip().upper() or "BVMT"
    tk = (ticker or "").strip().upper()
    ob = market_sync.sync_and_get_orderbook(tk) if ex == "BVMT" else {}
    if not ob or not (ob.get("bid") or ob.get("ask")):
        try:
            with db.get_conn(ex) as c:
                r = c.execute("SELECT bid, bid_qty, bid_ord, bids_qty, ask, ask_qty, ask_ord, asks_qty FROM orderbook_last_session WHERE UPPER(ticker)=? ORDER BY session_date DESC, captured_at DESC LIMIT 1", (tk,)).fetchone()
                if r:
                    ob = {"bid": r[0], "bidQty": r[1], "bidOrd": r[2], "bidsQty": r[3], "ask": r[4], "askQty": r[5], "askOrd": r[6], "asksQty": r[7]}
        except Exception:
            pass
    asks, bids = [], []
    if float(ob.get("ask") or 0) > 0 or int(ob.get("askQty") or 0) > 0:
        asks.append({"price": f"{float(ob.get('ask') or 0):.3f}", "qty": int(ob.get("askQty") or 0), "ord": int(ob.get("askOrd") or 0)})
    rem_a = int(ob.get("asksQty") or 0) - int(ob.get("askQty") or 0)
    if rem_a > 0:
        asks.append({"price": "Prof. Vente", "qty": rem_a, "ord": 0})
    if float(ob.get("bid") or 0) > 0 or int(ob.get("bidQty") or 0) > 0:
        bids.append({"price": f"{float(ob.get('bid') or 0):.3f}", "qty": int(ob.get("bidQty") or 0), "ord": int(ob.get("bidOrd") or 0)})
    rem_b = int(ob.get("bidsQty") or 0) - int(ob.get("bidQty") or 0)
    if rem_b > 0:
        bids.append({"price": "Prof. Achat", "qty": rem_b, "ord": 0})
    bq, aq = int(ob.get("bidsQty") or 0), int(ob.get("asksQty") or 0)
    b1, a1 = float(ob.get("bid") or 0), float(ob.get("ask") or 0)
    b1q, a1q = int(ob.get("bidQty") or 0), int(ob.get("askQty") or 0)
    tot_q = bq + aq
    imb = round(((bq - aq) / tot_q) * 100, 1) if tot_q > 0 else 0.0
    sp_pct = round(((a1 - b1) / b1) * 100, 2) if (b1 > 0 and a1 >= b1) else 0.0
    fear = 50
    anomalies = []
    if tot_q == 0:
        fear = 72
        anomalies.append("Carnet vide : absence de contrepartie visible")
    else:
        fear -= int(imb * 0.35)
        if imb <= -45: anomalies.append(f"Pression vendeuse extreme ({abs(imb):.0f}% offre)")
        if sp_pct > 1.5:
            fear += min(25, int(sp_pct * 6))
            anomalies.append(f"Spread anormalement large ({sp_pct:.2f}%) : risque de slippage")
        if (b1q > 0 and bq > 0 and b1q / bq < 0.08) or (a1q > 0 and aq > 0 and a1q / aq < 0.08):
            fear += 12
            anomalies.append("1ere limite tres fine (<8% du carnet) : mur de liquidite decale")
    fear = max(5, min(95, fear))
    lbl = "PANIQUE / PEUR FORTE" if fear >= 72 else ("PRUDENCE / TENSION" if fear >= 56 else ("NEUTRE / EQUILIBRE" if fear >= 42 else "CONFIANCE / APPETIT"))
    return {"ticker": tk, "mode": ob.get("mode", "EMPTY"), "session_date": ob.get("session_date", ""), "captured_at": ob.get("captured_at", ""), "asks": asks, "bids": bids, "bids_qty": bq, "asks_qty": aq, "static_min": float(ob.get("staticMin") or 0), "static_max": float(ob.get("staticMax") or 0), "fear_score": fear, "fear_label": lbl, "spread_pct": sp_pct, "imbalance_pct": imb, "slippage_anomalies": anomalies}

@router.get("/market/instruments")
def market_instruments(req: Request, exchange: str = ""):
    ex = (exchange or req.headers.get("X-Exchange") or "BVMT").strip().upper()
    try:
        eq = _latest_equities(ex)
    except Exception as e:
        print("instruments/equities:", repr(e)); eq = []
    try:
        op = _latest_opcvm() if ex == "BVMT" else []
    except Exception as e:
        print("instruments/opcvm:", repr(e)); op = []
    return {"actions": eq, "opcvm": op, "total": len(eq) + len(op)}

@router.get("/market/vitrine-summary")
def vitrine_summary():
    import time, market_sync
    now = time.time()
    if getattr(vitrine_summary, "_ts", 0) + 30 > now:
        return vitrine_summary._data
    try: eq = _latest_equities()
    except Exception: eq = []
    try: op = _latest_opcvm()
    except Exception: op = []
    avg_var = sum(x["var_pct"] for x in eq) / len(eq) if eq else 0.0
    vol_mdt = sum(x.get("volume", 0) * x.get("price", 0) for x in eq) / 1e6
    try:
        live = market_sync.fetch_bvmt_live_indices() or {}
    except Exception:
        live = {}
    try:
        bm = market_sync.sync_bct_macro_live() or {}
    except Exception:
        bm = {}
    res = {"indices": {"tunindex_val": live.get("tunindex", "19 428,81"), "tunindex_var": str(live.get("tunindex_var", f"{avg_var:+.2f}")).replace("%", "").strip(), "last_tunindex20": live.get("tunindex20", "8 563,01"), "last_tunindex20_var": str(live.get("tunindex20_var", f"{avg_var*1.05:+.2f}")).replace("%", "").strip(), "session_vol_mdt": live.get("session_vol_mdt") or f"{vol_mdt:.2f} MDT"}, "macros": [{"label": k, "valeur": (bm.get(c) or ["-"])[0]} for k, c in [("TMM BCT", "TN_TMM"), ("EUR/TND", "EUR_TND"), ("USD/TND", "USD_TND"), ("BMC BCT", "TN_BMC"), ("Refin. BCT", "TN_REFIN"), ("Inflation INS", "TN_INFL")]], "opcvm_stats": op[:12], "total_opcvm": len(op)}
    vitrine_summary._ts, vitrine_summary._data = now, res
    return res










@router.get("/market/movers-signals")
def movers_signals():
    eq = sorted(_latest_equities(), key=lambda x: x["var_pct"], reverse=True)
    return {"gainers": eq[:5], "losers": list(reversed(eq[-5:]))}

@router.post("/cea/simulate")
async def cea_simulate(req: Request):
    import datetime, cea_simulator
    b = await req.json()
    rev = float(b.get("revenu_brut") or 0)
    per = str(b.get("periodicite") or "annuel").lower()
    prof = str(b.get("profil") or "Salarie").lower()
    rev_an = rev * 12.0 if ("mens" in per and "sal" in prof) else rev
    cnss = round(rev_an * 0.0918, 3) if "sal" in prof else 0.0
    abatt_sal = round(rev_an * 0.25, 3) if "retrait" in prof else (round(min(2000.0, max(0.0, rev_an - cnss) * 0.10), 3) if "sal" in prof else 0.0)
    bic = float(b.get("revenus_bic") or 0) * (0.80 if "forf" in str(b.get("regime_bic") or "").lower() else 1.0)
    lib = float(b.get("revenus_liberaux") or 0) * (0.80 if "forf" in str(b.get("regime_liberal") or "").lower() else 1.0)
    fonc = float(b.get("revenus_fonciers") or 0) * (0.80 if "forf" in str(b.get("regime_foncier") or "").lower() else 1.0)
    pens = float(b.get("pension_imposable") or 0) * 0.75
    rev_net = max(0.0, rev_an - cnss - abatt_sal) + bic + lib + fonc + pens
    ded_fam = round((300.0 if b.get("chef_famille", True) else 0.0) + int(b.get("nb_enfants") or 0)*100.0 + int(b.get("nb_etudiants_non_boursiers") or 0)*1000.0 + min(100000.0, max(0.0, float(b.get("assurance_vie") or 0))) + max(0.0, float(b.get("interets_logement") or 0)), 3)
    assiette = max(0.0, rev_net - ded_fam)
    ir0 = cea_simulator.calculer_irpp_tunisie_2026(assiette)
    tmi = round(max(0.0, (cea_simulator.calculer_irpp_tunisie_2026(assiette + 1000.0) - ir0) / 1000.0) * 100.0, 1)
    plancher = round(ir0 * 0.45, 3)
    vers_opt = next((v for v in range(10, 100010, 10) if cea_simulator.calculer_irpp_tunisie_2026(max(0.0, assiette - v)) <= plancher), min(100000.0, assiette))
    vers = float(vers_opt) if "inv" in str(b.get("mode") or "").lower() else float(b.get("versement_cea") or 10000)
    ded = min(100000.0, assiette, max(0.0, vers))
    ir_th = cea_simulator.calculer_irpp_tunisie_2026(max(0.0, assiette - ded))
    ir1 = max(plancher, ir_th) if ir0 > 0 else 0.0
    eco = round(max(0.0, ir0 - ir1), 2)
    freq_5y = str(b.get("frequence_5y") or "periodique").lower()
    r_b = max(0.0, min(0.25, float(b.get("taux_bourse") or 8.0) / 100.0))
    cap_cea = cap_ep = cumul_eco = tot_v = 0.0
    yearly = []
    for yr in range(1, 6):
        ap = vers if (yr == 1 or freq_5y != "unique") else 0.0
        tot_v += ap
        d_y = min(100000.0, assiette, max(0.0, ap))
        eco_y = round(max(0.0, ir0 - (max(plancher, cea_simulator.calculer_irpp_tunisie_2026(max(0.0, assiette - d_y))) if ir0 > 0 else 0.0)), 2) if ap > 0 else 0.0
        cumul_eco += eco_y
        cap_cea, cap_ep = (cap_cea + ap) * (1.0 + r_b), (cap_ep + ap) * 1.06
        yearly.append({"annee": yr, "verse_cumul": round(tot_v), "capital_cea": round(cap_cea), "eco_cumul": round(cumul_eco), "patrimoine_cea": round(cap_cea + cumul_eco), "epargne_classique": round(cap_ep)})
    pat_f = round(cap_cea + cumul_eco)
    rend_eq = round(((pat_f / tot_v) ** 0.2 - 1.0) * 100.0, 1) if tot_v > 0 else 0.0
    return {"revenu_brut": round(rev_an, 2), "cnss": round(cnss, 2), "frais_pro": round(abatt_sal, 2), "deductions_famille": round(ded_fam, 2), "assiette_initiale": round(assiette, 2), "irpp_sans_cea": round(ir0, 2), "irpp_final_cea": round(ir1, 2), "minimum_impot": round(plancher, 2), "tmi_pct": tmi, "versement_retenu": round(ded, 2), "versement_optimal": round(vers_opt, 2), "economie_impot": eco, "economie_mensuelle": round(eco / 12.0, 2), "rendement_fiscal_pct": round((eco / ded * 100.0), 1) if ded > 0 else 0.0, "gain_impot_pct": round((eco / ir0 * 100.0), 1) if ir0 > 0 else 0.0, "plancher_atteint": bool(ir0 > 0 and ir_th <= plancher), "unlock_date": f"01/01/{datetime.date.today().year + 6}", "projection_5y": {"frequence": freq_5y, "taux_bourse_pct": round(r_b * 100.0, 1), "total_verse": round(tot_v), "gains_bourse": round(cap_cea - tot_v), "capital_cea": round(cap_cea), "economie_5y": round(cumul_eco), "patrimoine_final": pat_f, "epargne_classique": round(cap_ep), "avantage_vs_epargne": round(pat_f - cap_ep), "rendement_annuel_equiv": rend_eq, "yearly": yearly}}

@router.post("/cea/send-report")
async def cea_send_report(req: Request):
    b = await req.json()
    em, sm = str(b.get("email") or "").strip(), str(b.get("summary") or "").strip()
    if "@" not in em or not sm: raise HTTPException(status_code=400, detail="E-mail ou rapport invalide.")
    _send_real_email_otp(em, sm, subject="bTAQ.AI - Votre simulation fiscale & patrimoniale CEA")
    return {"ok": True, "message": f"Simulation envoyée à {em}"}

_VIRT = {"account": {"account_type": "CTO", "initial_cash": 50000.0, "cash_balance": 50000.0}, "positions": [], "transactions": []}

def _fees_bvmt(gross: float):
    bvmt = round(gross * 0.008, 3)
    rus = round(gross * 0.001, 3)
    tva = round((bvmt + rus) * 0.19, 3)
    tot = round(bvmt + rus + tva, 3)
    return bvmt, rus, tva, tot

_VIRT_USERS = {}
def _virt_cfg(ex: str):
    ex = (ex or "BVMT").strip().upper()
    cfg = {
        "BVMT": ("DT", 50000.0, 0.008, 0.001, 0.19, "BVMT (0.8%) + RUS (0.1%) + TVA (19%)"),
        "TADAWUL": ("SAR", 100000.0, 0.00155, 0.0, 0.15, "Tadawul (0.155%) + VAT (15%)"),
        "ADX": ("AED", 100000.0, 0.00275, 0.0, 0.05, "ADX (0.275%) + VAT (5%)"),
        "DFM": ("AED", 100000.0, 0.00275, 0.0, 0.05, "DFM (0.275%) + VAT (5%)"),
    }
    return ex, cfg.get(ex, cfg["BVMT"])

def _get_virt(uid: int, ex: str = "BVMT"):
    ex, (cur, init_cash, b_rate, r_rate, vat_rate, formula) = _virt_cfg(ex)
    store = globals().setdefault("_VIRT_STORE", {})
    key = f"{uid}:{ex}"
    if key not in store:
        store[key] = {
            "account": {
                "exchange": ex, "currency": cur, "account_type": f"CTO {ex}",
                "initial_cash": init_cash, "cash_balance": init_cash,
                "broker_fee_pct": round(b_rate * 100, 3), "rus_fee_pct": round(r_rate * 100, 3),
                "vat_pct": round(vat_rate * 100, 1), "fee_formula": formula,
            },
            "positions": [], "transactions": [],
        }
    return store[key]

@router.get("/virtual/state")
def virtual_state(req: Request, uid: int = Depends(current_user_id)):
    return _get_virt(uid, req.headers.get("X-Exchange", "BVMT"))

@router.post("/virtual/order")
async def virtual_order(req: Request, uid: int = Depends(current_user_id)):
    ex = req.headers.get("X-Exchange", "BVMT")
    v = _get_virt(uid, ex); b = await req.json()
    _, (cur, _, b_rate, r_rate, vat_rate, _) = _virt_cfg(ex)
    tk, side = str(b.get("ticker") or "").strip().upper(), str(b.get("side") or "").strip().upper()
    qty, px = int(b.get("qty") or b.get("quantity") or 0), float(b.get("price") or 0)
    if not tk or side not in ("BUY", "SELL") or qty <= 0 or not (math.isfinite(px) and px > 0):
        raise HTTPException(400, "Ordre virtuel invalide")
    gross = round(qty * px, 3)
    f_brk, f_rus = round(gross * b_rate, 3), round(gross * r_rate, 3)
    f_vat = round((f_brk + f_rus) * vat_rate, 3)
    fees = round(f_brk + f_rus + f_vat, 3)
    net = round(gross + fees if side == "BUY" else gross - fees, 3)
    cash = float(v["account"]["cash_balance"])
    pos = next((x for x in v["positions"] if x["ticker"] == tk), None)
    if side == "BUY" and net > cash:
        return {"ok": False, "message": f"Solde insuffisant ({cash:.2f} {cur} < {net:.2f} {cur})"}
    if side == "SELL" and (not pos or pos["qty"] < qty):
        return {"ok": False, "message": f"Quantit\u00e9 d\u00e9tenue insuffisante pour {tk}"}
    v["account"]["cash_balance"] = round(cash - net if side == "BUY" else cash + net, 3)
    if side == "BUY":
        if pos:
            tot_q = pos["qty"] + qty
            pos["avg_price"] = round((pos["qty"] * pos["avg_price"] + gross) / tot_q, 3)
            pos["qty"] = tot_q; pos["value"] = round(tot_q * px, 3)
        else:
            v["positions"].append({"ticker": tk, "qty": qty, "avg_price": px, "value": gross})
    else:
        pos["qty"] -= qty
        if pos["qty"] <= 0: v["positions"].remove(pos)
        else: pos["value"] = round(pos["qty"] * px, 3)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    v["transactions"].insert(0, {"ts": ts, "exec_date": ts, "ticker": tk, "side": side, "qty": qty, "price": px, "fees": fees, "net": net, "net_amount": net})
    return {"ok": True, "message": f"{side} {qty} {tk} @ {px:.3f} {cur} (Frais TTC: {fees:.3f} {cur})", "fees": fees, "net": net}

@router.get("/auth/me")
def get_auth_me(uid: int = Depends(current_user_id)):
    import auth_manager
    prof = auth_manager.get_client_profile(uid) or {}
    prof.pop("password_hash", None)
    import os as _os, sqlite3 as _sq
    _dbp = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'data', 'bvmt.db')
    _os.makedirs(_os.path.dirname(_dbp), exist_ok=True)
    with _sq.connect(_dbp, timeout=15) as _cn:
        _cn.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT)")
        _rw = _cn.execute("SELECT value FROM app_settings WHERE key='trial_1m_enabled'").fetchone()
    prof["trial_1m_enabled"] = (_rw[0] != "0") if _rw else True
    return {"user": prof, **prof}

@router.post("/auth/activate-trial")
def activate_free_trial_1m(uid: int = Depends(current_user_id)):
    from datetime import datetime as _dt, timedelta as _td
    import os as _os, sqlite3 as _sq
    _dbp = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'data', 'bvmt.db')
    with _sq.connect(_dbp, timeout=15) as cn:
        cn.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT)")
        st = cn.execute("SELECT value FROM app_settings WHERE key='trial_1m_enabled'").fetchone()
        if st and st[0] == "0":
            raise HTTPException(400, "L'offre 1 mois d'essai gratuit est actuellement supprimée.")
        u = cn.execute("SELECT COALESCE(promo_test_used, 0) FROM users WHERE id=?", (int(uid),)).fetchone()
        if not u:
            raise HTTPException(404, "Compte introuvable.")
        if int(u[0] or 0) == 1:
            raise HTTPException(400, "Vous avez déjà bénéficié de votre essai gratuit d'1 mois (offre unique).")
        end30 = (_dt.utcnow() + _td(days=30)).strftime("%Y-%m-%d")
        cn.execute("UPDATE users SET role='pro', promo_test_used=1, subscription_end=? WHERE id=?", (end30, int(uid)))
        cn.commit()
    return {"ok": True, "message": f"Essai gratuit 1 mois activé jusqu'au {end30}.", "subscription_end": end30}

@router.post("/admin/trial-offer/toggle")
def admin_toggle_trial_offer(payload: dict, uid: int = Depends(current_user_id)):
    import auth_manager as _am
    me = _am.get_client_profile(uid) or {}
    if str(me.get("role", "")).lower() != "admin":
        raise HTTPException(403, "Réservé à l'administrateur.")
    en = "1" if payload.get("enabled", True) else "0"
    import os as _os, sqlite3 as _sq
    _dbp = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'data', 'bvmt.db')
    with _sq.connect(_dbp, timeout=15) as cn:
        cn.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT)")
        cn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('trial_1m_enabled', ?)", (en,))
        cn.commit()
    return {"ok": True, "trial_1m_enabled": en == "1"}

def _read_local_secret(key: str, default: str = "") -> str:
    import os, tomllib
    from pathlib import Path
    val = os.getenv(key)
    if val: return val.strip()
    root = Path(__file__).resolve().parent.parent
    env_p = root / ".env"
    if env_p.exists():
        for line in env_p.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if k.strip() == key and v.strip():
                    return v.strip().strip('"').strip("'")
    sec_p = root / ".streamlit" / "secrets.toml"
    if sec_p.exists():
        data = tomllib.loads(sec_p.read_text(encoding="utf-8"))
        if key in data and str(data[key]).strip():
            return str(data[key]).strip()
    return default

def _otp_db():
    import sqlite3
    c = sqlite3.connect(DB_PATH, timeout=30)
    c.execute("CREATE TABLE IF NOT EXISTS api_otp_codes (scope TEXT, target TEXT, code_hash TEXT, expires_at REAL, tries INTEGER DEFAULT 0, PRIMARY KEY (scope, target))")
    return c

def _verify_api_otp(scope: str, target: str, code_in: str):
    import time, hashlib, hmac
    t = (target or "").strip().lower()
    if not t or not (code_in or "").strip():
        return False, "Code de v\u00e9rification OTP requis."
    with _otp_db() as c:
        row = c.execute("SELECT code_hash, expires_at, tries FROM api_otp_codes WHERE scope=? AND target=?", (scope, t)).fetchone()
        if not row:
            return False, "Aucun code OTP actif. Cliquez sur Envoyer le code."
        if time.time() > float(row[1] or 0):
            c.execute("DELETE FROM api_otp_codes WHERE scope=? AND target=?", (scope, t))
            return False, "Code OTP expir? (10 min). Demandez un nouveau code."
        if int(row[2] or 0) >= 5:
            return False, "Trop de tentatives (5 max). Demandez un nouveau code."
        c.execute("UPDATE api_otp_codes SET tries = tries + 1 WHERE scope=? AND target=?", (scope, t))
        h_got = hashlib.sha256(code_in.strip().encode()).hexdigest()
        if not hmac.compare_digest(row[0], h_got):
            return False, "Code OTP incorrect."
        c.execute("DELETE FROM api_otp_codes WHERE scope=? AND target=?", (scope, t))
    return True, "OK"

@router.post("/auth/otp/send")
async def auth_send_otp(req: Request):
    import time, secrets, hashlib
    from urllib.parse import quote
    from email.message import EmailMessage
    import account_recovery, captcha_security
    b = await req.json()
    scope = str(b.get("scope") or "register").strip()
    channel = str(b.get("channel") or "email").strip().lower()
    ident = str(b.get("identifier") or "").strip()
    email = str(b.get("email") or "").strip().lower()
    phone = str(b.get("phone") or "").strip()
    if scope in ("forgot_password", "security_update"):
        u = account_recovery.find_user_by_identifier(ident, db_path=DB_PATH)
        if not u and any(c.isdigit() for c in ident):
            dig = "".join(c for c in ident if c.isdigit())[-8:]
            if len(dig) == 8:
                with sqlite3.connect(DB_PATH) as _c:
                    _c.row_factory = sqlite3.Row
                    _r = _c.execute("SELECT * FROM users WHERE REPLACE(REPLACE(phone,' ',''),'+','') LIKE ?", (f"%{dig}",)).fetchone()
                    if _r: u = dict(_r)
        if not u:
            raise HTTPException(status_code=404, detail="Compte introuvable.")
        if not email: email = (u.get("email") or "").strip().lower()
        if not phone: phone = (u.get("phone") or "").strip()
    code = f"{secrets.randbelow(1000000):06d}"
    h_code = hashlib.sha256(code.encode()).hexdigest()
    if channel == "email":
        if "@" not in email:
            raise HTTPException(status_code=400, detail="Aucune adresse e-mail valide trouv\u00e9e.")
        if email.split("@")[-1] in getattr(captcha_security, "_DISPOSABLE", set()):
            raise HTTPException(status_code=400, detail="Les adresses e-mail jetables sont interdites.")
        try:
            _send_real_email_otp(email, f"Bonjour,{chr(10)}{chr(10)}Votre code de verification bTAQ.AI est : {code} (valable 10 minutes).", "bTAQ.AI - Code de verification")
        except Exception as _se:
            raise HTTPException(status_code=400, detail=f"Envoi e-mail impossible : {_se}")
        target = email
        msg_ok = f"Code OTP envoy\u00e9 \u00e0 {account_recovery._mask_email(email)} (valable 10 min)."
        wa_url = ""
    else:
        raise HTTPException(status_code=400, detail="Canal WhatsApp temporairement indisponible. Utilisez OTP E-mail.")
        dig = "".join(c for c in phone if c.isdigit())
        if len(dig) == 8: dig = "216" + dig
        if len(dig) < 10:
            raise HTTPException(status_code=400, detail="Num\u00e9ro WhatsApp invalide ou absent sur ce compte.")
        target = dig
        wa_txt = quote(f"\u03b2TAQ.AI - Code de s\u00e9curit\u00e9 : {code} (valable 10 min).")
        wa_url = f"https://wa.me/{dig}?text={wa_txt}"
        msg_ok = f"Code WhatsApp g\u00e9n\u00e9r\u00e9 pour {account_recovery._mask_phone(dig)} (valable 10 min)."
    with _otp_db() as c:
        c.execute("INSERT OR REPLACE INTO api_otp_codes (scope, target, code_hash, expires_at, tries) VALUES (?, ?, ?, ?, 0)", (scope, target, h_code, time.time() + 600))
    return {"ok": True, "message": msg_ok, "target": target, "whatsapp_url": wa_url}

@router.post("/auth/update-profile")
@router.post("/auth/profile")
async def post_auth_update_profile(req: Request):
    import auth_manager, account_recovery
    uid = _uid(req)
    d = await req.json()
    db_file = DB_PATH
    with db.get_conn() as c:
        row = c.execute("SELECT email, phone, password_hash FROM users WHERE id=?", (uid,)).fetchone()
    old_em, old_ph, old_hash = (row[0] or "").strip().lower(), (row[1] or "").strip(), (row[2] or "")
    new_em, new_ph, new_pw = str(d.get("email") or "").strip().lower(), str(d.get("phone") or "").strip(), str(d.get("new_password") or "").strip()
    sensitive = bool(new_pw) or (new_em != old_em) or (new_ph != old_ph)
    if sensitive:
        cur_p = str(d.get("current_password") or "")
        if not cur_p or not auth_manager.verify_password(cur_p, old_hash):
            return {"ok": False, "message": "Mot de passe actuel requis ou invalide."}
        otp_target = str(d.get("otp_target") or old_em or new_em).strip().lower()
        ok_o, msg_o = _verify_api_otp("security_update", otp_target, str(d.get("otp_code") or ""))
        if not ok_o:
            return {"ok": False, "message": msg_o}
    ok, msg = auth_manager.update_client_profile(uid, str(d.get("full_name") or "").strip(), str(d.get("account_type") or "Particulier"), new_em, new_ph, str(d.get("address") or ""), str(d.get("company_name") or ""), str(d.get("tax_id") or ""), str(d.get("hq_address") or ""), str(d.get("target_profile") or ""), db_path=db_file)
    if not ok: return {"ok": False, "message": str(msg)}
    if new_pw:
        ok_p, msg_p = auth_manager.change_user_password(uid, new_pw, db_path=db_file)
        if not ok_p: return {"ok": False, "message": str(msg_p)}
    return {"ok": True, "message": "Parametres mis \u00e0 jour apres v\u00e9rification OTP."}

@router.get("/comptes")
def get_comptes(req: Request, uid: int = Depends(current_user_id)):
    ex = req.headers.get("X-Exchange", "BVMT").strip().upper() or "BVMT"
    suid = _scoped_uid(uid, ex)
    with db.get_conn(ex) as c:
        accs = _user_accounts(c, suid)
        return {"accounts": accs, "comptes": accs}

def _ensure_b2b_cols(c):
    c.execute("CREATE TABLE IF NOT EXISTS real_accounts (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, account_name TEXT, envelope TEXT, broker TEXT, cash_dt REAL DEFAULT 0, cea_deposit_year INTEGER DEFAULT 2026, created_at TEXT, broker_client_ref TEXT DEFAULT '', broker_email TEXT DEFAULT '', broker_phone TEXT DEFAULT '')")
    for col in ("account_number TEXT DEFAULT ''", "rib TEXT DEFAULT ''", "broker_onboarding_url TEXT DEFAULT ''", "broker_api_url TEXT DEFAULT ''", "broker_api_key TEXT DEFAULT ''"):
        try: c.execute(f"ALTER TABLE real_accounts ADD COLUMN {col}")
        except Exception: pass

def _user_accounts(c, uid):
    _ensure_b2b_cols(c)
    rows = c.execute(
        "SELECT id, account_name, envelope, broker, cash_dt, cea_deposit_year, created_at, COALESCE(broker_client_ref,''), COALESCE(broker_email,''), COALESCE(broker_phone,''), COALESCE(account_number,''), COALESCE(rib,''), COALESCE(broker_onboarding_url,''), COALESCE(broker_api_url,''), COALESCE(broker_api_key,'') FROM real_accounts WHERE user_id=? ORDER BY id ASC",
        (uid,),
    ).fetchall()
    if not rows:
        c.execute(
            "INSERT INTO real_accounts (user_id, account_name, envelope, broker, cash_dt, cea_deposit_year, created_at, broker_client_ref, broker_email) VALUES (?,?,?,?,?,2026,datetime('now'),?,?)",
            (uid, "Compte Principal", "ORDINAIRE", "COURTIER TEST", 0.0, "", "ordres@tunisievaleurs.com"),
        )
        rows = c.execute(
            "SELECT id, account_name, envelope, broker, cash_dt, cea_deposit_year, created_at, COALESCE(broker_client_ref,''), COALESCE(broker_email,''), COALESCE(broker_phone,''), COALESCE(account_number,''), COALESCE(rib,''), COALESCE(broker_onboarding_url,''), COALESCE(broker_api_url,''), COALESCE(broker_api_key,'') FROM real_accounts WHERE user_id=? ORDER BY id ASC",
            (uid,),
        ).fetchall()
    return [
        {"id": r[0], "account_name": r[1], "envelope": r[2], "broker": r[3], "cash_dt": float(r[4] or 0.0), "cea_deposit_year": float(r[5] or 0.0), "created_at": r[6], "broker_client_ref": r[7], "broker_email": r[8], "broker_phone": r[9], "account_number": r[10], "rib": r[11], "broker_onboarding_url": r[12], "broker_api_url": r[13], "broker_api_key": r[14]}
        for r in rows
    ]

@router.get("/portefeuille")
def get_portefeuille(req: Request, account_id: int = 0, uid: int = Depends(current_user_id)):
    uid = _scoped_uid(uid, req.headers.get('X-Exchange', 'BVMT'))
    with db.get_conn(str(uid).split(':')[-1] if ':' in str(uid) else 'BVMT') as c:
        accs = _user_accounts(c, uid)
        acc = next((a for a in accs if a["id"] == account_id), accs[0])
        aid = acc["id"]
        txs = c.execute("SELECT ticker, side, qty, price, fees FROM real_transactions WHERE account_id=? ORDER BY id DESC LIMIT 30", (aid,)).fetchall()
        mvs = c.execute("SELECT id, mv_date, mv_type, amount, cash_after FROM real_cash_movements WHERE account_id=? ORDER BY id DESC LIMIT 30", (aid,)).fetchall()
        tks = [r["ticker"] for r in _latest_equities()]
        cm_list = [{"ref_index": f"MV-{r[0]}", "mv_date": r[1], "mv_type": r[2], "amount": r[3], "cash_after": r[4]} for r in mvs]; ord_list = [{"ticker": r[0], "side": r[1], "qty": r[2], "price": r[3], "fees": r[4], "status": "EXECUT\u00c9"} for r in txs]
        pos_list, _ = _calc_positions_and_caps(c, aid, acc.get("cash_dt", 0)); acc["positions"] = pos_list; acc["cash_movements"] = cm_list; acc["orders"] = ord_list
        return {"account": acc, "accounts": accs, "comptes": accs, "positions": pos_list, "cash_movements": cm_list, "orders": ord_list, "tickers": tks}

@router.post("/caisse/mouvement")
@router.post("/real-portfolio/mouvement-caisse")
@router.post("/portefeuille/caisse")
async def post_caisse(req: Request, uid: int = Depends(current_user_id)):
    uid = _scoped_uid(uid, req.headers.get('X-Exchange', 'BVMT'))
    d = await req.json()
    aid, amt, mtype = int(d.get("account_id", 1)), abs(float(d.get("amount", 0))), str(d.get("mv_type", "VERSEMENT")).upper()
    is_cr = any(k in mtype for k in ("DEPOT", "VERSEMENT", "CREDIT")); delta = amt if is_cr else -amt
    with db.get_conn() as c:
        row = c.execute("SELECT cash_dt FROM real_accounts WHERE id=? AND user_id=?", (aid, uid)).fetchone()
        if not row: raise HTTPException(403, "Compte non autorise")
        cur = float(row[0]) if row else 0.0
        if not is_cr and amt > cur + 1e-6:
            raise HTTPException(400, "Solde especes insuffisant")
        new_cash = round(cur + delta, 3)
        c.execute("UPDATE real_accounts SET cash_dt=? WHERE id=?", (new_cash, aid))
        c.execute("INSERT INTO real_cash_movements(account_id, mv_date, mv_type, amount, cash_after) VALUES(?,date('now'),?,?,?)", (aid, mtype, amt, new_cash))
    return {"ok": True, "cash_dt": new_cash}

@router.post("/ordres/simuler")
async def post_simuler_ordre(req: Request, uid: int = Depends(current_user_id)):
    d = await req.json()
    aid, tk, side = int(d.get("account_id", 1)), str(d.get("ticker", "")), str(d.get("side", "ACHAT")).upper()
    qty, px = float(d.get("qty", 0)), float(d.get("price", 0))
    gross = round(qty * px, 3)
    if side not in ("ACHAT", "VENTE") or not (math.isfinite(qty) and qty > 0 and math.isfinite(px) and px > 0):
        raise HTTPException(status_code=400, detail="Parametres d'ordre invalides")
    with db.get_conn() as c:
        is_opc = c.execute("SELECT 1 FROM opcvm WHERE code=?", (tk,)).fetchone() is not None
        row_c = c.execute("SELECT cash_dt FROM real_accounts WHERE id=? AND user_id=?", (aid, uid)).fetchone()
        if not row_c: raise HTTPException(status_code=403, detail="Compte non autorise")
        cash_av = round(float(row_c[0]) if row_c else 0.0, 3)
        _, tot_ptf = _calc_positions_and_caps(c, aid, cash_av)
        ob = c.execute("SELECT ask1_qty, ask1_price, bid1_qty, bid1_price FROM orderbook_snapshots WHERE ticker=? ORDER BY id DESC LIMIT 1", (tk,)).fetchone()
    f = _fees_dict(gross, is_opc)
    max_utc = round(tot_ptf * 0.25, 3)
    max_slip = round(float(ob[0] or 0) * float(ob[1] or px), 3) if (ob and side == "ACHAT") else (round(float(ob[2] or 0) * float(ob[3] or px), 3) if ob else gross)
    return {"gross": gross, "side": side, **f, "cash_available": cash_av, "max_utc_25": max_utc, "max_slippage_1st": max_slip}

@router.post("/ordres")
@router.post("/real-portfolio/passer-ordre")
async def post_ordre(req: Request, uid: int = Depends(current_user_id)):
    _ex = req.headers.get('X-Exchange', 'BVMT')
    uid = _scoped_uid(uid, _ex)
    d = await req.json()
    _assert_ticker_exchange(d.get('ticker', ''), _ex)
    aid, tk, side = int(d.get("account_id", 1)), str(d.get("ticker", "")).strip().upper(), str(d.get("side", "")).strip().upper()
    qty, px = float(d.get("qty", 0)), float(d.get("price", 0))
    if not tk or side not in ("ACHAT", "VENTE") or not (math.isfinite(qty) and qty > 0 and math.isfinite(px) and px > 0):
        raise HTTPException(400, "Parametres d'ordre invalides")
    BROKERS = {"TUNISIE VALEURS": "ordres@tunisievaleurs.com", "MAC SA": "ordres@macsa.com.tn", "AMEN INVEST": "ordres@ameninvest.com", "BNA CAPITAUX": "ordres@bnacapitaux.com.tn", "BIAT CAPITAL": "ordres@biatcapital.com.tn"}
    with db.get_conn() as c:
        acc = c.execute("SELECT cash_dt, broker FROM real_accounts WHERE id=? AND user_id=?", (aid, uid)).fetchone()
        if not acc: raise HTTPException(403, "Compte non autorise")
        b_mail = BROKERS.get(str(acc[1] or "").strip().upper())
        if not b_mail: raise HTTPException(400, "Intermediaire non autorise")
        if c.execute("SELECT COUNT(*) FROM broker_scheduled_orders WHERE user_id=? AND send_at >= datetime('now','-1 hour')", (uid,)).fetchone()[0] >= 10:
            raise HTTPException(429, "Quota horaire d'ordres atteint (10/h)")
        is_opc = c.execute("SELECT 1 FROM opcvm WHERE code=?", (tk,)).fetchone() is not None
        f = _fees_dict(qty * px, is_opc)
        if side == "ACHAT" and float(acc[0] or 0) < round(qty * px + f["total_fees"], 3):
            raise HTTPException(400, "Solde especes insuffisant")
        if side == "VENTE":
            held = c.execute("SELECT COALESCE(SUM(CASE WHEN side='ACHAT' THEN qty ELSE -qty END),0) FROM real_transactions WHERE account_id=? AND ticker=?", (aid, tk)).fetchone()[0]
            if float(held or 0) + 1e-6 < qty: raise HTTPException(400, "Quantite de titres detenus insuffisante")
        payload = json.dumps({"u": uid, "a": aid, "tk": tk, "s": side, "q": qty, "p": px, "t": int(time.time())}, sort_keys=True)
        sec = os.environ.get("BTAQ_JWT_SECRET", "").encode()
        ref = "BTAQ-" + hmac.new(sec, payload.encode(), hashlib.sha256).hexdigest()[:24].upper()
        c.execute("INSERT INTO broker_scheduled_orders(user_id, account_id, broker_email, send_at, order_body, auth_hash, status) VALUES(?,?,?,datetime('now'),?,?,?)", (uid, aid, b_mail, payload, ref, "EN_ATTENTE_BROKER"))
    return {"ok": True, "ref": ref, "status": "EN_ATTENTE_BROKER", "broker_email": b_mail, "fees": f}

@router.get("/analyse/{ticker}")
@router.get("/titres/{ticker}/analyse")
def get_analyse_ticker(ticker: str, days: int = 120, exchange: str = "BVMT"):
    import hashlib, json, os, sqlite3
    from datetime import datetime
    tk = ticker.strip().upper()
    _EX_MAP = {"TUNIS": "BVMT", "CASABLANCA": "CSE", "EGYPT": "EGX", "CAIRO": "EGX", "SAUDI": "TADAWUL", "RIYADH": "TADAWUL", "ABU DHABI": "ADX", "DUBAI": "DFM", "QATAR": "QSE", "DOHA": "QSE", "AMMAN": "ASE", "JORDAN": "ASE", "KUWAIT": "KWX", "JOHANNESBURG": "JSE", "SOUTH AFRICA": "JSE"}
    ex = _EX_MAP.get((exchange or "BVMT").strip().upper(), (exchange or "BVMT").strip().upper())
    days = max(15, min(365, int(days or 120)))
    eq = next((x for x in _latest_equities() if x["ticker"].upper() == tk), None) if ex == "BVMT" else None
    df = pd.DataFrame()
    ex_db = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "exchanges", f"{ex}.db")
    if ex != "BVMT" and os.path.exists(ex_db):
        con = sqlite3.connect(ex_db)
        df = pd.read_sql("SELECT session_date AS date, close, volume FROM ohlcv_history WHERE UPPER(ticker)=? OR UPPER(ticker) LIKE ? ORDER BY session_date ASC", con, params=(tk, tk + ".%"))
        row_c = con.execute("SELECT name, sector, last, change_pct FROM equities WHERE UPPER(ticker)=?", (tk,)).fetchone()
        con.close()
        nm = (row_c[0] if row_c and row_c[0] else tk)
        sec = (row_c[1] if row_c and row_c[1] else ex)
        if row_c:
            eq = {"ticker": tk, "name": nm, "sector": sec, "price": float(row_c[2] or 0), "var_pct": float(row_c[3] or 0)}
    elif ex == "BVMT":
        with db.get_conn() as c:
            df = pd.read_sql("SELECT date, close, volume FROM prices WHERE ticker=? ORDER BY date ASC", c, params=(tk,))
            row_c = c.execute("SELECT name, sector FROM companies WHERE ticker=?", (tk,)).fetchone()
        nm = (row_c[0] if row_c and row_c[0] else (eq or {}).get("name") or tk)
        sec = (row_c[1] if row_c and row_c[1] else "BVMT")
    if df.empty and not eq: raise HTTPException(404, "Titre inconnu")
    px = float(df["close"].iloc[-1]) if not df.empty else float(eq["price"])
    var_p = float(eq.get("var_pct", 0.0)) if eq else 0.0
    s252 = df["close"].tail(252) if not df.empty else pd.Series([px])
    hi52, lo52 = round(float(s252.max()), 3), round(float(s252.min()), 3)
    coul = round(((px - lo52) / (hi52 - lo52) * 100.0) if hi52 > lo52 else 50.0, 1)
    if not df.empty:
        df["sma20"] = df["close"].rolling(20, min_periods=5).mean()
        df["sma50"] = df["close"].rolling(50, min_periods=10).mean()
        ema12, ema26 = df["close"].ewm(span=12, adjust=False).mean(), df["close"].ewm(span=26, adjust=False).mean()
        macd_val = round(float((ema12 - ema26).iloc[-1]), 4)
        atr14 = round(float(df["close"].diff().abs().tail(14).mean() or px * 0.015), 3)
        std20 = float(df["close"].tail(20).std() or px * 0.02)
        sma20 = round(float(df["sma20"].iloc[-1]), 3) if pd.notna(df["sma20"].iloc[-1]) else px
        sma50 = round(float(df["sma50"].iloc[-1]), 3) if pd.notna(df["sma50"].iloc[-1]) else px
        bb_up, bb_lo = round(sma20 + 2 * std20, 3), round(max(0.01, sma20 - 2 * std20), 3)
        dlt = df["close"].diff().dropna()
        gain, loss = dlt.clip(lower=0).tail(14).mean(), (-dlt.clip(upper=0)).tail(14).mean()
        rsi = round(100.0 - (100.0 / (1.0 + (gain / loss))), 1) if loss and loss > 0 else 55.0
        sub = df.tail(days)
        series = [{"date": str(r["date"])[:10], "close": round(float(r["close"]), 3), "sma20": round(float(r["sma20"]), 3) if pd.notna(r["sma20"]) else None, "sma50": round(float(r["sma50"]), 3) if pd.notna(r["sma50"]) else None} for _, r in sub.iterrows()]
    else:
        sma20 = sma50 = px; macd_val = 0.0; atr14 = round(px * 0.015, 3); bb_up, bb_lo = round(px * 1.04, 3), round(px * 0.96, 3); rsi = 50.0
        series = [{"date": datetime.now().strftime("%Y-%m-%d"), "close": px, "sma20": px, "sma50": px}]
    sig = "HAUSSIER (AU-DESSUS MM20/MM50)" if px > sma20 > sma50 else ("BAISSIER (SOUS MM20/MM50)" if px < sma20 < sma50 else "NEUTRE / CONSOLIDATION")
    from api.ia_nemotron import synthese_bvmt
    syn_ia, src_ia = synthese_bvmt(tk, nm, px, var_p, rsi, sma20, sma50, sig)
    if ex != 'BVMT' and isinstance(syn_ia, str):
        from api.exchange_rules_guard import get_exchange_rules as _ger_syn
        _c_syn = str(_ger_syn(ex).get('currency') or ex)
        import re as _re_syn
        syn_ia = _re_syn.sub(r'\bDT\b', _c_syn, syn_ia).replace('BVMT', ex)
    vols = pd.to_numeric(df["volume"], errors="coerce").fillna(0).tail(20) if not df.empty else pd.Series([0.0])
    avg_vol = float(vols.mean()) if len(vols) > 0 else 0.0
    utc10 = max(1, int(round(avg_vol * 0.10))) if avg_vol > 0 else 0
    return {"ticker": tk, "name": nm, "sector": sec, "price": round(px, 3), "avg_vol_20": int(round(avg_vol)), "utc_10_qty": utc10, "var_pct": round(var_p, 2), "high_52w": hi52, "low_52w": lo52, "couloir_pct": coul, "sma20": sma20, "sma50": sma50, "rsi14": rsi, "macd": macd_val, "atr14": atr14, "bb_upper": bb_up, "bb_lower": bb_lo, "signal": sig, "series": series, "history": series, "synthese_ia": syn_ia, "source_ia": src_ia}

def _ensure_alerts_table(c):
    c.execute("CREATE TABLE IF NOT EXISTS price_alerts (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, scope TEXT, ticker TEXT, condition_type TEXT, target_value REAL, note TEXT, status TEXT, created_at TEXT)")

@router.get("/alerts")
def list_price_alerts(uid: int = Depends(current_user_id)):
    with db.get_conn() as c:
        _ensure_alerts_table(c)
        rows = c.execute("SELECT id, scope, ticker, condition_type, target_value, note, status, created_at FROM price_alerts WHERE user_id=? ORDER BY id DESC LIMIT 30", (uid,)).fetchall()
    return {"alerts": [{"id": r[0], "scope": r[1], "ticker": r[2], "condition_type": r[3], "target_value": r[4], "note": r[5], "status": r[6], "created_at": r[7]} for r in rows]}

@router.post("/alerts")
async def create_price_alert(req: Request, uid: int = Depends(current_user_id)):
    from datetime import datetime
    b = await req.json()
    scope = str(b.get("scope") or "CIBLE").upper()
    tk = str(b.get("ticker") or "GLOBAL").strip().upper()
    ctype = str(b.get("condition_type") or "TP_+10%").strip()
    tval = float(b.get("target_value") or 0)
    note = str(b.get("note") or "").strip()[:140]
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
    eq_map = {x["ticker"].upper(): float(x["price"]) for x in _latest_equities()}
    cur_px = eq_map.get(tk, 0.0)
    triggered = (cur_px > 0 and (("HAUSSE" in ctype or "TP" in ctype or "+" in ctype) and tval > 0 and cur_px >= tval and "PCT" not in scope))
    st = "DECLENCHEE" if triggered else "ACTIVE"
    with db.get_conn() as c:
        _ensure_alerts_table(c)
        c.execute("INSERT INTO price_alerts(user_id, scope, ticker, condition_type, target_value, note, status, created_at) VALUES (?,?,?,?,?,?,?,?)", (uid, scope, tk, ctype, tval, note, st, now_s))
    return {"ok": True, "status": st}

@router.post("/alerts/{alert_id}/update")
async def update_price_alert(alert_id: int, req: Request, uid: int = Depends(current_user_id)):
    b = await req.json()
    ctype = str(b.get("condition_type") or "TP_+5%").strip()
    tval = float(b.get("target_value") or 0)
    note = str(b.get("note") or "").strip()[:140]
    with db.get_conn() as c:
        _ensure_alerts_table(c)
        c.execute("UPDATE price_alerts SET condition_type=?, target_value=?, note=?, status='ACTIVE' WHERE id=? AND user_id=?", (ctype, tval, note, alert_id, uid))
    return {"ok": True}

@router.post("/alerts/{alert_id}/delete")
def delete_price_alert(alert_id: int, uid: int = Depends(current_user_id)):
    with db.get_conn() as c:
        _ensure_alerts_table(c)
        c.execute("DELETE FROM price_alerts WHERE id=? AND user_id=?", (alert_id, uid))
    return {"ok": True}

@router.get("/titres/{ticker}/audit-report")
def get_technical_audit_report(req: Request, ticker: str, days: int = 120, exchange: str = "BVMT"):
    import hashlib, json
    from datetime import datetime
    ex = (req.headers.get("X-Exchange") if req and req.headers.get("X-Exchange") else exchange).strip().upper()
    d = get_analyse_ticker(ticker, days, ex)
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    from terminal_charts_engine import compute_models
    import quant_engine as qe
    cls = [float(x["close"]) for x in (d.get("series") or []) if x.get("close") is not None] or [float(d["price"])] * 25
    qm = compute_models(cls[-60:], 15)
    qb = qe.compute_market_brief_metrics(d["ticker"], ex, cls[-60:])
    kf_px, slp = qm["kalman"][-1], qm["slopes"][-1]
    k_sc = max(-1.0, min(1.0, round(slp / 3.0, 2)))
    ou_m, ou_d, ou_u = qm["ou_mid"][-1], qm["ou_dn"][-1], qm["ou_up"][-1]
    ou_sig = f'{qb.get("ou", {}).get("signal", "MEAN_REV")} (bpd:{qb.get("ou", {}).get("bpd", 1.0):.1f})'
    v95, cv95 = qm["var95"] * 100, qm["cvar95"] * 100
    ks_st = "HALT / WATCH" if qb.get("risk", {}).get("kill_switch") else "ARMED / OK"
    digest = hashlib.sha256(json.dumps({"tk": d["ticker"], "px": d["price"], "kf": kf_px, "k_sc": k_sc, "ou": ou_sig, "var95": round(v95, 2), "ks": ks_st, "ts": now_s}, sort_keys=True).encode()).hexdigest().upper()
    from api.exchange_rules_guard import get_exchange_rules
    _cur = get_exchange_rules(ex)["currency"]
    report = (f"RAPPORT D'AUDIT QUANT & TECHNIQUE BTAQ.AI ({ex})\nHorodatage : {now_s}\n"
              f"Valeur : {d['ticker']} - {d['name']} ({d['sector']})\n"
              f"Cours : {d['price']:.3f} {_cur} ({d['var_pct']:+.2f}%) | Couloir 52s : {d['couloir_pct']}% [{d['low_52w']} - {d['high_52w']}]\n"
              f"Signal Global : {d['signal']} | Kill-Switch : {ks_st}\n"
              f"Kalman 2D : {kf_px:.3f} {_cur} | Score Tendance : {k_sc:+.2f} | Slope : {slp:+.2f}\n"
              f"Ornstein-Uhlenbeck : Eq. {ou_m:.3f} | Bandes +/-2sigma [{ou_d:.3f} - {ou_u:.3f}] | {ou_sig}\n"
              f"Niveaux & Risque : S20 {qm['s20']:.3f} / R20 {qm['r20']:.3f} | VaR 95% : {v95:.2f}% | CVaR 95% : {cv95:.2f}%\n"
              f"Classique : MM20 {d['sma20']} | MM50 {d['sma50']} | RSI(14) {d['rsi14']} | MACD {d['macd']} | ATR(14) {d['atr14']}\n"
              f"Synthese IA : {d['synthese_ia']}\nEmpreinte Audit SHA-256 : {digest}")
    return {"ok": True, "ticker": d["ticker"], "sha256": digest, "generated_at": now_s, "report_text": report}

@router.post("/auth/register")
async def auth_register(req: Request):
    import auth_manager
    from api.auth import create_token
    b = await req.json()
    db_file = DB_PATH
    uname = str(b.get("username") or b.get("email") or "").strip()
    pwd = str(b.get("password") or "")
    otp_target = str(b.get("otp_target") or b.get("email") or "").strip().lower()
    ok_o, msg_o = _verify_api_otp("register", otp_target, str(b.get("otp_code") or ""))
    if not ok_o: raise HTTPException(status_code=400, detail=msg_o)
    ok, msg = auth_manager.register_client_profile(
        uname, str(b.get("full_name") or uname).strip(), pwd,
        str(b.get("account_type") or "Particulier").strip(),
        str(b.get("email") or "").strip(), str(b.get("phone") or "").strip(),
        str(b.get("address") or "").strip(), str(b.get("company_name") or "").strip(),
        str(b.get("tax_id") or "").strip(), str(b.get("hq_address") or "").strip(),
        str(b.get("target_profile") or "Salari? / Investisseur").strip(), db_path=db_file
    )
    if not ok: raise HTTPException(status_code=400, detail=str(msg))
    u = auth_manager.authenticate_user(uname, pwd, db_path=db_file)
    _rip = (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()
    with db.get_conn() as _c:
        for _col in ("active_ip TEXT", "active_ip_ts REAL", "promo_test_used INTEGER DEFAULT 0"):
            try: _c.execute(f"ALTER TABLE users ADD COLUMN {_col}")
            except Exception: pass
        _c.execute("UPDATE users SET role='free', promo_test_used=0, subscription_end='', active_ip=?, active_ip_ts=? WHERE id=?", (_rip, time.time(), int(u["id"])))
        _c.commit()
    return {"ok": True, "message": str(msg), "access_token": create_token(int(u["id"])), "token_type": "bearer", "user": u}

@router.post("/auth/reset-password")
async def auth_reset_password(req: Request):
    import auth_manager, account_recovery
    b = await req.json()
    db_file = DB_PATH
    ident = str(b.get("identifier") or "").strip()
    u = account_recovery.find_user_by_identifier(ident, db_path=db_file)
    if not u: raise HTTPException(status_code=404, detail="Identifiant ou e-mail introuvable.")
    otp_target = str(b.get("otp_target") or u.get("email") or "").strip().lower()
    ok_o, msg_o = _verify_api_otp("forgot_password", otp_target, str(b.get("otp_code") or ""))
    if not ok_o: raise HTTPException(status_code=400, detail=msg_o)
    ok, msg = auth_manager.change_user_password(int(u["id"]), str(b.get("new_password") or ""), db_path=db_file)
    if not ok: raise HTTPException(status_code=400, detail=str(msg))
    return {"ok": True, "message": "Mot de passe r\u00e9initialis\u00e9 apres v\u00e9rification OTP."}


def _ia_seasonality(all_px):
    q_r, m_r = {1: [], 2: [], 3: [], 4: []}, {m: [] for m in range(1, 13)}
    for i in range(1, len(all_px)):
        ds, cc, cp = str(all_px[i][0]), float(all_px[i][1] or 0), float(all_px[i-1][1] or 0)
        if cp > 0 and cc > 0 and len(ds) >= 7:
            mo = int(ds[5:7]); r = ((cc / cp) - 1.0) * 100.0
            m_r[mo].append(r); q_r[(mo - 1) // 3 + 1].append(r)
    qa = {q: round(sum(v) / len(v), 2) for q, v in q_r.items() if v}
    ma = {m: round(sum(v) / len(v), 2) for m, v in m_r.items() if v}
    if not qa:
        return "Historique insuffisant pour le profil saisonnier."
    bq = max(qa, key=lambda k: qa[k])
    wq = min(qa, key=lambda k: qa[k])
    bm = max(ma, key=lambda k: ma[k]) if ma else 5
    wm = min(ma, key=lambda k: ma[k]) if ma else 8
    mn = ["", "Janvier", "F\u00e9vrier", "Mars", "Avril", "Mai", "Juin", "Juillet", "Ao\u00fbt", "Septembre", "Octobre", "Novembre", "D\u00e9cembre"]
    return f"Sur {len(all_px)} cotations historiques, le trimestre moyen le plus porteur est le T{bq} ({qa[bq]:+.2f} %) contre {qa[wq]:+.2f} % au T{wq}. Mensuellement, {mn[bm]} affiche la meilleure moyenne ({ma.get(bm,0.0):+.2f} %) face \u00e0 {mn[wm]} ({ma.get(wm,0.0):+.2f} %)."

def _ia_div_report(tk, sec, px, closes, h, score_ia, prob_up, drift, ann_vol, mean, p16, p84, p02, p98, ex="BVMT"):
    _cur = {"BVMT": "TND", "TADAWUL": "SAR", "ADX": "AED", "DFM": "AED", "CSE": "MAD", "EGX": "EGP", "ASE": "JOD", "QSE": "QAR", "KWX": "KWD", "JSE": "ZAR", "BRVM": "XOF"}.get(ex, "TND")
    all_px, divs, osts = [], [], []
    with db.get_conn(ex) as c:
        all_px = c.execute("SELECT date, close FROM prices WHERE ticker=? ORDER BY date ASC", (tk,)).fetchall()
        try: divs = c.execute("SELECT year, dividend_per_share, net_income, shares FROM financials WHERE ticker=? ORDER BY year DESC LIMIT 5", (tk,)).fetchall()
        except Exception: divs = []
        try: osts = c.execute("SELECT ex_date, droit FROM ost_events WHERE ticker=? AND ost_type LIKE '%DIV%' ORDER BY ex_date DESC LIMIT 2", (tk,)).fetchall()
        except Exception: osts = []
    db_v, dy, pay = 0.0, None, None
    for yr, dps, ni, sh in divs:
        if dps and float(dps) > 0:
            db_v, dy = float(dps), yr
            pay = round((db_v / (float(ni)/float(sh))) * 100.0, 1) if (ni and sh and float(ni) > 0 and float(sh) > 0) else None
            break
    if db_v <= 0 and osts and osts[0][1]: db_v = float(osts[0][1])
    from api.exchange_rules_guard import get_exchange_rules as _ger_div
    _tax_p = float(_ger_div(ex).get('div_tax_pct', 10.0))
    ras, dn = round(db_v * (_tax_p / 100.0), 3), round(db_v * (1.0 - _tax_p / 100.0), 3)
    pex = round(max(0.01, px - db_v), 3) if db_v > 0 else round(px, 3)
    drop = round((db_v / px) * 100.0, 2) if (px > 0 and db_v > 0) else 0.0
    yb, yn = (round((db_v / px) * 100.0, 2), round((dn / px) * 100.0, 2)) if (px > 0 and db_v > 0) else (0.0, 0.0)
    is_fin = any(k in sec for k in ("BANQ", "FINANC", "ASSUR", "LEAS"))
    ago = "Avril \u2013 Mai (accord BCT + AGO)" if is_fin else "Mai \u2013 Juin (AGO annuelle)"
    det = "Mai \u2013 Juin (sous 15j apres AGO)" if is_fin else "Juin \u2013 Juillet (d\u00e9lai CMF jusqu'au 30/09)"
    if osts and osts[0][0]: det = f"Dernier d\u00e9tachement : {osts[0][0]} | Fen\u00eatre : {det}"
    s1 = f"Sur {len(closes)} s\u00e9ances (cours {px:.3f} {_cur}), score IA {score_ia}/100 (hausse {prob_up} %), drift {drift*100:+.3f} %/j, volatilit\u00e9 {ann_vol:.1f} %. Cible J+{h} : {mean[-1]:.3f} {_cur} (IC 68 % : {p16[-1]:.3f}-{p84[-1]:.3f} ; IC 95 % : {p02[-1]:.3f}-{p98[-1]:.3f})."
    s3 = f"AGO usuelle : {ago}. D\u00e9tachement : {det}. " + (f"Dividende ({dy or 'hist.'}) : {db_v:.3f} {_cur} brut ({dn:.3f} {_cur} net apres RAS {_tax_p:g} % = {ras:.3f} {_cur}, Loi de Finances), rendement brut {yb:.2f} % / net {yn:.2f} %" + (f", payout {pay:.1f} %." if pay else ".") if db_v > 0 else "Aucun dividende r\u00e9cent en base ; consulter l'avis CMF/BVMT.")
    s4 = f"Formule BVMT matin du d\u00e9tachement : P_ex = P_veille - D_brut. Avec P_veille = {px:.3f} {_cur}" + (f" et D_brut = {db_v:.3f} {_cur}, le cours th\u00e9orique d'ouverture est {pex:.3f} {_cur} (-{drop:.2f} % m\u00e9canique compens\u00e9 par {dn:.3f} {_cur} net vers\u00e9, hors exon\u00e9ration CEA)." if db_v > 0 else f", ouverture th\u00e9orique = {px:.3f} - D_brut {_cur} (ajustement technique pur sans perte patrimoniale).")
    secs = [{"title": "1. Dynamique Quantitative & Corridor", "body": s1}, {"title": f"2. Variations Saisonnieres {ex}", "body": _ia_seasonality(all_px)}, {"title": "3. Calendrier & Rendement des Dividendes", "body": s3}, {"title": "4. Cours Th\u00e9orique d'Ouverture Ex-Dividende", "body": s4}]
    calc = {"has_dividend": db_v > 0, "p_veille": round(px, 3), "d_brut": round(db_v, 3), "ras_10": ras, "d_net": dn, "p_ex_theo": pex, "drop_ex_pct": drop, "yield_brut_pct": yb, "yield_net_pct": yn}
    return secs, calc

@router.get("/titres/{ticker}/projection")
def get_projection_ticker(ticker: str, req: Request, horizon: int = 15, exchange: str = "BVMT"):
    import math
    ex = (req.headers.get("X-Exchange") if req and req.headers.get("X-Exchange") else exchange).strip().upper()
    base = get_analyse_ticker(ticker, 120, ex)
    hist = base.get("history") or []
    closes = [float(x["close"]) for x in hist if x.get("close")]
    px = float(base.get("price") or (closes[-1] if closes else 1.0))
    rets = [(closes[i] / closes[i - 1]) - 1.0 for i in range(1, len(closes)) if closes[i - 1] > 0]
    nz_r = [r for r in rets if abs(r) > 1e-6]; src_r = nz_r if len(nz_r) >= 5 else rets; vol_d = max(0.0085, (sum((r - (sum(src_r) / len(src_r))) ** 2 for r in src_r) / max(1, len(src_r) - 1)) ** 0.5) if len(src_r) > 2 else 0.0125
    from api.exchange_rules_guard import get_exchange_rules as _ger
    _tdays = int(_ger(ex)["trading_days"])
    ann_vol = round(vol_d * math.sqrt(_tdays) * 100.0, 1)
    rsi = float(base.get("rsi") or 50.0)
    coul = float(base.get("couloir_pct") or 50.0)
    score_ia = int(max(10, min(95, round(0.45 * rsi + 0.35 * coul + (15 if "HAUSSIER" in str(base.get("signal")) else 5)))))
    prob_up = int(max(15, min(90, round(score_ia * 0.92))))
    h_dr = (sum(rets) / len(rets)) if rets else 0.0
    s_dr = (0.0012 if score_ia >= 55 else (-0.0008 if score_ia < 45 else 0.0002))
    drift = max(-0.003, min(0.003, 0.5 * h_dr + 0.5 * s_dr))
    h = max(5, min(90, int(horizon or 15)))
    mean, p16, p84, p02, p98 = [], [], [], [], []
    for t in range(1, h + 1):
        m = px * ((1.0 + drift) ** t)
        s = px * vol_d * math.sqrt(t)
        mean.append(round(m, 3))
        p16.append(round(max(0.01, m - s), 3)); p84.append(round(m + s, 3))
        p02.append(round(max(0.01, m - 1.96 * s), 3)); p98.append(round(m + 1.96 * s, 3))
    crosses = []
    if len(closes) >= 52:
        for i in range(50, len(closes)):
            s20_p, s50_p = sum(closes[i-21:i-1])/20, sum(closes[i-51:i-1])/50
            s20_c, s50_c = sum(closes[i-20:i])/20, sum(closes[i-50:i])/50
            if s20_p <= s50_p and s20_c > s50_c:
                crosses.append({"type": "GOLDEN_CROSS", "date": hist[i]["date"], "price": closes[i]})
            elif s20_p >= s50_p and s20_c < s50_c:
                crosses.append({"type": "DEATH_CROSS", "date": hist[i]["date"], "price": closes[i]})
    try:
        with db.exchange_scope("BVMT"):
            secs, calc = _ia_div_report((base.get("ticker") or ticker or "").upper(), (base.get("sector") or "").upper(), px, closes, h, score_ia, prob_up, drift, ann_vol, mean, p16, p84, p02, p98, ex)
    except Exception:
        secs, calc = [], {}
    return {**base, "score_ia": score_ia, "prob_up": prob_up, "ann_vol_pct": ann_vol, "drift_pct": round(drift * 100.0, 3), "horizon": h, "mean": mean, "central": mean, "p50": mean, "p16": p16, "p84": p84, "p05": p02, "p95": p98, "p02": p02, "p98": p98, "crosses": crosses[-5:], "report_sections": secs, "dividend_calc": calc}

@router.post("/real-portfolio/send-order-email")
async def send_order_email(req: Request, uid: int = Depends(current_user_id)):
    b = await req.json()
    to_mail = str(b.get("broker_email") or "").strip()
    if "@" not in to_mail:
        raise HTTPException(400, "E-mail courtier invalide")
    subj = f"Ordre BVMT {b.get('side','ACHAT')} {b.get('qty',0)} {b.get('ticker','')}"
    body = f"Bonjour,\n\nVeuillez ex\u00e9cuter l'ordre suivant sur mon compte BVMT :\n- Sens : {b.get('side')}\n- Valeur : {b.get('ticker')}\n- Quantit\u00e9 : {b.get('qty')}\n\nCordialement,\nbTAQ.AI"
    _send_real_email_otp(to_mail, body)
    return {"ok": True, "message": f"Ordre transmis ? {to_mail}"}


@router.post("/real-portfolio/broker-config")
async def save_broker_config(req: Request, uid: int = Depends(current_user_id)):
    uid = _scoped_uid(uid, req.headers.get("X-Exchange", "BVMT"))
    b = await req.json()
    aid = int(b.get("account_id") or 0)
    with db.get_conn() as c:
        _ensure_b2b_cols(c)
        c.execute(
            "UPDATE real_accounts SET broker=?, broker_client_ref=?, broker_email=?, broker_phone=?, broker_onboarding_url=?, broker_api_url=?, broker_api_key=? WHERE id=? AND user_id=?",
            (str(b.get("broker") or "").strip(), str(b.get("broker_client_ref") or "").strip(), str(b.get("broker_email") or "").strip(), str(b.get("broker_phone") or "").strip(), str(b.get("broker_onboarding_url") or "").strip(), str(b.get("broker_api_url") or "").strip(), str(b.get("broker_api_key") or "").strip(), aid, uid),
        )
    return {"ok": True}


def _send_real_email_otp(to_email: str, body: str, subject: str = "bTAQ.AI - Code de verification") -> None:
    import json, urllib.request, smtplib, ssl
    from email.message import EmailMessage
    hook = (_read_local_secret("EMAIL_WEBHOOK_URL") or "").strip()
    if hook:
        token = (_read_local_secret("EMAIL_WEBHOOK_TOKEN") or _read_local_secret("BTAQ_JWT_SECRET") or "").strip()
        payload = json.dumps({"to": to_email, "subject": subject, "body": body, "token": token}).encode("utf-8")
        req = urllib.request.Request(hook, data=payload, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
            if resp.status >= 400 or '"ok": false' in raw.lower():
                raise RuntimeError(f"Webhook e-mail erreur: {raw[:120]}")
        return
    raw_host = (_read_local_secret("SMTP_HOST") or _read_local_secret("BACKUP_SMTP_HOST") or "smtp.smtp.gmail.com").strip()
    host = raw_host.replace("https://", "").replace("http://", "").strip("/") or "smtp.smtp.gmail.com"
    pref_port = int((_read_local_secret("SMTP_PORT") or _read_local_secret("BACKUP_SMTP_PORT") or "465").strip() or 465)
    sender = (_read_local_secret("SMTP_FROM") or _read_local_secret("BACKUP_SMTP_FROM") or "").strip()
    user = (_read_local_secret("SMTP_USER") or _read_local_secret("BACKUP_SMTP_USER") or sender).strip()
    if not sender: sender = user
    pwd = (_read_local_secret("SMTP_PASS") or _read_local_secret("BACKUP_SMTP_PASS") or "").replace(" ", "").strip()
    if not user or not pwd:
        raise RuntimeError("Variables SMTP_USER / SMTP_PASS absentes sur le serveur Render.")
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, sender, to_email
    msg.set_content(body, charset="utf-8")
    ports = [pref_port] + [p for p in (465, 587) if p != pref_port]
    last_err = None
    for port in ports:
        try:
            if port == 587:
                with smtplib.SMTP(host, port, timeout=8) as s:
                    s.starttls(context=ssl.create_default_context())
                    s.login(user, pwd)
                    s.send_message(msg)
            else:
                with smtplib.SMTP_SSL(host, port, timeout=8, context=ssl.create_default_context()) as s:
                    s.login(user, pwd)
                    s.send_message(msg)
            return
        except Exception as e:
            last_err = e
    raise RuntimeError(f"SMTP {host} ({ports}) : {last_err}")


@router.post("/real-portfolio/submit-ticket")
async def submit_order_ticket(req: Request, uid: int = Depends(current_user_id)):
    import hashlib, hmac, json, os, re
    from datetime import datetime
    b = await req.json()
    clean = lambda s, n=80: re.sub(r"[\r\n\x00-\x1f]", " ", str(s or "")).strip()[:n]
    aid = int(b.get("account_id") or 0)
    tk, side = clean(b.get("ticker"), 20).upper(), clean(b.get("side") or "ACHAT", 10).upper()
    qty, px = float(b.get("qty") or 0), float(b.get("price") or 0)
    broker, cref = clean(b.get("broker") or "TUNISIE VALEURS", 60), clean(b.get("broker_client_ref"), 40)
    bmail, bphone = clean(b.get("broker_email"), 120).lower(), clean(b.get("broker_phone"), 30)
    if side not in ("ACHAT", "VENTE") or not tk or qty <= 0 or px <= 0 or not re.match(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$", bmail):
        raise HTTPException(400, "Parametres du ticket ou e-mail courtier invalides")
    with db.get_conn() as c:
        acc = c.execute("SELECT cash_dt, account_name, id FROM real_accounts WHERE (id=? OR ?=0) AND user_id=? ORDER BY id ASC LIMIT 1", (aid, aid, uid)).fetchone()
        if acc: aid = acc[2]
        usr = c.execute("SELECT full_name, username FROM users WHERE id=?", (uid,)).fetchone()
        if not acc: raise HTTPException(403, "Compte non autoris?")
        c.execute("UPDATE real_accounts SET broker=?, broker_client_ref=?, broker_email=?, broker_phone=? WHERE id=?", (broker, cref, bmail, bphone, aid))
        is_opc = c.execute("SELECT 1 FROM opcvm WHERE code=?", (tk,)).fetchone() is not None
        f = _fees_dict(qty * px, is_opc)
        net = round(qty * px + f["total_fees"], 3) if side == "ACHAT" else round(qty * px - f["total_fees"], 3)
        if side == "ACHAT" and float(acc[0] or 0) < net: raise HTTPException(400, "Solde especes insuffisant")
        if side == "VENTE":
            held = c.execute("SELECT COALESCE(SUM(CASE WHEN side='ACHAT' THEN qty ELSE -qty END),0) FROM real_transactions WHERE account_id=? AND ticker=?", (aid, tk)).fetchone()[0]
            if float(held or 0) + 1e-6 < qty: raise HTTPException(400, "Quantit\u00e9 de titres d\u00e9tenus insuffisante")
        now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        new_cash = round(float(acc[0] or 0) - net, 3) if side == "ACHAT" else round(float(acc[0] or 0) + net, 3)
        c.execute("UPDATE real_accounts SET cash_dt=? WHERE id=?", (new_cash, aid))
        raw = json.dumps({"uid": uid, "aid": aid, "tk": tk, "side": side, "qty": qty, "px": px, "net": net, "broker": broker, "cref": cref, "ts": now_s}, sort_keys=True)
        sec = os.environ.get("BTAQ_JWT_SECRET", "btaq-bvmt-seal").encode()
        sha = hashlib.sha256(raw.encode()).hexdigest().upper()
        ref = "BTAQ-" + datetime.now().strftime("%Y%m%d") + "-" + hmac.new(sec, raw.encode(), hashlib.sha256).hexdigest()[:10].upper()
        c.execute("INSERT INTO real_transactions(account_id, ticker, side, qty, price, fees, tx_date, note, created_at) VALUES (?,?,?,?,?,?,?,?,?)", (aid, tk, side, qty, px, f["total_fees"], now_s[:10], f"Ticket courtier {broker} [{ref}]", now_s))
        verify_url = f"{str(req.base_url).rstrip('/')}/verify-order/{ref}"
        chat_url = f"{str(req.base_url).rstrip('/')}/broker-chat/{ref}"
        holder = clean((usr[0] or usr[1] or f"Client #{uid}") if usr else f"Client #{uid}", 80)
        ticket_txt = f"TICKET D'ORDRE BVMT ? {ref}\nDate: {now_s}\nDonneur d'ordre: {holder} (R\u00e9f. Client: {cref or 'N/A'})\nInterm?diaire: {broker} ({bmail} | {bphone})\nOp\u00e9ration: {side} {qty} {tk} @ {px:.3f} DT | Net TTC: {net:.3f} DT\nEmpreinte SHA-256: {sha}\nV\u00e9rification: {verify_url}\nChat & Confirmation ex\u00e9cution: {chat_url}"
        c.execute("INSERT INTO broker_scheduled_orders(user_id, account_id, broker_email, send_at, order_body, auth_hash, status) VALUES (?,?,?,datetime('now'),?,?,?)", (uid, aid, bmail, ticket_txt, f"{ref}|{sha}", "ENVOYE_COURTIER"))
        try: _send_real_email_otp(bmail, ticket_txt)
        except Exception as _mail_err: print("[SMTP_ERR]", repr(_mail_err))
        return {"ok": True, "ref": ref, "sha256": sha, "verify_url": verify_url, "cash_dt": new_cash, "net_dt": net, "broker_email": bmail}

@router.get("/verify-order/{ref}")
def verify_order_certificate(ref: str):
    import html, re
    from fastapi.responses import HTMLResponse
    clean_ref = ref.strip().upper()
    if not re.match(r"^BTAQ-\d{8}-[A-F0-9]{10}$", clean_ref):
        return HTMLResponse("<html><head><meta charset='utf-8'></head><body style='font-family:sans-serif;background:#0A192F;color:#fff;padding:24px'><span style='background:#EF4444;color:#fff;padding:6px 14px;border-radius:999px;font-weight:bold'>INVALIDE / INTROUVABLE</span><h2>Certificat introuvable ou référence invalide</h2></body></html>", status_code=404)
    with db.get_conn() as c:
        row = c.execute("SELECT broker_email, send_at, order_body, auth_hash, status FROM broker_scheduled_orders WHERE auth_hash LIKE ?", (f"{clean_ref}|%",)).fetchone()
    if not row:
        return HTMLResponse("<html><head><meta charset='utf-8'></head><body style='font-family:sans-serif;background:#0A192F;color:#fff;padding:24px'><span style='background:#EF4444;color:#fff;padding:6px 14px;border-radius:999px;font-weight:bold'>INVALIDE / INTROUVABLE</span><h2>Certificat introuvable ou référence invalide</h2></body></html>", status_code=404)
    st = html.escape((row[4] or "").upper())
    bg = "#10B981" if st in ("ENVOYE_COURTIER", "EXECUTE_COURTIER", "EXECUTE", "VALIDE") else ("#EF4444" if st in ("ANNULE", "REJETE", "ECHEC") else "#F59E0B")
    fg = "#0A192F" if bg == "#F59E0B" else "#FFFFFF"
    return HTMLResponse(f"<html><head><meta charset='utf-8'></head><body style='font-family:sans-serif;background:#0A192F;color:#fff;padding:24px'><span style='background:{bg};color:{fg};padding:6px 14px;border-radius:999px;font-weight:bold'>{st}</span><h2>Certificat d'Authenticité bTAQ.AI — {html.escape(clean_ref)}</h2><p><b>Statut :</b> {st} | <b>Horodatage :</b> {html.escape(str(row[1]))}</p><pre style='background:#112240;padding:16px;border-radius:8px;white-space:pre-wrap;border-left:4px solid {bg}'>{html.escape(str(row[2]))}</pre></body></html>", media_type="text/html; charset=utf-8")

@router.get("/qr.png")
def render_iso_qr(data: str = ""):
    import io, re, qrcode
    from fastapi.responses import Response
    val = (data or "https://btaq.ai").strip()
    if not re.match(r"^https?://(127\.0\.0\.1(:\d+)?|localhost(:\d+)?|btaq\.ai|www\.btaq\.ai)(/verify-order/BTAQ-\d{8}-[A-F0-9]{10}|/\?ref=BTAQ-[A-Z0-9-]+)?$", val):
        val = "https://btaq.ai"
    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=8, border=3)
    qr.add_data(val)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0A192F", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png", headers={"Cache-Control": "public, max-age=3600"})



def _require_admin(uid: int):
    with db.get_conn() as c:
        r = c.execute("SELECT role FROM users WHERE id=?", (uid,)).fetchone()
    if not r or str(r[0] or "").lower() != "admin":
        raise HTTPException(status_code=403, detail="Acces r\u00e9serv\u00e9 aux administrateurs.")

@router.get("/admin/users")
def admin_list_users(page: int = 1, limit: int = 25, q: str = "", role: str = "", status: str = "", exchange: str = "", uid: int = Depends(current_user_id)):
    _require_admin(uid)
    page, limit = max(1, page), min(100, max(5, limit))
    where, args = ["1=1"], []
    if q.strip():
        like = f"%{q.strip()}%"
        where.append("(username LIKE ? OR full_name LIKE ? OR email LIKE ?)")
        args.extend([like, like, like])
    if role.strip() in ("pro", "moderator", "admin"):
        where.append("role=?"); args.append(role.strip())
    if status.strip() in ("0", "1"):
        where.append("is_active=?"); args.append(int(status.strip()))
    w_sql = " AND ".join(where)
    with db.get_conn() as c:
        total = c.execute(f"SELECT COUNT(*) FROM users WHERE {w_sql}", args).fetchone()[0]
        rows = c.execute(f"SELECT id, username, full_name, email, role, is_active, subscription_end FROM users WHERE {w_sql} ORDER BY id DESC LIMIT ? OFFSET ?", args + [limit, (page - 1) * limit]).fetchall()
    import sqlite3
    ex_map = {}
    try:
        os.makedirs(root / "data" / "global", exist_ok=True); gc = sqlite3.connect(str(root / "data" / "global" / "core_auth.db"))
        ex_map = {x[0]: (x[1] or "BVMT") for x in gc.execute("SELECT id, default_exchange FROM users").fetchall()}
        gc.close()
    except Exception:
        pass
    out = [{"id": r[0], "username": r[1], "full_name": r[2] or "", "email": r[3] or "", "role": r[4] or "pro", "is_active": int(r[5] or 0), "subscription_end": r[6] or "", "exchange": ex_map.get(r[0], "BVMT")} for r in rows]
    if exchange.strip().upper() in ("BVMT", "TADAWUL", "ADX", "DFM"):
        out = [u for u in out if u["exchange"] == exchange.strip().upper()]
        total = len(out)
    return {"total": total, "page": page, "limit": limit, "pages": max(1, (total + limit - 1) // limit), "users": out}

@router.post("/admin/unlock-ip")
def admin_unlock_ip(payload: dict = Body(...), uid: int = Depends(current_user_id)):
    _require_admin(uid)
    uname = str(payload.get("username") or "").strip()
    ip_addr = str(payload.get("ip_address") or "").strip()
    with db.get_conn() as c:
        if uname: c.execute("UPDATE users SET active_ip=NULL, active_ip_ts=NULL WHERE username=?", (uname,))
        if ip_addr: c.execute("UPDATE users SET active_ip=NULL, active_ip_ts=NULL WHERE active_ip=?", (ip_addr,))
        c.commit()
    return {"ok": True, "message": "Verrou IP lib\u00e9r\u00e9."}

@router.post("/admin/users/{target_id}/update")
def admin_update_user(target_id: int, payload: dict = Body(...), uid: int = Depends(current_user_id)):
    _require_admin(uid)
    import auth_manager
    with db.get_conn() as c:
        if "role" in payload and payload["role"] in ("pro", "moderator", "admin"):
            c.execute("UPDATE users SET role=? WHERE id=?", (payload["role"], target_id))
        if "is_active" in payload:
            c.execute("UPDATE users SET is_active=? WHERE id=?", (1 if payload["is_active"] else 0, target_id))
        if "subscription_end" in payload:
            c.execute("UPDATE users SET subscription_end=? WHERE id=?", (str(payload["subscription_end"]).strip() or None, target_id))
        pwd = str(payload.get("new_password") or "").strip()
        if len(pwd) >= 6:
            c.execute("UPDATE users SET password_hash=?, is_active=1 WHERE id=?", (auth_manager._hash_password(pwd), target_id))
        c.commit()
    return {"ok": True, "message": "Compte mis \u00e0 jour."}


@router.post("/real-portfolio/ai-audit")
async def real_portfolio_ai_audit(req: Request, uid: int = Depends(current_user_id)):
    try:
        b = await req.json()
        acc_id = b.get("account_id")
        try:
            from api.orders_service import get_portfolio_dashboard
        except ImportError:
            from orders_service import get_portfolio_dashboard
        dash = get_portfolio_dashboard(uid)
        accs = dash.get("accounts") or []
        target = next((a for a in accs if a.get("id") == acc_id), accs[0] if accs else None)
        if not target:
            return {"ok": True, "report": "Aucun compte reel configure."}
        pos = target.get("positions") or []
        cash = float(target.get("cash_balance") or target.get("cash_dt") or target.get("solde_especes") or target.get("cash") or 0.0)
        def _v(x):
            c = float(x.get("cost_net") or x.get("cost_ttc") or (float(x.get("qty") or 0) * float(x.get("pru_net") or x.get("pru") or 0)))
            nv = float(x.get("net_sell_val") or x.get("gross_val") or x.get("market_value") or 0.0)
            return nv if nv > 0 else max(0.0, c + float(x.get("pnl_dt") or 0.0))
        tot_cost = sum(float(x.get("cost_net") or x.get("cost_ttc") or (float(x.get("qty") or 0) * float(x.get("pru_net") or x.get("pru") or 0))) for x in pos)
        tot_pnl = sum(float(x.get("pnl_dt") or 0.0) for x in pos)
        tot_val = sum(_v(x) for x in pos)
        pat = cash + tot_val
        cash_pct = (cash / pat * 100.0) if pat > 0 else 100.0
        atype = str(target.get("account_type") or "CTO")
        name = str(target.get("account_name") or target.get("label") or target.get("broker_name") or "Compte Reel")
        header = f"### AUDIT TEMPS REEL - {name}" if f"({atype})" in name else f"### AUDIT TEMPS REEL - {name} ({atype})"
        lines = [
            header,
            f"- **Patrimoine global :** {pat:,.3f} DT | **Especes :** {cash:,.3f} DT ({cash_pct:.1f}%) | **Titres :** {tot_val:,.3f} DT",
            f"- **Plus/Moins-value latente :** {tot_pnl:+,.3f} DT (**Cout revient :** {tot_cost:,.3f} DT) sur **{len(pos)} ligne(s)**",
        ]
        if pos:
            top = max(pos, key=_v)
            top_w = (_v(top) / tot_val * 100.0) if tot_val > 0 else 0.0
            lines.append(f"- **Concentration max :** {top.get('ticker')} (**{top_w:.1f}%** du portefeuille titres)")
            if top_w > 35.0:
                lines.append("  -> **Alerte diversification :** exposition > 35% sur une seule valeur.")
        if "CEA" in atype.upper() and cash_pct > 20.0:
            lines.append(f"- **Conformite CEA :** {cash_pct:.1f}% en liquidites (rappel regle >= 80% investis en actions BVMT).")
        elif cash_pct > 25.0:
            lines.append("- **Capacite d'investissement :** liquidites disponibles exploitables via le Simulateur IA.")
        if pos:
            import sqlite3
            from terminal_charts_engine import compute_models
            import quant_engine as qe
            ex_pf = str(target.get("exchange") or "BVMT").strip().upper()
            dbp = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "bvmt.db")
            con_q = sqlite3.connect(dbp, timeout=15.0)
            lines.append("\n#### DIAGNOSTIC QUANTITATIF PAR LIGNE DETENUE")
            ks_alerts, cvar_tot = [], 0.0
            for x in sorted(pos, key=_v, reverse=True):
                tk = str(x.get("ticker") or "").strip().upper()
                rows_q = con_q.execute("SELECT close FROM prices WHERE UPPER(ticker)=? AND close>0 ORDER BY date ASC", (tk,)).fetchall()
                cls = [float(r[0]) for r in rows_q[-60:]] if rows_q else []
                if len(cls) >= 12:
                    qm = compute_models(cls, 15)
                    qb = qe.compute_market_brief_metrics(tk, ex_pf, cls)
                    kf_px, slp = qm["kalman"][-1], qm["slopes"][-1]
                    k_sc = max(-1.0, min(1.0, round(slp / 3.0, 2)))
                    ou_m, ou_d, ou_u = qm["ou_mid"][-1], qm["ou_dn"][-1], qm["ou_up"][-1]
                    ou_s, bpd = qb.get("ou", {}).get("signal", "MEAN_REV"), float(qb.get("ou", {}).get("bpd", 1.0))
                    v95, cv95 = qm["var95"] * 100.0, qm["cvar95"] * 100.0
                    ks = bool(qb.get("risk", {}).get("kill_switch"))
                    w_l = (_v(x) / tot_val) if tot_val > 0 else 0.0
                    cvar_tot += w_l * cv95
                    if ks: ks_alerts.append(tk)
                    lines.append(f"- **{tk}** ({w_l*100:.1f}%) | Kalman 2D : {kf_px:.3f} (Score {k_sc:+.2f}, Slope {slp:+.2f}) | OU : {ou_m:.3f} [{ou_d:.3f}; {ou_u:.3f}] ({ou_s}, bpd {bpd:.1f}) | VaR/CVaR 95% : {v95:.2f}% / {cv95:.2f}% | Kill-Switch : {'HALT / WATCH' if ks else 'ARMED / OK'}")
            con_q.close()
            lines.append(f"- **Risque Portefeuille CVaR 95% ponderee :** {cvar_tot:.2f}% / jour | **Alertes Kill-Switch :** {', '.join(ks_alerts) if ks_alerts else 'Aucune (Portefeuille arme)'}")
        return {"ok": True, "report": "\n".join(lines), "cash_balance": cash, "account_type": atype}
    except Exception as e:
        return {"ok": False, "report": f"Erreur technique audit : {e}"}

@router.post("/real-portfolio/ai-simulator")
def real_portfolio_ai_simulator(req: Request, b: dict = Body(default={})):
    _ = _virt_uid(req)
    budget = float(b.get("budget") or 10000.0)
    profile = str(b.get("profile") or "Equilibre")
    atype = str(b.get("account_type") or "CTO")
    horizon = int(b.get("horizon") or 3)
    exchange = str(b.get("exchange") or "BVMT").strip().upper()
    import ai_financial_agent as afa
    df_kb, macros = afa._load_ai_knowledge_base()
    rep = afa._run_budget_simulator_3_proposals(budget, profile, atype, horizon, df_kb, macros, exchange=exchange, max_lines=int(b.get('max_lines') or 4), max_pct=float(b.get('max_pct') or 40.0), variant=int(b.get('variant') or 0), reinvest=bool(b.get('reinvest', True)))
    return {"ok": True, "report": rep}


def _assert_ticker_exchange(tk: str, ex: str):
    e, t = (ex or "BVMT").strip().upper(), (tk or "").strip().upper()
    if not t: return
    import os, sqlite3
    base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
    dbp = os.path.join(base, "bvmt.db") if e == "BVMT" else os.path.join(base, "exchanges", f"{e}.db")
    if not os.path.exists(dbp): raise HTTPException(400, f"Bourse {e} introuvable.")
    con = sqlite3.connect(dbp)
    try:
        tbl = "companies" if e == "BVMT" else con.execute("SELECT name FROM sqlite_master WHERE type='table' LIMIT 1").fetchone()[0]
        if not con.execute(f"SELECT 1 FROM {tbl} WHERE UPPER(ticker)=? LIMIT 1", (t,)).fetchone():
            raise HTTPException(400, f"Compte verrouille sur {e} : titre {t} non cote sur cette bourse.")
    finally: con.close()

def _scoped_uid(uid, ex="BVMT"):
    e = (ex or "BVMT").strip().upper()
    return uid if e == "BVMT" else f"{uid}:{e}"

def _virt_uid(req: Request) -> int:
    try:
        auth = req.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            return current_user_id(req)
    except Exception:
        pass
    return 0

@router.get("/virtual-portfolio/accounts")
def virtual_pf_accounts(req: Request):
    uid = _scoped_uid(_virt_uid(req), getattr(req, "headers", {}).get("X-Exchange", "BVMT"))
    try:
        from api import virtual_portfolio_service as vps
    except ImportError:
        import virtual_portfolio_service as vps
    try:
        return vps.get_portfolio_dashboard(uid)
    except Exception as exc:
        return {'accounts': [], 'session': {'open': False, 'label': str(exc)}}

@router.post("/virtual-portfolio/simuler-ordre")
async def virtual_pf_simuler(req: Request):
    uid = _scoped_uid(_virt_uid(req), getattr(req, "headers", {}).get("X-Exchange", "BVMT"))
    d = await req.json()
    _assert_ticker_exchange(d.get("ticker", ""), req.headers.get("X-Exchange", "BVMT"))
    try:
        from api import virtual_portfolio_service as vps
    except ImportError:
        import virtual_portfolio_service as vps
    return vps.simulate_order(str(d.get("ticker", "")), str(d.get("side", "ACHAT")), float(d.get("qty", 1)), float(d.get("price", 0)), str(d.get("modality", "LIMITE")))

@router.post("/virtual-portfolio/passer-ordre")
async def virtual_pf_passer(req: Request):
    uid = _scoped_uid(_virt_uid(req), getattr(req, "headers", {}).get("X-Exchange", "BVMT"))
    d = await req.json()
    _assert_ticker_exchange(d.get("ticker", ""), req.headers.get("X-Exchange", "BVMT"))
    try:
        from api import virtual_portfolio_service as vps
    except ImportError:
        import virtual_portfolio_service as vps
    res = vps.create_or_send_order(uid, int(d.get("account_id", 0)), str(d.get("ticker", "")), str(d.get("side", "ACHAT")), float(d.get("qty", 1)), float(d.get("price", 0)), str(d.get("modality", "LIMITE")), str(d.get("validity", "Jour")), "simulateur@btaq.ai", None)
    if not res.get("ok"):
        raise HTTPException(400, res.get("message") or "Erreur ordre virtuel")
    return res

@router.post("/virtual-portfolio/mouvement-caisse")
async def virtual_pf_caisse(req: Request):
    uid = _scoped_uid(_virt_uid(req), getattr(req, "headers", {}).get("X-Exchange", "BVMT"))
    d = await req.json()
    try:
        from api import virtual_portfolio_service as vps
    except ImportError:
        import virtual_portfolio_service as vps
    res = vps.add_cash_movement(uid, int(d.get("account_id", 0)), str(d.get("mv_type", "VERSEMENT")), float(d.get("amount", 0)))
    if not res.get("ok"):
        raise HTTPException(400, res.get("message") or "Erreur mouvement caisse")
    return res

@router.post("/virtual-portfolio/reset")
def virtual_pf_reset(req: Request):
    uid = _scoped_uid(_virt_uid(req), getattr(req, "headers", {}).get("X-Exchange", "BVMT"))
    try:
        from api import virtual_portfolio_service as vps
    except ImportError:
        import virtual_portfolio_service as vps
    vps.reset_virtual_accounts(uid)
    return {"ok": True, "message": "Simulateur virtuel reinitialise (CTO 50 000 DT + CEA 20 000 DT)"}

@router.post("/virtual-portfolio/ai-audit")
async def virtual_pf_ai_audit(req: Request):
    uid = _scoped_uid(_virt_uid(req), getattr(req, "headers", {}).get("X-Exchange", "BVMT"))
    try:
        b = await req.json()
        acc_id = b.get("account_id")
        try:
            from api.virtual_portfolio_service import get_portfolio_dashboard
        except ImportError:
            from virtual_portfolio_service import get_portfolio_dashboard
        dash = get_portfolio_dashboard(uid)
        accs = dash.get("accounts") or []
        target = next((a for a in accs if a.get("id") == acc_id), accs[0] if accs else None)
        if not target:
            return {"ok": True, "report": "Aucun compte virtuel."}
        pos = target.get("positions") or []
        cash = float(target.get("cash_dt") or 0.0)
        tot_val = float(target.get("titres_dt") or 0.0)
        tot_pnl = float(target.get("pnl_dt") or 0.0)
        tot_cost = max(0.0, tot_val - tot_pnl)
        pat = cash + tot_val
        cash_pct = (cash / pat * 100.0) if pat > 0 else 100.0
        atype = str(target.get("envelope") or "CTO")
        name = str(target.get("account_name") or "Simulateur")
        ex_code = str(body.get("exchange") or target.get("exchange") or "BVMT").upper()
        curr_map = {"BVMT": "TND", "CSE": "MAD", "EGX": "EGP", "ASE": "JOD", "TADAWUL": "SAR", "ADX": "AED", "DFM": "AED", "QSE": "QAR", "KWX": "KWD", "JSE": "ZAR", "BRVM": "XOF"}
        curr = curr_map.get(ex_code, "TND")
        lines = [
            f"AUDIT SIMULATEUR VIRTUEL ({ex_code}) - {name} ({atype})",
            f"• Patrimoine total : {pat:,.3f} {curr} | Espèces : {cash:,.3f} {curr} ({cash_pct:.1f}%)",
            f"• Plus/Moins-value latente : {tot_pnl:+,.3f} {curr} (Coût de revient : {tot_cost:,.3f} {curr})",
            "",
            "DÉTAIL DES LIGNES DÉTENUES :",
        ]
        if pos:
            for item in pos:
                tk_i = item.get("ticker", "-")
                q_i = int(float(item.get("qty") or item.get("quantity") or 0))
                pru_i = float(item.get("avg_price") or item.get("pru") or 0.0)
                last_i = float(item.get("last_price") or item.get("price") or pru_i)
                val_i = float(item.get("net_sell_val") or item.get("gross_val") or (q_i * last_i))
                pnl_i = float(item.get("pnl") or (val_i - q_i * pru_i))
                w_i = (val_i / pat * 100.0) if pat > 0 else 0.0
                lines.append(f"  - {tk_i} : {q_i} titres | PRU {pru_i:,.3f} | Cours {last_i:,.3f} {curr} | Val. {val_i:,.3f} {curr} ({pnl_i:+,.3f} {curr} | {w_i:.1f}%)")
            top = max(pos, key=lambda x: float(x.get("net_sell_val") or x.get("gross_val") or 0.0))
            top_w = (float(top.get("net_sell_val") or top.get("gross_val") or 0.0) / pat * 100.0) if pat > 0 else 0.0
            lines.append(f"• Concentration max : {top.get('ticker')} ({top_w:.1f}% du portefeuille)")
            if top_w > 35.0:
                lines.append("  -> Alerte diversification : exposition > 35% sur une seule valeur.")
        else:
            lines.append("  - Aucune ligne détenue actuellement sur cette salle.")
        if "CEA" in atype.upper() and cash_pct > 20.0:
            lines.append(f"- **Conformite CEA :** {cash_pct:.1f}% en liquidites (rappel regle >= 80% investis en actions BVMT).")
        elif cash_pct > 25.0:
            lines.append("- **Capacite d'investissement :** liquidites disponibles exploitables via le Simulateur IA.")
        return {"ok": True, "report": "\n".join(lines), "cash_balance": cash, "account_type": atype}
    except Exception as e:
        return {"ok": False, "report": f"Erreur technique audit virtuel : {e}"}

@router.get("/broker-portal")
def broker_portal_home():
    from fastapi.responses import HTMLResponse
    with db.get_conn() as c:
        rows = c.execute("SELECT id, broker_email, send_at, auth_hash, status FROM broker_scheduled_orders ORDER BY id DESC LIMIT 30").fetchall()
    items = "".join(f"<tr><td>{r[2]}</td><td>{r[1]}</td><td><b>{r[4]}</b></td><td><a style='color:#D4AF37' href='/broker-chat/{str(r[3]).split(chr(124))[0]}'>Ouvrir Ticket &rarr;</a></td></tr>" for r in rows)
    return HTMLResponse(f"<html><body style='font-family:sans-serif;background:#0A192F;color:#fff;padding:24px'><h2>Espace Courtier Test Btaq.AI</h2><table border='1' cellpadding='8' style='border-collapse:collapse;width:100%'><tr><th>Date</th><th>Courtier</th><th>Statut</th><th>Action</th></tr>{items or '<tr><td colspan=4>Aucun ticket</td></tr>'}</table></body></html>")

@router.get("/broker-chat/{ref}")
def broker_chat_view(ref: str):
    import html, re
    from fastapi.responses import HTMLResponse
    clean_ref = ref.strip().upper()
    if not re.match(r"^BTAQ-\d{8}-[A-F0-9]{10}$", clean_ref):
        return HTMLResponse("<h3>Reference invalide</h3>", status_code=400)
    with db.get_conn() as c:
        row = c.execute("SELECT id, user_id, account_id, broker_email, send_at, order_body, auth_hash, status FROM broker_scheduled_orders WHERE auth_hash LIKE ?", (f"{clean_ref}|%",)).fetchone()
    if not row:
        return HTMLResponse("<h3>Ticket introuvable</h3>", status_code=404)
    st = html.escape(str(row[7] or ""))
    btns = f"<form method='post' action='/broker-chat/{clean_ref}/action' style='display:flex;gap:12px;margin-top:16px'><button name='decision' value='EXECUTE' style='background:#10B981;color:#fff;border:0;padding:12px 18px;border-radius:8px;font-weight:bold;cursor:pointer'>Valider &amp; Executer en Bourse</button><button name='decision' value='REJETE' style='background:#EF4444;color:#fff;border:0;padding:12px 18px;border-radius:8px;font-weight:bold;cursor:pointer'>Rejeter &amp; Recrediter</button></form>" if st == "ENVOYE_COURTIER" else f"<p><a style='color:#D4AF37' href='/verify-order/{clean_ref}'>Voir Certificat Officiel &rarr;</a> | <a style='color:#93C5FD' href='/broker-portal'>Tous les tickets</a></p>"
    return HTMLResponse(f"<html><body style='font-family:sans-serif;background:#0A192F;color:#fff;padding:24px'><h2>Terminal Courtier BVMT &mdash; {clean_ref}</h2><p>Destinataire : <b>{html.escape(str(row[3]))}</b> | Statut : <b style='color:#D4AF37'>{st}</b></p><pre style='background:#112240;padding:16px;border-radius:8px;white-space:pre-wrap;border-left:4px solid #D4AF37'>{html.escape(str(row[5]))}</pre>{btns}</body></html>")

@router.post("/broker-chat/{ref}/action")
async def broker_chat_action(req: Request, ref: str):
    import re
    from fastapi.responses import RedirectResponse, HTMLResponse
    clean_ref = ref.strip().upper()
    if not re.match(r"^BTAQ-\d{8}-[A-F0-9]{10}$", clean_ref):
        return HTMLResponse("<h3>Reference invalide</h3>", status_code=400)
    form = await req.form()
    dec = str(form.get("decision") or "").upper()
    if dec not in ("EXECUTE", "REJETE"):
        raise HTTPException(400, "Decision invalide")
    with db.get_conn() as c:
        row = c.execute("SELECT id, account_id, order_body, status FROM broker_scheduled_orders WHERE auth_hash LIKE ?", (f"{clean_ref}|%",)).fetchone()
        if row and row[3] == "ENVOYE_COURTIER":
            c.execute("UPDATE broker_scheduled_orders SET status=? WHERE id=?", (dec, row[0]))
            if dec == "REJETE":
                from api.messaging_hub import _revert_pending_ticket_tx
                _revert_pending_ticket_tx(c, clean_ref, row[1], row[2])
            if "SOLDE ESPECES" in str(row[2]) and dec == "EXECUTE":
                m_s = re.search(r"Solde declare client:\s*([0-9.]+)\s*DT", str(row[2]))
                if m_s:
                    target_c = round(float(m_s.group(1)), 3)
                    cur_c = float(c.execute("SELECT COALESCE(cash_dt,0) FROM real_accounts WHERE id=?", (row[1],)).fetchone()[0])
                    if abs(target_c - cur_c) > 1e-6:
                        c.execute("UPDATE real_accounts SET cash_dt=? WHERE id=?", (target_c, row[1]))
                        c.execute("INSERT INTO real_cash_movements(account_id,mv_date,mv_type,amount,cash_after) VALUES(?,date('now'),?,?,?)", (row[1], f"SYNC_COURTIER_{clean_ref}", round(abs(target_c - cur_c), 3), target_c))
            elif dec == "REJETE":
                m = re.search(r"Net TTC:\s*([0-9.]+)\s*DT", str(row[2]))
                net = float(m.group(1)) if m else 0.0
                if net > 0:
                    c.execute("UPDATE real_accounts SET cash_dt = cash_dt + ? WHERE id=?", (net, row[1]))
    return RedirectResponse(url=f"/broker-chat/{clean_ref}", status_code=303)

@router.post("/real-portfolio/create-account")
async def create_real_account_api(req: Request, uid: int = Depends(current_user_id)):
    uid = _scoped_uid(uid, req.headers.get('X-Exchange', 'BVMT'))
    b = await req.json()
    name = str(b.get("account_name") or "Portefeuille BVMT").strip()
    env = str(b.get("envelope") or "CTO").strip().upper()
    if env not in ("CTO", "CEA"):
        env = "CTO"
    raw_cash = b.get("cash_dt") if b.get("cash_dt") is not None else (b.get("initial_cash") if b.get("initial_cash") is not None else b.get("solde"))
    cash = float(str(raw_cash or 0).replace(" ", "").replace(",", ".") or 0.0)
    broker = str(b.get("broker") or "COURTIER TEST Btaq.AI").strip()
    bmail = str(b.get("broker_email") or "contact@btaq.tn").strip()
    bref = str(b.get("broker_client_ref") or "").strip()
    with db.get_conn() as c:
        _ensure_b2b_cols(c)
        cur = c.execute(
            "INSERT INTO real_accounts (user_id, account_name, envelope, broker, cash_dt, cea_deposit_year, created_at, broker_client_ref, broker_email, broker_phone, account_number, rib) VALUES (?,?,?,?,?,2026,datetime('now'),?,?,?,?,?)",
            (uid, name, env, broker, cash, bref, bmail, str(b.get("broker_phone") or "").strip(), str(b.get("account_number") or "").strip(), str(b.get("rib") or "").strip()),
        )
        acc_id = cur.lastrowid
        if cash > 0:
            c.execute("INSERT INTO real_cash_movements (account_id, mv_date, mv_type, amount, cash_after) VALUES (?, date('now'), 'VERSEMENT_INITIAL', ?, ?)", (acc_id, round(cash, 3), round(cash, 3)))
    return {"ok": True, "id": acc_id, "account_id": acc_id, "cash_dt": cash}


@router.get("/market/sentiment")
def market_sentiment_bvmt():
    import pandas as pd, analytics as an
    with db.get_conn() as c:
        df = pd.read_sql("SELECT ticker, date, close, volume FROM prices WHERE date >= date('now', '-120 days')", c)
    fg = an.bvmt_fear_greed_index(df)
    return {"ok": True, **fg}


import sqlite3
from pathlib import Path as _P
DB_PATH = str(_P(__file__).resolve().parent.parent / "data" / "bvmt.db")

# === TELEMETRY: TELECHARGEMENTS & INTERNAUTES CONNECTES (LIVE 2 MIN) ===
from datetime import datetime, timedelta
from fastapi import Request
from fastapi.responses import RedirectResponse

GITHUB_RELEASE_URL = "https://btaq-portal.onrender.com/downloads/btaq-ai.apk"

def _ensure_telemetry_tables(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS app_downloads (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, source TEXT DEFAULT 'github_release', platform TEXT DEFAULT 'web', ip_address TEXT DEFAULT '', user_agent TEXT DEFAULT '', username TEXT DEFAULT '')")
    conn.execute("CREATE TABLE IF NOT EXISTS active_sessions (session_id TEXT PRIMARY KEY, last_seen TEXT NOT NULL, username TEXT DEFAULT 'Invité', role TEXT DEFAULT 'visitor', page TEXT DEFAULT '/', platform TEXT DEFAULT 'web', ip_address TEXT DEFAULT '')")

@router.post("/track/heartbeat")
def track_heartbeat(payload: dict, request: Request):
    sid = str(payload.get("session_id") or "").strip()[:80]
    if not sid:
        return {"ok": False}
    now_iso = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    uname = str(payload.get("username") or "Invité").strip()[:60]
    role = str(payload.get("role") or "visitor").strip()[:30]
    page = str(payload.get("page") or "/").strip()[:100]
    plat = str(payload.get("platform") or "web").strip()[:30]
    ip = request.client.host if request.client else ""
    conn = sqlite3.connect(DB_PATH, timeout=5)
    _ensure_telemetry_tables(conn)
    conn.execute("INSERT INTO active_sessions (session_id, last_seen, username, role, page, platform, ip_address) VALUES (?,?,?,?,?,?,?) ON CONFLICT(session_id) DO UPDATE SET last_seen=excluded.last_seen, username=excluded.username, role=excluded.role, page=excluded.page, platform=excluded.platform, ip_address=excluded.ip_address", (sid, now_iso, uname, role, page, plat, ip))
    conn.commit(); conn.close()
    return {"ok": True, "ts": now_iso}

@router.post("/track/download")
def track_download(payload: dict, request: Request):
    now_iso = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    src = str(payload.get("source") or "github_release").strip()[:60]
    plat = str(payload.get("platform") or "android_apk").strip()[:30]
    uname = str(payload.get("username") or "").strip()[:60]
    ua = str(request.headers.get("user-agent") or "")[:200]
    ip = request.client.host if request.client else ""
    conn = sqlite3.connect(DB_PATH, timeout=5)
    _ensure_telemetry_tables(conn)
    conn.execute("INSERT INTO app_downloads (ts, source, platform, ip_address, user_agent, username) VALUES (?,?,?,?,?,?)", (now_iso, src, plat, ip, ua, uname))
    conn.commit(); conn.close()
    return {"ok": True, "ts": now_iso}

@router.get("/download/app")
def download_app_redirect(request: Request, platform: str = "android_apk", source: str = "github_release"):
    track_download({"platform": platform, "source": source}, request)
    return RedirectResponse(url=GITHUB_RELEASE_URL, status_code=302)

@router.get("/admin/telemetry")
def get_admin_telemetry():
    cutoff = (datetime.utcnow() - timedelta(minutes=2)).strftime("%Y-%m-%d %H:%M:%S")
    today = datetime.utcnow().strftime("%Y-%m-%d")
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.row_factory = sqlite3.Row
    _ensure_telemetry_tables(conn)
    online_rows = [dict(r) for r in conn.execute("SELECT session_id, last_seen, username, role, page, platform, ip_address FROM active_sessions WHERE last_seen >= ? ORDER BY last_seen DESC", (cutoff,)).fetchall()]
    total_dl = conn.execute("SELECT COUNT(*) FROM app_downloads").fetchone()[0]
    today_dl = conn.execute("SELECT COUNT(*) FROM app_downloads WHERE ts LIKE ?", (f"{today}%",)).fetchone()[0]
    by_plat = [dict(r) for r in conn.execute("SELECT platform, COUNT(*) as count FROM app_downloads GROUP BY platform ORDER BY count DESC").fetchall()]
    recent_dl = [dict(r) for r in conn.execute("SELECT id, ts, source, platform, ip_address, username FROM app_downloads ORDER BY id DESC LIMIT 25").fetchall()]
    conn.close()
    return {"online_count": len(online_rows), "window_minutes": 2, "total_downloads": total_dl, "today_downloads": today_dl, "downloads_by_platform": by_plat, "online_sessions": online_rows, "recent_downloads": recent_dl, "github_url": GITHUB_RELEASE_URL}


@router.get("/market/exchange/{exchange}")
def market_exchange(exchange: str):
    from api.market_hub_center import get_exchange_quotes
    return get_exchange_quotes(exchange)

def _legacy_market_exchange(exchange: str):
    ex = exchange.strip().upper()
    if ex == "BVMT":
        eq = [{"ticker": x["ticker"], "name": x["name"], "sector": x.get("sector", ""), "last": x["price"], "change_pct": x["var_pct"]} for x in _latest_equities()]
        return {"exchange": ex, "equities": eq, "total": len(eq)}
    dbp = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "exchanges", f"{ex}.db")
    if not os.path.exists(dbp):
        return {"exchange": ex, "equities": [], "total": 0}
    con = sqlite3.connect(dbp)
    rows = con.execute("SELECT e.ticker, e.name, e.sector, e.last, e.change_pct, COALESCE(v.vol, 0) FROM equities e LEFT JOIN (SELECT ticker, MAX(volume) AS vol FROM ohlcv_history GROUP BY ticker) v ON v.ticker = e.ticker ORDER BY e.turnover_usd DESC, e.ticker ASC").fetchall()
    con.close()
    eq = [{"ticker": r[0], "name": r[1] or r[0], "sector": r[2] or "", "last": float(r[3] or 0), "change_pct": float(r[4] or 0), "volume": int(r[5] or 0)} for r in rows]
    from api.live_quotes_sync import sync_exchange_live
    eq = sync_exchange_live(ex, eq)
    return {"exchange": ex, "equities": eq, "total": len(eq)}



def _ensure_global_alerts(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS global_alerts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        category TEXT NOT NULL,
        title TEXT NOT NULL,
        body TEXT NOT NULL,
        action_url TEXT DEFAULT '',
        priority TEXT DEFAULT 'NORMAL',
        created_at TEXT DEFAULT (datetime('now'))
    )""")
    cnt = conn.execute("SELECT COUNT(*) FROM global_alerts").fetchone()[0]
    if cnt == 0:
        conn.executemany(
            "INSERT INTO global_alerts (category, title, body, action_url, priority) VALUES (?, ?, ?, ?, ?)",
            [
                ("UPDATE", "Version 1.0.2 disponible", "Correctifs Projection IA 11 bourses, navigation tactile et centre d'alertes global.", "https://btaq-portal.onrender.com/downloads/btaq-ai.apk/mourad1971/CantaTun/releases/latest", "HIGH"),
                ("WEEKLY", "Rapport Hebdomadaire Marche & IA", "Synthese hebdomadaire des 11 bourses et signaux quantitatifs prete a consulter.", "", "NORMAL"),
                ("ADMIN", "Service BTAQ.AI Operationnel", "Connectivite temps reel activee sur BVMT et les 10 places internationales.", "", "NORMAL"),
            ]
        )
    conn.commit()

@router.get("/alerts/global")
def get_global_alerts(request: Request):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    _ensure_global_alerts(conn)
    rows = [dict(r) for r in conn.execute("SELECT id, category, title, body, action_url, priority, created_at FROM global_alerts ORDER BY id DESC LIMIT 40").fetchall()]
    for m in _latest_equities()[:15]:
        var = float(m.get("var_pct") or 0)
        if abs(var) >= 2.5:
            rows.append({
                "id": 100000 + abs(hash(m.get("ticker", ""))) % 90000,
                "category": "MARKET",
                "title": f"Alerte Prix {m.get('ticker')} ({'+' if var > 0 else ''}{var:.2f}%)",
                "body": f"Cours actuel : {m.get('price')} TND ? Mouvement significatif detecte sur BVMT.",
                "action_url": "",
                "priority": "HIGH" if abs(var) >= 4.0 else "NORMAL",
                "created_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M")
            })
    try:
        msgs = conn.execute("SELECT id, sender, subject, body, created_at FROM user_messages ORDER BY id DESC LIMIT 10").fetchall()
        for mg in msgs:
            rows.append({
                "id": 200000 + int(mg["id"]),
                "category": "MAIL",
                "title": f"Mail : {mg['subject'] or 'Message recu'}",
                "body": f"De {mg['sender'] or 'BTAQ.AI'} ? {str(mg['body'] or '')[:120]}",
                "action_url": "",
                "priority": "NORMAL",
                "created_at": str(mg["created_at"] or "")
            })
    except Exception:
        pass
    conn.close()
    return {
        "latest_version": "1.0.2",
        "apk_url": "https://btaq-portal.onrender.com/downloads/btaq-ai.apk/mourad1971/CantaTun/releases/latest",
        "total": len(rows),
        "alerts": rows
    }

@router.post("/admin/alerts/broadcast")
async def broadcast_global_alert(request: Request):
    b = await request.json()
    cat = str(b.get("category") or "ADMIN").strip().upper()
    title = str(b.get("title") or "").strip()
    body = str(b.get("body") or "").strip()
    url = str(b.get("action_url") or "").strip()
    prio = str(b.get("priority") or "HIGH").strip().upper()
    if not title or not body:
        raise HTTPException(status_code=400, detail="Titre et message requis.")
    conn = sqlite3.connect(DB_PATH)
    _ensure_global_alerts(conn)
    conn.execute("INSERT INTO global_alerts (category, title, body, action_url, priority) VALUES (?, ?, ?, ?, ?)", (cat, title, body, url, prio))
    conn.commit()
    conn.close()
    return {"ok": True, "message": "Alerte diffusee a tous les appareils."}



@router.post("/auth/2fa/toggle")
async def auth_2fa_toggle(req: Request):
    d = await req.json()
    uid = int(d.get("user_id") or 0)
    en = 1 if bool(d.get("enabled")) else 0
    with db_manager.get_db_connection() as c:
        try: c.execute("ALTER TABLE users ADD COLUMN two_factor_enabled INTEGER DEFAULT 0")
        except Exception: pass
        c.execute("UPDATE users SET two_factor_enabled=? WHERE id=?", (en, uid))
        c.commit()
    return {"ok": True, "two_factor_enabled": en}







