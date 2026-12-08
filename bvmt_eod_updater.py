import bvmt_guardrails as _bg
import os
import time
from io import StringIO
import requests
import pandas as pd
from datetime import datetime
from apscheduler.schedulers.blocking import BlockingScheduler
from db import get_conn

DATA_DIR = os.path.join("data", "eod")
os.makedirs(DATA_DIR, exist_ok=True)

SYMBOLS = {
    "PX1": ("TUNINDEX", "Indice"), "PX20": ("TUNINDEX20", "Indice"),
    "AB": ("AMEN BANK", "Banques"), "ATB": ("ARAB TUNISIAN BANK", "Banques"),
    "BH": ("BH BANK", "Banques"), "BIAT": ("BIAT", "Banques"),
    "BNA": ("BNA", "Banques"), "BT": ("BANQUE DE TUNISIE", "Banques"),
    "BTE": ("BTE (ADP)", "Banques"), "STB": ("STB", "Banques"),
    "TJARI": ("ATTIJARI BANK", "Banques"), "UBCI": ("UBCI", "Banques"),
    "UIB": ("UIB", "Banques"), "WIFAK": ("WIFAK INT BANK", "Banques"),
    "AST": ("ASTREE", "Assurances"), "BHASS": ("BH ASSURANCE", "Assurances"),
    "BNAAS": ("BNA ASSURANCES", "Assurances"), "MAG": ("MAGHREBIA", "Assurances"),
    "MVI": ("MAGHREBIA VIE", "Assurances"), "STAR": ("STAR", "Assurances"),
    "TRE": ("TUNIS RE", "Assurances"), "ATL": ("ATL", "Leasing"),
    "BL": ("BEST LEASE", "Leasing"), "CIL": ("CIL", "Leasing"),
    "HL": ("HANNIBAL LEASE", "Leasing"), "ML": ("MODERN LEASING", "Leasing"),
    "TLS": ("TUNISIE LEASING & FACTORING", "Leasing"),
    "SPDIT": ("SPDIT - SICAF", "Investissement"), "PLTU": ("PLACEMENT TUNISIE", "Investissement"),
    "TINV": ("TUNINVEST - SICAR", "Investissement"), "DH": ("DELICE HOLDING", "Agroalimentaire"),
    "LNDOR": ("LAND OR", "Agroalimentaire"), "SFBT": ("SFBT", "Agroalimentaire"),
    "SOPAT": ("SOPAT", "Agroalimentaire"), "AL": ("AIR LIQUIDE", "Chimie"),
    "ALKIM": ("ALKIMIA", "Chimie"), "ICF": ("ICF", "Chimie"),
    "CC": ("CARTHAGE CEMENT", "Batiment"), "MPBS": ("MPBS", "Batiment"),
    "SCB": ("CIMENTS BIZERTE", "Batiment"), "SIMPA": ("SIMPAR", "Immobilier"),
    "SITS": ("SITS", "Immobilier"), "SOMOC": ("SOMOCER", "Batiment"),
    "SOTEM": ("SOTEMAIL", "Batiment"), "AMS": ("AMS", "Industrie"),
    "ASSAD": ("ASSAD", "Industrie"), "ECYCL": ("EURO-CYCLES", "Industrie"),
    "GIF": ("GIF-FILTER", "Industrie"), "NBL": ("NEW BODY LINE", "Textile"),
    "OTH": ("ONE TECH HOLDING", "Industrie"), "SAH": ("SAH LILAS", "Consommation"),
    "SAM": ("SAM", "Industrie"), "SIAME": ("SIAME", "Industrie"),
    "SMART": ("SMART TUNISIE", "Distribution"), "SOTUV": ("SOTUVER", "Industrie"),
    "STPAP": ("SOTIPAPIER", "Industrie"), "TPR": ("TPR", "Industrie"),
    "ARTES": ("ARTES", "Distribution"), "CELL": ("CELLCOM", "Distribution"),
    "CITY": ("CITY CARS", "Distribution"), "NAKL": ("ENNAKL AUTOMOBILES", "Distribution"),
    "MNP": ("MONOPRIX", "Distribution"), "PGH": ("POULINA GROUP", "Holding"),
    "STA": ("STA", "Distribution"), "UADH": ("UADH", "Holding"),
    "STEQ": ("STEQ", "Distribution"), "AETEC": ("AETECH", "Technologies"),
    "SOTET": ("SOTETEL", "Technologies"), "TLNET": ("TELNET", "Technologies"),
    "SMD": ("SMD", "Sante"), "UMED": ("UNIMED", "Sante"),
    "TAIR": ("TUNISAIR", "Transport")
}

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

def clean_num(val) -> float:
    if pd.isna(val):
        return 0.0
    s = str(val).replace("\xa0", "").replace(" ", "").replace("%", "").replace(",", ".").strip()
    if s in ("-", "", "nan", "None", "ND"):
        return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0

