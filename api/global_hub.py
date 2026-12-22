import json
from fastapi import APIRouter
from api.db_factory import BASE_DIR, get_auth_db

router = APIRouter(prefix="/market", tags=["Global Hub"])
HUB_FILE = BASE_DIR / "global" / "hub_summary.json"
FX_FILE = BASE_DIR / "global" / "fx_rates.json"


def _read_json(p):
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except Exception:
        return {}



import time as _time, urllib.request as _ureq
_HUB_CACHE = {"ts": 0.0, "data": {}}
_YF_IDX = {"TADAWUL": "^TASI.SR", "ADX": "FADX15.AE", "DFM": "DFMGI.AE", "CSE": "^MASI", "EGX": "^CASE30", "ASE": "^GNRI", "QSE": "^QSI", "KWX": "^BKP.KW", "JSE": "^J200.JO", "BRVM": "^BRVM"}

def _sync_all_indices(markets: dict) -> dict:
    now = _time.time()
    if now - _HUB_CACHE["ts"] < 60 and _HUB_CACHE["data"]:
        for k, v in _HUB_CACHE["data"].items():
            if k in markets and isinstance(markets[k], dict):
                markets[k].update(v)
        return markets
    upd = {}
    for code, sym in _YF_IDX.items():
        if code not in markets or not isinstance(markets[code], dict):
            continue
        try:
            url = f"https://yahoo.com{sym}?interval=1d&range=2d"
            req = _ureq.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with _ureq.urlopen(req, timeout=3) as resp:
                meta = json.loads(resp.read().decode("utf-8"))["chart"]["result"][0]["meta"]
                px = float(meta.get("regularMarketPrice") or 0)
                prev = float(meta.get("chartPreviousClose") or meta.get("previousClose") or px)
                if px > 0:
                    chg = round(((px - prev) / prev) * 100, 2) if prev > 0 else 0.0
                    dec = int(markets[code].get("decimals") or 2)
                    upd[code] = {"last": round(px, dec), "change_pct": chg}
                    markets[code].update(upd[code])
        except Exception:
            pass
    if upd:
        _HUB_CACHE["ts"] = now
        _HUB_CACHE["data"] = upd
        try:
            HUB_FILE.write_text(json.dumps(markets, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
    return markets

@router.get("/global-hub")
def get_global_hub():
    from api.market_hub_center import get_global_hub_snapshot
    return get_global_hub_snapshot()

def _legacy_get_global_hub():
    markets = _sync_all_indices(_read_json(HUB_FILE))
    try:
        import market_sync
        live = market_sync.fetch_bvmt_live_indices() if hasattr(market_sync, "fetch_bvmt_live_indices") else {}
        tv = str(live.get("tunindex", "")).replace(" ", "").replace(",", ".")
        tc = str(live.get("tunindex_var", "")).replace("%", "").replace(",", ".").strip()
        if tv and float(tv) > 0 and isinstance(markets.get("BVMT"), dict):
            markets["BVMT"]["last"] = round(float(tv), 3)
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
    return {"status": "ok", "markets": markets, "fx_rates": fx}
