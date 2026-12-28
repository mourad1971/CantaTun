import json, os, webbrowser
import quant_engine, lse_bridge, quant_brief_formatter

def build_dataset():
    macros = lse_bridge.load_macro_series()
    assets = []
    for sym, reg, ccy in [("BRENT","LONDON","USD"),("GOLD","LONDON","USD"),("SPX500","US","USD"),("BTCUSD","CRYPTO","USDT"),("EURUSD","EUROPE","USD")]:
        cl = macros.get(sym, {}).get("close", [])[-80:]
        if len(cl) >= 10:
            m = quant_engine.compute_market_brief_metrics(sym, reg, cl, region=reg, currency=ccy)
            m["series"] = [round(x, 4) for x in cl[-40:]]
            assets.append(m)
    biat_cl = [96.0 + i*0.28 + ((-1)**i)*0.35 for i in range(45)]
    biat = quant_engine.compute_market_brief_metrics("BIAT", "BVMT", biat_cl, region="MEA", currency="TND")
    biat["series"] = [round(x, 3) for x in biat_cl[-40:]]
    assets.insert(0, biat)
    brief = quant_brief_formatter.build_quant_social_context({"code":"BVMT","index_name":"TUNINDEX","cur":"TND","rows":[{"close":x} for x in biat_cl]})
    return {"assets": assets, "brief": brief}
def spark(vals, w=130, h=30, col="#38bdf8"):
    mn, mx = min(vals), max(vals); sp = (mx - mn) or 1e-6
    pts = " ".join(f"{i*(w/(len(vals)-1)):.1f},{h-((v-mn)/sp)*(h-4)-2:.1f}" for i, v in enumerate(vals))
    return f'<svg width="{w}" height="{h}"><polyline fill="none" stroke="{col}" stroke-width="2" points="{pts}"/></svg>'

def render_html(out_path="exports/quant_visual_preview.html"):
    os.makedirs(os.path.dirname(out_path), exist_ok=True); d = build_dataset(); rows_html = ""
    for a in d["assets"]:
        k, ou, rk, lv = a["kalman"], a["ou"], a["risk"], a["levels"]
        c = "#22c55e" if k["direction"]=="BULLISH" else ("#ef4444" if k["direction"]=="BEARISH" else "#94a3b8")
        rows_html += f"<tr><td><b>{a['ticker']}</b> <small>{a['exchange']} ({a['region']})</small></td><td>{a['now']['price']} {a['currency']}</td><td>{spark(a['series'], col=c)}</td><td style='color:{c};font-weight:700'>{k['direction']} ({k['score']})</td><td>{ou['signal']} (z={ou['z_score']})</td><td>{lv['support_20']} / {lv['resistance_20']}</td><td>VaR {rk['var_95_pct']}% · <b>{rk['status']}</b></td></tr>"
    html = f"<!doctype html><html><head><meta charset='utf-8'><title>bTAQ.AI x LSE Terminal Preview</title><style>body{{background:#0b1120;color:#e2e8f0;font-family:Inter,Segoe UI,sans-serif;padding:24px}}h1{{color:#38bdf8;margin:0 0 6px}}table{{width:100%;border-collapse:collapse;background:#0f172a;border:1px solid #1e293b;margin-top:16px}}th,td{{padding:10px 12px;border-bottom:1px solid #1e293b;text-align:left;font-size:13px}}th{{background:#1e293b;color:#94a3b8;text-transform:uppercase;font-size:11px}}.box{{background:#0f172a;border-left:4px solid #38bdf8;padding:14px;margin-top:18px;font-size:13px;line-height:1.5}}</style></head><body><h1>βTAQ.AI — Apercu Quant Terminal (Kalman 2D · OU · Risk · Macro)</h1><div style='color:#94a3b8;font-size:13px'>Architecture multi-marches : MEA · US · LONDON · EUROPE · CRYPTO · ASIA · AUSTRALIA · AUSTRIA · SOUTH AMERICA</div><table><thead><tr><th>Actif / Marche</th><th>Dernier</th><th>Courbe 40j</th><th>Kalman 2D</th><th>Mean-Reversion OU</th><th>Niveaux 20j (Sup/Res)</th><th>Risque & Kill-Switch</th></tr></thead><tbody>{rows_html}</tbody></table><div class='box'><b>Briefing Social Institutionnel (Now / Why / Levels) :</b><br>{d['brief']['editorial_guide']}</div></body></html>"
    with open(out_path, "w", encoding="utf-8") as f: f.write(html)
    webbrowser.open("file:///" + os.path.abspath(out_path).replace("\\", "/"))

if __name__ == "__main__": render_html()
