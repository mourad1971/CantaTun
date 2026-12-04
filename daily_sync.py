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
        tun_val = str(macro.get("tunindex") or macro.get("tunindex_val") or "").strip()
        tun_var = str(macro.get("tunindex_var") or "").strip()
        if not tun_val or tun_val == "N/A":
            try:
                optiq = market_sync.fetch_optiq_market_snapshot()
                if optiq and optiq.get("tunindex"):
                    tun_val = str(optiq["tunindex"])
                    tun_var = str(optiq.get("tunindex_var", tun_var or "0,00%"))
            except Exception:
                pass
        tun_val = tun_val or "N/A"
        tun_var = tun_var or "N/A"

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
        # Fusion des cotations intraday temps reel (MAC SA / BVMT) dans la table prices du jour
        try:
            eq_res = market_sync.fetch_equities_quotes() or {}
            items = eq_res if isinstance(eq_res, list) else next((v for v in eq_res.values() if isinstance(v, list)), [])
            if items:
                c_intra = sqlite3.connect(db_path)
                c_intra.execute("CREATE TABLE IF NOT EXISTS intraday_ref (ticker TEXT PRIMARY KEY, date TEXT, close REAL, prev_close REAL, change_pct REAL, volume REAL DEFAULT 0)")
                # --- Surcharge officielle temps reel via API Optiq BVMT (78 titres exacts) ---
                try:
                    optiq_items = market_sync.fetch_optiq_market_snapshot(force_refresh=True)
                    if optiq_items:
                        by_tk = {str(x.get("ticker", "")).upper(): x for x in items if x.get("ticker")}
                        today_iso = datetime.now().strftime("%Y-%m-%d")
                        for oit in optiq_items:
                            ref = oit.get("referentiel") or {}
                            tk_o = str(ref.get("ticker") or "").strip().upper()
                            if not tk_o:
                                continue
                            qty_o = float(oit.get("quantity") or 0)
                            last_o = float(oit.get("last") or 0)
                            prev_o = float(oit.get("close") or 0)
                            px_o = last_o if last_o > 0 else prev_o
                            chg_o = float(oit.get("change") or 0) if qty_o > 0 else 0.0
                            if px_o > 0:
                                by_tk[tk_o] = {
                                    "ticker": tk_o,
                                    "date": today_iso,
                                    "close": px_o,
                                    "prev_close": prev_o if prev_o > 0 else px_o,
                                    "change_pct": round(chg_o, 2),
                                    "volume": qty_o,
                                }
                        items = list(by_tk.values())
                except Exception as _e_optiq:
                    print("WARN Optiq:", _e_optiq)

                for q in items:
                    tk_i = str(q.get("ticker") or "").strip().upper()
                    dt_i = str(q.get("date") or datetime.now().strftime("%Y-%m-%d"))[:10]
                    px_i = float(q.get("close") or 0)
                    p_ref = float(q.get("prev_close") or 0)
                    chg_i = float(q.get("change_pct") or 0)
                    vol_i = float(q.get("volume") or 0)
                    if tk_i and px_i > 0:
                # Garde-fou calibre BVMT : +/-6.15% sur 1 seance (plafond 6.09% + arrondi), +/-15% si rattrapage >3j
                _last_row = c_intra.execute(
                    "SELECT date, close FROM prices WHERE UPPER(ticker)=? AND close > 0 AND date < ? ORDER BY date DESC LIMIT 1",
                    (tk_i.upper(), dt_i)
                ).fetchone()
                if _last_row and _last_row[1] and float(_last_row[1]) > 0:
                    _prev_dt = datetime.strptime(str(_last_row[0])[:10], "%Y-%m-%d")
                    _curr_dt = datetime.strptime(str(dt_i)[:10], "%Y-%m-%d")
                    _gap_days = (_curr_dt - _prev_dt).days
                    _max_var = 0.0615 if _gap_days <= 3 else 0.15
                    _var_check = abs(px_i - float(_last_row[1])) / float(_last_row[1])
                    if _var_check > _max_var:
                        print(f"WARN Aberration BVMT bloquee pour {tk_i}: {px_i} vs {_last_row[1]} ({_var_check*100:.2f}% > seuil {_max_var*100:.2f}%)")
                        continue
                        c_intra.execute("INSERT OR REPLACE INTO prices (ticker, date, close, volume) VALUES (?, ?, ?, ?)", (tk_i, dt_i, px_i, vol_i))
                        c_intra.execute("INSERT OR REPLACE INTO intraday_ref (ticker, date, close, prev_close, change_pct, volume) VALUES (?, ?, ?, ?, ?, ?)", (tk_i, dt_i, px_i, p_ref, chg_i, vol_i))
                c_intra.commit(); c_intra.close()
                updated_stocks = max(updated_stocks, len(items))
        except Exception:
            pass

        status = "SUCCESS" if updated_stocks > 0 else "PARTIAL"
        details = f"{updated_stocks}/{len(tickers)} actions + {updated_opcvm} OPCVM synchronises | TUNINDEX={tun_val} ({tun_var})"

        conn = sqlite3.connect(db_path)
        conn.execute(
            "INSERT INTO sync_logs (run_at, status, updated_count, total_tickers, tunindex_val, tunindex_var, details) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (start_ts, status, updated_stocks, len(tickers), tun_val, tun_var, details)
        )
        conn.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT)")
        if tun_val != "N/A":
            conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('last_tunindex', ?)", (tun_val,))
        if tun_var != "N/A":
            conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('last_tunindex_var', ?)", (tun_var,))
        conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('last_sync_at', ?)", (start_ts,))
        conn.commit()
        conn.close()

        if updated_stocks > 0 or updated_opcvm > 0:
            try:
                import os, sync_cantatun_online
                db_tmp = os.path.join("data", "bvmt_cloud_tmp.db")
                src = sqlite3.connect(db_path)
                dst = sqlite3.connect(db_tmp)
                src.backup(dst)
                dst.close()
                src.close()
                sync_cantatun_online.push_file(db_tmp, "data/bvmt.db")
                if os.path.exists(db_tmp):
                    os.remove(db_tmp)
                logging.info("Cloud sync GitHub : True")
            except Exception as ce:
                logging.warning(f"Cloud sync ignore : {ce}")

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
