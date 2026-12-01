import time
from io import StringIO
import requests
import pandas as pd
from db import get_conn

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

def parse_mdt(val) -> float:
    if pd.isna(val):
        return 0.0
    s = str(val).replace("\xa0", "").replace(" ", "").replace(",", ".").strip()
    if s in ("-", "", "nan", "None", "ND"):
        return 0.0
    try:
        return float(s) * 1000.0
    except ValueError:
        return 0.0

def parse_per_share(val) -> float:
    if pd.isna(val):
        return 0.0
    s = str(val).replace("\xa0", "").replace(" ", "").strip()
    if s in ("-", "", "nan", "None", "ND"):
        return 0.0
    if "," in s or "." in s:
        try:
            return float(s.replace(",", "."))
        except ValueError:
            return 0.0
    try:
        return float(s) / 100.0
    except ValueError:
        return 0.0

def fetch_company_financials(ticker: str) -> list:
    host = "www." + "ilboursa" + ".com"
    url = "https://" + host + "/marches/societe/" + ticker
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        if r.status_code == 404:
            return list()
        r.raise_for_status()
        tables = pd.read_html(StringIO(r.text))
        
        target = pd.DataFrame()
        for t in tables:
            cols = [str(c).strip() for c in t.columns]
            if any(c.isdigit() and len(c) == 4 for c in cols):
                target = t.copy()
                target.columns = cols
                break
        if target.empty:
            return list()

        label_col = next(iter(target.columns))
        target = target.set_index(label_col)
        years = [c for c in target.columns if c.isdigit() and len(c) == 4]

        rev_row = next((idx for idx in target.index if "chiffre" in str(idx).lower() or "pnb" in str(idx).lower() or "revenu" in str(idx).lower()), None)
        rn_row = next((idx for idx in target.index if "résultat net" in str(idx).lower() or "resultat net" in str(idx).lower()), None)
        bnpa_row = next((idx for idx in target.index if "bnpa" in str(idx).lower() or "bpa" in str(idx).lower()), None)
        div_row = next((idx for idx in target.index if "dividende" in str(idx).lower()), None)

        records = list()
        for y in years:
            rev = parse_mdt(target.loc[rev_row, y]) if rev_row is not None else 0.0
            ni = parse_mdt(target.loc[rn_row, y]) if rn_row is not None else 0.0
            bnpa = parse_per_share(target.loc[bnpa_row, y]) if bnpa_row is not None else 0.0
            div = parse_per_share(target.loc[div_row, y]) if div_row is not None else 0.0

            if rev == 0.0 and ni == 0.0:
                continue

            shares = round(ni / bnpa) if (ni > 0 and bnpa > 0) else None

            records.append((
                ticker,
                int(y),
                rev if rev > 0 else None,
                ni if ni != 0 else None,
                None,
                None,
                None,
                None,
                div if div > 0 else 0.0,
                shares
            ))
        return records
    except Exception as e:
        print(f"[ERREUR] {ticker} : {e}")
        return list()

def update_all_fundamentals():
    conn = get_conn()
    try:
        rows = conn.execute("SELECT ticker FROM companies WHERE ticker NOT IN ('PX1', 'PX20') ORDER BY ticker").fetchall()
        tickers = [next(iter(r)) for r in rows]
        print("\n=======================================================")
        print(f"Extraction des donnees fondamentales pour {len(tickers)} societes BVMT...")
        print("=======================================================")

        total_rows = 0
        ok_companies = 0
        for t in tickers:
            recs = fetch_company_financials(t)
            if recs:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO financials
                    (ticker, year, revenue, net_income, total_assets, equity, total_debt, operating_cf, dividend_per_share, shares)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    recs
                )
                ok_companies += 1
                total_rows += len(recs)
                print(f"[OK] {t:<8} | {len(recs)} exercices injects")
            time.sleep(0.4)
        conn.commit()
        print("\n=======================================================")
        print(f"[BILAN FONDAMENTAL] {ok_companies} societes ({total_rows} exercices) injectes dans bvmt.db !")
        print("=======================================================")
    finally:
        conn.close()

if __name__ == "__main__":
    update_all_fundamentals()

