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

def fetch_equities_quotes(known_tickers: list, db_path: str) -> dict:
    """Connecteur 2 : Cotations individuelles des actions cotées."""
    lookup = _build_ticker_lookup(known_tickers, db_path)
    today_str = datetime.now().strftime("%Y-%m-%d")
    found = {}

    for url in ["https://ilboursa.commarches/aaz", "https://ilboursa.com"]:
        try:
            html = _fetch_html(url)
            parser = _TableParser()
            parser.feed(html)

            for r in parser.rows:
                # Parcours glissant sur la ligne pour gérer les tableaux simples ou doubles
                i = 0
                while i < len(r):
                    cell = r[i].upper().strip()
                    c_clean = re.sub(r"[^A-Z0-9]", "", cell)
                    tk = lookup.get(cell) or lookup.get(c_clean)
                    if tk:
                        nums = []
                        for nxt in r[i+1:i+8]:
                            nxt_up = nxt.upper().strip()
                            if nxt_up in lookup or re.sub(r"[^A-Z0-9]", "", nxt_up) in lookup:
                                break
                            v_num = nxt.replace(" ", "").replace("\xa0", "").replace(",", ".")
                            if re.match(r"^\d+(\.\d+)?$", v_num):
                                nums.append(float(v_num))
                        if len(nums) >= 4:
                            open_p, high_p, low_p, close_p = nums, nums, nums, nums
                            vol_p = int(nums[-1]) if len(nums) >= 5 else 0
                            if close_p > 0:
                                found[tk] = (tk, today_str, open_p, high_p, low_p, close_p, vol_p)
                        elif len(nums) >= 1 and tk not in found:
                            close_p = nums
                            if close_p > 0:
                                found[tk] = (tk, today_str, close_p, close_p, close_p, close_p, 0)
                    i += 1
        except Exception:
            continue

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

