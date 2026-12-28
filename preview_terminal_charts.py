import os, math, json, webbrowser
from datetime import date, timedelta

MOIS_FR = ["Jan","Fev","Mar","Avr","Mai","Juin","Juil","Aout","Sep","Oct","Nov","Dec"]

def real_dates(n_hist=45, n_proj=15, end_hist=date(2026, 12, 24)):
    hist = []
    d = end_hist
    while len(hist) < n_hist:
        if d.weekday() < 5:
            hist.append(f"{d.day:02d} {MOIS_FR[d.month-1]}")
        d -= timedelta(days=1)
    hist.reverse()
    proj, d = [], end_hist + timedelta(days=1)
    while len(proj) < n_proj:
        if d.weekday() < 5:
            k = len(proj) + 1
            lbl = f"{d.day:02d} {MOIS_FR[d.month-1]} (+{k}j)"
            proj.append(lbl)
        d += timedelta(days=1)
    return hist, proj

def kalman_2d(prices, q_pos=0.05, q_vel=0.01, r_obs=0.35):
    x, v, p00, p01, p11 = prices[0], 0.0, 1.0, 0.0, 1.0
    xs, vs = [], []
    for z in prices:
        xp, vp = x + v, v
        p00p, p01p, p11p = p00 + 2*p01 + p11 + q_pos, p01 + p11, p11 + q_vel
        k0, k1 = p00p / (p00p + r_obs), p01p / (p00p + r_obs)
        err = z - xp
        x, v = xp + k0 * err, vp + k1 * err
        p00, p01, p11 = (1 - k0) * p00p, (1 - k0) * p01p, p11p - k1 * p01p
        xs.append(round(x, 2)); vs.append(v)
    return xs, vs
def sparkline_svg(vals, col="#38bdf8", w=86, h=22):
    mn, mx = min(vals), max(vals); sp = (mx - mn) or 1e-6
    pts = " ".join(f"{i*(w/(len(vals)-1)):.1f},{h-3-((v-mn)/sp)*(h-6):.1f}" for i, v in enumerate(vals))
    return f'<svg width="{w}" height="{h}"><polyline fill="none" stroke="{col}" stroke-width="1.6" points="{pts}"/></svg>'

def compute_models(closes, steps=15):
    d_hist, d_proj = real_dates(len(closes), steps)
    kf, vel = kalman_2d(closes)
    ohlc = []
    for i, c in enumerate(closes):
        o = closes[i-1] if i > 0 else round(c * 0.997, 2)
        wig = round(abs(c - o) * 0.65 + 0.22, 2)
        ohlc.append([o, round(max(o, c) + wig, 2), round(min(o, c) - wig, 2), round(c, 2)])
    rets = [(closes[i]/closes[i-1]-1.0) for i in range(1, len(closes))]
    vol = math.sqrt(sum(r*r for r in rets[-20:]) / 20.0) or 0.01
    ou_mid = [round(sum(closes[max(0,i-19):i+1])/len(closes[max(0,i-19):i+1]), 2) for i in range(len(closes))]
    ou_sd = [math.sqrt(sum((x-ou_mid[i])**2 for x in closes[max(0,i-19):i+1])/len(closes[max(0,i-19):i+1])) or 0.3 for i in range(len(closes))]
    ou_up = [round(m + 2*s, 2) for m, s in zip(ou_mid, ou_sd)]
    ou_dn = [round(m - 2*s, 2) for m, s in zip(ou_mid, ou_sd)]
    slopes = [round(max(-3.0, min(3.0, v / (c * vol + 1e-6))), 2) for v, c in zip(vel, closes)]
    s_rets = sorted(rets); idx5 = max(0, int(0.05 * len(s_rets)))
    var95, cvar95 = s_rets[idx5], sum(s_rets[:max(1, idx5)]) / max(1, idx5)
    med, c68u, c68l, c95u, c95l = [], [], [], [], []
    lx, lv = kf[-1], vel[-1] * 0.85
    for t in range(1, steps + 1):
        m = lx + lv * t; sig = lx * vol * math.sqrt(t)
        med.append(round(m, 2)); c68u.append(round(m + sig, 2)); c68l.append(round(m - sig, 2))
        c95u.append(round(m + 1.96*sig, 2)); c95l.append(round(m - 1.96*sig, 2))
    return {"dates_ta": d_hist, "dates_pr": d_hist[-20:] + d_proj, "ohlc": ohlc, "close": closes,
            "kalman": kf, "ou_mid": ou_mid, "ou_up": ou_up, "ou_dn": ou_dn, "s20": min(closes[-20:]),
            "r20": max(closes[-20:]), "slopes": slopes, "var95": var95, "cvar95": cvar95,
            "proj": {"med": med, "c68u": c68u, "c68l": c68l, "c95u": c95u, "c95l": c95l}}
