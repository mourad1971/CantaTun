import os, sqlite3
from pathlib import Path

_BASE_DATA = Path(__file__).resolve().parents[1] / "data"

EXCHANGE_SPECS = {
    "BVMT":    {"currency": "TND", "decimals": 3, "trading_days": 252, "up_pct": 6.09,  "down_pct": -6.09,  "settlement": "T+2", "div_tax": 10.0, "min_px": 0.05, "max_px": 2000.0},
    "TADAWUL": {"currency": "SAR", "decimals": 2, "trading_days": 250, "up_pct": 10.00, "down_pct": -10.00, "settlement": "T+2", "div_tax": 5.0,  "min_px": 1.00, "max_px": 5000.0},
    "ADX":     {"currency": "AED", "decimals": 2, "trading_days": 252, "up_pct": 15.00, "down_pct": -10.00, "settlement": "T+2", "div_tax": 0.0,  "min_px": 0.05, "max_px": 5000.0},
    "DFM":     {"currency": "AED", "decimals": 2, "trading_days": 252, "up_pct": 15.00, "down_pct": -10.00, "settlement": "T+2", "div_tax": 0.0,  "min_px": 0.05, "max_px": 5000.0},
    "CSE":     {"currency": "MAD", "decimals": 2, "trading_days": 250, "up_pct": 10.00, "down_pct": -10.00, "settlement": "T+2", "div_tax": 15.0, "min_px": 5.00, "max_px": 20000.0},
    "EGX":     {"currency": "EGP", "decimals": 2, "trading_days": 248, "up_pct": 20.00, "down_pct": -20.00, "settlement": "T+2", "div_tax": 10.0, "min_px": 0.05, "max_px": 10000.0},
    "ASE":     {"currency": "JOD", "decimals": 3, "trading_days": 248, "up_pct": 7.50,  "down_pct": -7.50,  "settlement": "T+2", "div_tax": 0.0,  "min_px": 0.05, "max_px": 500.0},
    "QSE":     {"currency": "QAR", "decimals": 2, "trading_days": 250, "up_pct": 10.00, "down_pct": -10.00, "settlement": "T+2", "div_tax": 0.0,  "min_px": 0.10, "max_px": 2000.0},
    "KWX":     {"currency": "KWD", "decimals": 3, "trading_days": 248, "up_pct": 10.00, "down_pct": -10.00, "settlement": "T+2", "div_tax": 0.0,  "min_px": 1.00, "max_px": 10000.0},
    "JSE":     {"currency": "ZAR", "decimals": 2, "trading_days": 250, "up_pct": 25.00, "down_pct": -25.00, "settlement": "T+3", "div_tax": 20.0, "min_px": 1.00, "max_px": 500000.0},
    "BRVM":    {"currency": "XOF", "decimals": 2, "trading_days": 250, "up_pct": 7.50,  "down_pct": -7.50,  "settlement": "T+3", "div_tax": 10.0, "min_px": 50.0, "max_px": 500000.0},
}

def seed_all_exchange_rules():
    for ex, sp in EXCHANGE_SPECS.items():
        db_path = _BASE_DATA / ex.lower() / f"{ex.lower()}.db"
        if not db_path.exists():
            continue
        with sqlite3.connect(db_path) as c:
            c.execute("""CREATE TABLE IF NOT EXISTS exchange_formulas_rules (
                exchange TEXT PRIMARY KEY, currency TEXT NOT NULL, decimals INTEGER NOT NULL,
                trading_days_year INTEGER NOT NULL, daily_up_pct REAL NOT NULL, daily_down_pct REAL NOT NULL,
                settlement_cycle TEXT NOT NULL, div_tax_pct REAL NOT NULL, min_px REAL NOT NULL, max_px REAL NOT NULL
            )""")
            c.execute("""INSERT OR REPLACE INTO exchange_formulas_rules VALUES (?,?,?,?,?,?,?,?,?,?)""",
                      (ex, sp["currency"], sp["decimals"], sp["trading_days"], sp["up_pct"], sp["down_pct"], sp["settlement"], sp["div_tax"], sp["min_px"], sp["max_px"]))
            c.commit()

def get_exchange_rules(ex: str) -> dict:
    ex = (ex or "BVMT").strip().upper()
    db_path = _BASE_DATA / ex.lower() / f"{ex.lower()}.db"
    if db_path.exists():
        try:
            with sqlite3.connect(db_path) as c:
                r = c.execute("SELECT currency, decimals, trading_days_year, daily_up_pct, daily_down_pct, settlement_cycle, div_tax_pct, min_px, max_px FROM exchange_formulas_rules WHERE exchange=?", (ex,)).fetchone()
                if r:
                    return {"currency": r[0], "decimals": r[1], "trading_days": r[2], "up_pct": r[3], "down_pct": r[4], "settlement": r[5], "div_tax": r[6], "min_px": r[7], "max_px": r[8]}
        except Exception:
            pass
    return EXCHANGE_SPECS.get(ex, EXCHANGE_SPECS["BVMT"])

def validate_quote_anomaly(ex: str, px: float, chg_pct: float, ref_px: float = 0.0, prev_px: float = 0.0) -> bool:
    sp = get_exchange_rules(ex)
    if px <= 0 or px < sp["min_px"] or px > sp["max_px"]:
        return False
    # Priorité 1 : variation strictement journalière (1 seule séance J vs J-1, aucun cumul multi-jours)
    if prev_px > 0:
        daily_chg = ((px - prev_px) / prev_px) * 100.0
        if abs(chg_pct - daily_chg) > 0.15:
            return False
    else:
        daily_chg = chg_pct
    # Priorité 2 : contrôle d'anomalie de seuil journalier réglementaire de la salle
    if daily_chg > sp["up_pct"] + 0.05 or daily_chg < sp["down_pct"] - 0.05:
        return False
    if ref_px > 0 and abs((px - ref_px) / ref_px) > 0.35:
        return False
    return True
