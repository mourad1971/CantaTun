"""Service d'analyse BVMT, carnet Optiq et controle anti-slippage."""
import pandas as pd
import analytics as an
import market_sync
from api.helpers import clean

def list_titres() -> list:
    snap = {str(x.get("ticker") or (x.get("referentiel") or {}).get("ticker") or "").upper(): x for x in market_sync.fetch_optiq_market_snapshot()}
    out = []
    for tk in an.load_tickers():
        s = snap.get(tk.upper(), {})
        out.append({"ticker": tk, "last": s.get("last"), "close": s.get("close"), "bid": s.get("bid"), "ask": s.get("ask"), "volume": s.get("quantity")})
    return clean(out)

def analyze_titre(ticker: str) -> dict:
    tk = ticker.strip().upper()
    df = an.load_prices(tk)
    ind = {}
    if not df.empty:
        c = df["close"]
        out = pd.DataFrame({"close": c, "sma20": an.sma(c, 20), "sma50": an.sma(c, 50), "rsi14": an.rsi(c)}).join(an.macd(c)).join(an.bollinger(c).add_prefix("bb_"))
        ind = out.iloc[-1].to_dict()
    snap = market_sync.fetch_optiq_market_snapshot()
    bk = next((x for x in snap if str(x.get("ticker") or (x.get("referentiel") or {}).get("ticker") or "").upper() == tk), {})
    bid, ask = float(bk.get("bid") or 0), float(bk.get("ask") or 0)
    spread_pct = round(((ask - bid) / bid * 100.0), 3) if (bid > 0 and ask > 0) else 0.0
    book = {"bid": bid, "bid_qty": int(bk.get("bidQty") or 0), "ask": ask, "ask_qty": int(bk.get("askQty") or 0), "static_min": bk.get("staticMin"), "static_max": bk.get("staticMax"), "spread_pct": spread_pct, "trade_state": bk.get("tradeState")}
    return clean({"ticker": tk, "indicators": ind, "order_book": book})
