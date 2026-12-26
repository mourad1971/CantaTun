import os, json, time, sqlite3, threading
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
HUB_FILE = DATA_DIR / "global_hub.json"
FX_FILE = DATA_DIR / "fx_rates.json"
DB_BVMT = DATA_DIR / "bvmt.db"

_LOCK = threading.Lock()
_MEM = {"hub": {"ts": 0.0, "data": None}, "ex": {}, "vitrine": {"ts": 0.0, "data": None}}

ALIASES = {
    "BVMT": {"ATTIJARI": "TJARI", "TJARI": "ATTIJARI", "AMEN": "AB", "AB": "AMEN"},
}

def _read_json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except Exception:
        return {}

def get_exchange_quotes(exchange: str, force: bool = False):
    ex = (exchange or "BVMT").strip().upper()
    now = time.time()
    cached = _MEM["ex"].get(ex)
    if not force and cached and (now - cached["ts"] < 20):
        return cached["data"]

    source_tier = 3
    source_label = "LAST_CLOSE_SQLITE"
    eq = []

    if ex == "BVMT":
        try:
            from api.mobile_compat import _latest_equities
            raw = _latest_equities()
            eq = [{
                "ticker": x["ticker"],
                "name": x.get("name") or x["ticker"],
                "sector": x.get("sector", ""),
                "last": float(x.get("price") or 0),
                "change_pct": float(x.get("var_pct") or 0),
                "volume": int(x.get("volume") or 0),
                "source_tier": 1 if x.get("live") else 3,
            } for x in raw]
            if any(x.get("live") for x in raw):
                source_tier, source_label = 1, "OFFICIAL_BVMT_WS"
        except Exception:
            eq = []
    else:
        dbp = DATA_DIR / "exchanges" / f"{ex}.db"
        if dbp.exists():
            con = sqlite3.connect(str(dbp))
            try:
                rows = con.execute(
                    "SELECT e.ticker, e.name, e.sector, e.last, e.change_pct, COALESCE(v.vol, 0) "
                    "FROM equities e LEFT JOIN (SELECT ticker, MAX(volume) AS vol FROM ohlcv_history GROUP BY ticker) v "
                    "ON v.ticker = e.ticker ORDER BY e.turnover_usd DESC, e.ticker ASC"
                ).fetchall()
            finally:
                con.close()
            eq = [{"ticker": r[0], "name": r[1] or r[0], "sector": r[2] or "", "last": float(r[3] or 0), "change_pct": float(r[4] or 0), "volume": int(r[5] or 0)} for r in rows]
            try:
                from api.live_quotes_sync import sync_exchange_live
                eq = sync_exchange_live(ex, eq)
                source_tier, source_label = 2, "REALTIME_FEED_VERIFIED"
            except Exception:
                source_tier, source_label = 3, "LAST_CLOSE_SQLITE"

    # Enrichissement par alias pour garantir 0 desynchronisation entre composants
    by_tk = {str(item["ticker"]).upper(): item for item in eq}
    for src_tk, dst_tk in ALIASES.get(ex, {}).items():
        if src_tk in by_tk and dst_tk not in by_tk:
            clone = dict(by_tk[src_tk])
            clone["ticker"] = dst_tk
            clone["alias_of"] = src_tk
            eq.append(clone)

    payload = {
        "exchange": ex,
        "equities": eq,
        "total": len(eq),
        "source_tier": source_tier,
        "source_label": source_label,
        "synced_at": int(now),
    }
    _MEM["ex"][ex] = {"ts": now, "data": payload}
    return payload

def get_global_hub_snapshot():
    now = time.time()
    if _MEM["hub"]["data"] and (now - _MEM["hub"]["ts"] < 30):
        return _MEM["hub"]["data"]
    from api.global_hub import _legacy_get_global_hub, get_auth_db
    base = _legacy_get_global_hub()
    markets = dict(base.get("markets") or {})
    try:
        from api import market_sync
        live = market_sync.fetch_bvmt_live_indices() if hasattr(market_sync, "fetch_bvmt_live_indices") else {}
        tv = str(live.get("tunindex", "")).replace(" ", "").replace(",", ".")
        tc = str(live.get("tunindex_var", "")).replace("%", "").replace(",", ".").strip()
        if tv and float(tv) > 0 and isinstance(markets.get("BVMT"), dict):
            markets["BVMT"]["last"] = round(float(tv), 3)
            markets["BVMT"]["source_tier"] = 1
            if tc:
                markets["BVMT"]["change_pct"] = round(float(tc), 2)
    except Exception:
        pass
    try:
        conn = get_auth_db()
        try:
            fx = {r["currency_code"]: dict(r) for r in conn.execute("SELECT * FROM fx_rates").fetchall()}
        finally:
            conn.close()
    except Exception:
        fx = _read_json(FX_FILE)
    res = {"status": "ok", "markets": markets, "fx_rates": fx, "synced_at": int(now), "center": "BTAQ_HUB_CENTER_V1"}
    _MEM["hub"] = {"ts": now, "data": res}
    return res
