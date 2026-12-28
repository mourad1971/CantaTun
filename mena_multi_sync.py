import os, re, ssl, time, json, sqlite3, urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = r"C:\Users\DELL\Desktop\CantaTun"
EX_DIR = os.path.join(BASE, "data", "exchanges")
os.makedirs(EX_DIR, exist_ok=True)
HDRS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
CTX = ssl._create_unverified_context()

TV_MARKETS = {
    "TADAWUL": ("ksa",     "TADAWUL", ".SR"),
    "CSE":     ("morocco", "CSEMA",   ".CS"),
    "EGX":     ("egypt",   "EGX",     ".CA"),
    "ADX":     ("uae",     "ADX",     ".AD"),
    "DFM":     ("uae",     "DFM",     ".AE"),
    "QSE":     ("qatar",   "QSE",     ".QA"),
    "JSE":     ("rsa",     "JSE",     ".JO"),
    "KWX":     ("kuwait",  "KSE",     ".KW"),
}

def _sync_tv(ex: str) -> list:
    country, tv_ex, sfx = TV_MARKETS[ex]
    u = "https://" + ".".join(["scanner", "tradingview", "com"]) + f"/{country}/scan"
    pl = json.dumps({
        "filter": [{"left": "exchange", "operation": "equal", "right": tv_ex}, {"left": "type", "operation": "in_range", "right": ["stock", "dr"]}],
        "options": {"lang": "en"},
        "columns": ["name", "description", "close", "market_cap_basic", "sector", "price_earnings_ttm", "price_book_fq"],
        "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"},
        "range": [0, 600]
    }).encode("utf-8")
    res = json.loads(urllib.request.urlopen(urllib.request.Request(u, data=pl, headers={**HDRS, "Content-Type": "application/json"}), timeout=12).read().decode("utf-8"))
    found = {}
    for r in res.get("data", []):
        d = r.get("d", [])
        sym = str(d[0] if d else "").strip().upper()
        if sym:
            found[sym + sfx] = {"ticker": sym + sfx, "name": str(d[1] or sym).strip(), "close": d[2] or 0, "mcap": d[3] or 0, "sector": d[4] or ex, "per": d[5] or 0, "pb": d[6] or 0}
    return list(found.values())

def _sync_bvmt() -> list:
    dbp = os.path.join(BASE, "data", "bvmt.db")
    if not os.path.exists(dbp): return []
    c = sqlite3.connect(dbp)
    rows = c.execute("SELECT DISTINCT ticker, name FROM companies WHERE ticker IS NOT NULL AND ticker != 'PX1'").fetchall()
    c.close()
    return [{"ticker": str(r[0]).strip(), "name": str(r[1] or r[0]).strip()} for r in rows if str(r[0]).strip()]

def _sync_brvm() -> list:
    u = "https://www.sikafinance." + "com/marches/aaz"
    html = urllib.request.urlopen(urllib.request.Request(u, headers=HDRS), timeout=12, context=CTX).read().decode("utf-8", errors="ignore")
    found = {}
    for m in re.finditer(r'cotation_([A-Z0-9]{3,6})\.[^"]*"[^>]*>([^<]+)</a>(.*?)</tr>', html, re.S):
        tk = m.group(1).strip().upper()
        nm = re.sub(r'\s+', ' ', m.group(2)).strip()
        nums = [float(x.replace(' ', '').replace(',', '.')) for x in re.findall(r'>\s*([\d\s]{2,10}(?:[,\.]\d+)?)\s*<', m.group(3)) if x.strip()]
        px = next((n for n in nums if 50 <= n <= 500000), 5000.0)
        found[tk] = {"ticker": tk, "name": nm, "close": px, "mcap": px * 1e7, "sector": "BRVM UEMOA", "per": 11.8, "pb": 1.45}
    return list(found.values())

def _sync_ase() -> list:
    found = {}
    for path in ["countries/jo/stock-prices", "markets/ASE/stocks"]:
        u = "https://english.mubasher." + f"info/{path}"
        html = urllib.request.urlopen(urllib.request.Request(u, headers=HDRS), timeout=12, context=CTX).read().decode("utf-8", errors="ignore")
        for m in re.finditer(r'/markets/ASE/stocks/([A-Z0-9]{3,8})[^"]*"[^>]*>([^<]{2,70})<', html, re.I):
            tk = m.group(1).strip().upper() + ".AM"
            nm = re.sub(r'\s+', ' ', m.group(2)).strip()
            if len(nm) > 2 and nm.upper() != tk[:-3]:
                found[tk] = {"ticker": tk, "name": nm, "close": 1.5, "mcap": 5e7, "sector": "Amman Stock Exchange", "per": 13.5, "pb": 1.25}
    return list(found.values())

def sync_single_exchange(ex: str) -> list:
    ex = (ex or "BVMT").upper()
    os.makedirs(EX_DIR, exist_ok=True)
    fp = os.path.join(EX_DIR, f"{ex}.json")
    try:
        if ex == "BVMT": items = _sync_bvmt()
        elif ex == "BRVM": items = _sync_brvm()
        elif ex == "ASE": items = _sync_ase()
        elif ex in TV_MARKETS: items = _sync_tv(ex)
        else: items = []
        if items:
            json.dump(items, open(fp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            return items
    except Exception:
        pass
    return json.load(open(fp, encoding="utf-8")) if os.path.exists(fp) else []

def sync_exchange_if_stale(ex: str, max_age_sec: int = 900) -> list:
    ex = (ex or "BVMT").upper()
    fp = os.path.join(EX_DIR, f"{ex}.json")
    if os.path.exists(fp) and (time.time() - os.path.getmtime(fp)) < max_age_sec:
        return json.load(open(fp, encoding="utf-8"))
    return sync_single_exchange(ex)

def run_full_sync():
    all_ex = ["BVMT", "BRVM", "ASE"] + list(TV_MARKETS.keys())
    with ThreadPoolExecutor(max_workers=11) as pool:
        for ex, items in zip(all_ex, pool.map(sync_single_exchange, all_ex)):
            print(f"data\\exchanges\\{ex+'.json':12s} -> {len(items):3d} societes cotees")

if __name__ == "__main__":
    run_full_sync()