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

def _is_valid_bvmt_quote(cur, ticker, date_str, cl, vol):
    if cl is None or cl <= 0:
        return False
    row = cur.execute(
        "SELECT close FROM prices WHERE UPPER(ticker) = ? AND date < ? ORDER BY date DESC LIMIT 1",
        (ticker.upper(), date_str),
    ).fetchone()
    if row and row[0] and row[0] > 0:
        prev_cl = float(row[0])
        if abs(cl - prev_cl) / prev_cl > 0.15:
            return False
        if (vol is None or vol == 0) and abs(cl - prev_cl) > 1e-6:
            return False
    return True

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

def fetch_equities_quotes(known_tickers: list = None, db_path: str = "data/bvmt.db") -> dict:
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
                nom = nom_raw.upper().strip()
                tk = name_to_ticker.get(nom)
                if not tk:
                    for k_nm, v_tk in name_to_ticker.items():
                        if len(k_nm) >= 4 and (k_nm == nom or nom.startswith(k_nm + " ")):
                            tk = v_tk
                            break
                if tk:
                    op, hi, lo, vol, cl, var_p = _to_f(op_s), _to_f(hi_s), _to_f(lo_s), _to_f(vol_s) or 0.0, _to_f(cl_s), _to_f(var_s)
                    if cl and cl > 0:
                        prev_c = round(cl / (1.0 + var_p / 100.0), 3) if (var_p is not None and var_p != -100) else cl
                        found[tk] = {
                            "ticker": tk, "date": today_str,
                            "open": op or cl, "high": hi or cl, "low": lo or cl,
                            "close": cl, "prev_close": prev_c, "volume": vol,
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
            tk, dt, op, hi, lo, cl, vol = row
            if not _is_valid_bvmt_quote(cur, tk, dt, cl, vol):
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


def fetch_optiq_market_snapshot() -> list:
    import socket, requests, urllib3
    urllib3.disable_warnings()
    w3 = "w" * 3 + ".macsa.com.tn"
    _orig_getaddrinfo = socket.getaddrinfo
    def _patched_dns(host, port, *args, **kwargs):
        if host == "macsa.com.tn":
            host = w3
        return _orig_getaddrinfo(host, port, *args, **kwargs)
    socket.getaddrinfo = _patched_dns
    try:
        url = f"https://{w3}/sefApi/marketDelayApi/sbe/market/11,12,13,99"
        hdrs = {"User-Agent": "Mozilla/5.0", "Accept": "application/json", "Referer": f"https://{w3}/"}
        r = requests.get(url, headers=hdrs, timeout=10, verify=False)
        r.raise_for_status()
        return r.json().get("marketData", [])
    finally:
        socket.getaddrinfo = _orig_getaddrinfo

def fetch_bvmt_central_book() -> dict:
    res = {"ok": False, "capitaux": 0.0, "hausses": None, "baisses": None, "actives": None}
    try:
        items = fetch_optiq_market_snapshot()
        if items:
            tot_tnd, act, h, b = 0.0, 0, 0, 0
            for it in items:
                qty = int(it.get("quantity") or 0)
                tot_tnd += float(it.get("caps") or 0.0)
                chg = float(it.get("change") or 0.0)
                if qty > 0:
                    act += 1
                    if chg > 0.0001: h += 1
                    elif chg < -0.0001: b += 1
            res = {"ok": True, "capitaux": round(tot_tnd / 1_000_000.0, 2), "hausses": h, "baisses": b, "actives": f"{act} / {len(items)}"}
    except Exception:
        pass
    return res


def fetch_optiq_indices() -> dict:
    import socket, requests, urllib3
    urllib3.disable_warnings()
    w3 = "w" * 3 + ".macsa.com.tn"
    _orig = socket.getaddrinfo
    def _dns(host, port, *a, **kw):
        return _orig(w3 if host == "macsa.com.tn" else host, port, *a, **kw)
    socket.getaddrinfo = _dns
    out = {}
    try:
        hdrs = {"User-Agent": "Mozilla/5.0", "Accept": "application/json", "Referer": f"https://{w3}/"}
        for name, isin in [("TUNINDEX", "TN0009050014"), ("TUNINDEX20", "TN0009050287")]:
            r = requests.get(f"https://{w3}/sefApi/marketDelayApi/sbe/index/{isin}", headers=hdrs, timeout=8, verify=False)
            if r.status_code == 200:
                d = r.json()
                md = d.get("marketData") or d.get("indexData") or (d[0] if isinstance(d, list) and d else d)
                if isinstance(md, list) and md:
                    md = md[0]
                if isinstance(md, dict):
                    val = float(md.get("last") or md.get("value") or md.get("close") or 0.0)
                    chg = float(md.get("change") or md.get("variation") or 0.0)
                    if val > 0:
                        out[name] = {"val": round(val, 2), "chg": round(chg, 2)}
    except Exception:
        pass
    finally:
        socket.getaddrinfo = _orig
    return out


def sync_optiq_to_sqlite(db_path: str = None) -> int:
    """Synchronise instantanement les cours & volumes Optiq du jour dans data/bvmt.db."""
    import os, sqlite3
    from datetime import datetime
    if db_path is None:
        db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")
    if not os.path.exists(db_path):
        return 0
    items = fetch_optiq_market_snapshot()
    if not items:
        return 0
    today_str = datetime.now().strftime("%Y-%m-%d")
    conn = sqlite3.connect(db_path, timeout=5)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    updated = 0
    for it in items:
        ref = it.get("referentiel") or {}
        tk = (ref.get("ticker") or "").strip()
        last = float(it.get("last") or it.get("close") or 0.0)
        if not tk or last <= 0:
            continue
        op = float(it.get("open") or last)
        hi = float(it.get("high") or max(op, last))
        lo = float(it.get("low") or min(op, last))
        qty = int(it.get("quantity") or 0)
        if not _is_valid_bvmt_quote(conn.cursor(), tk, today_str, last, qty):
            continue
        conn.execute(
            "INSERT OR REPLACE INTO prices (ticker, date, open, high, low, close, volume) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (tk, today_str, op, hi, lo, last, qty),
        )
        updated += 1
    conn.commit()
    conn.close()
    return updated