def fetch_stock_history(ticker: str, name: str) -> pd.DataFrame:
    url = "https://" + "www." + "ilboursa" + ".com/marches/historiques/" + ticker
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        if r.status_code == 404:
            return pd.DataFrame()
        r.raise_for_status()
        tables = pd.read_html(StringIO(r.text), decimal=",", thousands=" ")
        target = pd.DataFrame()
        for t in tables:
            cols = [str(c).strip().lower() for c in t.columns]
            if any("date" in c for c in cols) and len(t) > 2:
                target = t.copy()
                target.columns = cols
                break
        if target.empty:
            return pd.DataFrame()
        df = pd.DataFrame()
        df["ticker"] = [ticker] * len(target)
        df["date"] = pd.to_datetime(target["date"], dayfirst=True, errors="coerce").dt.strftime("%Y-%m-%d")
        df["open"] = target["ouverture"].apply(clean_num)
        df["high"] = target["plus haut"].apply(clean_num)
        df["low"] = target["plus bas"].apply(clean_num)
        df["close"] = target["clôture"].apply(clean_num)
        vol_col = "volume titres" if "volume titres" in target.columns else target.columns[-2]
        df["volume"] = target[vol_col].apply(clean_num)
        df = df.dropna(subset=["date"])
        return df[df["close"] > 0]
    except Exception:
        return pd.DataFrame()

from opcvm_sync import sync_all_opcvm

def sync_all_opcvm() -> pd.DataFrame:
    url = "https://" + "www." + "ilboursa" + ".com/opcvm"
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        r.raise_for_status()
        tables = pd.read_html(StringIO(r.text), decimal=",", thousands=" ")
        if not tables:
            return pd.DataFrame()
        df = next(iter(tables))
        today = datetime.now().strftime("%Y-%m-%d")
        rows = []
        for _, row in df.iterrows():
            fname = str(row.get("Nom", "")).strip()
            if not fname or fname.lower() == "nan":
                continue
            code = "".join(ch for ch in fname.upper() if ch.isalnum())[:15]
            rows.append({
                "code": code,
                "name": fname,
                "manager": str(row.get("Gestionnaire", "Tunisie")).strip(),
                "risk": str(row.get("Risque", "-")).strip(),
                "date": today,
                "perf_1y": clean_num(row.get("Perf. 1 an", 0)),
                "perf_3y": clean_num(row.get("Perf. 3 ans", 0))
            })
        return pd.DataFrame(rows)
    except Exception as e:
        print(f"[ERREUR OPCVM] {e}")
        return pd.DataFrame()

def save_all_to_sqlite(prices_df: pd.DataFrame, opcvm_df: pd.DataFrame):
    conn = get_conn()
    try:
        comp_rows = [(t, nm, sec) for t, (nm, sec) in SYMBOLS.items()]
        conn.executemany("INSERT OR REPLACE INTO companies (ticker, name, sector) VALUES (?, ?, ?)", comp_rows)
        if not prices_df.empty:
            p_rows = list(prices_df[["ticker", "date", "open", "high", "low", "close", "volume"]].itertuples(index=False, name=None))
            p_rows = _bg.filter_price_tuples(conn, p_rows, source="EOD_UPDATER")
        conn.executemany("INSERT OR REPLACE INTO prices (ticker, date, open, high, low, close, volume) VALUES (?, ?, ?, ?, ?, ?, ?)", p_rows)
        if not opcvm_df.empty:
            o_rows = list(opcvm_df[["code", "name", "manager", "risk", "date", "perf_1y", "perf_3y"]].itertuples(index=False, name=None))
            conn.executemany("INSERT OR REPLACE INTO opcvm (code, name, manager, risk, date, perf_1y, perf_3y) VALUES (?, ?, ?, ?, ?, ?, ?)", o_rows)
        conn.commit()
    finally:
        conn.close()

def run_daily_eod_pipeline():
    print("\n=======================================================")
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Mise a jour COMPLETE BVMT + OPCVM")
    print("=======================================================")
    all_p = []
    ok = 0
    for ticker, (name, sector) in SYMBOLS.items():
        df = fetch_stock_history(ticker, name)
        if not df.empty:
            all_p.append(df)
            ok += 1
            print(f"[OK] {name:<25} ({ticker:<6}) | {len(df)} seances")
        time.sleep(0.4)
    master_p = pd.concat(all_p, ignore_index=True) if all_p else pd.DataFrame()
    print("\n--- Recuperation des OPCVM ---")
    opcvm_df = sync_all_opcvm()
    print(f"[OK] OPCVM recuperes : {len(opcvm_df)} fonds")
    save_all_to_sqlite(master_p, opcvm_df)
    if not master_p.empty:
        master_p.to_csv(os.path.join("data", "latest_bvmt_market.csv"), index=False)
    if not opcvm_df.empty:
        opcvm_df.to_csv(os.path.join("data", "latest_opcvm.csv"), index=False)
    print("\n=======================================================")
    print(f"[BILAN] {ok} valeurs BVMT ({len(master_p)} lignes) + {len(opcvm_df)} OPCVM injectes dans bvmt.db")
    print("=======================================================")

if __name__ == "__main__":
    run_daily_eod_pipeline()
    scheduler = BlockingScheduler(timezone="Africa/Tunis")
    scheduler.add_job(run_daily_eod_pipeline, trigger='cron', day_of_week='mon-fri', hour=14, minute=45)
    print("\nPlanificateur actif : mise a jour auto a 14h45. (Ctrl + C pour arreter)")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        print("\nArret.")


def fetch_opcvm_data():
    res = sync_all_opcvm()
    if isinstance(res, pd.DataFrame):
        return res
    try:
        conn = get_conn()
        df = pd.read_sql_query("SELECT * FROM opcvm", conn)
        conn.close()
        return df
    except Exception:
        return pd.DataFrame()
