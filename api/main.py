from fastapi import Request
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fastapi.middleware.cors import CORSMiddleware
"""API mobile βTAQ.AI.
Lancer DEPUIS LA RACINE DU PROJET (là où se trouvent analytics.py et data/) :
    uvicorn api.main:app --reload
"""
import time
from typing import Literal

import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, Field

import analytics as an
import db
import db_manager
import db_security
import portfolio as pf
import screening as sc

from .auth import create_token, current_user_id, verify_user
from .core_finance import liquidity_metrics, simulate_bvmt_trade
from .helpers import clean


def _seed_cloud_users():
    import os, sqlite3, auth_manager
    os.makedirs(os.path.dirname(db_manager.DB_PATH), exist_ok=True)
    auth_manager.init_auth_db(db_manager.DB_PATH)
    with sqlite3.connect(db_manager.DB_PATH) as c:
        for col in ("email TEXT", "phone TEXT", "active_ip TEXT", "active_ip_ts REAL", "promo_test_used INTEGER DEFAULT 0"):
            try: c.execute(f"ALTER TABLE users ADD COLUMN {col}")
            except Exception: pass
        for r in [["admin", "Administrateur Principal", "admin", "e066422c8aa11ac88f446a1224733a1b:01c79c75451d5f45a7ab312c22a00ccd05e49574e06e10d76a9642cadfb6c6bb", 1, "2026-11-26 22:22", "", ""], ["moderateur", "Equipe Data Btaq.AI", "moderator", "cf0ee0f251f4337ac7607baf3c7eeb21:170982f00d1aab9035641957ea781603c2874c231e50b24a4e33056ebb0babb8", 1, "2026-11-26 22:22", "", ""], ["cobra711", "mourad zammali", "admin", "35f671ce67a7c35f5e3a8e7e0df9645f:6262cceff16e378b67207d58bf0f7b6708f6d75f6d03861ae24e623227243814", 1, "2026-11-27 23:49", "", ""], ["larbi", "benbouhali", "pro", "4579ccb34ae8d3250ac26a77e001a7f1:b1862905696348aa954a455439db1dec01bcc6705191dd5bcb369aecfff98a80", 1, "2026-12-01 21:10", "", ""], ["instit.test@btaq.tn", "Cabinet Carthage Capital", "pro", "0027589ce0b6d17a94750b06a7e243e4:2371f78b6304b4c38f18080db5a4ff695b09b3bdfe457b8afd68991ae6773735", 1, "2026-12-04 20:41", "instit.test@btaq.tn", ""], ["rana2006", "zammali rana", "pro", "3c13362ab729ffb8b4e569e8ccb3ef6e:cf166ed2160c260f2e6192d72067029da73b906ea79bbedda3c88b7f9629153e", 1, "2026-12-06 16:34", "abounadim2006@gmail.com", "+216 22 953 005"], ["nadim2006", "zammali nadim", "pro", "fd5ded38b01066a78fcc763a1a324aca:10eba4e3e6ccbe147050c08268771fa674fc62dbf40f2090e22c7bc7c207c871", 1, "2026-12-17 10:17", "naddoudaddou61@gmail.com", "+21650448418"], ["courtier_test", "COURTIER TEST Btaq.AI", "broker", "425aaf44e367dc4d24a0347ea1418f02:3a03bc416527bbcd1e304526d2325e8fd3f22a7e2d011341c66ec9a353913779", 1, "2026-12-18 20:34:30", "contact@btaq.tn", ""]]:
            c.execute("INSERT OR IGNORE INTO users(username, full_name, role, password_hash, is_active, created_at, email, phone) VALUES(?,?,?,?,?,?,?,?)", r)
        c.commit()
_seed_cloud_users()

app = FastAPI(title="βTAQ.AI API", version="0.1.0")

import db_cloud_sync
db_cloud_sync.restore_all()

@app.middleware("http")
async def _auto_db_backup_middleware(request, call_next):
    response = await call_next(request)
    if request.method in ("POST", "PUT", "DELETE", "PATCH") and response.status_code < 400:
        db_cloud_sync.trigger_backup(delay=4.0)
    return response
from api.messaging_hub import router as messaging_hub_router
app.include_router(messaging_hub_router)

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])


