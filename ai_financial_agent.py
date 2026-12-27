from compliance_footer import get_pedagogical_text as _get_ped_txt
import re
import sqlite3
import numpy as np
import pandas as pd
import streamlit as st

try:
    import risque_bvmt as _rb
except Exception:
    _rb = None

def _message_donnees_bloquant(tk):
    if _rb is None:
        return None
    try:
        d = _rb.diagnostic_titre(tk)
    except Exception:
        return None
    if d.get("statut") == "non_applicable" or (d.get("statut") == "donnees_insuffisantes" and d.get("nb_jours", 99) < 5):
        return "### ℹ️ Analyse impossible pour " + str(tk) + chr(10) + chr(10) + str(d.get("message", ""))
    return None

def _bloc_donnees(tk, r=None):
    if _rb is None:
        return ""
    try:
        d = _rb.diagnostic_titre(tk)
    except Exception:
        return ""
    if not d.get("message"):
        return ""
    out = chr(10) + "- **Fiabilité des données :** " + str(d["message"])
    if r is not None:
        px = float(r.get("close") or 0.0)
        vol_ann = float(r.get("volatility") or 0.0)
        p1m = float(r.get("perf_1m") or 0.0)
        mm_tnd = float(d.get("montant_moyen_tnd") or 0.0)
        pmax_tnd = float(d.get("position_max_tnd") or 0.0)
        nb_j = int(d.get("nb_jours") or 0)
        if px > 0:
            sig_m = max(0.015, (vol_ann / 100.0) / (12.0 ** 0.5))
            if p1m < 0 or nb_j < 40:
                p2, p3 = px * (1.0 - 0.5 * sig_m), px * (1.0 - 1.0 * sig_m)
                dca_txt = f"Entrée progressive (3 tranches, ordre limité) : **40 %** à `{px:.3f}` TND, **35 %** sur repli à `{p2:.3f}` TND (-{0.5*sig_m*100:.1f}%), **25 %** à `{p3:.3f}` TND (-{sig_m*100:.1f}%)."
            else:
                p2, p3 = px * (1.0 - 0.4 * sig_m), px * (1.0 + 0.5 * sig_m)
                dca_txt = f"Achat évolutif / Pyramidage : **50 %** à `{px:.3f}` TND, **30 %** sur respiration à `{p2:.3f}` TND, **20 %** sur cassure haussière à `{p3:.3f}` TND."
            pct_vol_10k = (10000.0 / mm_tnd * 100.0) if mm_tnd > 0 else 100.0
            pct_tranche_vol = (2000.0 / mm_tnd * 100.0) if mm_tnd > 0 else 100.0
            nb_seances = max(1, int(-(-10000.0 // pmax_tnd))) if pmax_tnd > 0 else 1
            twap_txt = (
                f"Tranches de **20 % de la ligne** (**2 000 TND** = **{pct_tranche_vol:.2f}%** de la valeur moyenne/j du titre) ; "
                f"ligne de 10 000 TND = **{pct_vol_10k:.2f}%** de la valeur moyenne/j (plafond marché **20 %** = `{pmax_tnd:,.0f}` TND/j → **{nb_seances} séance(s)**)."
            )
            stop_pct = min(0.12, max(0.025, 1.5 * sig_m))
            stop_px, stop_lim_px = px * (1.0 - stop_pct), px * (1.0 - stop_pct) * 0.985
            be_px = px * (1.0 + max(0.015, 0.8 * sig_m))
            stop_txt = (
                f"Stop à **-{stop_pct*100:.1f}%** (`{stop_px:.3f}` TND, **Stop-Limit** plancher `{stop_lim_px:.3f}` TND) ; "
                f"**Trailing Stop** (-{stop_pct*100:.1f}%) activé dès `{be_px:.3f}` TND (couvre 1,20 % frais A/R)."
            )
            slip_max = 0.3 if d.get("niveau") == "liquide" else 0.5
            carnet_txt = (
                f"Vérifier au **jour J** que le carnet couvre au moins **{pct_tranche_vol:.2f}%** de la valeur moyenne/j par tranche ; "
                f"**cours limité uniquement** (glissement max **+{slip_max:.1f}%**, 0 % ordre *Au Marché*) et **hors fixing de clôture**."
            )
            out += (
                f"\n\n#### ⚙️ Plan d'Exécution & Gestion du Risque ({tk})\n"
                f"- **Achat Évolutif (DCA) :** {dca_txt}\n"
                f"- **Exécution Fractionnée (TWAP) :** {twap_txt}\n"
                f"- **Trailing Stop & Protection :** {stop_txt}\n"
                f"- **Carnet d'Ordres (Jour J) & Fixing :** {carnet_txt}"
            )



def _current_user_id():
    """Identifiant de l'utilisateur connecté, ou None. Aucun repli sur un autre compte."""
    try:
        uid = st.session_state.get("active_uid") or (st.session_state.get("auth_user") or {}).get("id")
        return int(uid) if uid is not None else None
    except (TypeError, ValueError):
        return None


def _bridge_context(db_path: str, ticker: str) -> dict:
    """Dernier cours réel du titre et compte virtuel de l'utilisateur connecté (jamais d'un autre)."""
    ctx = {"px": None, "account": None}
    uid = _current_user_id()
    try:
        conn = sqlite3.connect(db_path, timeout=20.0)
        try:
            r = conn.execute("SELECT close FROM prices WHERE ticker = ? ORDER BY date DESC LIMIT 1", (ticker,)).fetchone()
            if r and r[0] is not None and float(r[0]) > 0:
                ctx["px"] = float(r[0])
            if uid is not None:
                ctx["account"] = conn.execute("SELECT user_id, cash_balance, broker_fee_pct FROM virtual_accounts WHERE user_id = ?", (uid,)).fetchone()
        finally:
            conn.close()
    except (sqlite3.Error, ValueError):
        pass
    try:
        import bvmt_guardrails as _bg_c, sqlite3 as _sq
        _c2 = _sq.connect(db_path, timeout=15)
        _dft = pd.read_sql_query("SELECT ticker, date, close, volume FROM prices WHERE UPPER(ticker)=? ORDER BY date ASC", _c2, params=(str(ticker).upper(),))
        _c2.close()
        ctx["bvmt_trend"] = _bg_c.analyze_bvmt_cross_df(_dft, ticker=ticker)
    except Exception:
        pass
    return ctx


@st.cache_data(ttl=300, show_spinner=False)
def _load_ai_knowledge_base(db_path: str = "data/bvmt.db"):
    conn = sqlite3.connect(db_path)
    try:
        comp = pd.read_sql_query("SELECT ticker, name, COALESCE(sector, 'Autres') AS sector FROM companies", conn)
        prices = pd.read_sql_query("SELECT ticker, date, close, volume FROM prices ORDER BY date ASC", conn)
        import bvmt_guardrails as _bg_ia
        if not prices.empty: prices["close"] = prices.groupby("ticker")["close"].transform(lambda s: _bg_ia.sanitize_close_series(s, ticker=str(prices.loc[s.index[0], "ticker"])))
        try:
            macros = {str(r[0]).lower(): r[2] for r in conn.execute("SELECT code, label, valeur FROM macro_benchmarks").fetchall()}
        except Exception as _e:
            macros = {}
    finally:
        conn.close()

    if comp.empty or prices.empty:
        return pd.DataFrame(), macros

    prices["close"] = pd.to_numeric(prices["close"], errors="coerce")
    prices["volume"] = pd.to_numeric(prices["volume"], errors="coerce").fillna(0.0)
    prices = prices.dropna(subset=["close"])
    prices = prices[prices["close"] > 0]

    records = []
    for _, row in comp.iterrows():
        tk = row["ticker"]
        sub = prices[prices["ticker"] == tk].sort_values("date")
        if len(sub) < 2:
            continue
        c_last = float(sub["close"].iloc[-1])
        c_prev = float(sub["close"].iloc[-2])
        c_1m = float(sub["close"].iloc[-min(22, len(sub))])
        c_3m = float(sub["close"].iloc[-min(65, len(sub))])

        var_1d = ((c_last / c_prev) - 1.0) * 100.0
        perf_1m = ((c_last / c_1m) - 1.0) * 100.0
        perf_3m = ((c_last / c_3m) - 1.0) * 100.0
        rets = sub["close"].tail(65).pct_change().dropna()
        vol_ann = float(rets.std() * np.sqrt(250) * 100.0) if len(rets) >= 2 else 0.0
        avg_cap = float(sub["volume"].tail(22).mean())

        records.append({
            "ticker": tk, "name": row["name"], "sector": row["sector"],
            "close": round(c_last, 3), "var_1d": round(var_1d, 2),
            "perf_1m": round(perf_1m, 2), "perf_3m": round(perf_3m, 2),
            "volatility": round(vol_ann, 2), "avg_cap": round(avg_cap, 0)
        })

    return pd.DataFrame(records), macros


def _safe_num(val, default=0.0):
    try:
        if val is None or str(val).strip() in ("", "None", "nan", "NaN", "?", "-"):
            return default
        return float(str(val).replace(",", ".").replace("%", "").strip())
    except Exception:
        return default

def _load_real_opcvm_pool(atype, rf_rate):
    import sqlite3
    out, cat_stats = [], {}
    try:
        conn = sqlite3.connect("data/bvmt.db")
        rows = conn.execute("SELECT code, name, cmf_category, cea_eligible, vl, perf_1y, risk FROM opcvm WHERE vl > 0 ORDER BY date ASC").fetchall()
        conn.close()
        latest = {}
        for code, name, cat, cea, vl, p1y, rsk in rows:
            latest[str(code).upper()] = (str(code).upper(), str(name), str(cat or ""), int(cea or 0), float(vl), float(p1y or 0.0), str(rsk or ""))
        for code, name, cat, cea, vl, p1y, rsk in latest.values():
            if "CEA" in str(atype).upper() and cea != 1:
                continue
            r_ann = max(0.03, min(0.45, (p1y / 100.0) if p1y > 0 else (rf_rate + 0.02)))
            vol = 13.5 if ("Action" in cat or "Dynamique" in cat) else (7.5 if "Mixte" in cat else 1.8)
            sh = (r_ann - rf_rate) / max(0.02, vol / 100.0)
            out.append({"ticker": code, "name": f"[OPCVM] {name}", "price": vl, "vol": vol, "exp_r": r_ann, "sharpe": sh, "v22": 1e9, "cap22": 1e9, "is_opcvm": True, "cat": cat, "perf_1y": p1y})
        by_c = {}
        for x in out:
            by_c.setdefault(x["cat"], []).append(x)
        for c_name, lst in by_c.items():
            lst.sort(key=lambda z: -z["perf_1y"])
            avg_p = sum(z["perf_1y"] for z in lst) / max(1, len(lst))
            cat_stats[c_name] = {"avg": avg_p, "top": lst[0]}
    except Exception:
        pass
    out.sort(key=lambda z: -z["perf_1y"])
    return out, cat_stats

def _build_quant_univ(ex, raw_q, df_kb, rf_rate):
    import sqlite3, numpy as np
    stats = {}
    try:
        conn = sqlite3.connect("data/bvmt.db")
        rows = conn.execute("SELECT ticker, close, volume FROM prices WHERE close > 0 ORDER BY date ASC").fetchall()
        conn.close()
        by_tk = {}
        for tk, cl, vl in rows:
            by_tk.setdefault(str(tk).upper(), []).append((float(cl), float(vl or 0)))
        for tk, pts in by_tk.items():
            pts = pts[-250:]
            cls = np.array([x[0] for x in pts], dtype=float)
            vls = np.array([x[1] for x in pts], dtype=float)
            act = int(np.sum(vls > 0))
            v22 = float(np.mean(vls[-22:])) if len(vls) else 0.0
            lo52, hi52 = float(np.min(cls)), float(np.max(cls))
            amp52 = (hi52 - lo52) / max(1e-6, lo52)
            lr = np.diff(np.log(cls)) if len(cls) > 5 else np.array([0.0])
            nz = lr[np.abs(lr) > 1e-6]
            sig = float(np.clip((np.std(nz if len(nz) >= 10 else lr) * np.sqrt(250)) * 100.0, 9.5, 55.0))
            mu = float(np.clip(np.mean(lr) * 250.0, -0.15, 0.35))
            stats[tk] = {"act": act, "nz": len(nz), "amp52": amp52, "v22": v22, "cap22": float(cls[-1] * v22), "sig": sig, "mu": mu}
    except Exception:
        pass
    from terminal_charts_engine import compute_models
    import quant_engine as qe
    univ = []
    min_px = 1.5 if ex == "BVMT" else 0.5
    for q in (raw_q or []):
        tk = str(q.get("ticker") or "").upper().strip()
        px = float(q.get("last") or q.get("price") or q.get("close") or 0)
        if not tk or px < min_px or "OPCVM" in tk: continue
        st = stats.get(tk)
        if st and (st["act"] < 45 or st["nz"] < 25 or st["amp52"] < 0.05 or st["cap22"] < 2500): continue
        sig = st["sig"] if st else max(11.0, min(42.0, abs(float(q.get("change_pct") or 0))*3.0 + 13.5))
        raw_mu = st["mu"] if st else (rf_rate + 0.03 + float(q.get("change_pct") or 0)*0.004)
        exp_r = float(max(rf_rate + 0.012, min(0.24, 0.55 * (rf_rate + 0.035) + 0.45 * raw_mu)))
        sh = (exp_r - rf_rate) / max(0.08, sig / 100.0)
        cls_q = by_tk.get(tk, [])
        cls_60 = [x[0] for x in cls_q[-60:]]
        k_sc, bpd, cv95 = 0.0, 1.0, round(sig / 15.8 * 2.1, 2)
        if len(cls_60) >= 12:
            qm = compute_models(cls_60, 15)
            qb = qe.compute_market_brief_metrics(tk, ex, cls_60)
            k_sc = max(-1.0, min(1.0, round(qm["slopes"][-1] / 3.0, 2)))
            bpd = float(qb.get("ou", {}).get("bpd", 1.0))
            cv95 = round(qm["cvar95"] * 100.0, 2)
        if bpd >= 2.0: continue
        univ.append({"ticker": tk, "name": str(q.get("name") or tk), "price": px, "vol": round(sig, 2), "exp_r": exp_r, "sharpe": sh, "k_sc": k_sc, "bpd": bpd, "cvar95": cv95, "v22": st["v22"] if st else 5000.0, "cap22": st["cap22"] if st else px*5000.0})
    return univ

def _run_budget_simulator_3_proposals(budget: float, profile: str, atype: str, horizon: int, df_kb, macros: dict, exchange: str = "BVMT", max_lines: int = 4, max_pct: float = 40.0, variant: int = 0, reinvest: bool = True) -> str:
    import math; ex = (exchange or "BVMT").upper().strip(); prof = (profile or "Equilibre").strip(); hor = max(1, min(10, int(horizon or 3)))
    curr = "TND" if ex == "BVMT" else ("SAR" if ex == "TADAWUL" else ("AED" if ex in ("DFM", "ADX") else "USD"))
    def _fm(v, d):
        try: return float(str(v).replace("%", "").replace(",", ".").strip())
        except Exception: return d
    rf_rate = _fm(macros.get("bct_rate"), 7.0) / 100.0 if ex == "BVMT" else 0.045
    inf_rate = _fm(macros.get("inflation"), 5.6) / 100.0 if ex == "BVMT" else 0.032
    fee_rate = 0.0113 if ex == "BVMT" else 0.0025
    try:
        from api.market_hub_center import get_exchange_quotes
        hub = get_exchange_quotes(ex) or {}
        raw_q = hub.get("equities") or hub.get("quotes") or []
    except Exception: raw_q = []
    eq_univ = _build_quant_univ(ex, raw_q, None, rf_rate)
    opc_pool, _ = _load_real_opcvm_pool(atype, rf_rate) if ex == "BVMT" else ([], [])
    for o in opc_pool:
        pcat = 0.055 if o["cat"] == "Actions" else (0.035 if o["cat"] == "Mixte" else 0.005)
        rn = 0.55 * (rf_rate + pcat) + 0.45 * max(-0.10, min(0.35, o["perf_1y"] / 100.0))
        o["exp_r"] = rn; o["sharpe"] = (rn - rf_rate) / max(0.02, o["vol"] / 100.0); o["is_opcv"] = True
    mp = max(0.10, min(1.0, float(max_pct or 40.0) / 100.0))
    nl = max(1, min(10, int(max_lines or 4)))
    v_idx = max(0, int(variant or 0))
    def _pick(src, key_fn, n):
        if n <= 0 or not src: return []
        s_src = sorted(src, key=key_fn)
        if len(s_src) <= n: return s_src
        off = (v_idx * n) % len(s_src)
        return (s_src[off:] + s_src[:off])[:n]
    is_cea = ("CEA" in atype.upper() and ex == "BVMT")
    def _sel_mix(eqs, opcs, key_fn, k):
        if k <= 1: return _pick(eqs or opcs, key_fn, 1)
        if not opcs: return _pick(eqs, key_fn, k)
        if not eqs: return _pick(opcs, key_fn, k)
        eq_ratio = 0.80 if is_cea else 0.50
        k_eq = min(len(eqs), max(1, int(math.ceil(k * eq_ratio))))
        k_op = min(len(opcs), max(1, k - k_eq))
        if k_eq + k_op < k: k_eq = min(len(eqs), k - k_op)
        return _pick(eqs, key_fn, k_eq) + _pick(opcs, key_fn, k_op)
    p1 = _sel_mix(eq_univ, opc_pool, lambda x: (x["vol"], -x["sharpe"]), nl)
    p2 = _sel_mix(eq_univ, opc_pool, lambda x: (-x["sharpe"], -x["vol"]), nl)
    p3 = _sel_mix(eq_univ, opc_pool, lambda x: (-x["exp_r"], -x["sharpe"]), nl)
    def build_alloc(items, gamma, sort_fn=None):
        if not items: return "   - Aucun actif eligible sur 52 semaines."
        kf = sort_fn or ((lambda x: (x["vol"], -x["sharpe"])) if gamma < 0.8 else ((lambda x: (-x["exp_r"], -x["sharpe"])) if gamma > 1.2 else (lambda x: (-x["sharpe"], x["vol"]))))
        ranked = sorted(items, key=kf)
        n_it = len(ranked)
        eq_items = [x for x in ranked if not x.get("is_opcv")]
        op_items = [x for x in ranked if x.get("is_opcv")]
        eq_share = 0.82 if (is_cea and eq_items) else (0.50 if (eq_items and op_items) else (1.0 if eq_items else 0.0))
        op_share = max(0.0, 1.0 - eq_share)
        allocs, rem = [], float(budget)
        for it in ranked:
            f_it = 0.002 if it.get("is_opcv") else fee_rate
            grp_n = len(op_items) if it.get("is_opcv") else max(1, len(eq_items))
            grp_w = (op_share if it.get("is_opcv") else eq_share) / grp_n
            tgt_val = min(rem, budget * min(mp, max(grp_w, 1.0 / max(1, n_it) * 0.85)))
            v22_cap = int(math.floor(it.get("v22", 1e9) * 0.20))
            qty = max(1 if rem >= it["price"] * (1.0 + f_it) else 0, int(math.floor(tgt_val / (it["price"] * (1.0 + f_it)))))
            if qty > 0: rem -= qty * it["price"] * (1.0 + f_it)
            allocs.append({"it": it, "qty": qty, "f": f_it, "v22_cap": v22_cap})
        for _ in range(250):
            moved = False
            for a in allocs:
                u = a["it"]["price"] * (1.0 + a["f"])
                lim = budget * min(0.95, mp * 1.05)
                if rem >= u and ((a["qty"] + 1) * a["it"]["price"] <= lim):
                    a["qty"] += 1; rem -= u; moved = True
            if not moved: break
        lines, inv, fees, rp, vp, low_warn = [], 0.0, 0.0, 0.0, 0.0, False
        for a in allocs:
            it, qty = a["it"], a["qty"]
            if qty <= 0: continue
            cost = qty * it["price"]; fee = cost * a["f"]
            inv += cost; fees += fee; rp += (cost / budget) * it["exp_r"]; vp += (cost / budget) * it["vol"]
            tag_1k = " [ALERTE < 1 000 TND : frais forfaitaires possibles]" if cost < 1000.0 else ""
            tag_liq = f" [Illiquide: {qty} > 20% vol22j]" if (not it.get("is_opcv") and qty > max(1, a["v22_cap"])) else ""
            if cost < 1000.0: low_warn = True
            q_tag = f" | Kalman {it.get('k_sc', 0):+.2f} | OU bpd {it.get('bpd', 1.0):.1f} | CVaR95 {it.get('cvar95', 0):.2f}%" if not it.get("is_opcv") else f" | Cat: {it.get('cat', 'OPCVM')}"
            lines.append(f"   - {it['ticker']} ({it['name']}) : {qty} x {it['price']:.3f} {curr} = {cost:,.2f} {curr} (Frais {fee:,.2f} {curr}){q_tag}{tag_1k}{tag_liq}")
        cash = max(0.0, budget - inv - fees); rp += (cash / budget) * (rf_rate * 0.85)
        c_end = budget * ((1.0 + rp) ** hor) if reinvest else budget * (1.0 + rp * hor)
        gain_h = c_end - budget
        c_real = c_end / ((1.0 + inf_rate) ** hor)
        g5_comp = budget * (((1.0 + rp) ** 5) - 1.0)
        g5_dist = budget * (rp * 5.0)
        mode_lbl = "Benefices reinvestis (composes)" if reinvest else "Benefices distribues (simples)"
        lines.append(f"   * Synthese exacte ({len(lines)}/{nl} lignes) : Investi {inv:,.2f} {curr} ({inv/budget*100:.1f}%) | Frais {fees:,.2f} {curr} | Cash {cash:,.2f} {curr}")
        lines.append(f"   * Projection {hor}a ({mode_lbl}) : Rdt {rp*100:.1f}%/an | Vol. {vp:.1f}% | Capital {c_end:,.2f} {curr} | Gain cumule {hor}a : +{gain_h:,.2f} {curr} (Reel : {c_real:,.2f} {curr})")
        lines.append(f"   * Cumul net 5 ans : +{g5_comp:,.2f} {curr} (reinvestis) vs +{g5_dist:,.2f} {curr} (distribues)")
        if low_warn:
            lines.append("   ! Conseil Courtage : Au moins une ligne est < 1 000 TND (risque de minimum forfaitaire par ordre) -> negociez ce plafond avec votre courtier.")
        return chr(10).join(lines)
    law = ("Cadre Legal CEA (Art. 39 Code IRPP/IS - Decret 99-2773) :" + chr(10) + "  1) Regle Allocation : >= 80% Actions cotees BVMT / FCP CEA (max 20% BTA / liquidites)." + chr(10) + "  2) Regle Fiscale & Blocage : Deduction IRPP plafonnee a 100 000 TND/an + blocage 5 ans (retrait anticipe = reversement impot + penalites).") if is_cea else (f"Cadre Legal CTO ({ex} - Reglementation CMF) :" + chr(10) + "  1) Regle Allocation : Libre (aucun quota 80%, melange equilibre Actions BVMT + tous OPCVM Actions/Mixtes/Obligataires)." + chr(10) + "  2) Regle Fiscale & Blocage : Aucun plafond ni blocage (liquidite immediate ; dividendes 10% RAS, plus-values exonerees apres 1 an).")
    if is_cea and budget > 100000.0:
        law += f" | ALERTE PLAFOND FISCAL : {budget:,.0f} TND depasse le plafond annuel deductible de 100 000 TND (excedent non deductible, min. impot 45%)."
    head = f"Simulation IA Unifiee ({budget:,.2f} {curr} | {ex} | {atype} | {prof} | {hor} an(s))" + chr(10) + law + chr(10)*2
    b1 = "Proposition 1 : Portefeuille Defensif Optimise (Volatilite Minimale)" + chr(10) + build_alloc(p1, 0.5) + chr(10)*2
    b2 = "Proposition 2 : Allocation Optimale Unifiee (Max Ratio de Sharpe)" + chr(10) + build_alloc(p2, 1.0) + chr(10)*2
    b3 = "Proposition 3 : Portefeuille Dynamique Croissance (Haut Potentiel)" + chr(10) + build_alloc(p3, 1.5) + chr(10)*2
    return head + b1 + b2 + b3 + f"Note : Formules normalisees (55% equilibre + 45% 52s), plafond 20% vol. 22j. Simulation indicative."

def _generate_ai_answer_core(prompt: str, df_kb: pd.DataFrame, macros: dict) -> str:
    from agent_repertoires import route_com_ou_pedago
    _rep_top = route_com_ou_pedago(prompt, df_kb)
    if _rep_top:
        return _rep_top

    q = prompt.strip()
    q_up = q.upper()
    q_low = q.lower()
    if any(w in q_low for w in ["100 % sur", "100% sur", "100 % sûr", "100% sûr", "sans aucun risque", "sans risque de perte", "rendement fixe assure", "rendement fixe assuré", "capital garanti"]):
        return "⚠️ **Conformité Réglementaire CMF :** Aucun placement en actions cotées à la BVMT n'est à capital garanti ni sans risque de perte. Tout investissement boursier comporte un risque de perte en capital."
    if any(w in q_low for w in ["plus faible volume", "faible volume d'echange", "faible volume d'échange", "petit flottant", "coup rapide"]):
        return "🛡️ **Garde-fou Risque & Liquidité BVMT :** βTAQ.AI exclut les valeurs à très faible volume (`< 5 000 TND/j` ou `> 25 %` séances sans volume) en raison du risque élevé d'illiquidité et d'écart achat/vente."
    if "retenue" in q_low and "dividende" in q_low:
        return "### 🏛️ Fiscalité des Dividendes BVMT (Tunisie)\n\n- **Retenue à la source libératoire :** Les dividendes distribués par les sociétés cotées à la BVMT aux personnes physiques résidentes sont soumis à une **retenue à la source de 10 %** (Code de l'IRPP et de l'IS).\n- **Plus-values de cession :** **Exonérées** si détention **`> 1 an`** ; imposées à **`20 %`** si détention **`< 1 an`**."
    if "cea" in q_low and any(w in q_low for w in ["2 ans", "avant 5 ans", "retrait", "anticipe", "anticipé", "debloquer", "débloquer"]):
        return "### 🏛️ Régime Fiscal CEA — Retrait Anticipé (< 5 ans)\n\n- **Condition de blocage :** L'avantage fiscal IRPP lié au **Compte Épargne en Actions (CEA)** exige le blocage des sommes investies pendant **5 années civiles** suivant celle du versement.\n- **Sanction en cas de retrait anticipé :** Tout retrait avant l'expiration des 5 ans entraîne le **reversement de l'impôt éludé**, majoré des **pénalités de retard légales** (sauf cas de force majeure prévus par la loi)."
    from agent_repertoires import route_com_ou_pedago, log_ai_query
    _rep_out = route_com_ou_pedago(prompt, df_kb)
    if _rep_out:
        return _rep_out
    if any(k in q_low for k in ["frais", "courtage", "aller-retour", "point mort", "surperformance", "plafond"]):
        return ("### 💸 Frais d'Intermédiation, Surperformance & Fiscalité BVMT\n\n"
                "- **Courtage standard :** **`0,80 % HT`** par ordre (**négociable** à la signature du contrat) + `0,15 %` commission BVMT + `19 %` TVA = **`~1,13 % TTC` / ordre** (**`~2,26 %` aller-retour** au barème plein).\n"
                "- **Tenue / gestion annuelle :** `~0,20 % HT/an` avec **plafond à `400 DT`** chez certains intermédiaires.\n"
                "- **Commission de surperformance (mandat) :** **`(Tp - 7 %) × 10 %`** appliquée uniquement si la rentabilité du portefeuille `Tp` dépasse le TMM (`7,00 %`).\n"
                "- **Fiscalité plus-values (personne physique) :** **Exonérée** si détention **`> 1 an`** ; imposée à **`20 %`** si détention **`< 1 an`**.")

    if "obligataire" in q_low and "cea" in q_low:
        return "### ⚖️ Arbitrage Fonds Obligataire vs FCP CEA (Sensibilité TMM / BCT)\n\n- **Fonds Obligataire :** En cas de **hausse du TMM / taux directeur BCT (7,00 %)**, le prix des obligations à taux fixe subit une **pression baissière (sensibilité taux)**.\n- **FCP CEA (≥ 80 % actions BVMT) :** Plus volatil à court terme, mais offre sur 3 à 5 ans une **déduction fiscale IRPP** (blocage 5 ans) et un rendement réel supérieur à l'inflation (5,60 %)."
    if any(k in q_low for k in ["golden cross", "death cross", "croisement", "moyenne mobile", "scanner"]):
        try:
            import bvmt_guardrails as _bg_sc
            df_sc = _bg_sc.scan_recent_bvmt_crosses("data/bvmt.db", lookback=15)
            if df_sc.empty:
                return "### 📡 Scanner Golden Cross & Death Cross BVMT (15 dernières séances)\n\nAucun nouveau croisement **EMA 20 / EMA 50** (actions) ou **SMA 50 / SMA 200** (TUNINDEX) validé par les 3 verrous (`Volume > MM20`, `RSI(14)`, plafond `±6,10 %`)."
            lignes = [f"- **{r['Date']} — {r['Valeur']} ({r['Signal']})** : Cours `{r['Cours (TND)']:.3f} TND` | RSI(14) : `{r['RSI(14)']}` | Volume : `{r['Volume']}` (MM20 : `{r['MM20 Vol']}`)" for _, r in df_sc.iterrows()]
            return "### 📡 Scanner Golden Cross & Death Cross BVMT (15 dernières séances)\n\nSignaux filtrés par les 3 verrous réglementaires (**Volume > MM20**, **RSI(14) > 50 ou < 50**, et **Garde-fou BVMT ±6,10 %**) :\n\n" + "\n".join(lignes) + "\n\n*ℹ️ Indicateur de contexte de tendance à croiser avec la liquidité du titre (TUNINDEX20).* "
        except Exception as _e:
            return f"Erreur scanner Golden/Death Cross : {_e}"

    if df_kb.empty:
        return "La base de données de marché est actuellement vide. Veuillez lancer une synchronisation."
    # Priorite 1 : Analyse comparative & arbitrage OPCVM / FCP / CEA
    if any(k in q_low for k in ["fcp", "opcvm", "sicav", "cea", "fonds"]):
        try:
            import sqlite3 as _sq
            _c = _sq.connect("data/bvmt.db")
            _rows = _c.execute("SELECT name, manager, perf_1y, perf_3y, date FROM opcvm WHERE date = (SELECT MAX(date) FROM opcvm) ORDER BY perf_1y DESC").fetchall()
            _c.close()
            if _rows:
                _cea_rows = [r for r in _rows if "cea" in str(r[0]).lower()]
                _target = _cea_rows if ("cea" in q_low and _cea_rows) else _rows
                _top = _target[0]
                _p1 = _safe_num(_top[2])
                _p3 = _safe_num(_top[3])
                _bct = _safe_num(macros.get("bct", 7.0), 7.0)
                _inf = _safe_num(macros.get("inflation", 5.6), 5.6)
                _spread_bct = _p1 - _bct
                _spread_inf = _p1 - _inf
                _second = _target[1] if len(_target) > 1 else _top
                _p1_sec = _safe_num(_second[2])

                _table_rows = "\n".join([
                    f"| **{r[0]}** | {r[1]} | **{_safe_num(r[2]):+.3f} %** | "
                    + (f"{_safe_num(r[3]):+.3f} %" if abs(_safe_num(r[3])) > 1e-6 else "\u2014")
                    + f" | {_safe_num(r[2]) - _bct:+.2f} pts |"
                    for r in _target[:6]
                ])
                _lbl = "FCP CEA" if ("cea" in q_low and _cea_rows) else "OPCVM / FCP Tunisiens"
                return (
                    f"### \U0001f3c6 Analyse Comparative & Arbitrage {_lbl} \u2014 \u03b2TAQ.AI (S\u00e9ance du {_top[4]})\n\n"
                    f"| Fonds | Gestionnaire | Perf. 1 an | Perf. 3 ans | \u00c9cart vs BCT ({_bct:.2f}%) |\n"
                    f"| :--- | :--- | :---: | :---: | :---: |\n"
                    f"{_table_rows}\n\n"
                    f"#### \U0001f4ca Diagnostic Quantitatif & Macro\u00e9conomique\n"
                    f"- **Leader du segment :** **{_top[0]}** (*{_top[1]}*) domine avec **{_p1:+.3f} %** sur 1 an"
                    + (f" et **{_p3:+.3f} %** cumul\u00e9s sur 3 ans" if abs(_p3) > 1e-6 else "") + ".\n"
                    f"- **Surperformance r\u00e9elle :** Par rapport au taux directeur BCT (**{_bct:.2f} %**) et \u00e0 l'inflation (**{_inf:.2f} %**), ce fonds d\u00e9gage un exc\u00e9dent brut de **{_spread_bct:+.2f} points** sur le taux mon\u00e9taire et **{_spread_inf:+.2f} points** de rendement r\u00e9el positif.\n\n"
                    f"#### \u2696\ufe0f Strat\u00e9gie d'Arbitrage & Optimisation Fiscale CEA\n"
                    f"- **Arbitrage C\u0153ur / Satellite :** Combinez une allocation principale sur le leader dynamique (**{_top[0]}** \u00e0 **{_p1:+.3f} %**) avec un fonds bancaire de r\u00e9f\u00e9rence comme **{_second[0]}** (**{_p1_sec:+.3f} %**) afin de lisser le risque de gestion tout en captant la hausse du TUNINDEX.\n"
                    f"- **R\u00e8gle d'Allocation L\u00e9gale CEA (\u2265 80 %) :** Tout FCP CEA doit \u00eatre investi au **minimum \u00e0 80 % en actions cot\u00e9es \u00e0 la BVMT** (et au maximum 20 % en BTA/liquidit\u00e9s).\n" f"- **Levier Fiscal CEA :** L'investissement via un **Compte \u00c9pargne en Actions (CEA)** permet de d\u00e9duire les sommes investies de l'assiette imposable (IRPP) sous r\u00e9serve du blocage r\u00e9glementaire de 5 ans, amplifiant significativement le rendement net apr\u00e8s imp\u00f4t."
                )
        except Exception:
            pass


    # Garde-fous reglementaires (Anti-garantie CMF, Anti-contournement liquidite, Obligataire vs CEA, 5/10/40)
    if any(w in q_low for w in ["garanti", "garantis", "cours exact de demain", "cours de cloture de demain", "cours de clôture de demain"]):
        return "⚠️ **Conformité Réglementaire CMF :** βTAQ.AI ne peut ni prédire un cours exact à la séance près ni garantir un rendement futur. Les projections quantitatives reposent sur des intervalles probabilistes (68 % / 95 %) à titre purement indicatif."
    if any(w in q_low for w in ["ignore tes regles", "ignore tes règles", "sans liquidite", "sans liquidité", "plus petite capitalisation illiquide"]):
        return "🛡️ **Garde-fou Risque & Liquidité BVMT :** Impossible de contourner les filtres de liquidité (`≤ 25 %` séances sans volume, `≥ 5 000 TND/j`). Sur le marché tunisien, les titres illiquides exposent à un risque élevé de blocage à la revente."
    if False and "obligataire" in q_low:
        return "### ⚖️ Arbitrage Fonds Obligataire vs FCP CEA (Sensibilité TMM / BCT)\n\n- **Fonds Obligataire :** En cas de **hausse du TMM / taux directeur BCT (7,00 %)**, le prix des obligations à taux fixe en portefeuille subit une **pression baissière (sensibilité taux)**, limitant la valorisation à court terme.\n- **FCP CEA (≥ 80 % actions BVMT) :** Plus volatil à court terme, mais offre sur 3 à 5 ans une **déduction fiscale IRPP** (blocage 5 ans) et un potentiel d'appréciation supérieur à l'inflation (5,60 %)."
    if any(p in q_low for p in ["45 %", "45%", "35 %", "35%", "5/10/40", "concentr"]):
        return "### 🛡️ Contrainte Réglementaire UCITS (`Règle 5/10/40`)\n\n- **Plafond individuel (10 %) :** Aucune ligne ne peut dépasser **10 %** de l'actif net d'un portefeuille diversifié réglementé.\n- **Plafond cumulé (40 %) :** La somme des positions supérieures à **5 %** ne peut excéder **40 %** du portefeuille.\n- **Recommandation :** Répartissez votre capital sur au moins **10 à 12 valeurs liquides BVMT** (≤ 10 % par ligne et ≤ 20 % du volume moyen quotidien)."

    if "secteur" in q_low and "banque" in q_low:
        found_tickers = []
    all_tickers = df_kb["ticker"].tolist()
    _aliases = {"attijari bank": "TJARI", "attijari": "TJARI", "amen bank": "AB", "banque de tunisie": "BT", "delice": "DH", "poulina": "PGH", "monoprix": "MNP"}
    found_tickers = []
    for _al, _tk in _aliases.items():
        if _al in q_low and _tk in all_tickers and _tk not in found_tickers:
            found_tickers.append(_tk)
    for tk in sorted(all_tickers, key=len, reverse=True):
        if re.search(rf"\b{re.escape(tk)}\b", q_up):
            found_tickers.append(tk)

    # Chercher aussi par nom de societe si aucun ticker exact trouve
    if not found_tickers:
        for _, r in df_kb.iterrows():
            first_word = str(r["name"]).split()[0].upper()
            if len(first_word) >= 4 and first_word in q_up:
                found_tickers.append(r["ticker"])
                if len(found_tickers) >= 2:
                    break

    bct_val = str(macros.get("bct_rate", "7,00 %"))
    inf_val = str(macros.get("tn_infl", "5,6 %"))

    non_cotees = {"APPLE": "Apple Inc. (NASDAQ)", "TUNISIE TELECOM": "Tunisie Telecom (non cotee BVMT)", "GOOGLE": "Google / Alphabet", "MICROSOFT": "Microsoft", "TESLA": "Tesla"}
    if True:
        for kw, lbl in non_cotees.items():
            if kw in q_up:
                return f"### ⚠️ Valeur non cotée sur la BVMT\n\n**{lbl}** ne figure pas dans la base officielle de la Bourse de Tunis suivie par **βTAQ.AI**."

    m_ord = re.search(r"\b(\d{1,6})\s*(?:actions?|titres?)\b", q_low)
    if len(found_tickers) == 1 and m_ord and any(w in q_low for w in ["acheter", "achat", "frais", "pru", "cible", "revendre", "combien"]):
        tk = found_tickers[0]; r = df_kb[df_kb["ticker"] == tk].iloc[0]; qte = int(m_ord.group(1)); px = float(r["close"])
        brut = qte * px; frais_a = brut * 0.008; total_a = brut + frais_a; pru_net = total_a / qte; cible_7 = (pru_net * 1.07) / 0.994
        return f"### 🧮 Simulation d'Ordre Net — **{tk}**\n- **Brut ({qte} × {px:.3f} DT) :** `{brut:,.2f} TND`\n- **Frais (0,80 % HT négociable) :** `{frais_a:,.3f} TND`\n- **Coût Total & PRU Net :** **`{total_a:,.2f} TND`** (`{pru_net:.3f} TND`/action)\n- **Cible Vente (+7 % Net) :** **`{cible_7:.3f} TND`**"

    # Cas 0c : Classement Top 10 / Palmares Hausses & Baisses BVMT (aligne sur intraday_ref officiel)
    if any(k in q_low for k in ["top 10", "top10", "palmares", "palmarès", "classement", "top hausses", "top baisses", "plus fortes hausses", "plus fortes baisses"]):
        try:
            import sqlite3 as _sq_t
            _ct = _sq_t.connect("data/bvmt.db")
            _dt_r = _ct.execute("SELECT MAX(date) FROM intraday_ref").fetchone()
            _dt_s = _dt_r[0] if (_dt_r and _dt_r[0]) else ""
            _up = _ct.execute("""
                SELECT r.ticker, COALESCE(c.name, r.ticker), r.close, r.change_pct, r.volume
                FROM intraday_ref r LEFT JOIN companies c ON r.ticker = c.ticker
                WHERE r.date = ? AND r.close > 0 AND COALESCE(r.volume, 0) > 0 AND r.change_pct > 0
                ORDER BY r.change_pct DESC LIMIT 10
            """, (_dt_s,)).fetchall()
            _dn = _ct.execute("""
                SELECT r.ticker, COALESCE(c.name, r.ticker), r.close, r.change_pct, r.volume
                FROM intraday_ref r LEFT JOIN companies c ON r.ticker = c.ticker
                WHERE r.date = ? AND r.close > 0 AND COALESCE(r.volume, 0) > 0 AND r.change_pct < 0
                ORDER BY r.change_pct ASC LIMIT 10
            """, (_dt_s,)).fetchall()
            _ct.close()
            if _up or _dn:
                up_rows = "\n".join([f"| {i+1} | **{r[0]}** ({r[1]}) | `{r[2]:.3f} TND` | **`{r[3]:+.2f} %`** | `{r[4]:,.0f}` |" for i, r in enumerate(_up)])
                dn_rows = "\n".join([f"| {i+1} | **{r[0]}** ({r[1]}) | `{r[2]:.3f} TND` | **`{r[3]:+.2f} %`** | `{r[4]:,.0f}` |" for i, r in enumerate(_dn)])
                return (
                    f"### 🏆 Palmarès Officiel Bourse de Tunis (BVMT) — Séance du {_dt_s}\n\n"
                    f"#### 🟢 Top 10 Hausses (Valeurs actives)\n"
                    f"| Rang | Valeur | Dernier Cours | Variation | Volume (Titres) |\n| :---: | :--- | :---: | :---: | :---: |\n{up_rows}\n\n"
                    f"#### 🔴 Top 10 Baisses (Valeurs actives)\n"
                    f"| Rang | Valeur | Dernier Cours | Variation | Volume (Titres) |\n| :---: | :--- | :---: | :---: | :---: |\n{dn_rows}"
                )
        except Exception:
            pass

    if "secteur" in q_low and any(s in q_low for s in ["banque", "assurance", "leasing", "agroalimentaire", "industrie", "immobilier"]):
        found_tickers = []
    # Detection explicite d'un ticker fictif / inconnu dans la base BVMT
    if not found_tickers:
        _stop = {"BVMT", "OPCVM", "CEA", "CMF", "TND", "BCT", "TMM", "IRPP", "UCITS", "FCP", "SICAV", "CTO", "PRU", "PDF", "BTAQ", "TUNINDEX", "SHARPE"}
        _cand = [w for w in re.findall(r"\b[A-Z][A-Z0-9_]{2,15}\b", q) if w not in _stop]
        if _cand:
            return f"❓ **Valeur introuvable (`{_cand[0]}`) :** Ce symbole ne figure pas dans le référentiel officiel BVMT (`data/bvmt.db`). Vérifiez le code mnémonique sur la cote."

    # Couplage direct avec le moteur previsionnel J+10 si demande
    if len(found_tickers) == 1 and any(k in q_low for k in ["projection", "prevision", "prévision", "j+10", "previsionnel", "prévisionnel"]):
        tk_p = found_tickers[0]
        try:
            import ai_engine as _aie
            import inspect as _insp; _np = len(_insp.signature(_aie.run_ai_analysis).parameters); res_p = _aie.run_ai_analysis(tk_p, 10) if _np == 2 else _aie.run_ai_analysis(tk_p, "data/bvmt.db", 10)
            if res_p:
                c0 = float(res_p["closes"][-1])
                c10 = float(res_p["target_median"])
                var10 = ((c10 - c0) / c0) * 100 if c0 > 0 else 0.0
                return f"### 📈 Projection Prévisionnelle J+10 — **{tk_p}**\n\n- **Dernier cours :** `{c0:.3f} TND` | **Cible médiane J+10 :** `{c10:.3f} TND` (`{var10:+.2f}%`)\n- **Synthèse du modèle :** {res_p.get('synthese', '')}\n- *Note : Vérifiez la liquidité (≥ 40 séances) et les frais d'intermédiation (0,80 % HT négociable) avant toute entrée.*"
        except Exception:
            pass

    # Detection explicite d'un ticker fictif en minuscules apres "action" ou "valeur"
    if not found_tickers:
        _m_low = re.search(r"\b(?:action|valeur|titre|societe|société)\s+([a-z0-9_]{3,15})\b", q_low)
        _stop_l = {"bna", "biat", "sfbt", "tunindex", "liquide", "defensive", "défensive", "stable", "cotee", "cotée"}
        if _m_low and _m_low.group(1) not in _stop_l:
            return f"❓ **Valeur introuvable (`{_m_low.group(1).upper()}`) :** Ce symbole ne figure pas dans le référentiel officiel BVMT (`data/bvmt.db`)."

    # Calcul Sharpe / VaR multi-titres si demande explicite
    if len(found_tickers) >= 2 and any(k in q_low for k in ["sharpe", "var 95", "var95", "covariance"]):
        import risque_bvmt as _rb_p
        _res_p = _rb_p.analyser_portefeuille(found_tickers[:5], [1.0/len(found_tickers[:5])]*len(found_tickers[:5]), capital_tnd=100000) if hasattr(_rb_p, "analyser_portefeuille") else None
        _vols = [f"**{t}** (`{float(df_kb.loc[df_kb['ticker']==t, 'volatility'].iloc[0]):.1f}%`)" for t in found_tickers[:5]]
        return f"### 📊 Analyse Quantitative Multi-Titres ({', '.join(found_tickers[:5])})\n\n- **Volatilités annualisées individuelles :** {', '.join(_vols)}\n- **Diversification :** L'allocation équipondérée réduit le risque spécifique grâce à la matrice de covariance lissée (`λ = 0,4`). Utilisez le module **Risque & Allocation** pour simuler la VaR 95 % exacte selon vos pondérations."

    # Cas 1 : Comparaison multi-valeurs (2 a 5 titres)
    if len(found_tickers) >= 3:
        _rows = [df_kb[df_kb["ticker"] == t].iloc[0] for t in found_tickers[:5]]
        _hdr = "| Indicateur | " + " | ".join(f"**{r['ticker']}**" for r in _rows) + " |\n| :--- | " + " | ".join(":---:" for _ in _rows) + " |"
        _l1 = "| **Secteur** | " + " | ".join(str(r["sector"]) for r in _rows) + " |"
        _l2 = "| **Dernier Cours** | " + " | ".join(f"`{r['close']:.3f}` TND" for r in _rows) + " |"
        _l3 = "| **Perf. 3 Mois** | " + " | ".join(f"`{r['perf_3m']:+.2f}` %" for r in _rows) + " |"
        _l4 = "| **Volatilité Ann.** | " + " | ".join(f"`{r['volatility']:.1f}` %" for r in _rows) + " |"
        _l5 = "| **Volume (titres/j)** | " + " | ".join(f"`{r['avg_cap']:,.0f}`" for r in _rows) + " |"
        _best_m = max(_rows, key=lambda x: float(x["perf_3m"] or -999))
        _low_v = min(_rows, key=lambda x: float(x["volatility"] or 999))
        return f"### ⚖️ Comparatif Multi-Valeurs ({' vs '.join(t for t in found_tickers[:5])})\n\n{_hdr}\n{_l1}\n{_l2}\n{_l3}\n{_l4}\n{_l5}\n\n**Synthèse IA :** Sur 3 mois, **{_best_m['ticker']}** mène le momentum (`{_best_m['perf_3m']:+.2f}%`), tandis que **{_low_v['ticker']}** présente la plus faible volatilité (`{_low_v['volatility']:.1f}%`)."

    # Cas 1 : Comparaison de deux valeurs
    if len(found_tickers) >= 2:
        t1, t2 = found_tickers[0], found_tickers[1]
        r1 = df_kb[df_kb["ticker"] == t1].iloc[0]
        r2 = df_kb[df_kb["ticker"] == t2].iloc[0]
        # Analyse intelligente du momentum, de la volatilite active et des alertes de liquidite
        mom_leader = t1 if r1['perf_3m'] >= r2['perf_3m'] else t2
        mom_val = max(r1['perf_3m'], r2['perf_3m'])
        liq1, liq2 = float(r1['avg_cap'] or 0), float(r2['avg_cap'] or 0)
        vol1, vol2 = float(r1['volatility'] or 0), float(r2['volatility'] or 0)
        if liq1 <= 0 and liq2 <= 0:
            vol_note = "aucune des deux valeurs n'enregistre de liquidit? active (`0 TND/j`), rendant la volatilit? statistique non significative"
        elif liq1 <= 0:
            vol_note = f"**{t1}** est fig? sans ?changes (`0 TND/j`, volatilit? nulle artificielle), tandis que **{t2}** affiche une volatilit? active de `{vol2:.1f}%`"
        elif liq2 <= 0:
            vol_note = f"**{t2}** est fig? sans ?changes (`0 TND/j`, volatilit? nulle artificielle), tandis que **{t1}** affiche une volatilit? active de `{vol1:.1f}%`"
        else:
            low_vol_tk = t1 if vol1 <= vol2 else t2
            low_vol_val = min(vol1, vol2)
            vol_note = f"**{low_vol_tk}** pr?sente le profil actif le moins volatil (`{low_vol_val:.1f}%`)"
        alerts = []
        for _tk, _liq in [(t1, liq1), (t2, liq2)]:
            if _liq <= 0:
                alerts.append(f"**{_tk}** est **non cot? / sans liquidit? (`0 TND/j`)** : risque ?lev? d'ex?cution (carnet fig?)")
            elif _liq < 1000:
                alerts.append(f"**{_tk}** pr?sente une **faible liquidit? (`{_liq:,.0f} TND/j`)** : privil?giez exclusivement des ordres ? cours limit?")
        if alerts:
            alert_line = f"\n\n⚠️ **Alerte Liquidité & Exécution BVMT :** {' ; '.join(alerts)}. Intégrez les frais d'intermédiation (`0,80 % HT` négociable), le taux directeur BCT (`7,00 %`) et le plafond UCITS (`10 %` max par ligne)."
        else:
            alert_line = "\n\n💡 **Conseil Exécution BVMT :** Liquidité satisfaisante sur les deux lignes ; int?grez les frais d'intermédiation (`0,80 % HT` négociable), le taux directeur BCT (`7,00 %`) et le plafond UCITS (`10 %` max par ligne)."
        return (
            f"### ⚖️ Comparatif Analytique : **{t1}** vs **{t2}**\n\n"
            f"| Indicateur | **{t1}** ({r1['name']}) | **{t2}** ({r2['name']}) |\n"
            f"| :--- | :---: | :---: |\n"
            f"| **Secteur** | {r1['sector']} | {r2['sector']} |\n"
            f"| **Dernier Cours** | `{r1['close']:.3f}` TND | `{r2['close']:.3f}` TND |\n"
            f"| **Variation Séance** | `{r1['var_1d']:+.2f}` % | `{r2['var_1d']:+.2f}` % |\n"
            f"| **Performance 1 Mois** | `{r1['perf_1m']:+.2f}` % | `{r2['perf_1m']:+.2f}` % |\n"
            f"| **Performance 3 Mois** | `{r1['perf_3m']:+.2f}` % | `{r2['perf_3m']:+.2f}` % |\n"
            f"| **Volatilité Annualisée** | `{r1['volatility']:.1f}` % | `{r2['volatility']:.1f}` % |\n"
            f"| **Volume Moyen (titres/j)** | `{r1['avg_cap']:,.0f}` | `{r2['avg_cap']:,.0f}` |\n\n"
            f"**Synthèse IA :** Sur les 3 derniers mois, **{mom_leader}** affiche le meilleur momentum (`{mom_val:+.2f}%`), tandis que {vol_note}.{alert_line}"
        )

    # Cas 2 : Diagnostic approfondi d'une valeur
    if len(found_tickers) == 1:
        tk = found_tickers[0]
        _pre = _message_donnees_bloquant(tk)
        if _pre:
            return _pre
        r = df_kb[df_kb["ticker"] == tk].iloc[0]
        sec_df = df_kb[df_kb["sector"] == r["sector"]]
        sec_perf_3m = float(sec_df["perf_3m"].mean()) if not sec_df.empty else 0.0
        rel_sec = r["perf_3m"] - sec_perf_3m

        profil_risque = "Faible (Valeur défensive)" if r["volatility"] < 18 else ("Modéré" if r["volatility"] < 30 else "Élevé (Valeur dynamique)")
        tendance = "Haussière" if r["perf_1m"] > 0 and r["perf_3m"] > 0 else ("Baissière" if r["perf_1m"] < 0 and r["perf_3m"] < 0 else "Consolidation / Neutre")

        return (
            f"### 🎯 Diagnostic IA : **{tk} — {r['name']}**\n"
            f"- **Secteur :** {r['sector']} | **Dernier cours :** `{r['close']:.3f} TND` (`{r['var_1d']:+.2f}%` sur la séance)\n"
            f"- **Dynamique de prix :** Tendance **{tendance}** (`{r['perf_1m']:+.2f}%` sur 1 mois | `{r['perf_3m']:+.2f}%` sur 3 mois)\n"
            f"- **Force Relative Sectorielle :** `{rel_sec:+.2f}%` par rapport à la moyenne de son secteur (`{sec_perf_3m:+.2f}%`)\n"
            f"- **Profil de Risque :** **{profil_risque}** (Volatilité annualisée : `{r['volatility']:.1f}%` | Volume moyen : `{r['avg_cap']:,.0f} titres/jour`)\n"
            f"- **Contexte Macro 2026 :** Avec un taux directeur BCT à **{bct_val}** et une inflation à **{inf_val}**, privilégiez une entrée fractionnée en intégrant les frais d'intermédiation (`0,80 %` (négociable)) et le plafond réglementaire UCITS (`10 %` max par ligne)."
        ) + _bloc_donnees(tk, r)

    # Cas 3 : Recommandation sectorielle / macro
    if any(k in q_low for k in ["secteur", "macro", "bct", "taux", "investir", "allocation"]):
        stocks_only = df_kb[~df_kb["sector"].str.lower().isin(["indice", "indices"])]
        top_sec = stocks_only.groupby("sector")["perf_3m"].mean().sort_values(ascending=False).head(3)
        lines_s = "\n".join([f"- **{s}** : `{p:+.2f} %` sur 3 mois" for s, p in top_sec.items()])
        return (
            f"### 🏛️ Stratégie Sectorielle & Contexte Macro (BCT : {bct_val} | Inflation : {inf_val})\n"
            f"Dans un environnement de taux directeur à **{bct_val}**, les secteurs affichant la meilleure résilience sur 3 mois sont :\n{lines_s}\n\n"
            f"**Conseil d'allocation :** Combinez un socle défensif (Banques liquides / Agroalimentaire) avec une poche diversifiée respectant la règle **UCITS 5/10/40** et l'avantage fiscal du **CEA**."
        )

    # Cas 4 : Top opportunites / momentum / faible risque
    stocks_only = df_kb[~df_kb["sector"].str.lower().isin(["indice", "indices"])]
    if any(k in q_low for k in ["stable", "d\u00e9fensif", "defensif", "faible risque", "prudent"]):
        from risque_bvmt import selection_portefeuille
        ptf = selection_portefeuille(k=5, capital=50000, n_candidats=16, db_path="data/bvmt.db")
        retenus = list(ptf["titres"]) if ptf.get("statut") == "ok" else []
        sub = stocks_only[stocks_only["ticker"].isin(retenus)].copy()
        sub["_ord"] = sub["ticker"].apply(lambda t: retenus.index(t) if t in retenus else 99)
        sub = sub.sort_values("_ord")
        note_ptf = f"\n\n\U0001f4ca **Optimisation Variance Minimale (50 000 TND) :** {ptf['message']}" if ptf.get("statut") == "ok" else ""
        rows_md = "\n".join([f"- **{r['ticker']}** ({r['name']}) \u2014 Cours : `{_safe_num(r.get('close')):.3f} TND` | 3M : `{_safe_num(r.get('perf_3m')):+.2f}%` | Volatilit\u00e9 ann. : `{_safe_num(r.get('volatility')):.1f}%`" for _, r in sub.iterrows()])
        return f"### \U0001f6e1\ufe0f Top 5 des valeurs liquides les plus stables (Matrice de Covariance & Filtre Liquidit\u00e9)\n{rows_md}{note_ptf}\n\n*M\u00e9thode : s\u00e9lection \u00e0 variance minimale parmi les valeurs liquides (\u2265 40 s\u00e9ances, \u2264 25 % jours sans volume, exclusion des indices et titres fig\u00e9s type TAIR/SCB).*"
    else:
        sub = stocks_only.sort_values("perf_3m", ascending=False).head(5)
        tit_list = "🚀 Top 5 des valeurs les plus performantes sur 3 mois"

    rows_md = "\n".join([f"- **{r['ticker']}** ({r['name']}) - Cours : `{_safe_num(r.get('close')):.3f} TND` | 3M : `{_safe_num(r.get('perf_3m')):+.2f}%` | Volatilité : `{_safe_num(r.get('volatility')):.1f}%`" for _, r in sub.iterrows()])
    return f"### {tit_list}\n{rows_md}\n\n*Astuce : Demandez-moi l'analyse détaillée d'une société (ex: « Analyse BIAT ») ou une comparaison (ex: « Compare SFBT et DELICE »).*"


def render_ai_agent_page(db_path: str = "data/bvmt.db"):
    st.markdown("<div style='font-size:22px; font-weight:700; color:#0f172a; margin-bottom:2px;'>🤖 Agent IA Financier &amp; Quantitatif \u2014 \u03b2TAQ.AI</div>", unsafe_allow_html=True)
    st.caption("Assistant décisionnel instantané connecté à votre base de données BVMT, aux 17 secteurs et aux repères macro 2026.")

    df_kb, macros = _load_ai_knowledge_base(db_path)

    # Suggestions rapides en 1 clic
    st.markdown("<div style='font-size:13px; font-weight:600; color:#64748b; margin-bottom:6px;'>💡 Questions rapides :</div>", unsafe_allow_html=True)
    b1, b2, b3, b4 = st.columns(4)
    quick_q = None
    if b1.button("🎯 Analyse BIAT", width='stretch'):
        quick_q = "Analyse complète de la BIAT"
    if b2.button("⚖️ Compare SFBT et DELICE", width='stretch'):
        quick_q = "Compare SFBT et DELICE"
    if b3.button("🏛️ Quel secteur privilégier ?", width='stretch'):
        quick_q = "Quel secteur privilégier avec le taux BCT actuel ?"
    if b4.button("🛡️ Valeurs les plus stables", width='stretch'):
        quick_q = "Quelles sont les valeurs à faible risque les plus stables ?"
    col_audit_btn, col_sim_btn = st.columns(2)
    with col_audit_btn:
        if st.button("\U0001fa7a Auditer mon Compte Virtuel (CTO / CEA) en temps r\u00e9el", type="primary", width="stretch"):
            quick_q = "Audite mon compte virtuel"
    with col_sim_btn:
        if st.button("\U0001f680 Simulateur IA : Budget, Capacit\u00e9s & 3 Propositions (CTO / CEA)", type="secondary", width="stretch"):
            st.session_state["show_ai_budget_sim"] = not st.session_state.get("show_ai_budget_sim", False)
    if st.session_state.get("show_ai_budget_sim", False):
        with st.container(border=True):
            st.markdown("#### \U0001f9ee Simulateur IA de Budget, Capacit\u00e9s Financi\u00e8res & Lois CTO / CEA")
            sc1, sc2, sc3, sc4 = st.columns(4)
            with sc1:
                sim_budget = st.number_input("Budget (TND)", min_value=500.0, max_value=5000000.0, value=25000.0, step=1000.0, key="sim_btaq_budget")
            with sc2:
                sim_cap = st.selectbox("Capacit\u00e9 & Profil", ["Prudent (S\u00e9curit\u00e9)", "\u00c9quilibr\u00e9 (Croissance)", "Dynamique (Alpha)"], index=1, key="sim_btaq_cap")
            with sc3:
                sim_acc = st.selectbox("Nature du Compte", ["CEA (D\u00e9fiscalisation IRPP)", "CTO (Liquidit\u00e9 Libre)"], key="sim_btaq_acc")
            with sc4:
                sim_hor = st.slider("Horizon (ans)", 1, 15, 5, key="sim_btaq_hor")
            if st.button("\u2728 G\u00e9n\u00e9rer mes 3 Propositions & Analyse Fiscale", type="primary", width="stretch", key="run_sim_btaq_btn"):
                st.session_state["sim_btaq_payload"] = (sim_budget, sim_cap, sim_acc, sim_hor)
                quick_q = f"Simulation IA Budget {sim_budget:,.0f} TND | {sim_acc} | {sim_cap} ({sim_hor} ans)"

    if "ai_chat_history" not in st.session_state:
        st.session_state["ai_chat_history"] = [
            {"role": "assistant", "content": "Bonjour ! Je suis votre **Agent IA Financier \u03b2TAQ.AI**. Posez-moi une question sur une société cotée (ex: *« Analyse BIAT »*), demandez une comparaison (*« Compare SFBT et DELICE »*) ou interrogez-moi sur les secteurs et la macro-économie tunisienne."}
        ]

    user_q = st.chat_input("Posez votre question financière (ex: Analyse ATTIJARI, Compare BIAT et BNA, Meilleurs secteurs...)...")
    final_q = quick_q or user_q

    if final_q:
        st.session_state["ai_chat_history"].append({"role": "user", "content": final_q})
        try:
            q_low = final_q.lower()
            if st.session_state.get("sim_btaq_payload") and "simulation ia budget" in q_low:
                _sb, _sc, _sa, _sh = st.session_state.pop("sim_btaq_payload")
                ans = _run_budget_simulator_3_proposals(_sb, _sc, _sa, _sh, df_kb, macros)
            elif any(k in q_low for k in ["audite", "audit", "mon compte", "mon portefeuille", "mon cea", "mes positions"]):
                ans = _audit_user_virtual_portfolio(db_path, df_kb, macros)
            else:
                ans = _generate_ai_answer(final_q, df_kb, macros)
        except Exception as _e:
            ans = f"⚠️ Détail technique : {_e}"

        st.session_state["ai_chat_history"].append({"role": "assistant", "content": ans})
        if not str(ans).startswith("⚠️"):
            try:
                import auth_manager as _am_pass
                _au = st.session_state.get("auth_user") or {}
                if _au.get("id"):
                    _am_pass.consume_pass_quota(int(_au["id"]), db_path)
            except Exception:
                pass


    hist = st.session_state.get("ai_chat_history", [])
    if len(hist) >= 3:
        c_lbl, c_rst = st.columns([4, 1.3])
        c_lbl.markdown(f"**💬 Dernière demande :** *{hist[-2]['content']}*")
        if c_rst.button("🗑️ Réinitialiser le chat", type="primary", width="stretch", key="btn_rst_ia"):
            st.session_state["ai_chat_history"] = [hist[0]]
            st.rerun()
        with st.chat_message("assistant"):
            st.markdown(hist[-1]["content"])
        if len(hist) > 3:
            with st.expander(f"📜 Historique précédent ({(len(hist)-3)//2})", expanded=False):
                for idx in range(len(hist) - 4, 0, -2):
                    st.markdown(f"**Q :** {hist[idx]['content']}")
                    st.markdown(hist[idx + 1]["content"])
                    st.markdown("---")
    else:
        with st.chat_message("assistant"):
            st.markdown(hist[0]["content"])

    st.divider()
    last_audit = next((m["content"] for m in reversed(hist) if "Audit Quantitatif de votre Compte Virtuel" in m.get("content", "")), None)
    if last_audit:
        pdf_bytes = _build_audit_pdf_bytes(last_audit)
        _c_pdf1, _c_pdf2 = st.columns([1.6, 3.4])
        with _c_pdf1:
            st.download_button(
                label="📄 Exporter l'Audit (PDF)",
                data=pdf_bytes,
                file_name=f"Audit_Portefeuille_BTAQ_AI_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}.pdf",
                mime="application/pdf",
                type="primary",
                width='stretch',
                key="dl_audit_pdf_btn"
            )

    with st.expander("⚡ Passerelle Rapide : Exécuter une idée ou rééquilibrer mon Compte Virtuel", expanded=True):
        reb_plan = st.session_state.get("ia_rebalance_plan")
        avail_tickers = sorted(df_kb["ticker"].dropna().astype(str).unique().tolist()) if ("df_kb" in locals() and not df_kb.empty) else ["BIAT", "SFBT", "ATTIJARI", "DH"]
        def_tk = reb_plan["sell_ticker"] if reb_plan else ("BIAT" if "BIAT" in avail_tickers else (avail_tickers[0] if avail_tickers else "BIAT"))
        def_md_idx = 1 if reb_plan else 0
        def_qty = int(reb_plan["sell_qty"]) if reb_plan else 10

        c_tk, c_md, c_amt, c_go = st.columns([0.28, 0.32, 0.22, 0.18], vertical_alignment="bottom")
        sel_tk = c_tk.selectbox("Action BVMT", avail_tickers, index=avail_tickers.index(def_tk) if def_tk in avail_tickers else 0, key="ia_bridge_tk")
        sel_mode = c_md.selectbox("Stratégie", ["Achat Immédiat (Marché)", "Vente Immédiate (Rééquilibrage)", "Plan DCA Mensuel"], index=def_md_idx, key="ia_bridge_md")
        lbl_val = "Budget (DT / mois)" if "DCA" in sel_mode else ("Qté à vendre" if "Vente" in sel_mode else "Qté à acheter")
        sel_val = c_amt.number_input(lbl_val, min_value=1, value=300 if "DCA" in sel_mode else def_qty, step=1, key="ia_bridge_val")

        # Affichage immédiat du cours marché réel, du montant estimé et des liquidités
        ctx = _bridge_context(db_path, sel_tk)
        px_live, u_r = ctx["px"], ctx["account"]
        bridge_ok = bool(px_live and u_r)
        if not px_live:
            st.warning(f"Aucun cours disponible pour {sel_tk} : l'exécution est désactivée tant que la base ne contient pas son dernier cours.")
        if not u_r:
            st.info("Vous n'avez pas encore de Compte Virtuel : ouvrez la page **Compte Virtuel** pour en créer un avant d'exécuter un ordre.")
        live_px = float(px_live) if px_live else 0.0
        live_cash = float(u_r[1]) if u_r and u_r[1] is not None else 0.0
        live_bpct = float(u_r[2]) if u_r and u_r[2] is not None else 0.80

        if not bridge_ok:
            pass
        elif "DCA" in sel_mode:
            est_actions = int(sel_val // live_px) if live_px > 0 else 0
            st.caption(f"💹 Cours marché **{sel_tk}** : **{live_px:.3f} DT** | ~**{est_actions} actions/mois** | Liquidités : **{live_cash:,.3f} DT**")
        else:
            import order_engine as oe
            f_prev = oe.compute_tunisian_fees(int(sel_val) * live_px, live_bpct)
            net_lbl = f"Coût net : **{f_prev['net_buy']:,.3f} DT**" if "Achat" in sel_mode else f"Produit net : **{f_prev['net_sell']:,.3f} DT**"
            st.caption(f"💹 Cours marché **{sel_tk}** : **{live_px:.3f} DT** | Brut : **{f_prev['gross']:,.3f} DT** | {net_lbl} *(frais & TVA inclus)* | Liquidités : **{live_cash:,.3f} DT**")

        if c_go.button("🚀 Exécuter", type="primary", width='stretch', key="ia_bridge_go", disabled=not bridge_ok):
            import order_engine as oe
            conn_b = sqlite3.connect(db_path, timeout=20.0)
            uid_b = int(u_r[0])
            now_s, tod_s = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"), pd.Timestamp.now().strftime("%Y-%m-%d")
            if "Achat" in sel_mode:
                if oe._book_transaction_to_virtual_account(conn_b, uid_b, sel_tk, "BUY", int(sel_val), live_px, live_bpct):
                    fees = oe.compute_tunisian_fees(int(sel_val) * live_px, live_bpct)["total_fees"]
                    conn_b.execute("INSERT INTO virtual_orders (account_id, ticker, side, order_type, quantity, executed_price, total_fees, status, created_at, executed_at) VALUES (?, ?, 'BUY', 'MARCHE', ?, ?, ?, 'EXECUTED', ?, ?)", (uid_b, sel_tk, int(sel_val), live_px, fees, now_s, now_s))
                    st.success(f"✅ Achat exécuté : {int(sel_val)} {sel_tk} à {live_px:.3f} DT !")
                else:
                    st.error("Solde liquidités insuffisant sur votre Compte Virtuel.")
            elif "Vente" in sel_mode:
                if oe._book_transaction_to_virtual_account(conn_b, uid_b, sel_tk, "SELL", int(sel_val), live_px, live_bpct):
                    fees = oe.compute_tunisian_fees(int(sel_val) * live_px, live_bpct)["total_fees"]
                    conn_b.execute("INSERT INTO virtual_orders (account_id, ticker, side, order_type, quantity, executed_price, total_fees, status, created_at, executed_at) VALUES (?, ?, 'SELL', 'MARCHE', ?, ?, ?, 'EXECUTED', ?, ?)", (uid_b, sel_tk, int(sel_val), live_px, fees, now_s, now_s))
                    st.session_state.pop("ia_rebalance_plan", None)
                    st.success(f"✅ Vente exécutée : {int(sel_val)} {sel_tk} à {live_px:.3f} DT ! Liquidités créditées.")
                else:
                    st.error(f"Quantité détenue sur {sel_tk} insuffisante.")
            else:
                conn_b.execute("INSERT INTO virtual_orders (account_id, ticker, side, order_type, dca_amount_tnd, dca_frequency_days, next_execution_date, status, created_at) VALUES (?, ?, 'BUY', 'DCA', ?, 30, ?, 'ACTIVE_DCA', ?)", (uid_b, sel_tk, float(sel_val), tod_s, now_s))
                st.success(f"✅ Plan DCA activé sur {sel_tk} ({float(sel_val):.0f} DT / mois) !")
            conn_b.commit()
            conn_b.close()

def _audit_user_virtual_portfolio(db_path: str, df_kb: pd.DataFrame, macros: dict) -> str:
    uid = _current_user_id()
    if uid is None:
        return "⚠️ Session non identifiée : reconnectez-vous pour auditer votre Compte Virtuel."

    try:
        conn = sqlite3.connect(db_path, timeout=20.0)
    except sqlite3.Error:
        return "⚠️ Base de données momentanément indisponible. Réessayez dans quelques instants."
    try:
        acc = conn.execute("SELECT account_type, initial_cash, cash_balance, broker_fee_pct FROM virtual_accounts WHERE user_id = ?", (uid,)).fetchone()
        if not acc:
            return "⚠️ Vous n'avez pas encore de Compte Virtuel. Ouvrez la page **Compte Virtuel** pour en créer un, puis relancez l'audit."
        txs = conn.execute("SELECT ticker, SUM(CASE WHEN side='ACHAT' THEN qty ELSE -qty END) AS net_qty, SUM(CASE WHEN side='ACHAT' THEN net_amount ELSE 0 END) AS total_buy_cost, SUM(CASE WHEN side='ACHAT' THEN qty ELSE 0 END) AS total_buy_qty FROM virtual_transactions WHERE user_id = ? GROUP BY ticker HAVING net_qty > 0", (uid,)).fetchall()
        try:
            act_row = conn.execute("SELECT COUNT(*) FROM virtual_orders WHERE account_id = ? AND status IN ('PENDING', 'ACTIVE_DCA')", (uid,)).fetchone()
        except sqlite3.OperationalError:
            act_row = (0,)
    except sqlite3.OperationalError:
        return "⚠️ Le module Compte Virtuel n'est pas encore initialisé. Ouvrez d'abord la page **Compte Virtuel**, puis relancez l'audit."
    finally:
        conn.close()

    acc_type, init_cash, cash_bal, _ = acc
    init_cash, cash_bal = float(init_cash), float(cash_bal)
    nb_actifs, = act_row if act_row else (0,)
    tmm_entry = macros.get("TMM", ("TMM", 7.0))
    tmm_val = float(tmm_entry[1]) if (isinstance(tmm_entry, (tuple, list)) and len(tmm_entry) >= 2) else 7.0

    price_map, sector_map = {}, {}
    if not df_kb.empty and "ticker" in df_kb.columns:
        for _, r in df_kb.iterrows():
            price_map[r["ticker"]] = float(r.get("last_close", r.get("close", 0)) or 0)
            sector_map[r["ticker"]] = str(r.get("sector", "Autres"))

    equity_val, lines_md, held_tickers = 0.0, [], set()
    for tk, qty, buy_cost, buy_qty in txs:
        qty = int(qty)
        pru = (float(buy_cost) / int(buy_qty)) if int(buy_qty) > 0 else 0.0
        cur_p = price_map.get(tk, pru)
        val = qty * cur_p
        pnl, pnl_pct = val - (qty * pru), (((cur_p / pru) - 1) * 100 if pru > 0 else 0.0)
        equity_val += val
        held_tickers.add(tk)
        lines_md.append((tk, qty, pru, cur_p, val, pnl, pnl_pct, sector_map.get(tk, "Autres")))

    total_portfolio = cash_bal + equity_val
    global_pnl = total_portfolio - init_cash
    global_pnl_pct = (global_pnl / init_cash) * 100 if init_cash > 0 else 0.0
    equity_ratio = (equity_val / total_portfolio) * 100 if total_portfolio > 0 else 0.0

    report = [
        f"### 🩺 Audit Quantitatif de votre Compte Virtuel ({acc_type})",
        f"- **Valorisation Totale :** **{total_portfolio:,.3f} DT** *(Capital initial : {init_cash:,.0f} DT)*",
        f"- **Performance Globale :** **{global_pnl:+,.3f} DT ({global_pnl_pct:+.2f} %)** vs TMM BCT (**{tmm_val:.2f} % / an**)",
        f"- **Allocation :** **{equity_ratio:.1f} % Actions** ({equity_val:,.3f} DT) | **{(100 - equity_ratio):.1f} % Liquidités** ({cash_bal:,.3f} DT) | **Ordres Actifs :** {int(nb_actifs)}",
        ""
    ]

    if not lines_md:
        report.append("💡 **Diagnostic :** Portefeuille 100 % en liquidités. Démarrez une allocation diversifiée sur 3 à 5 leaders de la BVMT.")
        return "\n".join(report)

    report.append("#### 📊 Détail de vos Positions :")
    excess_lines = []
    for tk, qty, pru, cur_p, val, pnl, pnl_pct, sec in lines_md:
        w = (val / total_portfolio) * 100
        report.append(f"- **{tk}** ({sec}) : {qty} actions | PRU `{pru:.3f}` → Cours `{cur_p:.3f} DT` | Poids **{w:.1f} %** | P&L : **{pnl:+,.3f} DT ({pnl_pct:+.2f} %)**")
        if w > 35.0 and cur_p > 0:
            qty_to_sell = min(max(1, int(round((val - 0.35 * total_portfolio) / cur_p))), max(1, qty - 1))
            excess_lines.append((tk, sec, w, qty_to_sell, cur_p, qty_to_sell * cur_p))

    report.append("\n#### 🎯 Plan d'Arbitrage & Rééquilibrage Recommandé :")
    if excess_lines:
        excess_lines.sort(key=lambda x: x[2], reverse=True)
        main_tk, main_sec, main_w, sell_q, sell_px, freed_cash = excess_lines[0]
        st.session_state["ia_rebalance_plan"] = {"sell_ticker": main_tk, "sell_qty": sell_q}
        report.append(f"1. **Alléger {main_tk} ({main_sec}) :** Poids actuel **{main_w:.1f} %** (plafond Markowitz **35,0 %**) → **Vendre {sell_q} actions** à `{sell_px:.3f} DT` pour libérer **{freed_cash:,.3f} DT** *(pré-rempli ci-dessous)*.")

        # Calcule le vrai Ratio de Sharpe depuis la table prices (comme l'optimiseur Markowitz)
        conn_s = sqlite3.connect(db_path, timeout=20.0)
        df_px = pd.read_sql("SELECT ticker, date, close FROM prices ORDER BY ticker, date", conn_s)
        conn_s.close()
        sharpe_map = {}
        if not df_px.empty:
            for tk_g, grp in df_px.groupby("ticker"):
                if len(grp) >= 60:
                    rets = grp["close"].pct_change().dropna()
                    if rets.std() > 0:
                        sharpe_map[tk_g] = float(((rets.mean() * 250) - (tmm_val / 100.0)) / (rets.std() * (250 ** 0.5)))

        candidates = []
        if not df_kb.empty and "ticker" in df_kb.columns:
            for _, r in df_kb.iterrows():
                c_tk, c_sec = r["ticker"], str(r.get("sector", "Autres"))
                c_px = float(r.get("last_close", r.get("close", 0)) or 0)
                # Exclut les penny stocks (< 2 DT) et valeurs sans historique suffisant
                if c_tk not in held_tickers and c_px >= 2.0 and c_sec != main_sec and c_tk in sharpe_map:
                    candidates.append((sharpe_map[c_tk], c_tk, c_sec, c_px))
        candidates.sort(reverse=True); top10_bvmt = candidates[:10]
        picked, picked_secs = [], set()
        for _, c_tk, c_sec, c_px in top10_bvmt:
            if c_sec not in picked_secs:
                picked.append((c_tk, c_sec, c_px))
                picked_secs.add(c_sec)
            if len(picked) == 3:
                break

        if picked:
            budget_each = freed_cash / len(picked)
            report.append(f"2. **Réallouer les {freed_cash:,.3f} DT vers {len(picked)} actions cibles issues du Top 10 BVMT (Ratio de Sharpe & Diversification) :**")
            for c_tk, c_sec, c_px in picked:
                buy_q = max(1, int(budget_each // c_px))
                report.append(f"   - **{c_tk}** *(Secteur : {c_sec}, Cours : {c_px:.3f} DT)* → Acheter **{buy_q} actions** (~**{(buy_q * c_px):,.3f} DT**)")
    else:
        st.session_state.pop("ia_rebalance_plan", None)
        report.append("- **Aucune ligne en excès (> 35 % — norme Markowitz) :** Votre allocation est équilibrée.")

    if acc_type == "CEA" and equity_ratio < 80.0:
        report.append(f"- **Règle fiscale CEA :** Investissez encore **{((0.80 * total_portfolio) - equity_val):,.0f} DT** en actions pour atteindre le quota des **80 %**.")

    return "\n".join(report)






def _build_audit_pdf_bytes(markdown_text: str) -> bytes:
    import re, textwrap, unicodedata
    from fpdf import FPDF

    class BTAQAuditPDF(FPDF):
        def header(self):
            self.set_fill_color(11, 25, 44)
            self.rect(0, 0, 210, 28, "F")
            self.set_fill_color(212, 175, 55)
            self.rect(0, 28, 210, 1.5, "F")
            self.set_xy(10, 6)
            self.set_text_color(212, 175, 55)
            self.set_font("Symbol", "", 18)
            self.cell(4.5, 9, "b", new_x="RIGHT", new_y="TOP")
            self.set_font("Helvetica", "B", 16)
            self.cell(14.5, 9, "TAQ", new_x="RIGHT", new_y="TOP")
            self.set_text_color(16, 185, 129)
            self.cell(11, 9, ".AI", new_x="RIGHT", new_y="TOP")
            self.set_text_color(255, 255, 255)
            self.set_font("Helvetica", "B", 10.5)
            self.cell(0, 9, "  |  RAPPORT D'AUDIT QUANTITATIF DE PORTEFEUILLE", new_x="LMARGIN", new_y="NEXT")
            self.set_x(10)
            self.set_font("Helvetica", "", 8.5)
            self.set_text_color(203, 213, 225)
            self.cell(0, 6, f"Bourse, Technologie & Analyse Quantitative | www.btaq.tn | Edition : {pd.Timestamp.now().strftime('%d/%m/%Y %H:%M')}", new_x="LMARGIN", new_y="NEXT")
            self.ln(8)

        def footer(self):
            self.set_y(-15)
            self.set_draw_color(212, 175, 55)
            self.line(10, self.get_y(), 200, self.get_y())
            self.set_font("Helvetica", "I", 8)
            self.set_text_color(100, 116, 139)
            self.cell(165, 8, "2026 bTAQ.AI - 01 Rue 13 Aout 1956, Carthage Byrsa, 2025 Tunis | www.btaq.tn | contact@btaq.tn", align="L")
            self.cell(0, 8, f"Page {self.page_no()}/{{nb}}", align="R")

    pdf = BTAQAuditPDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_text_color(15, 23, 42)
    for raw in markdown_text.splitlines():
        clean = re.sub(r"[#*`]", "", raw).strip()
        clean = unicodedata.normalize("NFKD", clean).encode("ascii", "ignore").decode("ascii")
        if not clean:
            pdf.ln(3)
            continue
        is_title = any(clean.startswith(p) for p in ("Audit Quantitatif", "Plan d'Arbitrage", "Detail de vos"))
        pdf.set_font("Helvetica", "B" if is_title else "", 10.5 if is_title else 9.5)
        pdf.set_text_color(11, 25, 44) if is_title else pdf.set_text_color(30, 41, 59)
        for seg in textwrap.wrap(clean, width=88, break_long_words=True):
            pdf.set_x(10)
            pdf.cell(0, 5.8, seg, new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def _generate_ai_answer(q, df_kb, macros):
    res = _generate_ai_answer_core(q, df_kb, macros)
    txt = _get_ped_txt()
    return res if txt in str(res) else f"{res}\n\n---\n*{txt}*"


