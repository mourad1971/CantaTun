import sqlite3
import logging
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import market_sync
import bvmt_eod_updater

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")


def run_daily_bvmt_sync(db_path: str = "data/bvmt.db") -> dict:
    """Synchronise en une seule passe : Indices BVMT + Actions (prices) + Fonds (opcvm)."""
    start_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute("SELECT ticker, name FROM companies").fetchall()
        tickers = [(r[0], r[1] or r[0]) for r in rows]
    finally:
        conn.close()

    try:
        # 1. Indices en direct (TUNINDEX / TUNINDEX20)
        macro = market_sync.fetch_macro_indices()
        tun_val = str(macro.get("tunindex_val", "N/A"))
        tun_var = str(macro.get("tunindex_var", "N/A"))

        # 2. Actions BVMT (en parallele rapide sur les 78 valeurs)
        def _fetch_one(item):
            tk, nm = item
            df = bvmt_eod_updater.fetch_stock_history(tk, nm)
            return df.tail(5) if not df.empty else pd.DataFrame()

        all_prices = []
        with ThreadPoolExecutor(max_workers=6) as pool:
            for df_res in pool.map(_fetch_one, tickers):
                if not df_res.empty:
                    all_prices.append(df_res)

        prices_df = pd.concat(all_prices, ignore_index=True) if all_prices else pd.DataFrame()
        updated_stocks = int(prices_df["ticker"].nunique()) if not prices_df.empty else 0

        # 3. Fonds OPCVM (42 fonds)
        opcvm_df = bvmt_eod_updater.fetch_opcvm_data()
        updated_opcvm = len(opcvm_df) if not opcvm_df.empty else 0

            # Fusionner les cotations intraday en direct (market_sync)
        try:
            _live_eq = market_sync.fetch_equities_quotes(db_path=db_path)
            if _live_eq.get("ok") and _live_eq.get("rows"):
                _df_live = pd.DataFrame(_live_eq.get("rows"))
                if not prices_df.empty:
                    prices_df = prices_df.loc[~((prices_df["ticker"].isin(_df_live["ticker"])) & (prices_df["date"] == _live_eq.get("date")))]
                prices_df = pd.concat([prices_df, _df_live], ignore_index=True)
                updated_stocks = int(prices_df["ticker"].nunique())
        except Exception as _e_live:
            logging.warning(f"Intraday live fallback: {_e_live_live}")

        # 4. Sauvegarde atomique dans SQLite (prices + opcvm)
        bvmt_eod_updater.save_all_to_sqlite(prices_df, opcvm_df)

        status = "SUCCESS" if updated_stocks > 0 else "PARTIAL"
        details = f"{updated_stocks}/{len(tickers)} actions + {updated_opcvm} OPCVM synchronises | TUNINDEX={tun_val} ({tun_var})"

        conn = sqlite3.connect(db_path)
        conn.execute(
            "INSERT INTO sync_logs (run_at, status, updated_count, total_tickers, tunindex_val, tunindex_var, details) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (start_ts, status, updated_stocks, len(tickers), tun_val, tun_var, details)
        )
        conn.commit()
        conn.close()

        logging.info(f"Termine : {details}")
        return {"status": status, "updated": updated_stocks, "opcvm": updated_opcvm, "total": len(tickers), "tunindex": tun_val, "tunindex_var": tun_var}

    except Exception as e:
        err_msg = str(e)
        logging.error(f"Erreur synchronisation : {err_msg}")
        conn = sqlite3.connect(db_path)
        conn.execute(
            "INSERT INTO sync_logs (run_at, status, updated_count, total_tickers, details) VALUES (?, 'ERROR', 0, ?, ?)",
            (start_ts, len(tickers), err_msg)
        )
        conn.commit()
        conn.close()
        return {"status": "ERROR", "error": err_msg}


if __name__ == "__main__":
    print(run_daily_bvmt_sync())

