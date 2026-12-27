from fastapi import APIRouter, HTTPException, Query
import quant_engine
import lse_bridge

router = APIRouter(prefix="/api/quant", tags=["Quant Engine"])

from fastapi.responses import HTMLResponse
from terminal_charts_engine import render_terminal_html
@router.get("/terminal", response_class=HTMLResponse)
def quant_terminal_view(ticker: str = "BIAT", exchange: str = "BVMT"): return HTMLResponse(render_terminal_html(ticker, exchange))
@router.get("/macro/overview")
def macro_overview():
    macros = lse_bridge.load_macro_series()
    summary = {}
    for sym, data in macros.items():
        cl = data["close"]
        if len(cl) >= 2:
            chg = round(((cl[-1] / cl[-2]) - 1.0) * 100.0, 2)
            summary[sym] = {"last": round(cl[-1], 4), "chg_1d_pct": chg, "bars": len(cl)}
    return {"status": "ok", "macros": summary}



@router.get("/{ticker}")
def get_ticker_quant(ticker: str, exchange: str = Query("BVMT"), region: str = Query(None)):
    from vip_real_analytics import analyze_ticker_real
    rep = analyze_ticker_real(ticker.upper())
    closes = rep.get("hist_closes") or []
    if len(closes) < 5:
        raise HTTPException(status_code=404, detail=f"Historique insuffisant pour {ticker}")
    reg, ccy, _ = lse_bridge.GLOBAL_EXCHANGE_REGISTRY.get(exchange.upper(), (region or "MEA", "TND", "1d"))
    metrics = quant_engine.compute_market_brief_metrics(ticker.upper(), exchange.upper(), closes, region=region or reg, currency=ccy)
    return {"status": "ok", "ticker": ticker.upper(), "exchange": exchange.upper(), "quant": metrics}
