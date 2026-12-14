import bvmt_guardrails as _bg
"""Import de fichiers CSV/Excel (cours et états financiers) vers SQLite.

Les noms de colonnes sont reconnus en français ou en anglais (ex. export BVMT :
SEANCE, VALEUR, OUVERTURE, PLUS_HAUT, PLUS_BAS, CLOTURE, QUANTITE_NEGOCIEE).
"""
import unicodedata
import pandas as pd
from db import get_conn

PRICE_ALIASES = {
    "ticker": ["ticker", "valeur", "code", "symbole", "mnemo"],
    "date": ["date", "seance", "jour"],
    "open": ["open", "ouverture", "cours_ouverture"],
    "high": ["high", "plus_haut", "haut", "max"],
    "low": ["low", "plus_bas", "bas", "min"],
    "close": ["close", "cloture", "dernier", "cours", "cours_cloture"],
    "volume": ["volume", "quantite_negociee", "quantite", "qte", "titres"],
}
FIN_ALIASES = {
    "ticker": ["ticker", "valeur", "code", "symbole", "mnemo"],
    "year": ["year", "annee", "exercice"],
    "revenue": ["revenue", "chiffre_affaires", "ca", "revenus", "produits"],
    "net_income": ["net_income", "resultat_net"],
    "total_assets": ["total_assets", "total_actif", "actif_total", "total_bilan", "total_des_actifs", "total_general_actif", "bilan", "actif"],
    "equity": ["equity", "capitaux_propres", "fonds_propres", "total_capitaux_propres", "capitaux_propres_part_du_groupe", "capitaux_propres_et_assimiles"],
    "total_debt": ["total_debt", "dettes", "dette_totale", "endettement", "dettes_financieres", "total_dettes", "emprunts", "passifs", "total_passif", "total_des_passifs"],
    "operating_cf": ["operating_cf", "flux_exploitation", "flux_tresorerie_exploitation"],
    "dividend_per_share": ["dividend_per_share", "dividende", "dividende_par_action", "dps"],
    "shares": ["shares", "nombre_actions", "actions"],
}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return s.strip().lower().replace(" ", "_").replace("-", "_")


def _to_number(s: pd.Series) -> pd.Series:
    if s.dtype.kind in "fi":
        return s.astype(float)
    cleaned = (s.astype(str).str.replace("\u00a0", "", regex=False)
               .str.replace(" ", "", regex=False).str.replace(",", ".", regex=False))
    return pd.to_numeric(cleaned, errors="coerce")


def _read(file) -> pd.DataFrame:
    name = getattr(file, "name", str(file)).lower()
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(file)
    for enc in ("utf-8-sig", "latin-1"):
        try:
            if hasattr(file, "seek"):
                file.seek(0)
            return pd.read_csv(file, sep=None, engine="python", encoding=enc)
        except UnicodeDecodeError:
            continue
    raise ValueError("Encodage du fichier non reconnu.")


def _rename(df: pd.DataFrame, aliases: dict) -> pd.DataFrame:
    df = df.copy()
    df.columns = [_norm(c) for c in df.columns]
    mapping = {}
    for target, names in aliases.items():
        for n in names:
            if n in df.columns and n not in mapping:
                mapping[n] = target
                break
    return df.rename(columns=mapping)


def import_prices(file) -> int:
    df = _rename(_read(file), PRICE_ALIASES)
    missing = [c for c in ("ticker", "date", "close") if c not in df.columns]
    if missing:
        raise ValueError(f"Colonnes manquantes : {missing}. Trouvées : {list(df.columns)}")
    for c in ("open", "high", "low", "volume"):
        if c not in df.columns:
            df[c] = float("nan")
    df["date"] = pd.to_datetime(df["date"], dayfirst=True, errors="coerce").dt.strftime("%Y-%m-%d")
    for c in ("open", "high", "low", "close", "volume"):
        df[c] = _to_number(df[c])
    df["ticker"] = df["ticker"].astype(str).str.strip().str.upper()
    df = df.dropna(subset=["date", "close"])
    rows = df[["ticker", "date", "open", "high", "low", "close", "volume"]]
    rows = list(rows.itertuples(index=False, name=None))
    with get_conn() as conn:
        rows = _bg.filter_price_tuples(conn, rows, source="IMPORT_DATA")
        conn.executemany("INSERT OR REPLACE INTO prices VALUES (?,?,?,?,?,?,?)", rows)
        conn.executemany("INSERT OR IGNORE INTO companies(ticker) VALUES (?)",
                         [(t,) for t in df["ticker"].unique()])
    return len(rows)


