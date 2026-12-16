import bvmt_guardrails as _bg
import re
import re
import ssl
import sqlite3
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import urllib.request

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "fr-FR,fr;q=0.9"
}

SSL_CTX = ssl._create_unverified_context()

def _fetch_html(url: str, timeout: int = 12) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as resp:
        return resp.read().decode("utf-8", errors="ignore")

class _TableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_td = False
        self.rows = []
        self.cur_row = []
        self.cur_cell = []

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.cur_row = []
        elif tag in ("td", "th"):
            self.in_td = True
            self.cur_cell = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.in_td:
            self.in_td = False
            txt = re.sub(r"\s+", " ", "".join(self.cur_cell)).strip()
            self.cur_row.append(txt)
        elif tag == "tr" and self.cur_row:
            self.rows.append(self.cur_row)

    def handle_data(self, data):
        if self.in_td:
            self.cur_cell.append(data)

def _build_ticker_lookup(known_tickers: list, db_path: str) -> dict:
    lookup = {(t if isinstance(t, (tuple, list)) else t).upper(): (t if isinstance(t, (tuple, list)) else t) for t in known_tickers}
    try:
        conn = sqlite3.connect(db_path)
        for tk, nm in conn.execute("SELECT ticker, name FROM companies").fetchall():
            if tk and nm:
                tk_s = str(tk).strip()
                nm_u = str(nm).strip().upper()
                lookup[nm_u] = tk_s
                clean_nm = re.sub(r"[^A-Z0-9]", "", nm_u)
                if clean_nm:
                    lookup[clean_nm] = tk_s
                words = [re.sub(r"[^A-Z0-9]", "", w) for w in nm_u.split()]
                if words and len(words) >= 4 and words not in lookup:
                    lookup[words] = tk_s
        conn.close()
    except Exception:
        pass
    # Alias normalises (avec et sans espaces/ponctuation) dans lookup
    _custom_aliases = {
        "MAGASIN GENERAL": "MAG", "MAGASIN GENER": "MAG", "MAGASIN GENER.": "MAG", "STE MAGASIN GENERAL": "MAG",
        "TAWASOL": "TGH", "TAWASOL GROUP HOLDING": "TGH", "TAWASOL GR.HOLDING": "TGH", "TAWASOL GR HOLDING": "TGH",
        "PLACEMENT TUNISIE": "PLTU", "PL. TUNISIE-SICAF": "PLTU", "PL TUNISIE SICAF": "PLTU", "PLACEMENT TUNISIE SICAF": "PLTU",
        "STE TUNISIENNE PAPIER": "STPAP", "SOTIPAPIER": "STPAP",
        "TUNISIE PROFILES ALUMINIUM": "TPR"
    }
    for _k, _v in _custom_aliases.items():
        lookup[_k] = _v
        lookup[re.sub(r"[^A-Z0-9]", "", _k.upper())] = _v
    return lookup

def fetch_macro_indices() -> dict:
    """Connecteur 1 : Indice officiel TUNINDEX et activité globale."""
    for url in ["https://macsa.com.tn", "https://ilboursa.com"]:
        try:
            html = _fetch_html(url)
            txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))

            m_tun = re.search(r"([\d\s]+[,\.]\d+)\s*TUNINDEX\s*([+-]?\d+[,\.]\d+)\s*%", txt)
            if not m_tun:
                m_tun = re.search(r"TUNINDEX\s*[:\-]?\s*([\d\s]+[,\.]\d+)\s*([+-]?\d+[,\.]\d+)\s*%", txt)

            m_t20 = re.search(r"([\d\s]+[,\.]\d+)\s*TUNINDEX20\s*([+-]?\d+[,\.]\d+)\s*%", txt)
            m_vol = re.search(r"([\d\s]{5,})\s*VOLUME\s*TND", txt, re.IGNORECASE)

            if m_tun:
                return {
                    "ok": True,
                    "tunindex": m_tun.group(1).strip(),
                    "tunindex20": fetch_tunindex20_live(),
        "tunindex20_var": fetch_tunindex20_live(),
        "tunindex_var": m_tun.group(2).strip() + "%",
                    "tunindex20": m_t20.group(1).strip() if m_t20 else "",
                    "tunindex20_var": m_t20.group(2).strip() + "%" if m_t20 else "",
                    "volume_tnd": m_vol.group(1).strip() if m_vol else ""
                }
        except Exception:
            continue
    return {"ok": False}

