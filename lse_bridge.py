import csv, json, os, time
import numpy as np

LSE_DATA_DIR = os.path.join(os.path.expanduser("~"), ".config", "lse-terminal", "data")
GLOBAL_EXCHANGE_REGISTRY = {
    "BVMT": ("MEA", "TND", "1d"), "CSE": ("MEA", "MAD", "1d"), "BRVM": ("MEA", "XOF", "1d"),
    "EGX": ("MEA", "EGP", "1d"), "TADAWUL": ("MEA", "SAR", "1d"), "DFM": ("MEA", "AED", "1d"),
    "ADX": ("MEA", "AED", "1d"), "QSE": ("MEA", "QAR", "1d"), "KWX": ("MEA", "KWD", "1d"),
    "ASE": ("MEA", "JOD", "1d"), "JSE": ("MEA", "ZAR", "1d"),
    "NYSE": ("US", "USD", "1d"), "NASDAQ": ("US", "USD", "1d"),
    "EURONEXT": ("EUROPE", "EUR", "1d"), "XETRA": ("EUROPE", "EUR", "1d"),
    "LSE": ("LONDON", "GBP", "1d"), "CRYPTO": ("CRYPTO", "USDT", "1h"),
    "TSE": ("ASIA", "JPY", "1d"), "HKEX": ("ASIA", "HKD", "1d"),
    "ASX": ("AUSTRALIA", "AUD", "1d"), "WBAG": ("AUSTRIA", "EUR", "1d"),
    "B3": ("SOUTH_AMERICA", "BRL", "1d"),
}

def load_macro_series(symbols=("BRENT", "GOLD", "EURUSD", "USYIELDS", "SPX500", "BTCUSD"), data_dir=LSE_DATA_DIR):
    out = {}
    for sym in symbols:
        fp = os.path.join(data_dir, f"{sym}.csv")
        if not os.path.isfile(fp):
            continue
        with open(fp, "r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        ts_l, cl_l = [], []
        for r in rows:
            t_raw = r.get("ts") or r.get("time")
            c_raw = r.get("close") or r.get("us10y")
            if t_raw and c_raw:
                ts_l.append(int(float(t_raw)))
                cl_l.append(float(c_raw))
        if ts_l:
            out[sym] = {"ts": ts_l, "close": cl_l}
    return out
def compute_macro_correlations(asset_ts, asset_closes, window=60, data_dir=LSE_DATA_DIR):
    macros = load_macro_series(data_dir=data_dir)
    a_days = {int(t) // 86400: float(c) for t, c in zip(asset_ts, asset_closes) if c > 0}
    corrs = {}
    for sym, m in macros.items():
        m_days = {int(t) // 86400: float(c) for t, c in zip(m["ts"], m["close"]) if c > 0}
        common = sorted(set(a_days) & set(m_days))[-(window + 1):]
        if len(common) < 10:
            continue
        ra = np.diff(np.log([a_days[d] for d in common]))
        rm = np.diff(np.log([m_days[d] for d in common]))
        if np.std(ra) > 0 and np.std(rm) > 0:
            corrs[sym] = round(float(np.corrcoef(ra, rm)[0, 1]), 3)
    return corrs

def export_to_lse_manifest(ticker, exchange, rows, name=None, export_dir="exports/lse_data"):
    os.makedirs(export_dir, exist_ok=True)
    reg, ccy, tf = GLOBAL_EXCHANGE_REGISTRY.get(exchange.upper(), ("MEA", "TND", "1d"))
    csv_path = os.path.join(export_dir, f"{ticker.upper()}.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ts", "open", "high", "low", "close", "volume"])
        for r in rows:
            w.writerow([int(r["ts"]), r["open"], r["high"], r["low"], r["close"], r.get("volume", 0)])
    man_path = os.path.join(export_dir, "manifest.json")
    manifest = json.load(open(man_path, "r", encoding="utf-8")) if os.path.isfile(man_path) else {}
    manifest[ticker.upper()] = {"symbol": ticker.upper(), "name": name or f"{ticker.upper()} ({exchange})", "kind": "ohlcv", "timeframe": tf, "region": reg, "currency": ccy, "rows": len(rows), "first_ts": int(rows[0]["ts"]), "last_ts": int(rows[-1]["ts"]), "imported_at": int(time.time()), "source": "btaq-ai"}
    with open(man_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    return manifest[ticker.upper()]
