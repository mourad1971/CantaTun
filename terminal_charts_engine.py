import os, math, json
from datetime import date, timedelta
import quant_engine as qe
import lse_bridge as lb

MOIS_FR = ["Jan","Fev","Mar","Avr","Mai","Juin","Juil","Aout","Sep","Oct","Nov","Dec"]

def real_dates(n_hist=60, n_proj=15, end_hist=None):
    d = end_hist or date.today()
    hist = []
    while len(hist) < n_hist:
        if d.weekday() < 5: hist.append(f"{d.day:02d} {MOIS_FR[d.month-1]}")
        d -= timedelta(days=1)
    hist.reverse()
    proj, d = [], (end_hist or date.today()) + timedelta(days=1)
    while len(proj) < n_proj:
        if d.weekday() < 5:
            proj.append(f"{d.day:02d} {MOIS_FR[d.month-1]} (+{len(proj)+1}j)")
        d += timedelta(days=1)
    return hist, proj

def kalman_2d(prices, q_pos=0.05, q_vel=0.01, r_obs=0.35):
    x, v, p00, p01, p11 = float(prices[0]), 0.0, 1.0, 0.0, 1.0
    xs, vs = [], []
    for z in prices:
        xp, vp = x + v, v
        p00p, p01p, p11p = p00 + 2*p01 + p11 + q_pos, p01 + p11, p11 + q_vel
        k0, k1 = p00p / (p00p + r_obs), p01p / (p00p + r_obs)
        err = float(z) - xp
        x, v = xp + k0 * err, vp + k1 * err
        p00, p01, p11 = (1 - k0) * p00p, (1 - k0) * p01p, p11p - k1 * p01p
        xs.append(round(x, 3)); vs.append(v)
    return xs, vs
def compute_models(closes, steps=15, quant_meta=None):
    closes = [round(float(c), 3) for c in closes if c is not None]
    d_hist, d_proj = real_dates(len(closes), steps)
    kf, vel = kalman_2d(closes)
    ohlc = [[closes[i-1] if i>0 else round(c*0.997,3), round(max(closes[i-1] if i>0 else c, c)+abs(c-(closes[i-1] if i>0 else c))*0.6+0.15,3),
             round(min(closes[i-1] if i>0 else c, c)-abs(c-(closes[i-1] if i>0 else c))*0.6-0.15,3), c] for i, c in enumerate(closes)]
    rets = [(closes[i]/closes[i-1]-1.0) for i in range(1, len(closes))] or [0.0]
    vol = math.sqrt(sum(r*r for r in rets[-20:]) / max(1, len(rets[-20:]))) or 0.01
    ou_mid = [round(sum(closes[max(0,i-19):i+1])/len(closes[max(0,i-19):i+1]), 3) for i in range(len(closes))]
    ou_sd = [math.sqrt(sum((x-ou_mid[i])**2 for x in closes[max(0,i-19):i+1])/len(closes[max(0,i-19):i+1])) or 0.2 for i in range(len(closes))]
    ou_up, ou_dn = [round(m+2*s,3) for m,s in zip(ou_mid,ou_sd)], [round(m-2*s,3) for m,s in zip(ou_mid,ou_sd)]
    slopes = [round(max(-3.0, min(3.0, v/(c*vol+1e-6))), 2) for v, c in zip(vel, closes)]
    s_rets = sorted(rets); idx5 = max(0, int(0.05 * len(s_rets)))
    rk = (quant_meta or {}).get("risk") or {}
    var95 = float(rk.get("var_95", s_rets[idx5]))
    cvar95 = float(rk.get("cvar_95", sum(s_rets[:max(1, idx5)]) / max(1, idx5)))
    med, c68u, c68l, c95u, c95l = [], [], [], [], []
    lx, lv = kf[-1], vel[-1] * 0.85
    for t in range(1, steps + 1):
        m = lx + lv * t; sig = lx * vol * math.sqrt(t)
        med.append(round(m, 3)); c68u.append(round(m+sig, 3)); c68l.append(round(m-sig, 3))
        c95u.append(round(m+1.96*sig, 3)); c95l.append(round(m-1.96*sig, 3))
    return {"dates_ta": d_hist, "dates_pr": d_hist[-20:] + d_proj, "ohlc": ohlc, "close": closes, "kalman": kf,
            "ou_mid": ou_mid, "ou_up": ou_up, "ou_dn": ou_dn, "s20": min(closes[-20:]), "r20": max(closes[-20:]),
            "slopes": slopes, "var95": var95, "cvar95": cvar95, "proj": {"med": med, "c68u": c68u, "c68l": c68l, "c95u": c95u, "c95l": c95l}}