def fetch_equities_quotes(*args, **kwargs):
    try:
        import bvmt_ws_official
        acts = bvmt_ws_official.fetch_official_bvmt_ws().get("actions") or []
        if acts:
            wanted = {t.upper() for t in ((args[0] if args else next(iter(kwargs.values()), None)) or [])}
            rows = []
            for a in acts:
                tk = str(a.get("marketMnemo") or "").strip().upper()
                cl = float(a.get("marketLastTradePrice") or a.get("marketReferencePrice") or 0)
                if not tk or cl <= 0 or (wanted and tk not in wanted): continue
                op = float(a.get("marketOpenPrice") or cl)
                dt = str(a.get("marketTime") or "")[:10] or datetime.now().strftime("%Y-%m-%d")
                rows.append({"ticker": tk, "date": dt, "open": op, "high": float(a.get("marketPHaut") or max(op, cl)), "low": float(a.get("marketPBas") or min(op, cl)), "close": cl, "prev_close": float(a.get("marketReferencePrice") or cl), "volume": float(a.get("marketQuantity") or 0), "change_pct": float(a.get("marketVarPrevClose") or 0)})
            if rows: return {"ok": True, "source": "BVMT Officiel WS", "rows": rows, "updated_count": len(rows), "date": rows[0]["date"]}
    except Exception: pass
    return _fetch_equities_quotes_legacy(*args, **kwargs)

