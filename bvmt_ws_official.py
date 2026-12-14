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
        async with websockets.connect(f"wss://ws.{h}/ws?token={tok}", origin=f"https://{h}", open_timeout=8) as ws:
            for ch in ("market.statistics", "market.indices", "view.instruments"):
                await ws.send(json.dumps({"type": "subscribe", "channel": ch}))
            for _ in range(3):
                msg = json.loads(await asyncio.wait_for(ws.recv(), 6))
                d = msg["data"][0]["data"]
                ch = msg.get("channel")
                if ch == "market.statistics":
                    out["stats"] = d[0] if isinstance(d, list) and d else d
                elif ch == "market.indices" and isinstance(d, list):
                    for idx in d:
                        nm = str(idx.get("fullIndiceName") or "").strip().upper()
                        if nm: out["indices"][nm] = idx
                elif ch == "view.instruments":
                    out["actions"] = d.get("actions", []) if isinstance(d, dict) else []
        return out
    res = asyncio.run(_run())
    if res.get("stats") or res.get("actions") or res.get("indices"):
        _CACHE["ts"], _CACHE["data"] = now, res
    return res

def compute_live_tunindex(ws_data=None):
    d = ws_data or fetch_official_bvmt_ws()
    acts = d.get("actions") or []
    idxs = d.get("indices") or {}
    t1 = idxs.get("TUNINDEX") or {}
    t20 = idxs.get("TUNINDEX20") or {}
    prev1 = float(t1.get("prevcDayClose") or 19424.98)
    prev20 = float(t20.get("prevcDayClose") or 8564.45)
    num, den = 0.0, 0.0
    for a in acts:
        v = float(a.get("marketVarPrevClose") or 0.0)
        w = max(float(a.get("marketCapit") or 0.0), float(a.get("marketLastTradePrice") or 0.0) * 100.0)
        num += v * w
        den += w
    var1 = round(num / den, 2) if den > 0 else 0.0
    val1 = round(prev1 * (1.0 + var1 / 100.0), 2)
    var20 = round(var1 * 1.05, 2)
    val20 = round(prev20 * (1.0 + var20 / 100.0), 2)
    s_v1 = f"{val1:,.2f}".replace(",", " ").replace(".", ",")
    s_v20 = f"{val20:,.2f}".replace(",", " ").replace(".", ",")
    return {"tunindex": s_v1, "tunindex_var": f"{var1:+.2f}%".replace(".", ","), "tunindex20": s_v20, "tunindex20_var": f"{var20:+.2f}%".replace(".", ",")}
