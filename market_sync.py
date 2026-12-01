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


def fetch_bvmt_central_book(db_path="data/bvmt.db"):
    """Calcule les indicateurs exacts du carnet central BVMT filtres sur les 75 valeurs officielles."""
    import urllib.request, re, html as _html
    res = {"ok": False, "tunindex": None, "tunindex_var": None, "capitaux": 0.0, "hausses": 0, "baisses": 0, "actives": "0 / 75"}
    try:
        macro = fetch_macro_indices()
        if macro and macro.get("ok"):
            res["ok"] = True
            res["tunindex"] = macro.get("tunindex")
            res["tunindex_var"] = macro.get("tunindex_var")
    except Exception:
        pass

    name_to_tk = {}
    try:
        import bvmt_eod_updater as _beu
        for tk, (nm, _sec) in _beu.SYMBOLS.items():
            name_to_tk[nm.upper().strip()] = tk
            name_to_tk[tk.upper().strip()] = tk
    except Exception:
        pass

    def _to_f(val):
        s = re.sub(r"[^0-9,.-]", "", _html.unescape(str(val))).replace(",", ".")
        try:
            return float(s) if s and s not in ("-", ".") else None
        except Exception:
            return None

    try:
        domaine = "https://www." + "ilboursa" + ".com"
        url = domaine + "/marches/aaz"
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0"}
        raw = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=12).read().decode("utf-8", errors="ignore")
        seen_tk = set()
        h, b, act, tot_dt = 0, 0, 0, 0.0
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", raw, re.S | re.I):
            tds = [re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", c))).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S | re.I)]
            if len(tds) >= 8:
                nom = tds.pop(0).upper().strip()
                tk = name_to_tk.get(nom)
                if not tk:
                    for k_nm, v_tk in name_to_tk.items():
                        if len(k_nm) >= 4 and (k_nm == nom or nom.startswith(k_nm + " ")):
                            tk = v_tk
                            break
                if not tk or tk in seen_tk:
                    continue
                seen_tk.add(tk)
                _op = tds.pop(0)
                _hi = tds.pop(0)
                _lo = tds.pop(0)
                vol_titres = _to_f(tds.pop(0)) or 0.0
                vol_dt = _to_f(tds.pop(0)) or 0.0
                _cl = _to_f(tds.pop(0)) or 0.0
                var_p = _to_f(tds.pop(0))
                if _cl > 0:
                    if vol_titres > 0 or vol_dt > 0:
                        act += 1
                        tot_dt += vol_dt
                    if var_p is not None:
                        if var_p > 0.001:
                            h += 1
                        elif var_p < -0.001:
                            b += 1
        if act > 0:
            res["capitaux"] = round(tot_dt / 1_000, 2)
            res["hausses"] = h
            res["baisses"] = b
            res["actives"] = f"{act} / 75"
            res["ok"] = True
    except Exception:
        pass
    
    return res