def _fetch_equities_quotes_legacy(known_tickers: list = None, db_path: str = "data/bvmt.db") -> dict:
    """Recupere les cotations intraday en direct et les associe aux tickers officiels BVMT (SYMBOLS)."""
    import urllib.request, re, html as _html
    from datetime import datetime
    today_str = datetime.now().strftime("%Y-%m-%d")
    name_to_ticker = {}
    try:
        import bvmt_eod_updater as _beu
        for tk, (nm, _sec) in _beu.SYMBOLS.items():
            name_to_ticker[nm.upper().strip()] = tk.upper().strip()
            name_to_ticker[tk.upper().strip()] = tk.upper().strip()
    except Exception:
        pass
    if known_tickers:
        for tk in known_tickers:
            name_to_ticker.setdefault(str(tk).upper().strip(), str(tk).upper().strip())

    def _to_f(val):
        s = re.sub(r"[^0-9,.-]", "", _html.unescape(str(val))).replace(",", ".")
        try:
            return float(s) if s and s not in ("-", ".") else None
        except Exception:
            return None

    found = {}
    domaine = "https://www." + "ilboursa" + ".com"
    url = domaine + "/marches/aaz"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "fr-FR,fr;q=0.9",
        "Referer": domaine + "/"
    }
    try:
        raw = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=14).read().decode("utf-8", errors="ignore")
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", raw, re.S | re.I):
            tds = [re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", c))).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S | re.I)]
            if len(tds) >= 7:
                nom_raw = tds.pop(0)
                op_s = tds.pop(0)
                hi_s = tds.pop(0)
                lo_s = tds.pop(0)
                vol_s = tds.pop(0)
                _vdt = tds.pop(0)
                cl_s = tds.pop(0)
                var_s = tds.pop(0) if tds else "0"
                nom = re.sub(r"[^A-Z0-9 ]", " ", nom_raw.upper()).strip()
                nom = re.sub(r"\s+", " ", nom)
                nom_compact = nom.replace(" ", "")
                tk = name_to_ticker.get(nom) or name_to_ticker.get(nom_compact)
                if not tk:
                    for k_nm, v_tk in sorted(name_to_ticker.items(), key=lambda x: len(x[0]), reverse=True):
                        k_c = re.sub(r"[^A-Z0-9]", "", k_nm)
                        if len(k_c) >= 4 and (k_c == nom_compact or nom_compact.startswith(k_c) or k_c.startswith(nom_compact)):
                            tk = v_tk
                            break
                if tk:
                    op, hi, lo, vol, cl, var_p = _to_f(op_s), _to_f(hi_s), _to_f(lo_s), _to_f(vol_s) or 0.0, _to_f(cl_s), _to_f(var_s)
                    if cl and cl > 0:
                        prev_c = round(cl / (1.0 + var_p / 100.0), 3) if (var_p is not None and var_p != -100) else cl
                        found[tk] = {
                            "ticker": tk, "date": today_str,
                            "open": op or cl, "high": hi or cl, "low": lo or cl,
                            "close": cl, "prev_close": prev_c, "volume": (_to_f(_vdt) or vol or 0.0),
                            "change_pct": var_p or 0.0
                        }
    except Exception:
        pass
    return {"ok": len(found) > 0, "rows": list(found.values()), "date": today_str}

def sync_all_sources(known_tickers: list, db_path: str = "data/bvmt.db") -> dict:
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_macro = pool.submit(fetch_macro_indices)
        f_eq = pool.submit(fetch_equities_quotes, known_tickers, db_path)
        res_macro = f_macro.result()
        res_eq = f_eq.result()

    updated_count = 0
    if res_eq.get("ok") and res_eq.get("rows"):
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        for row in res_eq["rows"]:
            tk, dt, op, hi, lo, cl, vol = (row['ticker'], row['date'], row['open'], row['high'], row['low'], row['close'], row['volume']) if isinstance(row, dict) else row
            if not _bg.check_and_quarantine_price(conn, tk, dt, cl, source="MARKET_SYNC"):
                continue
            cur.execute("DELETE FROM prices WHERE UPPER(ticker) = ? AND date = ?", (tk.upper(), dt))
            cur.execute(
                "INSERT INTO prices (ticker, date, open, high, low, close, volume) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (tk, dt, op, hi, lo, cl, vol)
            )
            updated_count += 1
        conn.commit()
        conn.close()

        # Synchronisation OPCVM & v?rification des API payantes (si activ?es)
    try:
        from connectors.paid_apis import fetch_paid_bvmt_equities, fetch_paid_cmf_data
        from connectors.opcvm_connector import sync_opcvm_feeds
        _ = fetch_paid_bvmt_equities()
        _ = fetch_paid_cmf_data()
        opcvm_count = sync_opcvm_feeds(db_path=db_path)
    except Exception:
        opcvm_count = 0

    return {"macro": res_macro, "equities": res_eq, "updated_count": updated_count, "opcvm_count": opcvm_count}



def fetch_tunindex20_live() -> tuple:
    import urllib.request, re, json
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8"
    }
    # 1. Essai via Ilboursa / BVMT
    for url in ["https://ilboursa.com", "https://bvmt.com.tn", "https://bvmt.com.tn"]:
        try:
            req = urllib.request.Request(url, headers=headers)
            html = urllib.request.urlopen(req, timeout=8).read().decode("utf-8", errors="ignore")
            for pat in [
                r"TUNINDEX\s*20[^0-9]{0,150}([0-9]{1,2}[\s\.,]?[0-9]{3}[\.,][0-9]{2})",
                r"id=\"cotation\"[^>]*>\s*([0-9\s\.,]+)<"
            ]:
                m = re.search(pat, html, re.IGNORECASE)
                if m:
                    raw = m.group(1).replace(" ", "").replace("\xa0", "").replace(",", ".")
                    if raw.count(".") > 1:
                        p = raw.split(".")
                        raw = "".join(p[:-1]) + "." + p[-1]
                    val = float(raw)
                    if 3000 < val < 30000:
                        mv = re.search(r"([+-]?[0-9]+[\.,][0-9]{2})\s*%", html[m.end():m.end()+250])
                        var = float(mv.group(1).replace(",", ".")) if mv else 0.0
                        return round(val, 2), round(var, 2)
        except Exception:
            continue
    return None, None


