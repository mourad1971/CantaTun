import math, os, webbrowser
import numpy as np
import quant_engine, lse_bridge

def compute_ta_and_projection(closes, steps=15):
    c = np.asarray(closes, dtype=float)
    z = np.log(c); lvl, vel, p11, p12, p22 = z[0], 0.0, 1.0, 0.0, 1.0
    k_line = []
    for x in z:
        lvl += vel; p11, p12, p22 = p11+2*p12+p22+1e-4, p12+p22, p22+1e-4
        s = 1.0/(p11+1.0); k1, k2 = p11*s, p12*s; e = x - lvl
        lvl += k1*e; vel += k2*e; p11, p12, p22 = p11-k1*p11, p12-k1*p12, p22-k2*p22
        k_line.append(round(math.exp(lvl), 3))
    mu = [round(float(np.mean(c[max(0,i-11):i+1])), 3) for i in range(len(c))]
    sd = [float(np.std(c[max(0,i-11):i+1])) or 0.5 for i in range(len(c))]
    up = [round(m + 2*s, 3) for m, s in zip(mu, sd)]
    dn = [round(m - 2*s, 3) for m, s in zip(mu, sd)]
    sig = float(np.std(np.diff(z))) or 0.01
    h = np.arange(1, steps + 1)
    med = [round(float(c[-1] * math.exp(vel * t)), 3) for t in h]
    c68_u = [round(m * math.exp(sig * math.sqrt(t)), 3) for m, t in zip(med, h)]
    c68_l = [round(m * math.exp(-sig * math.sqrt(t)), 3) for m, t in zip(med, h)]
    c95_u = [round(m * math.exp(1.96 * sig * math.sqrt(t)), 3) for m, t in zip(med, h)]
    c95_l = [round(m * math.exp(-1.96 * sig * math.sqrt(t)), 3) for m, t in zip(med, h)]
    return {"close": [round(float(x),3) for x in c], "kalman": k_line, "ou_mid": mu, "ou_up": up, "ou_dn": dn, "proj": {"med": med, "c68_u": c68_u, "c68_l": c68_l, "c95_u": c95_u, "c95_l": c95_l}}
def svg_chart(series_list, bands=None, w=560, h=220):
    all_v = [v for s, _, _ in series_list for v in s if v is not None] + ([v for u, l, _ in (bands or []) for v in u + l if v is not None])
    mn, mx = min(all_v), max(all_v); sp = (mx - mn) or 1e-6; n = max(len(s) for s, _, _ in series_list)
    px = lambda i: 38 + i * ((w - 50) / max(1, n - 1)); py = lambda v: 14 + (h - 32) * (1 - (v - mn) / sp)
    out = f'<svg width="{w}" height="{h}" style="background:#0f172a;border:1px solid #1e293b;border-radius:6px">'
    for g in range(4):
        yv = mn + g * sp / 3; yy = py(yv)
        out += f'<line x1="38" y1="{yy:.1f}" x2="{w-12}" y2="{yy:.1f}" stroke="#1e293b"/><text x="4" y="{yy+3:.1f}" fill="#64748b" font-size="10">{yv:.1f}</text>'
    for u, l, col in (bands or []):
        pts = " ".join(f"{px(i):.1f},{py(v):.1f}" for i, v in enumerate(u) if v is not None) + " " + " ".join(f"{px(len(l)-1-i):.1f},{py(v):.1f}" for i, v in enumerate(reversed(l)) if v is not None)
        out += f'<polygon points="{pts}" fill="{col}" fill-opacity="0.16"/>'
    for s, col, dash in series_list:
        pts = " ".join(f"{px(i):.1f},{py(v):.1f}" for i, v in enumerate(s) if v is not None)
        out += f'<polyline fill="none" stroke="{col}" stroke-width="2" stroke-dasharray="{dash}" points="{pts}"/>'
    return out + '</svg>'

def render_all(out_path="exports/terminal_charts_preview.html"):
    cl = [96.0 + i*0.28 + ((-1)**i)*0.45 for i in range(45)]; d = compute_ta_and_projection(cl, 15)
    ta_svg = svg_chart([(d["close"],"#e2e8f0",""),(d["kalman"],"#38bdf8",""),(d["ou_mid"],"#f59e0b","4,3")], [(d["ou_up"],d["ou_dn"],"#38bdf8")])
    hist = d["close"][-20:]; pad = [None]*19; p = d["proj"]
    pr_svg = svg_chart([(hist+[None]*15,"#e2e8f0",""),([None]*19+[hist[-1]]+p["med"],"#22c55e","4,3")], [([None]*19+[hist[-1]]+p["c95_u"],[None]*19+[hist[-1]]+p["c95_l"],"#22c55e"),([None]*19+[hist[-1]]+p["c68_u"],[None]*19+[hist[-1]]+p["c68_l"],"#38bdf8")])
    html = f"<!doctype html><html><head><meta charset='utf-8'><title>btaq.ai terminal</title><style>body{{background:#0b1120;color:#e2e8f0;font-family:Inter,Segoe UI,sans-serif;padding:22px}}h1{{color:#38bdf8;margin:0 0 14px;font-size:22px}}.grid{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}.card{{background:#0f172a;border:1px solid #1e293b;padding:14px;border-radius:8px}}.leg{{font-size:12px;color:#94a3b8;margin-top:8px}}</style></head><body><h1>btaq.ai terminal</h1><div class='grid'><div class='card'><b>Analyse Technique — Prix · Filtre Kalman 2D · Bandes OU (±2σ)</b><br><br>{ta_svg}<div class='leg'>Blanc : Prix · Bleu : Kalman 2D · Orange : Moyenne OU · Zone bleue : ±2σ</div></div><div class='card'><b>Projection Quant 15j — Trajectoire Kalman & Cônes 68% / 95%</b><br><br>{pr_svg}<div class='leg'>Blanc : Historique 20j · Vert pointillé : Médiane projetée · Cônes : 68% & 95%</div></div></div></body></html>"
    with open(out_path, "w", encoding="utf-8") as f: f.write(html)
    webbrowser.open("file:///" + os.path.abspath(out_path).replace("\\", "/"))

if __name__ == "__main__": render_all()
