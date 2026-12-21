from api.exchange_rules_guard import get_exchange_rules, validate_quote_anomaly
import json, os, sqlite3, time, urllib.request

_CACHE = {}
_TTL = 30.0
_SUFFIX = {"TADAWUL": ".SR", "ADX": ".AE", "DFM": ".AE", "CSE": ".CS", "EGX": ".CA", "ASE": ".AM", "QSE": ".QA", "KWX": ".KW", "JSE": ".JO", "BRVM": ".BC"}

def sync_bvmt_live(rows: list) -> list:
    now = time.time()
    ent = _CACHE.get("BVMT")
    if ent and now - ent["ts"] < _TTL:
        by_tk = ent["data"]
    else:
        by_tk = {}
        try:
            import bvmt_ws_official
            acts = (bvmt_ws_official.fetch_official_bvmt_ws() or {}).get("actions") or []
            for a in acts:
                tk = str(a.get("marketMnemo") or "").strip().upper()
                if tk:
                    by_tk[tk] = a
            if by_tk:
                _CACHE["BVMT"] = {"ts": now, "data": by_tk}
        except Exception:
            pass
    for r in rows:
        a = by_tk.get(str(r.get("ticker") or "").upper())
        if not a:
            continue
        lp = float(a.get("marketLastTradePrice") or a.get("marketReferencePrice") or 0)
        if lp > 0:
            r["price"] = round(lp, 3)
            r["close"] = round(lp, 3)
            r["last"] = round(lp, 3)
        vp = a.get("marketVarPrevClose") if a.get("marketVarPrevClose") not in (None, "") else a.get("marketVarLastPrice")
        try: val_vp = round(float(str(vp).replace(",", ".")), 2) if (vp not in (None, "") and lp > 0) else 0.0
        except Exception: val_vp = 0.0
        r["var_pct"] = val_vp
        r["change_pct"] = val_vp
        try: r["volume"] = float(str(a.get("marketQuantity") or 0).replace(",", ".")) if lp > 0 else 0.0
        except Exception: r["volume"] = 0.0
    return rows

def _fetch_one_v8(sym: str):
    try:
        base = "/".join(["https:/", ".".join(["query1","finance","yahoo","com"]), "v8", "finance", "chart", sym])
        req = urllib.request.Request(f"{base}?interval=1d&range=1d", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            res0 = json.loads(resp.read().decode("utf-8"))["chart"]["result"][0]
            meta = res0["meta"]
            px = float(meta.get("regularMarketPrice") or 0)
            prev = float(meta.get("previousClose") or meta.get("chartPreviousClose") or px)
            vol = int(meta.get("regularMarketVolume") or 0)
            if vol <= 0:
                q_vols = [v for v in (res0.get("indicators", {}).get("quote", [{}])[0].get("volume") or []) if v]
                if q_vols:
                    vol = int(q_vols[-1])
            if px > 0:
                chg = round(((px - prev) / prev) * 100, 2) if prev > 0 else 0.0
                return sym, {"last": px, "prev": prev, "change_pct": chg, "volume": vol}
    except Exception:
        pass
    return sym, None

def sync_exchange_live(ex: str, rows: list) -> list:
    ex = ex.strip().upper()
    if ex == "BVMT":
        return sync_bvmt_live(rows)
    now = time.time()
    ent = _CACHE.get(ex)
    if ent and now - ent["ts"] < _TTL:
        live = ent["data"]
    else:
        live = {}
        suf = _SUFFIX.get(ex, "")
        syms = [r["ticker"] if "." in r["ticker"] else f"{r['ticker']}{suf}" for r in rows if r.get("ticker")]
        if syms:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=16) as pool:
                for s, q in pool.map(_fetch_one_v8, syms):
                    if q:
                        live[s.upper()] = live[s.upper().split(".")[0]] = q
            if live:
                _CACHE[ex] = {"ts": now, "data": live}
    sp = get_exchange_rules(ex)
    dec = int(sp["decimals"])
    for r in rows:
        tk = str(r.get("ticker") or "").upper()
        q = live.get(tk) or live.get(tk.split(".")[0])
        if q and validate_quote_anomaly(ex, q["last"], q["change_pct"], float(r.get("last") or 0), float(q.get("prev") or 0)):
            r["last"] = round(q["last"], dec)
            r["change_pct"] = q["change_pct"]
            if q["volume"] > 0:
                r["volume"] = q["volume"]
        elif not validate_quote_anomaly(ex, float(r.get("last") or 0), float(r.get("change_pct") or 0)):
            r["change_pct"] = 0.0
    return rows