def render_ta_svg(d, w=680, h=330):
    ohlc, kf, oum, ouu, oud, sl, dts = d["ohlc"], d["kalman"], d["ou_mid"], d["ou_up"], d["ou_dn"], d["slopes"], d["dates_ta"]
    n = len(kf); ph = 212; all_v = [x[1] for x in ohlc] + [x[2] for x in ohlc] + ouu + oud
    mn, mx = min(all_v), max(all_v); sp = (mx - mn) or 1e-6
    px = lambda i: 54 + i * ((w - 72) / max(1, n - 1)); py = lambda v: 14 + (1 - (v - mn) / sp) * (ph - 22)
    svg = f'<svg id="ta_svg" viewBox="0 0 {w} {h}" width="100%" style="cursor:crosshair">'
    for k in range(5):
        yv = mn + k * (sp / 4); y = py(yv)
        svg += f'<line x1="54" y1="{y:.1f}" x2="{w-18}" y2="{y:.1f}" stroke="#1e293b"/><text x="4" y="{y+3:.1f}" fill="#94a3b8" font-size="9.5">{yv:.2f}</text>'
    for i in range(0, n, 8):
        x = px(i)
        svg += f'<line x1="{x:.1f}" y1="14" x2="{x:.1f}" y2="{h-22}" stroke="#1e293b" stroke-dasharray="2,3"/><text x="{x-16:.1f}" y="{h-5}" fill="#94a3b8" font-size="9.5">{dts[i]}</text>'
    pts = " ".join(f"{px(i):.1f},{py(v):.1f}" for i, v in enumerate(ouu)) + " " + " ".join(f"{px(n-1-i):.1f},{py(v):.1f}" for i, v in enumerate(reversed(oud)))
    svg += f'<polygon points="{pts}" fill="#38bdf8" fill-opacity="0.12"/>'
    for yv, col in [(d["r20"], "#ef4444"), (d["s20"], "#22c55e")]:
        svg += f'<line x1="54" y1="{py(yv):.1f}" x2="{w-18}" y2="{py(yv):.1f}" stroke="{col}" stroke-dasharray="3,3"/>'
    for i, (o, hi, lo, c) in enumerate(ohlc):
        col = "#22c55e" if c >= o else "#ef4444"; x = px(i)
        svg += f'<line x1="{x:.1f}" y1="{py(hi):.1f}" x2="{x:.1f}" y2="{py(lo):.1f}" stroke="{col}"/>'
        y1, y2 = min(py(o), py(c)), max(py(o), py(c))
        svg += f'<rect x="{x-3:.1f}" y="{y1:.1f}" width="6" height="{max(2.0, y2-y1):.1f}" fill="{col}"/>'
    for arr, col, dash in [(kf, "#38bdf8", ""), (oum, "#f59e0b", "4,3")]:
        svg += f'<polyline fill="none" stroke="{col}" stroke-width="2" stroke-dasharray="{dash}" points="' + " ".join(f"{px(i):.1f},{py(v):.1f}" for i, v in enumerate(arr)) + '"/>'
    by0 = 268; svg += f'<line x1="54" y1="{by0}" x2="{w-18}" y2="{by0}" stroke="#334155"/><text x="4" y="{by0+3}" fill="#94a3b8" font-size="9">Slope</text>'
    for i, s in enumerate(sl):
        bh = (abs(s)/3.0)*32; y = by0 - bh if s >= 0 else by0
        svg += f'<rect x="{px(i)-2.5:.1f}" y="{y:.1f}" width="5" height="{bh:.1f}" fill="{"#22c55e" if s>=0 else "#ef4444"}"/>'
    svg += f'<line id="ta_vx" x1="54" y1="14" x2="54" y2="{h-22}" stroke="#f8fafc" stroke-dasharray="3,2"/><line id="ta_hy" x1="54" y1="100" x2="{w-18}" y2="100" stroke="#64748b" stroke-dasharray="2,3"/><circle id="ta_pt" cx="54" cy="100" r="4.5" fill="#38bdf8" stroke="#fff" stroke-width="1.5"/></svg>'
    return svg