def import_financials(file) -> int:
    df = _rename(_read(file), FIN_ALIASES)
    missing = [c for c in ("ticker", "year") if c not in df.columns]
    if missing:
        raise ValueError(f"Colonnes manquantes : {missing}. Trouvées : {list(df.columns)}")
    cols = ["revenue", "net_income", "total_assets", "equity", "total_debt",
            "operating_cf", "dividend_per_share", "shares"]
    for c in cols:
        df[c] = _to_number(df[c]) if c in df.columns else float("nan")
    df["year"] = pd.to_numeric(df["year"], errors="coerce")
    df["ticker"] = df["ticker"].astype(str).str.strip().str.upper()
    df = df.dropna(subset=["year"])
    df["year"] = df["year"].astype(int)
    sub = df[["ticker", "year"] + cols].where(pd.notna(df[["ticker", "year"] + cols]), None)
    rows = list(sub.itertuples(index=False, name=None))
    sql_upsert = """
        INSERT INTO financials (ticker, year, revenue, net_income, total_assets, equity, total_debt, operating_cf, dividend_per_share, shares)
        VALUES (?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(ticker, year) DO UPDATE SET
            revenue = COALESCE(excluded.revenue, financials.revenue),
            net_income = COALESCE(excluded.net_income, financials.net_income),
            total_assets = COALESCE(excluded.total_assets, financials.total_assets),
            equity = COALESCE(excluded.equity, financials.equity),
            total_debt = COALESCE(excluded.total_debt, financials.total_debt),
            operating_cf = COALESCE(excluded.operating_cf, financials.operating_cf),
            dividend_per_share = COALESCE(excluded.dividend_per_share, financials.dividend_per_share),
            shares = COALESCE(excluded.shares, financials.shares)
    """
    with get_conn() as conn:
        conn.executemany(sql_upsert, rows)
        conn.executemany("INSERT OR IGNORE INTO companies(ticker) VALUES (?)",
                         [(t,) for t in df["ticker"].unique()])
    return len(rows)


TX_ALIASES = {
    "date": ["date", "seance", "jour"],
    "ticker": ["ticker", "valeur", "code", "symbole"],
    "side": ["side", "sens", "type", "operation"],
    "quantity": ["quantity", "quantite", "qte", "nombre"],
    "price": ["price", "prix", "cours"],
    "fees": ["fees", "frais", "commission"],
}


def import_transactions(file) -> int:
    df = _rename(_read(file), TX_ALIASES)
    missing = [c for c in ("date", "ticker", "side", "quantity", "price") if c not in df.columns]
    if missing:
        raise ValueError(f"Colonnes manquantes : {missing}. Trouvées : {list(df.columns)}")
    if "fees" not in df.columns:
        df["fees"] = 0.0
    df["date"] = pd.to_datetime(df["date"], dayfirst=True, errors="coerce").dt.strftime("%Y-%m-%d")
    side = df["side"].astype(str).str.strip().str.lower()
    df["side"] = side.map(lambda s: "ACHAT" if s in ("achat", "buy", "a", "b") else
                          ("VENTE" if s in ("vente", "sell", "v", "s") else None))
    for c in ("quantity", "price", "fees"):
        df[c] = _to_number(df[c])
    df["fees"] = df["fees"].fillna(0.0)
    df["ticker"] = df["ticker"].astype(str).str.strip().str.upper()
    df = df.dropna(subset=["date", "side", "quantity", "price"])
    rows = list(df[["date", "ticker", "side", "quantity", "price", "fees"]].itertuples(index=False, name=None))
    with get_conn() as conn:
        conn.executemany("INSERT INTO transactions(date,ticker,side,quantity,price,fees) VALUES (?,?,?,?,?,?)", rows)
    return len(rows)
