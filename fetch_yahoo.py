"""Télécharge cours et états financiers depuis Yahoo Finance (bibliothèque yfinance)
et les importe dans la base de l'application.

Usage (terminal, environnement (venv) activé, dans le dossier de l'application) :
    python fetch_yahoo.py                    -> valeurs par défaut (AAPL, MSFT, KO, JPM)
    python fetch_yahoo.py AAPL MSFT NVDA     -> valeurs de votre choix
    python fetch_yahoo.py AAPL --start 2015-01-01

Remarques : service gratuit non officiel, usage personnel. Chaque valeur est dans sa devise
(USD pour les valeurs américaines) : l'application ne convertit pas les devises.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import import_data as imp

DEFAULT_TICKERS = ["AAPL", "MSFT", "KO", "JPM"]
OUT_DIR = Path(__file__).parent / "data" / "exports"


def _val(df, names, col):
    """Première ligne trouvée parmi `names` dans le tableau financier, pour la colonne `col`."""
    if df is None or df.empty or col not in df.columns:
        return np.nan
    for n in names:
        if n in df.index and pd.notna(df.loc[n, col]):
            return float(df.loc[n, col])
    return np.nan


def fetch_prices(tk: str, start: str) -> pd.DataFrame:
    h = yf.Ticker(tk).history(start=start, auto_adjust=False)
    if h.empty:
        return pd.DataFrame()
    h = h.reset_index()
    dates = pd.to_datetime(h["Date"]).dt.tz_localize(None)
    return pd.DataFrame({
        "valeur": tk, "seance": dates.dt.strftime("%d/%m/%Y"),
        "ouverture": h["Open"], "plus_haut": h["High"], "plus_bas": h["Low"],
        "cloture": h["Close"], "quantite_negociee": h["Volume"],
    })


def fetch_financials(tk: str) -> pd.DataFrame:
    t = yf.Ticker(tk)
    inc, bal, cf = t.financials, t.balance_sheet, t.cashflow
    if inc is None or inc.empty:
        return pd.DataFrame()
    try:
        shares_now = t.info.get("sharesOutstanding", np.nan)
    except Exception:
        shares_now = np.nan
    try:
        div = t.dividends
        div_by_year = div.groupby(div.index.year).sum() if len(div) else pd.Series(dtype=float)
    except Exception:
        div_by_year = pd.Series(dtype=float)

    rows = []
    for col in sorted(inc.columns):
        shares = _val(bal, ["Ordinary Shares Number", "Share Issued"], col)
        rows.append({
            "ticker": tk, "annee": col.year,
            "chiffre_affaires": _val(inc, ["Total Revenue", "Operating Revenue"], col),
            "resultat_net": _val(inc, ["Net Income", "Net Income Common Stockholders"], col),
            "total_actif": _val(bal, ["Total Assets"], col),
            "capitaux_propres": _val(bal, ["Stockholders Equity", "Common Stock Equity"], col),
            "dettes": _val(bal, ["Total Debt"], col),
            "flux_exploitation": _val(cf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"], col),
            "dividende_par_action": float(div_by_year.get(col.year, np.nan)),
            "nombre_actions": shares if pd.notna(shares) else shares_now,
        })
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tickers", nargs="*", default=DEFAULT_TICKERS)
    ap.add_argument("--start", default="2019-01-01", help="date de début AAAA-MM-JJ")
    args = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    prices, fins = [], []
    for tk in [t.upper() for t in args.tickers]:
        print(f"[{tk}] téléchargement des cours...")
        try:
            p = fetch_prices(tk, args.start)
            if p.empty:
                print(f"[{tk}] aucun cours trouvé (symbole inconnu ?)")
                continue
            prices.append(p)
            print(f"[{tk}] {len(p)} séances. Téléchargement des états financiers...")
            f = fetch_financials(tk)
            if f.empty:
                print(f"[{tk}] pas d'états financiers disponibles.")
            else:
                fins.append(f)
        except Exception as e:
            print(f"[{tk}] erreur : {e}")

    if prices:
        path = OUT_DIR / "yahoo_prix.csv"
        pd.concat(prices).to_csv(path, index=False)
        print(f"Cours importés : {imp.import_prices(path)} lignes")
    if fins:
        path = OUT_DIR / "yahoo_financiers.csv"
        pd.concat(fins).to_csv(path, index=False)
        print(f"États financiers importés : {imp.import_financials(path)} lignes")
    if not prices:
        print("Rien n'a été importé. Vérifiez la connexion internet et les symboles.")
    else:
        print("Terminé. Rechargez la page de l'application dans le navigateur (touche F5).")


if __name__ == "__main__":
    main()