def render_proj_svg(d, w=680, h=330):
    hist = d["close"][-20:]; p = d["proj"]; dts = d["dates_pr"]; n = 35; last = hist[-1]
    s_h = hist + [None]*15; s_m = [None]*19 + [last] + p["med"]
    u68, l68 = [None]*19 + [last] + p["c68u"], [None]*19 + [last] + p["c68l"]
    u95, l95 = [None]*19 + [last] + p["c95u"], [None]*19 + [last] + p["c95l"]
    var_lvl, cvar_lvl = round(last*(1+d["var95"]), 2), round(last*(1+d["cvar95"]), 2)
    all_v = hist + p["c95u"] + p["c95l"] + [var_lvl, cvar_lvl]; mn, mx = min(all_v), max(all_v); sp = (mx - mn) or 1e-6
    px = lambda i: 54 + i * ((w - 72) / (n - 1)); py = lambda v: 14 + (1 - (v - mn) / sp) * (h - 38)
    svg = f'<svg id="pr_svg" viewBox="0 0 {w} {h}" width="100%" style="cursor:crosshair">'
    for k in range(5):
        yv = mn + k*(sp/4); y = py(yv)
        svg += f'<line x1="54" y1="{y:.1f}" x2="{w-18}" y2="{y:.1f}" stroke="#1e293b"/><text x="4" y="{y+3:.1f}" fill="#94a3b8" font-size="9.5">{yv:.2f}</text>'
    for idx, lbl in [(0, dts[0].split(" (")[0]), (9, dts[9].split(" (")[0]), (19, dts[19].split(" (")[0]), (27, "+8j"), (34, "+15j")]:
        x = px(idx)
        svg += f'<line x1="{x:.1f}" y1="14" x2="{x:.1f}" y2="{h-24}" stroke="#1e293b" stroke-dasharray="2,3"/><text x="{x-14:.1f}" y="{h-6}" fill="#94a3b8" font-size="9.5">{lbl}</text>'
    for u, l, col in [(u95, l95, "#22c55e"), (u68, l68, "#38bdf8")]:
        pts = " ".join(f"{px(i):.1f},{py(v):.1f}" for i, v in enumerate(u) if v is not None) + " " + " ".join(f"{px(n-1-i):.1f},{py(v):.1f}" for i, v in enumerate(reversed(l)) if v is not None)
        svg += f'<polygon points="{pts}" fill="{col}" fill-opacity="0.16"/>'
    for yv, col in [(var_lvl, "#f59e0b"), (cvar_lvl, "#ef4444")]:
        svg += f'<line x1="{px(19):.1f}" y1="{py(yv):.1f}" x2="{w-18}" y2="{py(yv):.1f}" stroke="{col}" stroke-dasharray="4,3"/>'
    for arr, col, dash in [(s_h, "#e2e8f0", ""), (s_m, "#22c55e", "4,3")]:
        svg += f'<polyline fill="none" stroke="{col}" stroke-width="2" stroke-dasharray="{dash}" points="' + " ".join(f"{px(i):.1f},{py(v):.1f}" for i, v in enumerate(arr) if v is not None) + '"/>'
    svg += f'<line id="pr_vx" x1="{px(19):.1f}" y1="14" x2="{px(19):.1f}" y2="{h-24}" stroke="#f8fafc" stroke-dasharray="3,2"/><line id="pr_hy" x1="54" y1="{py(last):.1f}" x2="{w-18}" y2="{py(last):.1f}" stroke="#64748b" stroke-dasharray="2,3"/><circle id="pr_pt" cx="{px(19):.1f}" cy="{py(last):.1f}" r="4.5" fill="#22c55e" stroke="#fff" stroke-width="1.5"/></svg>'
    return svg

