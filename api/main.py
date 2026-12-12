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

app = FastAPI(title="βTAQ.AI API", version="0.1.0")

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


_FAILS: dict = {}  # échecs de connexion récents, par identifiant (en mémoire)


def _throttled(key: str) -> bool:
    now = time.time()
    recent = [t for t in _FAILS.get(key, []) if now - t < 900]
    _FAILS[key] = recent
    return len(recent) >= 5


@app.post("/auth/login")
def login(body: LoginIn):
    key = body.username.strip().lower()
    if _throttled(key):
        raise HTTPException(429, "Trop de tentatives. Réessayez dans 15 minutes.")
    user = verify_user(body.username, body.password)
    if not user:
        _FAILS.setdefault(key, []).append(time.time())
        db_security.log_security_event(key, "API_LOGIN_FAILED", "mobile")
        raise HTTPException(401, "Identifiants invalides")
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


@app.get("/screening")
def screening(request: Request):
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
