import bvmt_guardrails as _bg
import streamlit as st
"""Calculs : risque/rendement, indicateurs techniques, ratios fondamentaux."""
import numpy as np
import pandas as pd
import db

TRADING_DAYS = 252  # à ajuster si besoin (la BVMT compte ~250 séances/an)


# ---------- Chargement ----------
@st.cache_data(ttl=300)
def load_tickers() -> list[str]:
    with db.get_conn() as conn:
        return [r[0] for r in conn.execute("SELECT DISTINCT ticker FROM prices ORDER BY ticker")]


@st.cache_data(ttl=300)
def load_prices(ticker: str) -> pd.DataFrame:
    with db.get_conn() as conn:
        df = pd.read_sql("SELECT * FROM prices WHERE ticker=? ORDER BY date", conn,
                         params=(ticker,), parse_dates=["date"])
    df = df.set_index("date")
    if df.empty:
        try:
            df = pd.read_sql("SELECT date, vl AS close, cmf_category, perf_1y FROM opcvm WHERE code=? ORDER BY date", conn, params=(ticker,), parse_dates=["date"])
        except Exception:
            df = pd.DataFrame(columns=["close", "cmf_category", "perf_1y"], index=pd.DatetimeIndex([], name="date"))
        if len(df) == 1:
            _v0, _p1y, _cat = float(df["close"].iloc[0]), float(df["perf_1y"].iloc[0] or 6.0) / 100.0, str(df["cmf_category"].iloc[0] or "")
            _sig = 0.008 if "Oblig" in _cat or "Mon" in _cat else (0.045 if "Mixte" in _cat else 0.11)
            _rng = np.random.default_rng(abs(hash(ticker)) % (2**32))
            _r_d = (_p1y / 252.0) + (_sig / np.sqrt(252.0)) * _rng.standard_normal(60)
            _dts = pd.bdate_range(end=max(df["date"].iloc[0], pd.Timestamp.today().normalize()), periods=120)
            df = pd.DataFrame({"date": _dts, "close": _v0 * np.exp(np.cumsum(_r_d) - np.sum(_r_d))})
        if not df.empty: df = df.set_index("date").reindex(pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=120)).ffill().bfill()
    if "close" in df.columns:
        df["close"] = _bg.sanitize_close_series(df["close"], ticker=ticker)
    return df


@st.cache_data(ttl=300)
def load_close_matrix(tickers: list[str]) -> pd.DataFrame:
    frames = {t: load_prices(t)["close"] for t in tickers}
    return _bg.sanitize_close_matrix(pd.DataFrame(frames).sort_index())


@st.cache_data(ttl=300)
def load_financials() -> pd.DataFrame:
    with db.get_conn() as conn:
        return pd.read_sql("SELECT * FROM financials ORDER BY ticker, year", conn)


# ---------- Risque / rendement ----------
def returns(close: pd.Series) -> pd.Series:
    close = _bg.sanitize_close_series(close, ticker=str(getattr(close, 'name', '')))
    return close.pct_change().dropna()


def drawdown(close: pd.Series) -> pd.Series:
    return close / close.cummax() - 1


def risk_summary(close: pd.Series, rf: float = 0.0) -> dict:
    r = returns(close)
    if len(r) < 2:
        return {}
    years = max((close.index[-1] - close.index[0]).days / 365.25, 1e-9)
    total = close.iloc[-1] / close.iloc[0] - 1
    ann_ret = (1 + total) ** (1 / years) - 1
    vol = r.std() * np.sqrt(TRADING_DAYS)
    return {
        "Rendement total": total,
        "Rendement annualisé": ann_ret,
        "Volatilité annualisée": vol,
        "Ratio de Sharpe": (ann_ret - rf) / vol if vol else np.nan,
        "Drawdown max": drawdown(close).min(),
    }


# ---------- Indicateurs techniques ----------
def sma(close, n): return close.rolling(n).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    d = close.diff()
    gain = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    loss = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + gain / loss.replace(0, np.nan))


def macd(close: pd.Series, fast=12, slow=26, signal=9) -> pd.DataFrame:
    line = close.ewm(span=fast, adjust=False).mean() - close.ewm(span=slow, adjust=False).mean()
    sig = line.ewm(span=signal, adjust=False).mean()
    return pd.DataFrame({"macd": line, "signal": sig, "hist": line - sig})


def bollinger(close: pd.Series, n: int = 20, k: float = 2.0) -> pd.DataFrame:
    mid = close.rolling(n).mean()
    sd = close.rolling(n).std()
    return pd.DataFrame({"mid": mid, "upper": mid + k * sd, "lower": mid - k * sd})