def render_all(out_path="exports/terminal_charts_preview.html"):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    cl = [round(96.0 + i*0.26 + ((-1)**i)*0.55 + math.sin(i/3.0)*1.1, 2) for i in range(45)]
    d = compute_models(cl, 15)
    macros = [("BRENT",74.85,"+0.82%",[73.9,74.1,74.0,74.5,74.85],"+0.68","MEAN_REV (bpd:1.2)","ARMED / OK"),
              ("GOLD",2684.0,"+0.45%",[2665,2670,2668,2679,2684],"+0.81","TREND_UP (bpd:0.9)","ARMED / OK"),
              ("EURUSD",1.0842,"-0.18%",[1.088,1.087,1.086,1.085,1.0842],"-0.42","OU_SHORT (bpd:1.4)","ARMED / OK"),
              ("USYIELDS",4.28,"+0.11%",[4.21,4.23,4.25,4.27,4.28],"+0.54","NEUTRAL (bpd:0.7)","ARMED / OK"),
              ("SPX500",6042.5,"+0.64%",[5995,6010,6018,6030,6042.5],"+0.88","TREND_UP (bpd:1.1)","ARMED / OK"),
              ("BTCUSD",97450.0,"-1.35%",[99200,98900,98100,97800,97450],"-0.61","GUARD_BPD>=2","WATCH")]
    rows = "".join(f"<tr onclick=\"document.getElementById('mac_info').innerText='Actif : {a} | Cours : {p} ({chg}) | Score Kalman 2D : {ks} | Signal OU : {ou} | Kill-Switch : {ks_st}'\" style='cursor:pointer'><td><b>{a}</b></td><td>{p}</td><td>{chg}</td><td>{sparkline_svg(sp)}</td><td>{ks}</td><td>{ou}</td><td><span class='badge'>{ks_st}</span></td></tr>" for a,p,chg,sp,ks,ou,ks_st in macros)
    js = f"<script>const D={json.dumps(d)};function bind(id,vx,hy,pt,tip,n,mn,mx,ph,getY,fmt){{const s=document.getElementById(id),v=document.getElementById(vx),h=document.getElementById(hy),c=document.getElementById(pt),t=document.getElementById(tip);let lock=false;const upd=(e,force)=>{{if(lock&&!force)return;const r=s.getBoundingClientRect(),x=((e.clientX-r.left)/r.width)*680;let i=Math.round((x-54)/((680-72)/(n-1)));i=Math.max(0,Math.min(n-1,i));const cx=54+i*((680-72)/(n-1)),yv=getY(i),cy=14+(1-(yv-mn)/((mx-mn)||1e-6))*(ph-22);v.setAttribute('x1',cx);v.setAttribute('x2',cx);h.setAttribute('y1',cy);h.setAttribute('y2',cy);c.setAttribute('cx',cx);c.setAttribute('cy',cy);const txt=fmt(i,lock);t.style.display='block';t.style.left=Math.min(e.offsetX+14,r.width-230)+'px';t.style.top=Math.max(8,e.offsetY-12)+'px';t.innerHTML=txt;}};s.addEventListener('mousemove',e=>upd(e,false));s.addEventListener('click',e=>{{lock=!lock;upd(e,true);}});}}const taAll=D.ohlc.flatMap(x=>[x[1],x[2]]).concat(D.ou_up,D.ou_dn);bind('ta_svg','ta_vx','ta_hy','ta_pt','ta_tip',D.kalman.length,Math.min(...taAll),Math.max(...taAll),212,i=>D.kalman[i],(i,lk)=>{{const o=D.ohlc[i],st=lk?'[VERROUILLE] ':'';const line=`${{st}}Date: ${{D.dates_ta[i]}} | Cours: ${{o[3]}} (O:${{o[0]}} H:${{o[1]}} L:${{o[2]}}) | Kalman 2D: ${{D.kalman[i]}} | OU: [${{D.ou_dn[i]}} / ${{D.ou_mid[i]}} / ${{D.ou_up[i]}}] | Slope: ${{D.slopes[i]}}`;document.getElementById('ta_read').innerText=line;return `<b>${{D.dates_ta[i]}}</b> ${{lk?'(Verrouille)':''}}<br>Cours: <b>${{o[3]}}</b> · Kalman: <b>${{D.kalman[i]}}</b><br>OU ±2s: [${{D.ou_dn[i]}} ; ${{D.ou_up[i]}}]`;}});const prH=D.close.slice(-20),prAll=prH.concat(D.proj.c95u,D.proj.c95l);bind('pr_svg','pr_vx','pr_hy','pr_pt','pr_tip',35,Math.min(...prAll),Math.max(...prAll),306,i=>i<20?prH[i]:D.proj.med[i-20],(i,lk)=>{{const dt=D.dates_pr[i],st=lk?'[VERROUILLE] ':'';const line=i<20?`${{st}}Date: ${{dt}} | Cours historique: ${{prH[i]}}`:`${{st}}Date: ${{dt}} | Mediane Kalman: ${{D.proj.med[i-20]}} | IC68%: [${{D.proj.c68l[i-20]}}, ${{D.proj.c68u[i-20]}}] | IC95%: [${{D.proj.c95l[i-20]}}, ${{D.proj.c95u[i-20]}}]`;document.getElementById('pr_read').innerText=line;return i<20?`<b>${{dt}}</b><br>Cours: <b>${{prH[i]}}</b>`:`<b>${{dt}}</b> ${{lk?'(Verrouille)':''}}<br>Mediane: <b>${{D.proj.med[i-20]}}</b><br>IC68%: [${{D.proj.c68l[i-20]}} ; ${{D.proj.c68u[i-20]}}]<br>IC95%: [${{D.proj.c95l[i-20]}} ; ${{D.proj.c95u[i-20]}}]`;}});</script>"
    html = f"<!doctype html><html><head><meta charset='utf-8'><title>btaq.ai terminal</title><style>body{{background:#0b1120;color:#e2e8f0;font-family:Inter,Segoe UI,sans-serif;padding:18px}}h1{{color:#38bdf8;margin:0 0 12px;font-size:22px}}.card{{background:#0f172a;border:1px solid #1e293b;padding:13px;border-radius:8px;margin-bottom:14px}}.grid{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}.box{{position:relative}}.tip{{display:none;position:absolute;background:rgba(2,6,23,.94);border:1px solid #38bdf8;color:#f8fafc;padding:6px 9px;border-radius:6px;font-size:11px;pointer-events:none;line-height:1.4;z-index:10}}table{{width:100%;border-collapse:collapse;font-size:12px}}th,td{{padding:6px 8px;border-bottom:1px solid #1e293b;text-align:left}}tr:hover{{background:#1e293b}}th{{color:#94a3b8}}.badge{{background:#064e3b;color:#34d399;padding:2px 7px;border-radius:4px;font-size:11px}}.read{{background:#020617;border:1px solid #1e293b;color:#38bdf8;padding:6px 10px;border-radius:6px;font-size:11.5px;margin:6px 0;font-family:monospace}}</style></head><body><h1>btaq.ai terminal</h1><div class='card'><b>1. Matrice Multi-Marches & Macro</b><div id='mac_info' class='read'>Cliquez sur une ligne du tableau pour inspecter l'actif...</div><table><tr><th>Actif</th><th>Dernier</th><th>Var</th><th>Sparkline</th><th>Score Kalman 2D</th><th>Signal OU</th><th>Kill-Switch</th></tr>{rows}</table></div><div class='grid'><div class='card'><b>2. Analyse Technique Terminal (OHLC · Kalman 2D · OU ±2s · S/R 20j · Slope)</b><div id='ta_read' class='read'>Survolez le graphique (cliquez pour verrouiller/deverrouiller le reticule)...</div><div class='box'>{render_ta_svg(d)}<div id='ta_tip' class='tip'></div></div></div><div class='card'><b>3. Projection Quant & Risque 15j (Cone 68%/95% · VaR/CVaR 95%)</b><div id='pr_read' class='read'>Survolez le cone de projection (cliquez pour verrouiller/deverrouiller)...</div><div class='box'>{render_proj_svg(d)}<div id='pr_tip' class='tip'></div></div></div></div>{js}</body></html>"
    with open(out_path, "w", encoding="utf-8") as f: f.write(html)
    webbrowser.open("file:///" + os.path.abspath(out_path).replace("\\", "/"))

if __name__ == "__main__": render_all()
