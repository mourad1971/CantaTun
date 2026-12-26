import quant_engine
import lse_bridge

def build_quant_social_context(d, cross=None, lang="fr"):
    ex = str(d.get("code", "BVMT")).upper()
    reg, ccy, _ = lse_bridge.GLOBAL_EXCHANGE_REGISTRY.get(ex, ("MEA", d.get("cur", "TND"), "1d"))
    rows = d.get("rows") or []
    closes = [float(r["close"]) for r in rows if r.get("close") and float(r["close"]) > 0]
    q_sig = quant_engine.compute_market_brief_metrics(d.get("index_name", ex), ex, closes[-60:], region=reg, currency=ccy) if len(closes) >= 5 else {}
    macros = lse_bridge.load_macro_series(("BRENT", "GOLD", "EURUSD", "USYIELDS"))
    m_snap = {}
    for sym, m in macros.items():
        cl = m["close"]
        if len(cl) >= 2:
            m_snap[sym] = f"{round(cl[-1], 2)} ({round(((cl[-1]/cl[-2])-1)*100, 2):+.2f}%)"
    k = q_sig.get("kalman", {})
    lv = q_sig.get("levels", {})
    guide = (
        "Structure obligatoire Now / Why / Levels : "
        f"Now (indice/prix & Kalman {k.get('direction','NEUTRAL')} {k.get('score',0)}/100), "
        f"Why (flux locaux + macro {m_snap}), "
        f"Levels (Support {lv.get('support_20','N/A')} / Resistance {lv.get('resistance_20','N/A')} {ccy})."
    )
    return {"region": reg, "currency": ccy, "kalman": k, "ou": q_sig.get("ou", {}), "levels": lv, "macro": m_snap, "editorial_guide": guide}
