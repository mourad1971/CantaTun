import urllib.request, json, asyncio, time, websockets

_CACHE = {"ts": 0.0, "data": None}

def fetch_official_bvmt_ws(ttl=30):
    now = time.time()
    if _CACHE["data"] and (now - _CACHE["ts"]) < ttl:
        return _CACHE["data"]
    async def _run():
        h = "tunis-stockexchange.com"
        req = urllib.request.Request(f"https://{h}/bourse/api/ws-token", headers={"User-Agent": "Mozilla/5.0"})
        tok = json.loads(urllib.request.urlopen(req, timeout=10).read().decode())["token"]
        out = {"stats": {}, "indices": {}, "actions": []}
        async with websockets.connect(f"wss://ws.{h}/ws?token={tok}", origin=f"https://{h}", open_timeout=8, max_size=5_000_000) as ws:
            for ch in ("market.statistics", "market.indices", "view.instruments"):
                await ws.send(json.dumps({"type": "subscribe", "channel": ch}))
            for _ in range(8):
                if out["stats"] and out["indices"] and out["actions"]:
                    break
                try:
                    raw = json.loads(await asyncio.wait_for(ws.recv(), 4))
                except asyncio.TimeoutError:
                    break
                msgs = raw if isinstance(raw, list) else [raw]
                for msg in msgs:
                    if not isinstance(msg, dict): continue
                    d = msg["data"][0]["data"]
                    ch = msg.get("channel")
                    if ch == "market.statistics":
                        out["stats"] = d[0] if isinstance(d, list) and d else d
                    elif ch == "market.indices" and isinstance(d, list):
                        for idx in d:
                            nm = str(idx.get("fullIndiceName") or "").strip().upper()
                            if not nm: continue
                            prev = out["indices"].get(nm)
                            if not prev or (idx.get("indexLevel") is not None and str(idx.get("time","")) >= str(prev.get("time",""))):
                                out["indices"][nm] = idx
                    elif ch == "view.instruments":
                        out["actions"] = d.get("actions", []) if isinstance(d, dict) else []
        return out
    res = asyncio.run(_run())
    if res.get("stats") or res.get("actions") or res.get("indices"):
        _CACHE["ts"], _CACHE["data"] = now, res
    return res

def compute_live_tunindex(ws_data=None):
    d = ws_data or fetch_official_bvmt_ws()
    idxs = d.get("indices") or {}
    t1 = idxs.get("TUNINDEX") or {}
    t20 = idxs.get("TUNINDEX20") or {}
    v1 = float(t1.get("indexLevel") or t1.get("prevcDayClose") or 19424.98)
    p1 = float(t1.get("prevcDayClose") or 19424.98)
    var1 = float(t1.get("varLastPrice")) if t1.get("varLastPrice") is not None else round(((v1 / p1) - 1.0) * 100.0, 2)
    v20 = float(t20.get("indexLevel") or t20.get("prevcDayClose") or 8564.45)
    p20 = float(t20.get("prevcDayClose") or 8564.45)
    var20 = float(t20.get("varLastPrice")) if t20.get("varLastPrice") is not None else round(((v20 / p20) - 1.0) * 100.0, 2)
    return {
        "tunindex": f"{v1:,.2f}".replace(",", " ").replace(".", ","),
        "tunindex_var": f"{var1:+.2f}%".replace(".", ","),
        "tunindex_low": float(t1.get("dailyLow") or v1),
        "tunindex_high": float(t1.get("dailyHigh") or v1),
        "tunindex20": f"{v20:,.2f}".replace(",", " ").replace(".", ","),
        "tunindex20_var": f"{var20:+.2f}%".replace(".", ","),
        "tunindex20_low": float(t20.get("dailyLow") or v20),
        "tunindex20_high": float(t20.get("dailyHigh") or v20),
    }

def sync_bvmt_index_to_db(ws_data=None):
    import os, sqlite3
    d = ws_data or fetch_official_bvmt_ws()
    idxs = d.get("indices") or {}
    if idxs and os.path.exists("data/bvmt.db"):
        try:
            con = sqlite3.connect("data/bvmt.db")
            pcols = [c[1] for c in con.execute("PRAGMA table_info(prices)").fetchall()]
            dt_ref = None
            for nm, tk in (("TUNINDEX", "PX1"), ("TUNINDEX20", "PX20")):
                it = idxs.get(nm) or {}
                lv, dt = it.get("indexLevel"), it.get("dateSeance")
                if lv and dt and {"ticker","date","close"}.issubset(pcols):
                    dt_ref = dt
                    con.execute("DELETE FROM prices WHERE ticker=? AND date=?", (tk, dt))
                    row = {"ticker": tk, "date": dt, "open": it.get("openPrice") or lv, "high": it.get("dailyHigh") or lv, "low": it.get("dailyLow") or lv, "close": lv, "volume": (d.get("stats") or {}).get("capitaux") or 0.0}
                    ks = [k for k in row if k in pcols]
                    con.execute(f"INSERT INTO prices({','.join(ks)}) VALUES ({','.join('?'*len(ks))})", [row[k] for k in ks])
            for eq in (d.get("actions") or []):
                tk = str(eq.get("marketMnemo") or "").strip().upper()
                cl = eq.get("marketLastTradePrice") or eq.get("marketReferencePrice")
                if tk and cl and dt_ref:
                    con.execute("DELETE FROM prices WHERE ticker=? AND date=?", (tk, dt_ref))
                    row = {"ticker": tk, "date": dt_ref, "open": eq.get("marketOpenPrice") or cl, "high": eq.get("marketHighPrice") or cl, "low": eq.get("marketLowPrice") or cl, "close": cl, "volume": eq.get("marketCapit") or 0.0}
                    ks = [k for k in row if k in pcols]
                    con.execute(f"INSERT INTO prices({','.join(ks)}) VALUES ({','.join('?'*len(ks))})", [row[k] for k in ks])
            con.commit(); con.close()
        except Exception: pass
    return d