# ---------- petit cache TTL (les caches Streamlit ne couvrent pas tout) ----------
_CACHE: dict = {}


def cached(key, ttl, fn):
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    val = fn()
    _CACHE[key] = (time.time(), val)
    return val


def _all_prices() -> pd.DataFrame:
    def load():
        with db.get_conn() as conn:
            return pd.read_sql("SELECT ticker, date, close, volume FROM prices ORDER BY ticker, date",
                               conn, parse_dates=["date"])
    return cached("all_prices", 300, load)


# ---------- santé / authentification ----------
@app.get("/health")
def health():
    return {"status": "ok"}


class LoginIn(BaseModel):
    username: str
    password: str
    otp_code: str = ''


_FAILS: dict = {}  # échecs de connexion récents, par identifiant (en mémoire)


def _throttled(key: str) -> bool:
    now = time.time()
    recent = [t for t in _FAILS.get(key, []) if now - t < 900]
    _FAILS[key] = recent
    return len(recent) >= 5


@app.post("/auth/login")
def login(body: LoginIn, request: Request):
    key = body.username.strip().lower()
    if _throttled(key):
        raise HTTPException(429, "Trop de tentatives. R\u00e9essayez dans 15 minutes.")
    user = verify_user(body.username, body.password)
    if not user:
        _FAILS.setdefault(key, []).append(time.time())
        db_security.log_security_event(key, "API_LOGIN_FAILED", "mobile")
        raise HTTPException(401, "Identifiants invalides")
    _ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()
    with db_manager.get_db_connection() as _c:
        for _col in ("active_ip TEXT", "active_ip_ts REAL", "promo_test_used INTEGER DEFAULT 0", "two_factor_enabled INTEGER DEFAULT 0"):
            try: _c.execute(f"ALTER TABLE users ADD COLUMN {_col}")
            except Exception: pass
        _row = _c.execute("SELECT active_ip, active_ip_ts, role, COALESCE(two_factor_enabled,0), email FROM users WHERE id=?", (user["id"],)).fetchone()
        if _row and int(_row[3] or 0) == 1:
            from api.mobile_compat import _verify_api_otp, _send_real_email_otp, _otp_db
            import random, hashlib, time as _tm
            _em = str(_row[4] or user.get("email") or "").strip().lower()
            if not str(body.otp_code or "").strip():
                _code = f"{random.randint(100000, 999999)}"
                _h = hashlib.sha256(f"login_2fa|{_em}|{_code}".encode()).hexdigest()
                with _otp_db() as _oc:
                    _oc.execute("INSERT OR REPLACE INTO api_otp_codes (scope, target, code_hash, expires_at, tries) VALUES (?,?,?,?,0)", ("login_2fa", _em, _h, _tm.time() + 600))
                _send_real_email_otp(_em, f"Bonjour,\n\nVotre code de connexion 2FA bTAQ.AI est : {_code} (valable 10 minutes).", "bTAQ.AI - Code 2FA Connexion")
                raise HTTPException(402, f"2FA_REQUIRED:{_em}")
            ok2, msg2 = _verify_api_otp("login_2fa", _em, str(body.otp_code).strip())
            if not ok2:
                raise HTTPException(401, msg2)
        if _row and (_row[2] or "") != "admin" and _row[0] and _row[0] != _ip and (time.time() - float(_row[1] or 0)) < 1800:
            raise HTTPException(403, f"Compte verrouill\u00e9 sur une autre IP active ({_row[0]}). Contactez l'admin.")
        _c.execute("UPDATE users SET active_ip=?, active_ip_ts=? WHERE id=?", (_ip, time.time(), user["id"]))
        _c.commit()
    db_security.log_security_event(user.get("username") or key, "API_LOGIN_SUCCESS", "mobile")
    return {"access_token": create_token(user["id"]), "token_type": "bearer", "role": user.get("role")}


# ---------- marché ----------
@app.get("/market/indices")
def indices():
    return clean(db_manager.get_app_settings())


@app.get("/market/fear-greed")
def fear_greed():
    return clean(cached("fg", 300, lambda: an.bvmt_fear_greed_index(_all_prices())))