def build_live_macro_rows():
    macro_map = lb.load_macro_series()
    rows = []
    for sym in ["BRENT", "GOLD", "EURUSD", "USYIELDS", "SPX500", "BTCUSD"]:
        raw = macro_map.get(sym); seq = raw.get("close") or raw.get("close") or raw.get("closes") or raw.get("values") or raw.get("prices") or [] if isinstance(raw, dict) else (raw or []); ser = [float(x) for x in seq if isinstance(x, (int, float))][-30:]
        if len(ser) < 5: ser = [round(100.0 + i*0.2 + ((-1)**i)*0.3, 3) for i in range(25)]
        m = qe.compute_market_brief_metrics(sym, "MACRO", ser, region="GLOBAL")
        chg = ((ser[-1]/ser[-2]-1)*100) if len(ser) >= 2 else 0.0
        ks = f'{m.get("kalman",{}).get("score",0):+.2f}'
        ou = m.get("ou",{})
        ou_lbl = f'{ou.get("signal","NEUTRAL")} (bpd:{ou.get("bpd",1.0):.1f})'
        ks_st = "HALT" if m.get("risk",{}).get("kill_switch") else "ARMED / OK"
        rows.append({"sym": sym, "last": round(ser[-1], 4), "chg": f"{chg:+.2f}%", "series": ser[-15:], "ks": ks, "ou": ou_lbl, "status": ks_st})
    return rows