_OPTIQ_CACHE = {"ts": 0.0, "data": []}
_INDEX_CACHE = {"ts": 0.0, "data": {}}
_HTTP_SESSION = None


def _get_optiq_session():
    global _HTTP_SESSION
    if _HTTP_SESSION is None:
        import requests
        from requests.adapters import HTTPAdapter
        from urllib3.util.retry import Retry
        import urllib3
        urllib3.disable_warnings()
        sess = requests.Session()
        retry = Retry(total=2, backoff_factor=0.3, status_forcelist=[429, 500, 502, 503, 504])
        adapter = HTTPAdapter(max_retries=retry, pool_connections=4, pool_maxsize=8)
        sess.mount("https://", adapter)
        sess.mount("http://", adapter)
        _HTTP_SESSION = sess
    return _HTTP_SESSION


def _current_optiq_ttl() -> float:
    from datetime import datetime
    try:
        from zoneinfo import ZoneInfo
        now = datetime.now(ZoneInfo("Africa/Tunis"))
    except Exception:
        now = datetime.now()
    if now.weekday() < 5 and (8, 55) <= (now.hour, now.minute) <= (14, 25):
        return 25.0
    return 600.0


def fetch_bvmt_live_indices(force_refresh: bool = False) -> dict:
    import time
    now_ts = time.time()
    ttl = _current_optiq_ttl()
    if not force_refresh and _INDEX_CACHE["data"] and (now_ts - _INDEX_CACHE["ts"]) < ttl:
        return _INDEX_CACHE["data"]

    w3 = "www" + ".macsa.com.tn"
    hdrs = {"User-Agent": "Mozilla/5.0", "Accept": "application/json", "Referer": f"https://{w3}/"}
    sess = _get_optiq_session()
    out = {}

    for key, isin in [("tunindex", "TN0009050014"), ("tunindex20", "TN0009050287")]:
        try:
            r = sess.get(f"https://{w3}/sefApi/marketDelayApi/sbe/market/equity/{isin}", headers=hdrs, timeout=5, verify=False)
            r.raise_for_status()
            md = r.json().get("marketData", [])
            if md:
                row = md[0]
                last_v = float(row.get("last") or row.get("close") or 0.0)
                close_v = float(row.get("close") or 0.0)
                if close_v > 0 and last_v > 0:
                    var_pct = ((last_v - close_v) / close_v) * 100.0
                else:
                    var_pct = float(row.get("change") or 0.0) / 10.0
                if last_v > 0:
                    val_fmt = f"{last_v:,.2f}".replace(",", " ").replace(".", ",")
                    var_fmt = f"{var_pct:+.2f} %".replace(".", ",")
                    out[key] = val_fmt
                    out[f"{key}_var"] = var_fmt
        except Exception:
            pass

    if True:
        import bvmt_ws_official
        out.update(bvmt_ws_official.compute_live_tunindex())
    if out:
        _INDEX_CACHE["ts"] = now_ts
        _INDEX_CACHE["data"] = out
        return out
    return _INDEX_CACHE["data"]