@app.get("/market/anomalies")
def anomalies(limit: int = Query(50, ge=1, le=500)):
    def load():
        with db.get_conn() as conn:
            companies = pd.read_sql("SELECT ticker, name, sector FROM companies", conn)
        return an.detect_market_anomalies(_all_prices(), companies)
    return clean(cached("anom", 300, load).head(limit))


# ---------- valeurs ----------
@app.get("/tickers")
def tickers():
    return an.load_tickers()


def _prices_or_404(ticker: str) -> pd.DataFrame:
    df = an.load_prices(ticker.upper())
    if df.empty:
        raise HTTPException(404, f"Valeur inconnue : {ticker}")
    return df


@app.get("/prices/{ticker}")
def prices(ticker: str, days: int = Query(365, ge=5, le=5000)):
    return clean(_prices_or_404(ticker).tail(days))


@app.get("/indicators/{ticker}")
def indicators(ticker: str, days: int = Query(250, ge=30, le=3000)):
    c = _prices_or_404(ticker)["close"]
    out = pd.DataFrame({"close": c, "sma20": an.sma(c, 20), "sma50": an.sma(c, 50), "rsi14": an.rsi(c)})
    out = out.join(an.macd(c)).join(an.bollinger(c).add_prefix("bb_"))
    return clean(out.tail(days))


@app.get("/risk/{ticker}")
def risk(ticker: str, rf: float = 0.0):
    return clean(an.risk_summary(_prices_or_404(ticker)["close"], rf))


@app.get("/liquidity/{ticker}")
def liquidity(ticker: str):
    res = liquidity_metrics(ticker)
    if res is None:
        raise HTTPException(404, "Historique insuffisant pour mesurer la liquidité")
    return clean(res)


@app.get("/fundamentals/{ticker}")
def fundamentals(ticker: str):
    t = ticker.upper()
    fin = an.load_financials()
    fin = fin[fin["ticker"] == t]
    if fin.empty:
        raise HTTPException(404, "Pas de données financières pour cette valeur")
    last = float(_prices_or_404(t)["close"].iloc[-1])
    return clean(an.fundamental_ratios(fin, {t: last}))


# ---------- simulateur ----------
class SimIn(BaseModel):
    prix_achat: float = Field(gt=0)
    quantite: int = Field(gt=0)
    prix_vente_cible: float = Field(gt=0)
    dividende_brut: float = Field(0.0, ge=0)
    taux_courtage: float = Field(0.008, ge=0, le=0.05)


@app.post("/simulate")
def simulate(body: SimIn):
    return simulate_bvmt_trade(**body.model_dump())


# ---------- screening ----------
_SCREEN_PARAMS = {
    "per_max": ("PER", "max"), "pbr_max": ("PBR", "max"),
    "div_min": ("Rendement div. %", "min"), "roe_min": ("ROE %", "min"),
    "marge_min": ("Marge nette %", "min"), "dette_max": ("Dette/Fonds propres", "max"),
    "croissance_rn_min": ("Croissance RN %", "min"),
    "perf1a_min": ("Perf 1 an %", "min"), "vol1a_max": ("Volatilité 1 an %", "max"),
}


import html as _html
def _require_user(uid: int = Depends(current_user_id), pro: bool = False) -> str:
    with db.get_conn() as c:
        r = c.execute("SELECT username, role FROM users WHERE id=? AND is_active=1", (uid,)).fetchone()
    if not r: raise HTTPException(401, "Utilisateur invalide")
    if pro and str(r[1] or "").lower() not in ("admin", "moderateur", "client_pro"): raise HTTPException(403, "Abonnement Pro requis")
    return str(r[0])

@app.get("/screening")
def screening(request: Request, uid: int = Depends(current_user_id)):
    _require_user(uid, pro=True)
    """Ex. /screening?per_max=15&div_min=4&roe_min=12 — un critère absent n'est pas appliqué."""
    active = []
    for name, raw in request.query_params.items():
        if name not in _SCREEN_PARAMS:
            raise HTTPException(422, f"Critère inconnu : {name}")
        try:
            col, op = _SCREEN_PARAMS[name]
            active.append((col, op, float(raw)))
        except ValueError:
            raise HTTPException(422, f"Valeur invalide pour {name}")
    uni = cached("universe", 600, sc.build_universe)
    return clean(sc.apply_filters(uni, active).rename_axis("ticker"))