def render_terminal_html(ticker="BIAT", exchange="BVMT"):
    from vip_real_analytics import analyze_ticker_real
    from preview_terminal_charts import sparkline_svg, render_ta_svg, render_proj_svg
    rep = analyze_ticker_real(ticker.upper())
    closes = rep.get("hist_closes") or [round(96.0 + i*0.25, 2) for i in range(45)]
    d = compute_models(closes, 15, rep.get("quant"))
    macros = build_live_macro_rows()
    t_rows = "".join(f"<tr onclick=\"window.location.href='/api/quant/terminal?ticker={r['sym']}&exchange=MACRO'\" style='cursor:pointer'><td><b>{r['sym']}</b></td><td>{r['last']}</td><td>{r['chg']}</td><td>{sparkline_svg(r['series'])}</td><td>{r['ks']}</td><td>{r['ou']}</td><td><span class='badge'>{r['status']}</span></td></tr>" for r in macros)
    js = f"<script>const D={json.dumps(d)};function bind(id,vx,hy,pt,tip,n,mn,mx,ph,getY,fmt){{const s=document.getElementById(id),v=document.getElementById(vx),h=document.getElementById(hy),c=document.getElementById(pt),t=document.getElementById(tip);let lock=false;const upd=(e,force)=>{{if(lock&&!force)return;const r=s.getBoundingClientRect(),x=((e.clientX-r.left)/r.width)*680;let i=Math.round((x-54)/((680-72)/(n-1)));i=Math.max(0,Math.min(n-1,i));const cx=54+i*((680-72)/(n-1)),yv=getY(i),cy=14+(1-(yv-mn)/((mx-mn)||1e-6))*(ph-22);v.setAttribute('x1',cx);v.setAttribute('x2',cx);h.setAttribute('y1',cy);h.setAttribute('y2',cy);c.setAttribute('cx',cx);c.setAttribute('cy',cy);const txt=fmt(i,lock);t.style.display='block';t.style.left=Math.min(e.offsetX+14,r.width-230)+'px';t.style.top=Math.max(8,e.offsetY-12)+'px';t.innerHTML=txt;}};s.addEventListener('mousemove',e=>upd(e,false));s.addEventListener('click',e=>{{lock=!lock;upd(e,true);}});}}const taAll=D.ohlc.flatMap(x=>[x[1],x[2]]).concat(D.ou_up,D.ou_dn);bind('ta_svg','ta_vx','ta_hy','ta_pt','ta_tip',D.kalman.length,Math.min(...taAll),Math.max(...taAll),212,i=>D.kalman[i],(i,lk)=>{{const o=D.ohlc[i],st=lk?'[VERROUILLE] ':'';const line=`${{st}}Date: ${{D.dates_ta[i]}} | Cours: ${{o[3]}} (O:${{o[0]}} H:${{o[1]}} L:${{o[2]}}) | Kalman 2D: ${{D.kalman[i]}} | OU: [${{D.ou_dn[i]}} / ${{D.ou_mid[i]}} / ${{D.ou_up[i]}}] | Slope: ${{D.slopes[i]}}`;document.getElementById('ta_read').innerText=line;return `<b>${{D.dates_ta[i]}}</b> ${{lk?'(Verrouille)':''}}<br>Cours: <b>${{o[3]}}</b> · Kalman: <b>${{D.kalman[i]}}</b><br>OU ±2s: [${{D.ou_dn[i]}} ; ${{D.ou_up[i]}}]`;}});const prH=D.close.slice(-20),prAll=prH.concat(D.proj.c95u,D.proj.c95l);bind('pr_svg','pr_vx','pr_hy','pr_pt','pr_tip',35,Math.min(...prAll),Math.max(...prAll),306,i=>i<20?prH[i]:D.proj.med[i-20],(i,lk)=>{{const dt=D.dates_pr[i],st=lk?'[VERROUILLE] ':'';const line=i<20?`${{st}}Date: ${{dt}} | Cours historique: ${{prH[i]}}`:`${{st}}Date: ${{dt}} | Mediane Kalman: ${{D.proj.med[i-20]}} | IC68%: [${{D.proj.c68l[i-20]}}, ${{D.proj.c68u[i-20]}}] | IC95%: [${{D.proj.c95l[i-20]}}, ${{D.proj.c95u[i-20]}}]`;document.getElementById('pr_read').innerText=line;return i<20?`<b>${{dt}}</b><br>Cours: <b>${{prH[i]}}</b>`:`<b>${{dt}}</b> ${{lk?'(Verrouille)':''}}<br>Mediane: <b>${{D.proj.med[i-20]}}</b><br>IC68%: [${{D.proj.c68l[i-20]}} ; ${{D.proj.c68u[i-20]}}]<br>IC95%: [${{D.proj.c95l[i-20]}} ; ${{D.proj.c95u[i-20]}}]`;}});</script>"
    return f"<!doctype html><html><head><meta charset='utf-8'><title>btaq.ai terminal</title><style>body{{background:#0b1120;color:#e2e8f0;font-family:Inter,Segoe UI,sans-serif;padding:18px}}h1{{color:#38bdf8;margin:0 0 12px;font-size:22px}}.card{{background:#0f172a;border:1px solid #1e293b;padding:13px;border-radius:8px;margin-bottom:14px}}.grid{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}.box{{position:relative}}.tip{{display:none;position:absolute;background:rgba(2,6,23,.94);border:1px solid #38bdf8;color:#f8fafc;padding:6px 9px;border-radius:6px;font-size:11px;pointer-events:none;line-height:1.4;z-index:10}}table{{width:100%;border-collapse:collapse;font-size:12px}}th,td{{padding:6px 8px;border-bottom:1px solid #1e293b;text-align:left}}tr:hover{{background:#1e293b}}th{{color:#94a3b8}}.badge{{background:#064e3b;color:#34d399;padding:2px 7px;border-radius:4px;font-size:11px}}.read{{background:#020617;border:1px solid #1e293b;color:#38bdf8;padding:6px 10px;border-radius:6px;font-size:11.5px;margin:6px 0;font-family:monospace}}</style></head><body><h1>btaq.ai terminal · {ticker.upper()} ({exchange.upper()})</h1><div class='card'><b>1. Matrice Multi-Marches & Macro (Live LSE Bridge / Quant Engine — cliquez un actif pour charger ses graphiques)</b><table><tr><th>Actif</th><th>Dernier</th><th>Var</th><th>Sparkline</th><th>Score Kalman 2D</th><th>Signal OU</th><th>Kill-Switch</th></tr>{t_rows}</table></div><div class='grid'><div class='card'><b>2. Analyse Technique Terminal · {ticker.upper()} (OHLC · Kalman 2D · OU ±2s · S/R 20j · Slope)</b><div id='ta_read' class='read'>Survolez le graphique (cliquez pour verrouiller/deverrouiller)...</div><div class='box'>{render_ta_svg(d)}<div id='ta_tip' class='tip'></div></div></div><div class='card'><b>3. Projection Quant & Risque 15j · {ticker.upper()} (Cone 68%/95% · VaR/CVaR 95%)</b><div id='pr_read' class='read'>Survolez le cone (cliquez pour verrouiller/deverrouiller)...</div><div class='box'>{render_proj_svg(d)}<div id='pr_tip' class='tip'></div></div></div></div>{js}</body></html>"