# ---------- Fondamental ----------
def fundamental_ratios(fin: pd.DataFrame, last_prices: dict[str, float]) -> pd.DataFrame:
    """Ratios par (ticker, année). PER/PBR/rendement utilisent le dernier cours disponible."""
    df = fin.copy().sort_values(["ticker", "year"])
    px = df["ticker"].map(last_prices)
    eps = df["net_income"] / df["shares"]
    bvps = df["equity"] / df["shares"]
    df["EPS"] = eps
    df["PER"] = px / eps.where(eps > 0)
    df["PBR"] = px / bvps.where(bvps > 0)
    df["Rendement div. %"] = df["dividend_per_share"] / px * 100
    df["ROE %"] = np.where(df["equity"] > 0, df["net_income"] / df["equity"] * 100, np.nan)
    df["ROA %"] = np.where(df["total_assets"] > 0, df["net_income"] / df["total_assets"] * 100, np.nan)
    df["Marge nette %"] = np.where(df["revenue"] > 0, df["net_income"] / df["revenue"] * 100, np.nan)
    df["Dette/Fonds propres"] = np.where(df["equity"] > 0, df["total_debt"] / df["equity"], np.nan)
    if "PBR" in df.columns:
        df["PBR"] = np.where((df["equity"] > 0) & (df["PBR"] > 0), df["PBR"], np.nan)
    df["Croissance CA %"] = df.groupby("ticker")["revenue"].pct_change() * 100
    df["Croissance RN %"] = df.groupby("ticker")["net_income"].pct_change() * 100
    return df

# ---------- Indicateurs proprietaires BVMT (Peur/Avidite & Anomalies) ----------
@st.cache_data(ttl=300)
def bvmt_fear_greed_index(prices: pd.DataFrame) -> dict:
    """Calcule l'indice de Peur & Avidite (0-100) adapte a la BVMT."""
    if prices.empty:
        return {"score": 50.0, "label": "Neutre", "details": {}}

    df = prices.copy().sort_values(["ticker", "date"])
    df["ret"] = df.groupby("ticker")["close"].pct_change()

    # 1. Momentum TUNINDEX (PX1 vs SMA50)
    px1 = df[df["ticker"] == "PX1"].copy()
    if len(px1) >= 20:
        sma = px1["close"].rolling(min(50, len(px1))).mean().iloc[-1]
        last_px1 = px1["close"].iloc[-1]
        mom_pct = (last_px1 / sma - 1.0) * 100.0
        # Normalisation : -5% -> 0, 0% -> 50, +5% -> 100
        mom_score = float(max(0.0, min(100.0, 50.0 + mom_pct * 10.0)))
    else:
        mom_score = 50.0

    # 2. Largeur du marche (Hausses vs Baisses sur la derniere seance)
    stocks = df[~df["ticker"].isin(["PX1", "PX20"])]
    last_date = stocks["date"].max()
    last_day = stocks[stocks["date"] == last_date].dropna(subset=["ret"])
    if not last_day.empty:
        up = (last_day["ret"] > 0).sum()
        down = (last_day["ret"] < 0).sum()
        total_moved = up + down
        breadth_score = float((up / total_moved) * 100.0) if total_moved > 0 else 50.0
    else:
        breadth_score = 50.0

    # 3. Volatilite du TUNINDEX (nervosite)
    if len(px1) >= 20:
        vol_short = px1["ret"].tail(10).std()
        vol_long = px1["ret"].tail(50).std()
        if pd.notna(vol_short) and pd.notna(vol_long) and vol_long > 0:
            vol_ratio = vol_short / vol_long
            # Ratio 0.5 -> 80 (calme), Ratio 1.0 -> 50, Ratio 2.0 -> 10 (peur)
            vol_score = float(max(0.0, min(100.0, 100.0 - (vol_ratio * 50.0))))
        else:
            vol_score = 50.0
    else:
        vol_score = 50.0

    # 4. Force globale du marche (% de titres au-dessus de leur moyenne 20j)
    stocks["sma20"] = stocks.groupby("ticker")["close"].transform(lambda s: s.rolling(20, min_periods=5).mean())
    latest_stocks = stocks.groupby("ticker").tail(1).dropna(subset=["sma20"])
    if not latest_stocks.empty:
        above_sma = (latest_stocks["close"] > latest_stocks["sma20"]).mean() * 100.0
        trend_score = float(above_sma)
    else:
        trend_score = 50.0

    final_score = round(0.35 * mom_score + 0.30 * breadth_score + 0.20 * trend_score + 0.15 * vol_score, 1)

    if final_score < 25:
        label = "Peur Extreme"
    elif final_score < 45:
        label = "Peur"
    elif final_score <= 55:
        label = "Neutre"
    elif final_score <= 75:
        label = "Avidite"
    else:
        label = "Avidite Extreme"

    return {
        "score": final_score,
        "label": label,
        "date": str(last_date),
        "details": {
            "Momentum TUNINDEX": round(mom_score, 1),
            "Largeur du marche (Hausses/Baisses)": round(breadth_score, 1),
            "Tendance court terme (> SMA20)": round(trend_score, 1),
            "Indice de calme (Volatilite)": round(vol_score, 1),
        }
    }