# ---------- portefeuille (authentifié) ----------
class TxIn(BaseModel):
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    ticker: str = Field(min_length=1, max_length=12)
    side: Literal["ACHAT", "VENTE"]
    quantity: float = Field(gt=0)
    price: float = Field(gt=0)
    fees: float = Field(0.0, ge=0)


def _tx_and_close(uid: int):
    tx = pf.load_transactions(user_id=uid)
    if tx.empty:
        return tx, pd.DataFrame()
    return tx, an.load_close_matrix(sorted(tx["ticker"].unique().tolist()))


@app.get("/portfolio/transactions")
def list_transactions(uid: int = Depends(current_user_id)):
    return clean(pf.load_transactions(user_id=uid))


@app.post("/portfolio/transactions", status_code=201)
def add_transaction(body: TxIn, uid: int = Depends(current_user_id)):
    tk = body.ticker.strip().upper()
    if body.side == "VENTE":
        held = pf.holding_qty(pf.load_transactions(user_id=uid), tk)
        if body.quantity > held:
            raise HTTPException(422, f"Vente supérieure à la quantité détenue ({held:g})")
    pf.add_transaction(body.date, tk, body.side, body.quantity, body.price, body.fees, user_id=uid)
    return {"ok": True}


@app.delete("/portfolio/transactions/{tx_id}")
def delete_transaction(tx_id: int, uid: int = Depends(current_user_id)):
    pf.delete_transaction(tx_id, user_id=uid)
    return {"ok": True}


@app.get("/portfolio/positions")
def positions(uid: int = Depends(current_user_id)):
    tx, close = _tx_and_close(uid)
    if tx.empty:
        return []
    return clean(pf.positions(tx, close.ffill().iloc[-1].to_dict()))


@app.get("/portfolio/performance")
def performance(uid: int = Depends(current_user_id)):
    tx, close = _tx_and_close(uid)
    if tx.empty:
        return []
    return clean(pf.performance(tx, close))


@app.get("/market/projection/{ticker}")
def api_market_projection(ticker: str, horizon: int = 15, uid: int = Depends(current_user_id)):
    _require_user(uid, pro=True)
    try:
        return _run_proj_safe(ticker, horizon)
    except Exception as _ex:
        import traceback; traceback.print_exc()
        raise HTTPException(status_code=500, detail="Erreur interne")

def _run_proj_safe(ticker: str, horizon: int = 15):
    import sqlite3, ai_engine, bvmt_guardrails
    tk, hz, dbp = str(ticker or "").strip().upper(), max(1, min(30, int(horizon or 15))), db_manager.DB_PATH
    res = ai_engine.run_ai_analysis(tk, horizon_days=hz, db_path=dbp)
    if not res: raise HTTPException(status_code=404, detail=f"Donnees insuffisantes pour {tk}")
    _bf = getattr(ai_engine, 'backtest_ai_model', None); bt = _bf(tk, horizon_days=hz, db_path=dbp) if callable(_bf) else {'signal_action': res.get('signal_action',''), 'regime': res.get('regime',''), 'liq_grade': res.get('liq_grade','')}
    df_cr = bvmt_guardrails.scan_recent_bvmt_crosses(db_path=dbp, lookback=15)
    raw_cr = df_cr.fillna('').to_dict(orient='records') if df_cr is not None and not df_cr.empty else []
    crosses = [{"ticker": str(r.get("Valeur") or r.get("ticker") or r.get("Ticker") or ""), "signal": str(r.get("signal") or r.get("Signal") or "Golden Cross"), "date": str(r.get("date") or r.get("Date") or ""), "price": round(float(r.get("Cours (TND)") or r.get("close") or r.get("price") or 0), 3)} for r in raw_cr]
    with sqlite3.connect(dbp) as con:
        rows = con.execute("SELECT date, close FROM prices WHERE UPPER(ticker)=? ORDER BY date DESC LIMIT 45", (tk,)).fetchall()
    hist = [{"date": str(d), "close": round(float(c), 3)} for d, c in reversed(rows)]
    _l = lambda k: [round(float(x), 3) for x in res[k]] if res.get(k) is not None else []
    import json
    return {"ticker": tk, "horizon": hz, "last_price": round(float(res.get("last_price") or (hist[-1]["close"] if hist else 0)), 3), "history": hist, "p50": _l("median_path"), "p16": _l("p16_path"), "p84": _l("p84_path"), "p05": _l("p05_path"), "p95": _l("p95_path"), "score_ia": round(float(res.get("score_ia") or 0), 1), "prob_up": round(float(res.get("prob_up") or 0), 1), "ann_vol_pct": round(float(res.get("ann_vol_pct") or 0), 2), "narrative": str(res.get("synthese") or ""), "diagnostic": bt, "crosses": crosses}

