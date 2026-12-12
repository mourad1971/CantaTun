import re, sqlite3, requests
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup

BASE = "https://www." + "ilboursa" + ".com"
CATS = [
    ("CEA", "Actions (CEA >= 80%)", 1),
    ("MIXTE DYNAMIQUE", "Mixte Dynamique", 0),
    ("MIXTE EQUILIBR\u00c9", "Mixte \u00c9quilibr\u00e9", 0),
    ("MIXTE PRUDENT", "Mixte Prudent", 0),
    ("TAUX", "Obligataire / Mon\u00e9taire", 0),
]

def _num(txt):
    if not txt: return None
    m = re.search(r"[-+]?\d[\d\s]*[.,]?\d*", str(txt).replace("\xa0", " "))
    return float(m.group(0).replace(" ", "").replace(",", ".")) if m else None

def _fetch_vl(href):
    try:
        r = requests.get(BASE + href, headers={"User-Agent": "Mozilla/5.0"}, timeout=12)
        m = re.search(r"VALEUR\s+LIQUIDATIVE\s*[:\|]?\s*([\d\s.,]+)\s*TND", r.text, re.I)
        if not m:
            txt = " ".join(BeautifulSoup(r.text, "html.parser").stripped_strings)
            m = re.search(r"VALEUR\s+LIQUIDATIVE\s*([\d\s.,]+)\s*TND", txt, re.I)
        return _num(m.group(1)) if m else None
    except Exception:
        return None
def sync_all_opcvm(db_path="data/bvmt.db"):
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0"})
    soup0 = BeautifulSoup(s.get(BASE + "/opcvm", timeout=15).text, "html.parser")
    tok = soup0.find("input", {"name": "__RequestVerificationToken"})["value"]
    today, rows = datetime.now().strftime("%Y-%m-%d"), []
    for raw_cat, cmf_label, is_cea in CATS:
        soup = BeautifulSoup(s.post(BASE + "/opcvm", data={"dlGestion2": raw_cat, "__RequestVerificationToken": tok}, timeout=15).text, "html.parser")
        for tr in soup.select("table tr")[1:]:
            tds = tr.find_all("td")
            if len(tds) < 5: continue
            a = tds[0].find("a", href=True)
            href = a["href"] if a else ""
            isin = href.split("_")[-1].strip().upper() if "_" in href else re.sub(r"[^A-Z0-9]", "", tds[0].text.upper())[:15]
            rows.append({"code": isin, "isin": isin, "name": tds[0].get_text(strip=True), "manager": tds[1].get_text(strip=True), "risk": tds[2].get_text(strip=True), "perf_1y": _num(tds[3].get_text()), "perf_3y": _num(tds[4].get_text()), "cmf_category": cmf_label, "cea_eligible": is_cea, "href": href})
    with ThreadPoolExecutor(max_workers=8) as ex:
        vls = list(ex.map(lambda r: _fetch_vl(r["href"]), rows))
    con = sqlite3.connect(db_path)
    cols = {c[1] for c in con.execute("PRAGMA table_info(opcvm)").fetchall()}
    for col, ddl in [("isin", "TEXT"), ("vl", "REAL"), ("cmf_category", "TEXT"), ("cea_eligible", "INTEGER DEFAULT 0")]:
        if col not in cols: con.execute(f"ALTER TABLE opcvm ADD COLUMN {col} {ddl}")
    con.execute("DELETE FROM opcvm WHERE date = ?", (today,))
    for r, vl in zip(rows, vls):
        con.execute("INSERT INTO opcvm(code, isin, name, manager, date, risk, perf_1y, perf_3y, vl, cmf_category, cea_eligible) VALUES (?,?,?,?,?,?,?,?,?,?,?)", (r["code"], r["isin"], r["name"], r["manager"], today, r["risk"], r["perf_1y"], r["perf_3y"], vl, r["cmf_category"], r["cea_eligible"]))
    con.commit(); con.close()
    return len(rows)

if __name__ == "__main__":
    print("Fonds OPCVM synchronises:", sync_all_opcvm())

def sync_opcvm_history_60d(db_path="data/bvmt.db", only_code=None, length=60):
    from datetime import date, timedelta
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0", "Referer": BASE + "/opcvm", "Content-Type": "application/json;charset=UTF-8"})
    con = sqlite3.connect(db_path)
    q = "SELECT DISTINCT code, name, manager, risk, isin, perf_1y, perf_3y, cmf_category, cea_eligible FROM opcvm WHERE code LIKE 'TN%'"
    funds = con.execute(q + (" AND code=?" if only_code else ""), (only_code,) if only_code else ()).fetchall()
    ins_rows = []
    for code, name, mgr, risk, isin, p1y, p3y, cat, cea in funds:
        try:
            r = s.get(BASE + "/api/charting/GetTicksEOD", params={"symbol": code, "length": length, "period": 0}, timeout=10).json()
            for pt in r.get("QuoteTab") or []:
                dt_s = (date(1970, 1, 1) + timedelta(days=int(pt["d"]))).isoformat()
                vl_v = float(pt["c"])
                if vl_v > 0:
                    ins_rows.append((code, name, mgr, risk, dt_s, isin or code, vl_v, p1y, p3y, cat, cea))
        except Exception:
            continue
    if ins_rows:
        con.executemany("INSERT OR REPLACE INTO opcvm (code, name, manager, risk, date, isin, vl, perf_1y, perf_3y, cmf_category, cea_eligible) VALUES (?,?,?,?,?,?,?,?,?,?,?)", ins_rows)
        con.commit()
    con.close()
    return len(ins_rows)