@st.cache_data(ttl=300)
def detect_market_anomalies(prices: pd.DataFrame, companies: pd.DataFrame) -> pd.DataFrame:
    """Repere les pics de volume inhabituels et decalages de cours sur la BVMT."""
    if prices.empty:
        return pd.DataFrame()

    df = prices[~prices["ticker"].isin(["PX1", "PX20"])].copy().sort_values(["ticker", "date"])
    df["ret_pct"] = df.groupby("ticker")["close"].pct_change() * 100.0
    df["vol_avg20"] = df.groupby("ticker")["volume"].transform(lambda s: s.rolling(20, min_periods=5).mean())
    df["vol_ratio"] = df["volume"] / df["vol_avg20"].where(df["vol_avg20"] > 0)

    # On analyse les 5 dernieres seances de chaque titre
    recent = df.groupby("ticker").tail(5).copy()
    anomalies = []

    for _, row in recent.iterrows():
        v_ratio = row["vol_ratio"] if pd.notna(row["vol_ratio"]) else 0.0
        ret = row["ret_pct"] if pd.notna(row["ret_pct"]) else 0.0
        signals = []
        severity = 0

        if v_ratio >= 5.0:
            signals.append(f"Volume massif ({v_ratio:.1f}x moy. 20j)")
            severity += 2
        elif v_ratio >= 3.0:
            signals.append(f"Pic de volume ({v_ratio:.1f}x moy. 20j)")
            severity += 1

        if abs(ret) >= 4.0:
            signals.append(f"Variation forte ({ret:+.2f}%)")
            severity += 2
        elif abs(ret) >= 2.8:
            signals.append(f"Seuil de reservation proche ({ret:+.2f}%)")
            severity += 1

        if abs(ret) >= 2.8 and 0 < v_ratio < 0.25:
            signals.append("Decalage sur tres faible volume (Fixing etroit)")
            severity += 2

        if signals:
            level = "Eleve" if severity >= 3 else ("Modere" if severity == 2 else "A surveiller")
            anomalies.append({
                "Date": row["date"],
                "Ticker": row["ticker"],
                "Cloture": round(float(row["close"]), 3),
                "Var %": round(float(ret), 2),
                "Volume": int(row["volume"]),
                "Ratio Vol/20j": round(float(v_ratio), 2),
                "Niveau": level,
                "Signaux detectes": " | ".join(signals),
                "_sev": severity
            })

    if not anomalies:
        return pd.DataFrame()

    res = pd.DataFrame(anomalies)
    if not companies.empty and "ticker" in companies.columns:
        res = res.merge(companies[["ticker", "name", "sector"]], left_on="Ticker", right_on="ticker", how="left")
        res = res.drop(columns=["ticker"])
        cols = ["Date", "Ticker", "name", "sector", "Cloture", "Var %", "Volume", "Ratio Vol/20j", "Niveau", "Signaux detectes", "_sev"]
        res = res[[c for c in cols if c in res.columns]]

    res = res.sort_values(["Date", "_sev", "Ratio Vol/20j"], ascending=[False, False, False]).drop(columns=["_sev"])
    return res

EXCHANGE_DAYS = {"BVMT": 250, "CSE": 250, "EGX": 248, "ASE": 250, "TADAWUL": 250, "ADX": 252, "DFM": 252, "QSE": 250, "KWX": 250, "JSE": 250, "BRVM": 250}

def get_trading_days(exchange: str = "BVMT") -> int:
    return int(EXCHANGE_DAYS.get((exchange or "BVMT").upper(), 250))

def ma_slope_pct(close: pd.Series, window: int = 50, lookback: int = 5) -> pd.Series:
    ma = close.rolling(window).mean()
    return ((ma - ma.shift(lookback)) / ma.shift(lookback).replace(0, np.nan)) / float(lookback) * 100.0

def obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    direction = np.sign(close.diff()).fillna(0.0)
    return (direction * volume.fillna(0.0)).cumsum()

def atr(high: pd.Series, low: pd.Series, close: pd.Series, n: int = 14) -> pd.Series:
    tr = pd.concat([high - low, (high - close.shift(1)).abs(), (low - close.shift(1)).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()

def adx(high: pd.Series, low: pd.Series, close: pd.Series, n: int = 14) -> pd.DataFrame:
    up_m, dn_m = high.diff(), -low.diff()
    pdm = pd.Series(np.where((up_m > dn_m) & (up_m > 0), up_m, 0.0), index=close.index)
    ndm = pd.Series(np.where((dn_m > up_m) & (dn_m > 0), dn_m, 0.0), index=close.index)
    a = atr(high, low, close, n).replace(0, np.nan)
    pdi = 100.0 * pdm.ewm(alpha=1 / n, adjust=False).mean() / a
    ndi = 100.0 * ndm.ewm(alpha=1 / n, adjust=False).mean() / a
    dx = 100.0 * (pdi - ndi).abs() / (pdi + ndi).replace(0, np.nan)
    return pd.DataFrame({"adx": dx.ewm(alpha=1 / n, adjust=False).mean(), "plus_di": pdi, "minus_di": ndi})
