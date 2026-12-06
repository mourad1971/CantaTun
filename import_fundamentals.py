import csv
import sqlite3
from datetime import date

DB_PATH = "data/bvmt.db"
CSV_PATH = "data/fondamentaux_bvmt.csv"

def parse_float(val):
    if val is None:
        return None
    s = str(val).strip().replace(",", ".")
    if s == "" or s.upper() in ("NA", "N/A", "NONE", "NULL", "-"):
        return None
    return float(s)

def main():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fundamentals (
            ticker TEXT PRIMARY KEY,
            dividend_tnd REAL,
            roe_pct REAL,
            per REAL,
            updated_at TEXT
        )
    """)
    count = 0
    with open(CSV_PATH, mode="r", encoding="utf-8-sig") as f:
        sample = f.read(1024)
        f.seek(0)
        delim = ";" if ";" in sample else ","
        reader = csv.DictReader(f, delimiter=delim)
        for row in reader:
            tk = (row.get("ticker") or "").strip().upper()
            if not tk:
                continue
            div_v = parse_float(row.get("dividend_tnd"))
            roe_v = parse_float(row.get("roe_pct"))
            per_v = parse_float(row.get("per"))
            upd_v = (row.get("updated_at") or str(date.today())).strip()
            conn.execute(
                "INSERT OR REPLACE INTO fundamentals VALUES (?, ?, ?, ?, ?)",
                (tk, div_v, roe_v, per_v, upd_v),
            )
            count += 1
    conn.commit()
    conn.close()
    print(f"OK : {count} sociétés importées depuis {CSV_PATH} vers {DB_PATH}")

if __name__ == "__main__":
    main()