def _fallback_snapshot_from_db() -> list:
    import sqlite3
    try:
        with sqlite3.connect("data/bvmt.db", timeout=10) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT p.ticker, p.close, p.volume, c.name
                FROM prices p
                LEFT JOIN companies c ON p.ticker = c.ticker
                WHERE p.date = (SELECT MAX(date) FROM prices)
                  AND p.ticker NOT IN ('PX1', 'PX20', 'UNIM')
                """
            ).fetchall()
        return [
            {
                "referentiel": {"ticker": r["ticker"], "stockName": r["name"] or r["ticker"]},
                "last": float(r["close"] or 0.0),
                "close": float(r["close"] or 0.0),
                "quantity": int(r["volume"] or 0),
                "caps": round(float(r["close"] or 0.0) * int(r["volume"] or 0), 3),
                "change": 0.0,
            }
            for r in rows
        ]
    except Exception:
        return []


def fetch_optiq_market_snapshot(force_refresh: bool = False) -> list:
    import time
    now_ts = time.time()
    ttl = _current_optiq_ttl()
    if not force_refresh and _OPTIQ_CACHE["data"] and (now_ts - _OPTIQ_CACHE["ts"]) < ttl:
        return _OPTIQ_CACHE["data"]

    w3 = "www" + ".macsa.com.tn"
    url = f"https://{w3}/sefApi/marketDelayApi/sbe/market/11,12,13,99"
    hdrs = {"User-Agent": "Mozilla/5.0", "Accept": "application/json", "Referer": f"https://{w3}/"}
    try:
        sess = _get_optiq_session()
        r = sess.get(url, headers=hdrs, timeout=7, verify=False)
        r.raise_for_status()
        data = r.json().get("marketData", [])
        if data:
            _OPTIQ_CACHE["ts"] = now_ts
            _OPTIQ_CACHE["data"] = data
            return data
    except Exception:
        pass

    if _OPTIQ_CACHE["data"]:
        return _OPTIQ_CACHE["data"]
    return _fallback_snapshot_from_db()


def fetch_bvmt_central_book() -> dict:
    try:
        import bvmt_ws_official
        ws_d = bvmt_ws_official.fetch_official_bvmt_ws()
        st = ws_d.get("stats") or {}
        if st and st.get("nbSocieteCote"):
            m = fetch_macro_indices()
            cap_md = round(float(str(st.get("capi") or 0).strip()) / 1_000_000.0, 2)
            tnd = float(st.get("capitaux") or 0)
            return {"ok": True, "capi_md": cap_md, "capitaux": round(tnd / 1_000_000.0, 2), "capitaux_tnd": int(round(tnd)), "quantite": int(round(float(st.get("quantite") or 0))), "transactions": int(st.get("transactions") or 0), "hausses": int(st.get("hausses") or 0), "baisses": int(st.get("baisses") or 0), "actives": f"{st.get('nbSocieteActives', 0)} / {st.get('nbSocieteCote', 75)}", **bvmt_ws_official.compute_live_tunindex(ws_d)}
    except Exception: pass
    return _fetch_bvmt_central_book_legacy()

def _fetch_bvmt_central_book_legacy() -> dict:
    res = {"ok": False, "capitaux": 0.0, "hausses": None, "baisses": None, "actives": None}
    try:
        items = fetch_optiq_market_snapshot()
        idx_data = fetch_bvmt_live_indices()
        if items:
            tot_tnd, act, h, b = 0.0, 0, 0, 0
            for it in items:
                qty = int(it.get("quantity") or 0)
                tot_tnd += float(it.get("caps") or 0.0)
                chg = float(it.get("change") or 0.0)
                if qty > 0:
                    act += 1
                    if chg > 0.0001:
                        h += 1
                    elif chg < -0.0001:
                        b += 1
            res = {
                "ok": True,
                "capitaux": round(tot_tnd / 1_000_000.0, 2),
                "hausses": h,
                "baisses": b,
                "actives": f"{act} / {len(items)}",
            }
            if act == 0:
                rows_live = fetch_equities_quotes().get("rows") or []
                if rows_live:
                    act = sum(1 for r in rows_live if float(r.get("volume") or 0) > 0)
                    h = sum(1 for r in rows_live if float(r.get("change_pct") or 0) > 0.0001)
                    b = sum(1 for r in rows_live if float(r.get("change_pct") or 0) < -0.0001)
                    tot_tnd = sum(float(r.get("close") or 0) * float(r.get("volume") or 0) for r in rows_live)
                    res.update({"capitaux": round(tot_tnd / 1_000_000.0, 2), "hausses": h, "baisses": b, "actives": f"{act} / {len(items)}"})
            res.update(idx_data)
            if not res.get("tunindex_var") or res.get("tunindex_var") == "+0,00 %":
                m_live = fetch_macro_indices()
                if m_live.get("ok") and m_live.get("tunindex"):
                    res["tunindex"] = m_live["tunindex"]
                    res["tunindex_var"] = m_live.get("tunindex_var") or res.get("tunindex_var", "")
    except Exception:
        pass
    return res


def sync_and_get_orderbook(ticker: str, force_refresh: bool = False, db_path: str = "data/bvmt.db") -> dict:
    from datetime import datetime, time as dtime
    from zoneinfo import ZoneInfo
    tk = str(ticker or "").strip().upper()
    now_tn = datetime.now(ZoneInfo("Africa/Tunis"))
    in_session = (now_tn.weekday() < 5) and (dtime(9, 0) <= now_tn.time() <= dtime(14, 10))
    c = sqlite3.connect(db_path)
    c.execute("CREATE TABLE IF NOT EXISTS orderbook_last_session (ticker TEXT PRIMARY KEY, session_date TEXT, captured_at TEXT, bid REAL, bid_qty INTEGER, bid_ord INTEGER, bids_qty INTEGER, ask REAL, ask_qty INTEGER, ask_ord INTEGER, asks_qty INTEGER, static_min REAL, static_max REAL)")
    c.commit()
    snap = fetch_optiq_market_snapshot(force_refresh=force_refresh) or []
    if in_session:
        for row in snap:
            rtk = str(row.get("ticker") or (row.get("referentiel") or {}).get("ticker") or "").strip().upper()
            if not rtk: continue
            b, bq, bo, bt = float(row.get("bid") or 0), int(row.get("bidQty") or 0), int(row.get("bidOrd") or 0), int(row.get("bidsQty") or 0)
            a, aq, ao, at = float(row.get("ask") or 0), int(row.get("askQty") or 0), int(row.get("askOrd") or 0), int(row.get("asksQty") or 0)
            smin, smax = float(row.get("staticMin") or 0), float(row.get("staticMax") or 0)
            if b > 0 or a > 0 or bq > 0 or aq > 0:
                c.execute("INSERT OR REPLACE INTO orderbook_last_session VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (rtk, now_tn.strftime("%Y-%m-%d"), now_tn.strftime("%H:%M:%S"), b, bq, bo, bt, a, aq, ao, at, smin, smax))
        c.commit()
    item = next((x for x in snap if str(x.get("ticker") or (x.get("referentiel") or {}).get("ticker") or "").strip().upper() == tk), None)
    if in_session and item and (float(item.get("bid") or 0) > 0 or float(item.get("ask") or 0) > 0 or int(item.get("bidQty") or 0) > 0 or int(item.get("askQty") or 0) > 0):
        c.close()
        return {"mode": "LIVE", "session_date": now_tn.strftime("%Y-%m-%d"), "captured_at": now_tn.strftime("%H:%M:%S"), "bid": float(item.get("bid") or 0), "bidQty": int(item.get("bidQty") or 0), "bidOrd": int(item.get("bidOrd") or 0), "bidsQty": int(item.get("bidsQty") or 0), "ask": float(item.get("ask") or 0), "askQty": int(item.get("askQty") or 0), "askOrd": int(item.get("askOrd") or 0), "asksQty": int(item.get("asksQty") or 0), "staticMin": float(item.get("staticMin") or 0), "staticMax": float(item.get("staticMax") or 0)}
    saved = c.execute("SELECT session_date, captured_at, bid, bid_qty, bid_ord, bids_qty, ask, ask_qty, ask_ord, asks_qty, static_min, static_max FROM orderbook_last_session WHERE ticker=?", (tk,)).fetchone()
    c.close()
    if saved:
        return {"mode": "LAST_SESSION", "session_date": saved[0], "captured_at": saved[1], "bid": float(saved[2] or 0), "bidQty": int(saved[3] or 0), "bidOrd": int(saved[4] or 0), "bidsQty": int(saved[5] or 0), "ask": float(saved[6] or 0), "askQty": int(saved[7] or 0), "askOrd": int(saved[8] or 0), "asksQty": int(saved[9] or 0), "staticMin": float(saved[10] or 0), "staticMax": float(saved[11] or 0)}
    return {"mode": "EMPTY", "staticMin": float((item or {}).get("staticMin") or 0), "staticMax": float((item or {}).get("staticMax") or 0)}

_BCT_CACHE = {"ts": 0.0}
def sync_bct_macro_live(db_path: str = "data/bvmt.db", ttl: int = 900) -> dict:
    import time, sqlite3
    now = time.time()
    defaults = {
        "TN_TMM": ("6,99 %", "Nov. 2026 • TM 7,00 %"),
        "BCT_RATE": ("7,00 %", "Taux Directeur BCT"),
        "TN_INFL": ("5,6 %", "Glissement annuel (IPC)"),
        "TN_PIB": ("+1,9 % | 87 j", "23 237 MDT devises"),
        "TN_BUDGET": ("78,2 Mrd TND", "Loi de Finances • Min. Fin."),
        "EUR_TND": ("3,3526 TND", "Cours réf. BCT"),
        "USD_TND": ("3,0816 TND", "Cours réf. BCT"),
        "TN_BMC": ("29 346 MDT", "Au 14/12/2026 • BCT"),
        "TN_REFIN": ("5 788 MDT", "Au 15/12/2026 • BCT"),
    }
    if (now - _BCT_CACHE["ts"]) >= ttl:
        _BCT_CACHE["ts"] = now
        try:
            html = _fetch_html("https://bct.gov.tn")
            txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
            m_tmm = re.search(r"Taux du march[eé] mon[eé]taire.*?(\d+[,\.]\d{2})\s*%", txt, re.I)
            m_td = re.search(r"Taux directeur.*?(\d+[,\.]\d{2})\s*%", txt, re.I)
            m_eur = re.search(r"EUR\s*/\s*TND\s*[:\-]?\s*(\d+[,\.]\d{3,4})", txt, re.I)
            m_usd = re.search(r"USD\s*/\s*TND\s*[:\-]?\s*(\d+[,\.]\d{3,4})", txt, re.I)
            m_res = re.search(r"Avoirs nets en devises.*?(\d[\d\s]{3,8})\s*MDT.*?(\d{2,3})\s*jours", txt, re.I)
            m_bmc = re.search(r"Billets et monnaies en circulation.*?(\d[\d\s]{3,8})\s*MDT", txt, re.I)
            m_ref = re.search(r"Volume global de refinancement.*?(\d[\d\s]{2,8})\s*MDT", txt, re.I)
            if m_tmm: defaults["TN_TMM"] = (m_tmm.group(1).replace(".", ",") + " %", "Synchro BCT Live")
            if m_td: defaults["BCT_RATE"] = (m_td.group(1).replace(".", ",") + " %", "Synchro BCT Live")
            if m_eur: defaults["EUR_TND"] = (m_eur.group(1).replace(".", ",") + " TND", "Cours réf. BCT")
            if m_usd: defaults["USD_TND"] = (m_usd.group(1).replace(".", ",") + " TND", "Cours réf. BCT")
            if m_res: defaults["TN_PIB"] = (f"+1,9 % | {m_res.group(2)} j", f"{m_res.group(1).strip()} MDT devises")
            if m_bmc: defaults["TN_BMC"] = (f"{m_bmc.group(1).strip()} MDT", "Synchro BCT Live")
            if m_ref: defaults["TN_REFIN"] = (f"{m_ref.group(1).strip()} MDT", "Synchro BCT Live")
        except Exception:
            pass
    try:
        cn = sqlite3.connect(db_path)
        cn.execute("CREATE TABLE IF NOT EXISTS macro_benchmarks (code TEXT PRIMARY KEY, valeur TEXT, note TEXT)")
        for k, (v, n) in defaults.items():
            cn.execute("INSERT OR REPLACE INTO macro_benchmarks(code, valeur, note) VALUES(?,?,?)", (k, v, n))
        cn.commit()
        cn.close()
    except Exception:
        pass
    return defaults