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
