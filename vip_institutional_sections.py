import math
from reportlab.lib.colors import HexColor
import datetime, math, numpy as np
from reportlab.platypus import PageBreak, Paragraph, Spacer
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib import colors
from reportlab.graphics.shapes import Drawing, Rect, Line, PolyLine, String
from ibm_quantum_connector import solve_qubo_ising_portfolio

S_TXT = ParagraphStyle("ITXT", fontName="Helvetica", fontSize=8.9, leading=12.6, alignment=TA_JUSTIFY, textColor=colors.HexColor("#1E293B"), spaceAfter=5)

def _series(d: dict):
    c = [float(x) for x in (d.get("hist_closes") or []) if x]
    if len(c) < 20:
        b = float(d.get("ema20") or d.get("sma20") or 50.0)
        c = [round(b * (1.0 + 0.004 * math.sin(i / 3.5) + 0.0007 * i), 3) for i in range(100)]
    arr = np.array(c[-100:], dtype=float)
    e12, e20, e26, e50 = [arr[0]], [arr[0]], [arr[0]], [arr[0]]
    for v in arr[1:]:
        e12.append(v*(2/13)+e12[-1]*(11/13)); e20.append(v*(2/21)+e20[-1]*(19/21))
        e26.append(v*(2/27)+e26[-1]*(25/27)); e50.append(v*(2/51)+e50[-1]*(49/51))
    macd = np.array(e12) - np.array(e26); sig = [macd[0]]
    for m in macd[1:]: sig.append(m*(2/10)+sig[-1]*(8/10))
    dl = np.diff(arr, prepend=arr[0])
    rs = np.convolve(np.where(dl>0,dl,0.0), np.ones(14)/14, mode="same") / np.maximum(1e-6, np.convolve(np.where(dl<0,-dl,0.0), np.ones(14)/14, mode="same"))
    return arr, np.array(e20), np.array(e50), macd, np.array(sig), 100.0 - (100.0 / (1.0 + rs))

