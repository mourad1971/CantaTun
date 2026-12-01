"""Screening : univers de valeurs (ratios + indicateurs de cours) et filtres."""
import numpy as np
import pandas as pd
import analytics as an

# (colonne, sens, valeur par défaut, libellé)
CRITERIA = [
    ("PER", "max", 15.0, "PER ≤"),
    ("PBR", "max", 1.5, "PBR ≤"),
    ("Rendement div. %", "min", 4.0, "Rendement div. % ≥"),
    ("ROE %", "min", 12.0, "ROE % ≥"),
    ("Marge nette %", "min", 8.0, "Marge nette % ≥"),
    ("Dette/Fonds propres", "max", 1.0, "Dette/Fonds propres ≤"),
    ("Croissance RN %", "min", 0.0, "Croissance RN % ≥"),
    ("Perf 1 an %", "min", 0.0, "Perf 1 an % ≥"),
    ("Volatilité 1 an %", "max", 30.0, "Volatilité 1 an % ≤"),
]
RATIO_COLS = ["PER", "PBR", "Rendement div. %", "ROE %", "ROA %", "Marge nette %",
              "Dette/Fonds propres", "Croissance CA %", "Croissance RN %"]


def price_metrics(tickers) -> pd.DataFrame:
    rows = {}
    for tk in tickers:
        c = an.load_prices(tk)["close"]
        if c.empty:
            rows[tk] = {"Dernier cours": np.nan, "Perf 1 an %": np.nan, "Volatilit\u00e9 1 an %": np.nan}
            continue
        past = c.loc[:c.index[-1] - pd.Timedelta(days=365)]
        perf = c.iloc[-1] / past.iloc[-1] - 1 if len(past) else np.nan
        vol = c.pct_change().tail(an.TRADING_DAYS).std() * np.sqrt(an.TRADING_DAYS)
        rows[tk] = {"Dernier cours": c.iloc[-1], "Perf 1 an %": perf * 100, "Volatilité 1 an %": vol * 100}
    return pd.DataFrame(rows).T.rename_axis("Valeur")


def build_universe() -> pd.DataFrame:
    tickers = set(an.load_tickers())
    try:
        import sqlite3 as _sq_s
        _cs = _sq_s.connect("data/bvmt.db")
        tickers.update(str(next(iter(r))) for r in _cs.execute("SELECT ticker FROM companies WHERE ticker NOT IN ('PX1', 'PX20', 'UNIM')").fetchall())
        _cs.close()
    except Exception:
        pass
    tickers = sorted(t for t in tickers if t not in ('PX1', 'PX20', 'UNIM'))
    uni = price_metrics(tickers)
    fin = an.load_financials()
    if not fin.empty:
        last = uni["Dernier cours"].to_dict()
        ratios = an.fundamental_ratios(fin, last)
        latest = ratios.sort_values("year").groupby("ticker").tail(1).set_index("ticker")
        uni = uni.join(latest[["year"] + RATIO_COLS].rename(columns={"year": "Exercice"}))
    for c in ["Exercice"] + RATIO_COLS:
        if c not in uni.columns:
            uni[c] = np.nan
    return uni


def apply_filters(df: pd.DataFrame, active: list) -> pd.DataFrame:
    """active : liste de (colonne, 'min'|'max', seuil). Une valeur manquante est exclue."""
    mask = pd.Series(True, index=df.index)
    for col, op, val in active:
        mask &= (df[col] >= val) if op == "min" else (df[col] <= val)
    return df[mask]