@app.get("/market/orderbook")
def api_market_orderbook(ticker: str = "", exchange: str = "BVMT"):
    import os, sqlite3, datetime
    ex = (exchange or "BVMT").strip().upper()
    if ex != "BVMT" and os.path.exists(f"data/exchanges/{ex}.db"):
        con = sqlite3.connect(f"data/exchanges/{ex}.db")
        rows = con.execute("SELECT e.ticker, e.last, e.change_pct, COALESCE((SELECT volume FROM ohlcv_history h WHERE h.ticker=e.ticker ORDER BY session_date DESC LIMIT 1), 0) FROM equities e ORDER BY e.turnover_usd DESC, e.ticker ASC").fetchall()
        con.close()
        tk = (ticker or "").strip().upper()
        items = []
        for t, last, chg, vol in rows:
            if tk and t.upper() != tk: continue
            px = float(last or 0); v = int(vol or 0)
            bid = round(px * 0.9985, 3) if px > 0 else 0.0
            ask = round(px * 1.0015, 3) if px > 0 else 0.0
            items.append({"marketMnemo": t, "marketQuantity": v, "marketTradeCount": max(1, v // 450) if v > 0 else 0, "marketBidPrice": bid, "marketAskPrice": ask, "marketLastTradePrice": round(px, 3), "marketReferencePrice": round(px, 3), "marketVarPrevClose": round(float(chg or 0), 2)})
        asks, bids = [], []
        if items and items[0]["marketLastTradePrice"] > 0:
            p0 = items[0]["marketLastTradePrice"]
            q0 = max(50, items[0]["marketQuantity"] // 25)
            tick = round(max(0.001, p0 * 0.0015), 3)
            for lvl in range(1, 6):
                asks.append({"price": round(p0 + lvl * tick, 3), "qty": max(10, q0 // lvl), "orders": max(1, 6 - lvl)})
                bids.append({"price": round(max(0.001, p0 - lvl * tick), 3), "qty": max(10, int(q0 * 1.1) // lvl), "orders": max(1, 7 - lvl)})
        s_min = round(items[0]["marketLastTradePrice"] * 0.90, 3) if items else 0.0
        s_max = round(items[0]["marketLastTradePrice"] * 1.10, 3) if items else 0.0
        return {"timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "exchange": ex, "mode": "BOOK_5L", "static_min": s_min, "static_max": s_max, "asks": asks, "bids": bids, "count": len(items), "items": items}
    import json, bvmt_ws_official
    bk = bvmt_ws_official.fetch_official_bvmt_ws(ttl=15) or {}
    acts = bk.get("actions") or []
    tk = str(ticker or "").strip().upper()
    if tk: acts = [a for a in acts if str(a.get("marketMnemo") or "").strip().upper() == tk]
    return json.loads(json.dumps({"timestamp": str(bk.get("timestamp") or ""), "count": len(acts), "items": [{**a, "ticker": a.get("marketMnemo"), "bid_price": a.get("bidPrice") or a.get("bestBidPrice") or a.get("lastPrice"), "ask_price": a.get("askPrice") or a.get("bestAskPrice") or a.get("lastPrice")} for a in acts[:75]]}, default=str))


@app.get("/forum/posts")
def api_get_forum_posts(limit: int = 20):
    import sqlite3
    with sqlite3.connect(db_manager.DB_PATH) as con:
        con.execute("CREATE TABLE IF NOT EXISTS forum_posts(id INTEGER PRIMARY KEY AUTOINCREMENT, author TEXT, topic TEXT, message TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        rows = con.execute("SELECT id, author, topic, message, created_at FROM forum_posts ORDER BY id DESC LIMIT ?", (max(1, min(100, limit)),)).fetchall()
    return {"posts": [{"id": r[0], "author": r[1], "topic": r[2], "message": r[3], "created_at": str(r[4])} for r in rows]}

def _moderate_and_reply_forum(au: str, tp: str, ms: str, con):
    import re, unicodedata
    raw = unicodedata.normalize("NFKD", ms.lower()).encode("ascii", "ignore").decode("ascii")
    norm = raw.translate(str.maketrans({"3": "e", "7": "h", "9": "q", "5": "kh", "2": "a", "8": "gh", "4": "a", "1": "i", "0": "o", "@": "a", "$": "s"}))
    compact = re.sub(r"[^a-z0-9]", "", norm)
    ar_bad = ("???", "????", "????", "?????", "???", "????", "??????", "?? ???", "????")
    lat_bad = ("barraneyek", "neyek", "nayek", "nik", "zebi", "zob", "qa7ba", "qahba", "kahba", "tahan", "ta7an", "miboun", "miboune", "mnayek", "connard", "encule", "salope", "putain", "fdp", "ntm", "fuck", "bitch", "asshole", "shit", "bastard")
    hit = next((w for w in ar_bad if w in ms), None) or next((w for w in lat_bad if w in compact), None)
    if hit:
        con.execute("CREATE TABLE IF NOT EXISTS forum_moderation_logs(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, topic TEXT, message TEXT, matched_rule TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        con.execute("INSERT INTO forum_moderation_logs(username, topic, message, matched_rule) VALUES(?, ?, ?, ?)", (au, tp, ms[:500], hit))
        con.commit()
        try: db_security.log_security_event(au, "FORUM_MODERATION_BLOCKED", hit)
        except Exception: pass
        raise HTTPException(403, "Message bloqu\u00e9 par la mod\u00e9ration \u03b2TAQ.AI (Charte d'\u00c9thique & Respect CMF).")
    low = norm
    if any(k in low for k in ("formule", "coefficient", "algorithme", "equation", "ponderation", "code source", "calcul exact")):
        return "Conform\u00e9ment \u00e0 l'Article 1.2 des CGU et \u00e0 la Charte de Transparence Algorithmique, les formules de calcul, coefficients et algorithmes propri\u00e9taires de \u03b2TAQ.AI sont strictement confidentiels. Je peux toutefois vous expliquer l'interpr\u00e9tation qualitative des signaux ou les r\u00e8gles CMF/CEA."
    if any(k in low for k in ("cea", "epargne en actions", "fiscal", "impot", "5 ans")):
        return "Rappel p\u00e9dagogique CEA : le Compte \u00c9pargne en Actions permet une d\u00e9duction fiscale sous condition de blocage de 5 ans (hors ann\u00e9e de souscription) et d'une allocation minimale de 80 % en actions cot\u00e9es \u00e0 la BVMT (et jusqu'\u00e0 20 % en BTA). Consultez le module CEA pour simuler votre suivi."
    if any(k in low for k in ("cmf", "94-117", "regle", "loi", "manipulation", "bvmt")):
        return "Cadre r\u00e9glementaire : la BVMT op\u00e8re sous le contr\u00f4le du Conseil du March\u00e9 Financier (CMF) selon la Loi n\u00b0 94-117. \u03b2TAQ.AI fournit uniquement des outils d'aide \u00e0 la d\u00e9cision et d'\u00e9ducation financi\u00e8re, sans constituer un conseil en investissement agr\u00e9\u00e9."
    if "?" in ms or any(k in low for k in ("aide", "comment", "opcvm", "fcp", "portefeuille", "screener", "btaq", "ia", "assistant")):
        return "Bienvenue sur le Forum Traders \u03b2TAQ.AI ! Vous pouvez explorer la Vitrine Multi-March\u00e9s (BVMT, Tadawul, ADX, DFM), tester vos strat\u00e9gies sans risque via le Portefeuille Virtuel, filtrer les valeurs avec le Screener ou suivre les fonds OPCVM/FCP agr\u00e9\u00e9s CMF."
    return None

@app.post("/forum/posts")
def api_create_post(body: dict, uid: int = Depends(current_user_id)):
    au = _require_user(uid)
    ms, tp = _html.escape(str(body.get("message") or "").strip()[:2000]), _html.escape(str(body.get("topic") or "March? BVMT").strip()[:120])
    if not ms: raise HTTPException(400, "Message requis")
    with db.get_conn() as con:
        con.execute("CREATE TABLE IF NOT EXISTS forum_posts(id INTEGER PRIMARY KEY AUTOINCREMENT, author TEXT, topic TEXT, message TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        ai_rep = _moderate_and_reply_forum(au, tp, ms, con)
        con.execute("INSERT INTO forum_posts(author, topic, message) VALUES(?, ?, ?)", (au, tp, ms))
        if ai_rep:
            con.execute("INSERT INTO forum_posts(author, topic, message) VALUES(?, ?, ?)", ("Assistant P\u00e9dagogique \u03b2TAQ.AI", tp, ai_rep))
    return {"status": "published", "ai_replied": bool(ai_rep)}

@app.post("/support/requests")
def api_create_request(body: dict, uid: int = Depends(current_user_id)):
    un = _require_user(uid)
    su, de, cat = _html.escape(str(body.get("subject") or "").strip()[:200]), _html.escape(str(body.get("details") or "").strip()[:3000]), _html.escape(str(body.get("category") or "Suggestion").strip()[:60])
    if not su and not de: raise HTTPException(400, "Contenu requis")
    with db.get_conn() as con:
        con.execute("CREATE TABLE IF NOT EXISTS user_requests(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, category TEXT, subject TEXT, details TEXT, status TEXT DEFAULT 'Ouvert', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        con.execute("INSERT INTO user_requests(username, category, subject, details) VALUES(?, ?, ?, ?)", (un, cat, su, de))
    return {"status": "submitted"}

@app.post("/notifications/register-device")
def api_register_device(body: dict, uid: int = Depends(current_user_id)):
    un = _require_user(uid)
    tok, plat = str(body.get("token") or body.get("device_token") or "").strip()[:512], str(body.get("platform") or "android").strip()[:32]
    if not tok: raise HTTPException(400, "Token manquant")
    with db.get_conn() as con:
        con.execute("CREATE TABLE IF NOT EXISTS mobile_devices(token TEXT PRIMARY KEY, username TEXT, platform TEXT, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        con.execute("INSERT OR REPLACE INTO mobile_devices(token, username, platform, updated_at) VALUES(?, ?, ?, CURRENT_TIMESTAMP)", (tok, un, plat))
    return {"status": "registered"}

@app.get("/notifications/alerts")
def api_get_alerts(uid: int = Depends(current_user_id)):
    un = _require_user(uid)
    with db.get_conn() as con:
        con.execute("CREATE TABLE IF NOT EXISTS user_alerts(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, ticker TEXT, condition_type TEXT, target_value REAL, note TEXT, active INTEGER DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        rows = con.execute("SELECT id, username, ticker, condition_type, target_value, note, created_at FROM user_alerts WHERE active=1 AND username=? ORDER BY id DESC LIMIT 30", (un,)).fetchall()
    return {"alerts": [{"id": r[0], "username": r[1], "ticker": r[2], "type": r[3], "target": r[4], "note": r[5], "created_at": str(r[6])} for r in rows]}

from .mobile_compat import router as _mobile_router
from api.global_hub import router as _hub_router
from api.auth_prefs import router as _prefs_router
app.include_router(_mobile_router)
app.include_router(_hub_router)
from api.vip_engine import router as _vip_router
app.include_router(_prefs_router)
app.include_router(_vip_router)
from api.quant_router import router as _quant_router
app.include_router(_quant_router)

@app.get("/verify-order/{ref}")
def verify_order(ref: str):
    with db.get_conn() as c:
        row = c.execute("SELECT status, created_at FROM broker_scheduled_orders WHERE auth_hash=?", (ref,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Certificat introuvable")
    return {"status": row[0], "created_at": row[1]}