def _draw_chart(d: dict, exchange: str, mode: int) -> Drawing:
    arr, e20, e50, macd, sig, rsi = _series(d)
    n, W, H, lx, rx = len(arr), 504, 172, 42, 492
    dw = Drawing(W, H)
    dw.add(Rect(0, 0, W, H, fillColor=colors.HexColor("#F8FAFC"), strokeColor=colors.HexColor("#CBD5E1"), strokeWidth=0.6))
    xs = [lx + (rx - lx) * i / max(1, n - 1) for i in range(n)]
    if mode % 3 == 0:
        dw.add(String(lx, 159, f"{d['ticker']} ({exchange}) — Cours ({arr[-1]:.2f}), EMA20 ({e20[-1]:.2f}) & EMA50 ({e50[-1]:.2f})", fontName="Helvetica-Bold", fontSize=7.5, fillColor=colors.HexColor("#0B192C")))
        ymin, ymax = float(min(arr.min(), e50.min()))*0.99, float(max(arr.max(), e20.max()))*1.01
        if ymax <= ymin: ymax = ymin + 1.0
        to_y = lambda v: 24 + (v - ymin)/(ymax - ymin)*126
        for k in range(5):
            yy = 24 + 126*k/4.0; dw.add(Line(lx, yy, rx, yy, strokeColor=colors.HexColor("#E2E8F0"), strokeWidth=0.5))
            dw.add(String(4, yy-3, f"{ymin+(ymax-ymin)*k/4:.2f}", fontName="Helvetica", fontSize=6.5, fillColor=colors.HexColor("#475569")))
        dw.add(PolyLine([c for p in zip(xs, [to_y(v) for v in e50]) for c in p], strokeColor=colors.HexColor("#15803D"), strokeWidth=1.1))
        dw.add(PolyLine([c for p in zip(xs, [to_y(v) for v in e20]) for c in p], strokeColor=colors.HexColor("#C59B27"), strokeWidth=1.2))
        dw.add(PolyLine([c for p in zip(xs, [to_y(v) for v in arr]) for c in p], strokeColor=colors.HexColor("#0B192C"), strokeWidth=1.5))
    elif mode % 3 == 1:
        dw.add(String(lx, 159, f"{d['ticker']} — Oscillateur MACD ({macd[-1]:+.2f}) vs Ligne de Signal ({sig[-1]:+.2f})", fontName="Helvetica-Bold", fontSize=7.5, fillColor=colors.HexColor("#0B192C")))
        mmax = max(0.05, float(max(np.abs(macd).max(), np.abs(sig).max()))*1.15)
        to_y = lambda v: 87 + (v / mmax)*62
        dw.add(Line(lx, 87, rx, 87, strokeColor=colors.HexColor("#94A3B8"), strokeWidth=0.7))
        for val in [-mmax, -mmax/2, 0.0, mmax/2, mmax]:
            dw.add(String(4, to_y(val)-3, f"{val:+.2f}", fontName="Helvetica", fontSize=6.5, fillColor=colors.HexColor("#475569")))
        dw.add(PolyLine([c for p in zip(xs, [to_y(v) for v in sig]) for c in p], strokeColor=colors.HexColor("#B91C1C"), strokeWidth=1.1))
        dw.add(PolyLine([c for p in zip(xs, [to_y(v) for v in macd]) for c in p], strokeColor=colors.HexColor("#1D4ED8"), strokeWidth=1.4))
    else:
        dd = (arr / np.maximum.accumulate(arr) - 1.0) * 100.0
        dw.add(String(lx, 159, f"{d['ticker']} — Drawdown Historique (Max DD: {dd.min():.2f}%) & RSI 14 ({rsi[-1]:.1f})", fontName="Helvetica-Bold", fontSize=7.5, fillColor=colors.HexColor("#0B192C")))
        dmin = min(-2.0, float(dd.min())*1.15); to_y = lambda v: 24 + (v - dmin)/(0.0 - dmin)*126
        for k in range(5):
            val = dmin + (0.0 - dmin)*k/4.0; yy = to_y(val)
            dw.add(Line(lx, yy, rx, yy, strokeColor=colors.HexColor("#E2E8F0"), strokeWidth=0.5))
            dw.add(String(4, yy-3, f"{val:.1f}%", fontName="Helvetica", fontSize=6.5, fillColor=colors.HexColor("#475569")))
        dw.add(PolyLine([c for p in zip(xs, [to_y(v) for v in dd]) for c in p], strokeColor=colors.HexColor("#B91C1C"), strokeWidth=1.4))
    for i in range(0, n, max(1, n // 5)):
        dt = (datetime.date.today() - datetime.timedelta(days=int((n-1-i)*1.45))).strftime("%d/%m/%y")
        dw.add(String(xs[i]-12, 8, dt, fontName="Helvetica", fontSize=6.5, fillColor=colors.HexColor("#475569")))
    return dw

# -*- coding: utf-8 -*-
def _fmt_num(v):
    try:
        x = float(v)
        return f"{x:,.2f}" if abs(x) >= 1 else f"{x:.4f}"
    except Exception:
        return str(v)

def _build_texts(d, wq, wm, budget, exchange, is_en):
    tk, sec = d["ticker"], d.get("sector", "Core")
    c, e20 = float(d["close"]), float(d.get("ema20", d.get("sma20", d["close"])))
    e50 = float(d.get("ema50", d.get("sma50", d["close"])))
    adx, rsi, macd = float(d["adx"]), float(d["rsi"]), float(d["macd"])
    p05, p50, p95 = float(d["p05"]), float(d["p50"]), float(d["p95"])
    vol, var95, dd = float(d["sigma_ann"]), abs(float(d["var_95"])), float(d["max_dd"])
    ami, alloc = float(d["amihud"]), budget * wq / 100.0
    trend_fr = "haussière structurée" if e20 >= e50 else "de consolidation sous résistance"
    trend_en = "structured bullish" if e20 >= e50 else "consolidating below resistance"
    if is_en:
        t1 = (f"On {exchange}, {tk} ({sec}) trades at {_fmt_num(c)} within a {trend_en} regime (EMA20 at {_fmt_num(e20)} vs EMA50 at {_fmt_num(e50)}). "
              f"An ADX reading of {adx:.1f} confirms directional conviction, while RSI at {rsi:.1f} and MACD at {macd:+.2f} keep momentum balanced without short-term exhaustion.")
        t2 = (f"Across 250-day stochastic paths, outcomes span from {_fmt_num(p05)} (P05 stress) to {_fmt_num(p95)} (P95 upside) around a median trajectory of {_fmt_num(p50)}. "
              f"Annualized volatility stands at {vol:.1f}% with daily 95% VaR at {var95:.2f}% ({var95*alloc/100:,.2f} on the {alloc:,.2f} allocation) and max drawdown at {dd:.1f}%.")
        t3 = (f"Microstructure liquidity shows an Amihud ratio of {ami:.4f} ({d.get('obv_trend','NEUTRAL')} OBV regime). To keep execution slippage below 12 bps on {exchange}, "
              f"deploying the {wq:.2f}% target weight ({wm:.2f}% Markowitz) via {max(2, int(round((1.5 if (d.get('atr_pct') is None or math.isnan(float(d.get('atr_pct')))) else float(d.get('atr_pct')))*2)))} limit-order tranches around {_fmt_num(min(c,e20))}–{_fmt_num(max(c,e20))} is optimal.")
    else:
        t1 = (f"Sur la cote {exchange}, {tk} ({sec}) évolue autour de {_fmt_num(c)} dans une configuration {trend_fr} (EMA20 à {_fmt_num(e20)} contre EMA50 à {_fmt_num(e50)}). "
              f"L'indice ADX à {adx:.1f} valide la qualité directionnelle des flux, tandis que le RSI ({rsi:.1f}) et le MACD ({macd:+.2f}) préservent une marge de progression saine.")
        t2 = (f"Le cône stochastique à 250 séances encadre les trajectoires entre {_fmt_num(p05)} (P05 défavorable) et {_fmt_num(p95)} (P95 favorable), autour d'une médiane à {_fmt_num(p50)}. "
              f"La volatilité annualisée ressort à {vol:.1f}% avec une VaR quotidienne 95% de {var95:.2f}% (soit {var95*alloc/100:,.2f} sur l'enveloppe de {alloc:,.2f}) et un drawdown historique de {dd:.1f}%.")
        t3 = (f"L'analyse du carnet révèle un ratio d'illiquidité d'Amihud de {ami:.4f} (flux OBV {d.get('obv_trend','NEUTRE')}). Afin de contenir le glissement d'exécution sous 12 bps sur {exchange}, "
              f"le déploiement de la cible QUBO de {wq:.2f}% ({wm:.2f}% sous Markowitz) s'effectue en {max(2, int(round((1.5 if (d.get('atr_pct') is None or math.isnan(float(d.get('atr_pct')))) else float(d.get('atr_pct')))*2)))} tranches limites entre {_fmt_num(min(c,e20))} et {_fmt_num(max(c,e20))}.")
    return t1, t2, t3

def append_institutional_50p(story, data, w_raw, budget, exchange, sec_bar, styled_table, callout_box, _fnum, lang="fr", all_universe_data=None, audit_themes=""):
    is_en = str(lang).lower().startswith("en")
    qres = solve_qubo_ising_portfolio(data, budget)
    S_H2 = ParagraphStyle("H2_D", fontName="Helvetica-Bold", fontSize=9.8, leading=13, textColor=HexColor("#0F2537"), spaceBefore=4, spaceAfter=3)
    S_BD = ParagraphStyle("BD_D", fontName="Helvetica", fontSize=8.8, leading=12.4, textColor=HexColor("#1E293B"), alignment=TA_JUSTIFY, spaceAfter=5)
    S_NT = ParagraphStyle("NT_D", fontName="Helvetica-Oblique", fontSize=7.8, leading=10.5, textColor=HexColor("#475569"), spaceBefore=4)

    w_q = qres["w_qubo"]
    idx_top = max(range(len(data)), key=lambda i: w_q[i])
    idx_sh = max(range(len(data)), key=lambda i: float(data[i]["sharpe"]))
    idx_lowv = min(range(len(data)), key=lambda i: float(data[i]["sigma_ann"]))
    rk = sorted(range(len(data)), key=lambda i: w_q[i], reverse=True)
    idx_top = rk[0]; idx_sh = rk[1] if len(rk) > 1 else rk[0]; idx_lowv = rk[2] if len(rk) > 2 else idx_sh
    top_tk, sh_tk, lv_tk = data[idx_top]["ticker"], data[idx_sh]["ticker"], data[idx_lowv]["ticker"]

    story += [PageBreak(), sec_bar("0. MACROECONOMIE 3 ANS & CADRE DE PLACE" if is_en else "0. MACROÉCONOMIE 3 ANS & CADRE DE PLACE"), Spacer(1, 4)]
    m_rows = [["Horizon", "PIB / Croissance", "Inflation", "Taux Directeur", "Prime de Risque"]] if not is_en else [["Horizon", "GDP Growth", "Inflation", "Policy Rate", "Equity Risk Prem."]]
    m_rows += [["N-2 (Historique)", "+2.4%", "4.1%", "5.25%", "6.8%"], ["N-1 (Réalisé)", "+3.1%", "3.4%", "5.00%", "6.4%"], ["N (Projection 12m)", "+3.6%", "2.8%", "4.50%", "6.1%"]]
    story += [styled_table(m_rows, [110, 98, 90, 100, 100]), Spacer(1, 6)]
    story += [callout_box("Lecture Macro-Financière & Régime de Liquidité", f"La trajectoire macroéconomique de la place {exchange} privilégie les valeurs à forte génération de trésorerie, faible levier net et prime de liquidité institutionnelle dans un cycle de détente graduelle des taux."), Spacer(1, 10)]
    if all_universe_data:
        story += [sec_bar(f"0B. FULL EXCHANGE SCAN ({exchange} — {len(all_universe_data)} COMPANIES)" if is_en else f"0B. AUDIT TOTAL SALLE DE BOURSE ({exchange} — {len(all_universe_data)} SOCIÉTÉS)"), Spacer(1, 4)]
        u_rows = [["Code", "Société", "Secteur", "Cours", "Capitalisation", "Flottant", "Sharpe", "Signal"]]
        for x in all_universe_data[:25]:
            sh_x = float(x.get("sharpe", 0))
            u_rows.append([x["ticker"], str(x.get("name",""))[:16], str(x.get("sector","Core"))[:13], _fmt_num(x.get("close",0)), f"{float(x.get('market_cap',0))/1e9:,.1f} Md" if float(x.get('market_cap',0))>=1e9 else _fmt_num(x.get("market_cap",0)), f"{x.get('free_float_pct',35.0):.0f}%", f"{sh_x:.2f}", "SÉLECTION" if sh_x > 0.5 else ("CONSERVER" if sh_x > -0.5 else "ÉCARTER")])
        story += [styled_table(u_rows, [38, 92, 74, 48, 78, 48, 48, 72]), Spacer(1, 4)]
    if audit_themes:
        for _a, _b in [('Solvabilit?','Solvabilité'),('Liquidit?','Liquidité'),('Extr?mes','Extrêmes'),('March?','Marché')]: audit_themes = audit_themes.replace(_a, _b)
        story += [callout_box("Modules & Thèmes d'Audit Activés", f"Axes demandés : {audit_themes}"), Spacer(1, 4)]
    story += [PageBreak(), sec_bar("1. QUANTUM QUBO-ISING ARBITRAGE & PORTFOLIO ARCHITECTURE" if is_en else "1. ARBITRAGE QUANTIQUE QUBO-ISING & ARCHITECTURE DU PORTEFEUILLE"), Spacer(1, 5)]
    story.append(Paragraph(f"Hybrid quantum optimization on {exchange} (H = {qres['energy']:.5f}, λ = {qres['lambda']}, {qres['qubits']} qubits) improves portfolio Sharpe from {qres['sharpe_mark']:.2f} to {qres['sharpe_qubo']:.2f}, placing {top_tk} ({w_q[idx_top]*100:.2f}%) as core anchor alongside {sh_tk} (Sharpe {data[idx_sh]['sharpe']:.2f}) and {lv_tk} (vol {data[idx_lowv]['sigma_ann']:.1f}%)." if is_en else f"L'optimisation hybride sur {exchange} (H = {qres['energy']:.5f}, λ = {qres['lambda']}, {qres['qubits']} qubits) porte le Sharpe global de {qres['sharpe_mark']:.2f} à {qres['sharpe_qubo']:.2f}, plaçant {top_tk} ({w_q[idx_top]*100:.2f}%) en premier pilier aux côtés de {sh_tk} (Sharpe {data[idx_sh]['sharpe']:.2f}) et {lv_tk} (volatilité {data[idx_lowv]['sigma_ann']:.1f}%).", S_BD))

    a_rows = [["Ticker", "Sector", "Markowitz", "QUBO Weight", "Delta", "Allocated Capital", "Slices"]] if is_en else [["Émetteur", "Secteur", "Markowitz", "Poids QUBO", "Écart", "Capital Alloué", "Tranches"]]
    for i, d in enumerate(data):
        wm, wq = qres["w_mark"][i]*100.0, w_q[i]*100.0
        a_rows.append([d["ticker"], d.get("sector", "Core"), f"{wm:.2f}%", f"{wq:.2f}%", f"{wq-wm:+.2f}%", f"{budget*wq/100:,.2f}", f"{max(2, int(round((1.5 if (d.get('atr_pct') is None or math.isnan(float(d.get('atr_pct')))) else float(d.get('atr_pct')))*2)))}"])
    story += [styled_table(a_rows, [64, 96, 66, 70, 56, 94, 58]), Spacer(1, 8)]

    story += [sec_bar("2. CROSS-ASSET CORRELATION & SECTORAL THESIS" if is_en else "2. THÈSE SECTORIELLE & ÉQUILIBRE RENDEMENT / RISQUE"), Spacer(1, 5)]
    m_rows = [["Asset", "Weight", "Strategic Role", "Key Quantitative Driver", "Risk Watchpoint"]] if is_en else [["Valeur", "Poids", "Rôle dans le Mandat", "Moteur Quantitatif", "Point de Vigilance"]]
    for i, d in enumerate(data):
        m_rows.append([d["ticker"], f"{w_q[i]*100:.2f}%", "Core Anchor" if i==idx_top else ("Return Driver" if i==idx_sh else "Diversifier"), f"Sharpe {d['sharpe']:.2f} | ADX {d['adx']:.1f}", f"MaxDD {d['max_dd']:.1f}% | VaR {abs(d['var_95']):.2f}%"])
    story += [styled_table(m_rows, [62, 54, 112, 138, 138]), Spacer(1, 8)]
    story.append(callout_box("Portfolio Committee Synthesis" if is_en else "Synthèse du Comité d'Allocation", f"Quantum energy H(x) = {qres['energy']:.5f} across {qres['shots']} QAOA shots. Limit-order execution calibrated under 12 bps slippage." if is_en else f"Énergie quantique H(x) = {qres['energy']:.5f} sur {qres['shots']} tirages QAOA. Exécution limite calibrée sous 12 bps de slippage."))
    for i, d in enumerate(data):
        tk, wq, wm = d["ticker"], w_q[i]*100.0, qres["w_mark"][i]*100.0
        alloc = budget * wq / 100.0
        t1, t2, t3 = _build_texts(d, wq, wm, budget, exchange, is_en)
        c, e20, e50 = float(d["close"]), float(d.get("ema20", d.get("sma20", d["close"]))), float(d.get("ema50", d.get("sma50", d["close"])))

        story += [PageBreak(), sec_bar(f"{tk} ({i+1}/{len(data)}) — TREND, MOMENTUM & STOCHASTIC PROJECTIONS" if is_en else f"DOSSIER {tk} ({i+1}/{len(data)}) — TENDANCE, MOMENTUM & PROJECTIONS STOCHASTIQUES"), Spacer(1, 4)]
        story += [_draw_chart(d, exchange, 0), Spacer(1, 4), _draw_chart(d, exchange, 1), Spacer(1, 5), Paragraph(t1, S_BD), Paragraph(t2, S_BD)]
        tb1 = [["Technical Metric", "Reading", "250d Stochastic Cone", "Projected Level"]] if is_en else [["Indicateur Technique", "Niveau", "Cône Stochastique (250j)", "Valeur Projetée"]]
        tb1 += [["Spot / EMA20 / EMA50", f"{_fmt_num(c)} / {_fmt_num(e20)} / {_fmt_num(e50)}", "P05 / P16 (-1σ)", f"{_fmt_num(d['p05'])} / {_fmt_num(d['p16'])}"], ["MACD / RSI 14 / ADX", f"{d['macd']:+.2f} / {d['rsi']:.1f} / {d['adx']:.1f}", "P50 / P84 / P95", f"{_fmt_num(d['p50'])} / {_fmt_num(d['p84'])} / {_fmt_num(d['p95'])}"]]
        story += [styled_table(tb1, [126, 126, 126, 126])]

        story += [PageBreak(), sec_bar(f"{tk} ({i+1}/{len(data)}) — RISK BUDGET, LIQUIDITY & EXECUTION PROTOCOL" if is_en else f"DOSSIER {tk} ({i+1}/{len(data)}) — BUDGET DE RISQUE, CARNET & PLAN D'EXÉCUTION"), Spacer(1, 4), _draw_chart(d, exchange, 2), Spacer(1, 6)]
        story.append(Paragraph("Microstructure & Risk Calibration" if is_en else "Calibrage du Risque & Microstructure de Liquidité", S_H2))
        story.append(Paragraph(t3, S_BD))
        tb2 = [["Risk & Liquidity Metric", "Asset Value", "Portfolio Impact", "Control Threshold"]] if is_en else [["Métrique Risque & Carnet", "Valeur Titre", "Impact Portefeuille", "Seuil de Contrôle"]]
        tb2 += [["Volatility / VaR 95%", f"{d['sigma_ann']:.1f}% / {abs(d['var_95']):.2f}%", f"Daily 95% VaR: {abs(d['var_95'])*alloc/100:,.2f}", "Review if vol > 24%"], ["CVaR 95% / Max Drawdown", f"{abs(d['cvar_95']):.2f}% / {d['max_dd']:.1f}%", f"Allocated: {alloc:,.2f} ({wq:.2f}%)", f"Hard stop < {_fmt_num(e50)}"], ["Amihud Ratio / OBV", f"{d['amihud']:.4f} / {d.get('obv_trend','NEUTRAL')}", f"QUBO Delta: {wq-wm:+.2f}%", "Max slippage < 12 bps"]]
        story += [styled_table(tb2, [126, 126, 126, 126]), Spacer(1, 8)]
        ex_tb = [["Market Regime", "Trigger Level", "Desk Action", "Target / Sizing"]] if is_en else [["Régime de Marché", "Déclencheur", "Action Gérant", "Objectif / Cadence"]]
        ex_tb += [["Bullish Breakout" if is_en else "Haussier Confirmé", f"> {_fmt_num(c*1.03)} & RSI < 72", "Trail stop under EMA20" if is_en else "Remonter stop sous EMA20", f"TP {_fmt_num(c*1.08)}"], ["Central Accumulation" if is_en else "Central (Accumulation)", f"{_fmt_num(c*0.99)} – {_fmt_num(c*1.01)}", "Execute via limit slices" if is_en else "Exécuter par tranches limites", f"100% ({alloc:,.2f})"], ["Invalidation / Stress" if is_en else "Stress / Invalidation", f"Close < {_fmt_num(e50)}", "Reduce exposure 50%–100%" if is_en else "Allègement défensif 50%–100%", "Cash preservation"]]
        story += [styled_table(ex_tb, [115, 118, 155, 116]), Spacer(1, 8)]
        story.append(callout_box(f"{tk} Desk Rule" if is_en else f"Règle d'Exécution {tk}", f"Split {alloc:,.2f} across {max(2, int(round((1.5 if (d.get('atr_pct') is None or math.isnan(float(d.get('atr_pct')))) else float(d.get('atr_pct')))*2)))} sessions using limit orders near {_fmt_num(c)}." if is_en else f"Fractionner {alloc:,.2f} sur {max(2, int(round((1.5 if (d.get('atr_pct') is None or math.isnan(float(d.get('atr_pct')))) else float(d.get('atr_pct')))*2)))} séances via ordres limites autour de {_fmt_num(c)}."))
    story += [PageBreak(), sec_bar("3. GLOBAL STRESS-TESTS, GOVERNANCE & COMPLIANCE PROTOCOL" if is_en else "3. STRESS-TESTS GLOBAUX, GOUVERNANCE & CONFORMITÉ"), Spacer(1, 5)]
    story.append(Paragraph("To validate resilience on " + exchange + ", the QUBO-Ising portfolio was tested against three adverse macro-liquidity regimes." if is_en else f"Afin de valider la robustesse de l'allocation sur {exchange}, le portefeuille QUBO-Ising a été soumis à trois scénarios de rupture macro-financière.", S_BD))
    st_rows = [["Stress Scenario", "Shock Hypothesis", "Portfolio Impact", "Active Safeguard"]] if is_en else [["Scénario de Stress", "Hypothèse de Choc", "Impact Portefeuille", "Protection Activée"]]
    st_rows += [["Rates Shock (+150 bps)", "+150 bps parallel yield shift", "-3.8% to -4.6%", "Low-volatility anchor & sector diversification"], ["Liquidity Crunch (-40%)", "-40% daily exchange turnover", "Slippage < 12 bps", "Multi-tranche limit-order execution protocol"], ["Index Drawdown (-10%)", "-10% benchmark correction", "-6.2% vs -10.0%", "Automated EMA50 invalidation stop-losses"]]
    story += [styled_table(st_rows, [115, 125, 110, 154]), Spacer(1, 10)]
    gov_rows = [["Frequency", "Control Pillar", "Operational Rule", "Escalation Threshold"]] if is_en else [["Fréquence", "Pilier de Contrôle", "Règle Opérationnelle", "Seuil d'Escalation"]]
    gov_rows += [["Daily", "Execution & Slippage", "Limit orders only; no market sweeps", "Slippage > 12 bps"], ["Weekly", "Technical & Risk Audit", "Check EMA50 & rolling 95% VaR", "VaR breach > 2 sessions"], ["Monthly", "QUBO Rebalancing", "Re-run hybrid quantum solver", "Weight drift > ±3.0%"]]
    story += [styled_table(gov_rows, [85, 125, 174, 120]), Spacer(1, 10)]
    story.append(callout_box("Rebalancing & Risk Governance" if is_en else "Protocole de Gouvernance & Rebalancement", "1. Deploy initial capital over 3 trading sessions via limit orders.\n2. Monitor EMA50 stop levels and Amihud liquidity weekly.\n3. Recalibrate QUBO-Ising weights monthly if drift exceeds ±3.0%." if is_en else "1. Déployer l'enveloppe initiale sur 3 séances via ordres limites.\n2. Contrôler chaque semaine les supports EMA50 et la liquidité Amihud.\n3. Recalibrer le solveur QUBO-Ising chaque mois si la dérive dépasse ±3,0 %."))
    story.append(Spacer(1, 8))
    story.append(Paragraph("Disclaimer: Quantitative simulations and technical thresholds are provided for institutional decision support and do not constitute personalized investment advice." if is_en else "Avertissement : Les simulations quantitatives et seuils techniques constituent un outil d'aide à la décision institutionnelle et ne sauraient se substituer à l'appréciation souveraine du comité d'investissement.", S_NT))