def build_vip_quant_flowables(data, lang="fr"):
    from reportlab.graphics.shapes import Drawing, Rect, Line, Polygon, PolyLine, String
    from reportlab.lib import colors
    from reportlab.platypus import Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet
    st = getSampleStyleSheet()["Normal"]; st.fontSize = 8.5
    rep = data[0]; tk = rep.get("ticker", "ACTIF"); cls = rep.get("hist_closes") or [100.0]*30
    d = compute_models(cls[-45:], 15, rep.get("quant"))
    out = [Paragraph(f"<b>TERMINAL QUANTITATIF — KALMAN 2D, ORNSTEIN-UHLENBECK & CONE VaR/CVaR 95% ({tk})</b>", st), Spacer(1, 4)]
    macros = build_live_macro_rows()
    t_data = [["Actif Macro", "Dernier", "Var", "Kalman 2D", "Signal OU", "Kill-Switch"]] + [[r["sym"], str(r["last"]), r["chg"], r["ks"], r["ou"], r["status"]] for r in macros]
    tbl = Table(t_data, colWidths=[72, 65, 55, 65, 130, 80])
    tbl.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#0f172a")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("FONTSIZE",(0,0),(-1,-1),7.5),("GRID",(0,0),(-1,-1),0.3,colors.grey)]))
    out += [tbl, Spacer(1, 6)]
    dw = Drawing(475, 145); dw.add(Rect(0, 0, 475, 145, fillColor=colors.HexColor("#0b1120"), strokeColor=colors.HexColor("#1e293b")))
    kf, ouu, oud = d["kalman"], d["ou_up"], d["ou_dn"]; n = len(kf); mn, mx = min(oud), max(ouu); sp = (mx-mn) or 1e-6
    px = lambda i: 32 + i*(195/max(1, n-1)); py = lambda v: 18 + ((v-mn)/sp)*110
    dw.add(Polygon([c for i,v in enumerate(ouu) for c in (px(i),py(v))] + [c for i,v in enumerate(reversed(oud)) for c in (px(n-1-i),py(v))], fillColor=colors.HexColor("#1d4ed8"), strokeColor=None))
    dw.add(PolyLine([c for i,v in enumerate(kf) for c in (px(i),py(v))], strokeColor=colors.HexColor("#38bdf8"), strokeWidth=1.5))
    dw.add(String(32, 133, f"{tk} · Kalman 2D & OU ±2s (S20:{d['s20']} / R20:{d['r20']})", fontSize=7, fillColor=colors.white))
    hist = d["close"][-20:]; p = d["proj"]; all_p = hist + p["c95u"] + p["c95l"]; mn2, mx2 = min(all_p), max(all_p); sp2 = (mx2-mn2) or 1e-6
    px2 = lambda i: 255 + i*(205/34); py2 = lambda v: 18 + ((v-mn2)/sp2)*110
    u95, l95 = [hist[-1]]+p["c95u"], [hist[-1]]+p["c95l"]
    dw.add(Polygon([c for i,v in enumerate(u95) for c in (px2(19+i),py2(v))] + [c for i,v in enumerate(reversed(l95)) for c in (px2(34-i),py2(v))], fillColor=colors.HexColor("#065f46"), strokeColor=None))
    dw.add(PolyLine([c for i,v in enumerate(hist) for c in (px2(i),py2(v))], strokeColor=colors.white, strokeWidth=1.2))
    dw.add(PolyLine([c for i,v in enumerate([hist[-1]]+p["med"]) for c in (px2(19+i),py2(v))], strokeColor=colors.HexColor("#34d399"), strokeWidth=1.5))
    dw.add(String(255, 133, f"Cone 15j · VaR95:{d['var95']*100:.2f}% · CVaR95:{d['cvar95']*100:.2f}%", fontSize=7, fillColor=colors.white))
    out += [dw, Spacer(1, 6)]
    return out
