import streamlit as st
import sqlite3
import numpy as np
import pandas as pd


def _compute_rsi(closes: np.ndarray, period: int = 14) -> float:
    if len(closes) <= period:
        return 50.0
    deltas = np.diff(closes[-(period + 1):])
    gains = np.where(deltas > 0, deltas, 0.0)
    losses = np.where(deltas < 0, -deltas, 0.0)
    avg_gain = float(np.mean(gains))
    avg_loss = float(np.mean(losses))
    if avg_loss < 1e-9:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return float(100.0 - (100.0 / (1.0 + rs)))


@st.cache_data(ttl=300)
def run_ai_analysis(ticker: str, horizon_days: int = 15, db_path: str = "data/bvmt.db"):
    conn = sqlite3.connect(db_path)
    try:
        df = pd.read_sql_query(
            "SELECT date, close, volume FROM prices WHERE UPPER(ticker) = ? ORDER BY date",
            conn,
            params=(ticker.upper(),)
        )
    finally:
        conn.close()

    if df.empty or len(df) < 2:
        return None

    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df["volume"] = pd.to_numeric(df["volume"], errors="coerce").fillna(0.0)
    df = df.dropna(subset=["close"]).reset_index(drop=True)
    if len(df) < 2:
        return None

    closes = df["close"].values
    vols = df["volume"].values
    last_price = float(closes[-1])
    if last_price <= 0:
        return None

    # 1. Analyse specifique de la liquidite BVMT (seances actives vs seances figees)
    recent_w = min(60, len(df))
    active_ratio = float((vols[-recent_w:] > 0).mean())
    avg_vol_dt = float(np.mean(closes[-recent_w:] * vols[-recent_w:]))

    if active_ratio >= 0.85 and avg_vol_dt >= 25000:
        liq_grade = "A (Très liquide)"
        liq_score = 95.0
    elif active_ratio >= 0.65 and avg_vol_dt >= 5000:
        liq_grade = "B (Liquide)"
        liq_score = 78.0
    elif active_ratio >= 0.40:
        liq_grade = "C (Liquidité modérée)"
        liq_score = 52.0
    else:
        liq_grade = "D (Faible liquidité BVMT)"
        liq_score = 25.0

    # 2. Rendements logarithmiques filtres (evite la sous-estimation du risque sur jours sans volume)
    all_log_rets = np.diff(np.log(np.maximum(closes, 1e-6)))
    active_mask = vols[1:] > 0
    active_rets = all_log_rets[active_mask] if np.sum(active_mask) >= 3 else all_log_rets

    # Derive hybride : tendance de fond (60%) + momentum recent EWMA (40%)
    mu_long = float(np.mean(all_log_rets[-min(120, len(all_log_rets)):]))
    mu_short = float(np.mean(all_log_rets[-min(20, len(all_log_rets)):]))
    mu_hybrid = 0.60 * mu_long + 0.40 * mu_short
    # Amortissement prudent de la derive pour eviter les projections irreelles
    mu_adj = float(np.clip(mu_hybrid, -0.0035, 0.0035))

    sigma = float(np.std(active_rets[-min(90, len(active_rets)):])) if len(active_rets) > 1 else 0.012
    sigma = float(np.clip(sigma, 0.004, 0.045)) * float(np.sqrt(max(active_ratio, 0.25)))
    if len(closes) < 40:
        mu_adj = mu_adj * (len(closes) / 40.0)

    # 3. Simulation Monte-Carlo contrainte par les seuils de reservation BVMT (+/- 6.09% max/seance)
    _rng = np.random.default_rng(42)
    daily_shocks = (mu_adj - 0.5 * sigma ** 2) + sigma * _rng.normal(0, 1, (1500, horizon_days))
    # Borne logarithmique correspondant aux seuils de reservation quotidiens BVMT (~ +/- 6.09%)
    daily_shocks = np.clip(daily_shocks, -0.0628, 0.0591)
    paths = last_price * np.cumprod(np.exp(daily_shocks), axis=1)

    med = np.median(paths, axis=0)
    p16 = np.percentile(paths, 16, axis=0)
    p84 = np.percentile(paths, 84, axis=0)
    p05 = np.percentile(paths, 5, axis=0)
    p95 = np.percentile(paths, 95, axis=0)

    target = float(med[-1])
    move_pct = ((target - last_price) / last_price) * 100.0
    prob_up = float(np.mean(paths[:, -1] > last_price) * 100.0)

    # 4. Rentabilite nette apres frais tunisiens (Aller-Retour ~ 1.85% : courtage 0.6% + BVMT + RUS + TVA)
    round_trip_cost_pct = 1.85
    net_move_pct = move_pct - round_trip_cost_pct
    prob_net_profit = float(np.mean(paths[:, -1] > last_price * (1.0 + round_trip_cost_pct / 100.0)) * 100.0)
    take_profit_7_price = round(last_price * (1.07 + round_trip_cost_pct / 100.0), 3)

    # 5. Indicateurs techniques & comparaison TMM BCT (7.00% annuel)
    rsi_14 = _compute_rsi(closes, 14)
    mm20 = float(np.mean(closes[-min(20, len(closes)):]))
    mm50 = float(np.mean(closes[-min(50, len(closes)):]))
    ann_vol = sigma * np.sqrt(252)
    ann_expected_ret = move_pct * (252.0 / max(horizon_days, 1))
    alpha_vs_tmm = ann_expected_ret - 7.0

    win = min(20, len(closes))
    z_p = (last_price - float(np.mean(closes[-win:]))) / max(float(np.std(closes[-win:])), 1e-6)
    v_rat = float(vols[-1]) / max(float(np.mean(vols[-win:])), 1e-6)

    if active_ratio < 0.75 or avg_vol_dt < 5000:
        ano = f"Titre peu liquide ({active_ratio*100:.0f}% de séances cotées) — Prudence sur l'exécution"
    elif abs(z_p) >= 2.0:
        ano = f"Écart statistique marqué (Z = {z_p:+.2f} sigma) — Risque de retour à la moyenne"
    elif v_rat >= 2.5:
        ano = f"Pic de volume détecté ({v_rat:.1f}x la moyenne 20j) — Intérêt acheteur/vendeur actif"
    elif rsi_14 <= 30:
        ano = f"Zone de survente technique (RSI = {rsi_14:.0f}) — Rebond potentiel à surveiller"
    elif rsi_14 >= 72:
        ano = f"Zone de surachat technique (RSI = {rsi_14:.0f}) — Surveiller prise de bénéfices"
    else:
        ano = f"Activité normale BVMT (RSI {rsi_14:.0f} | Volume {v_rat:.1f}x moy.)"

    # 6. Regime de marche tunisien
    if last_price > mm20 > mm50 and ann_vol < 0.25:
        reg = "Tendance Haussière Structurée (Cours > MM20 > MM50)"
    elif last_price > mm20 and ann_vol >= 0.25:
        reg = "Tendance Haussière Volatile"
    elif last_price < mm20 < mm50:
        reg = "Régime Baissier / Pression Vendeuse (Cours < MM20 < MM50)"
    else:
        reg = "Consolidation Latérale / Accumulation (Range)"

    # 7. Score IA Multi-Facteurs Calibre BVMT (/100)
    s_net_pot = float(np.clip(50.0 + net_move_pct * 5.5, 0.0, 100.0))
    s_prob = float(np.clip(prob_net_profit * 1.25, 0.0, 100.0))
    s_trend = 80.0 if (last_price > mm20 > mm50) else (62.0 if last_price > mm20 else (35.0 if last_price < mm20 < mm50 else 50.0))
    s_rsi = 75.0 if 40 <= rsi_14 <= 65 else (82.0 if rsi_14 < 35 else 40.0)
    s_vol = float(np.clip(100.0 - ann_vol * 140.0, 15.0, 100.0))

    score = round(
        0.30 * s_net_pot
        + 0.25 * s_prob
        + 0.20 * liq_score
        + 0.15 * (0.6 * s_trend + 0.4 * s_rsi)
        + 0.10 * s_vol,
        1
    )

    # 8. Signal actionnable et synthese pedagogique
    if active_ratio < 0.40:
        signal_action = "SURVEILLER (Illiquide)"
        syn = (
            f"Liquidité faible sur la BVMT ({active_ratio*100:.0f}% de séances cotées, {avg_vol_dt:,.0f} DT/jour). "
            f"Privilégiez exclusivement des ordres à cours limité."
        )
    elif score >= 68 and net_move_pct > 1.0:
        signal_action = "ACHAT / RENFORCEMENT"
        syn = (
            f"Configuration favorable à J+{horizon_days} : gain potentiel net estimé à {net_move_pct:+.2f}% "
            f"après frais tunisiens (~1,85%), avec {prob_net_profit:.0f}% de probabilité de dépasser le point mort. "
            f"Cible prise de profit (+7% net) : {take_profit_7_price:.3f} TND."
        )
    elif score >= 48:
        signal_action = "CONSERVER / ACCUMULATION"
        syn = (
            f"Profil équilibré (RSI {rsi_14:.0f}, liquidité {liq_grade}). Le mouvement brut médian ({move_pct:+.2f}%) "
            f"couvre tout juste les frais de transaction (~1,85%). Attendre un repli vers MM20 ({mm20:.3f} TND) pour entrer."
        )
    else:
        signal_action = "PRUDENCE / ALLÉGEMENT"
        syn = (
            f"Momentum fragile à court terme (potentiel net {net_move_pct:+.2f}% après frais BVMT). "
            f"Risque de sous-performance par rapport au TMM sans risque (7,00%)."
        )

    return {
        "ticker": ticker.upper(),
        "last_price": last_price,
        "closes": closes,
        "median_path": med,
        "p16_path": p16,
        "p84_path": p84,
        "p05_path": p05,
        "p95_path": p95,
        "target_median": target,
        "expected_move_pct": move_pct,
        "net_move_pct": net_move_pct,
        "prob_up": prob_up,
        "prob_net_profit": prob_net_profit,
        "take_profit_7_price": take_profit_7_price,
        "ann_vol_pct": ann_vol * 100.0,
        "alpha_vs_tmm": alpha_vs_tmm,
        "rsi_14": rsi_14,
        "mm20": mm20,
        "mm50": mm50,
        "liq_grade": liq_grade,
        "active_ratio_pct": active_ratio * 100.0,
        "avg_vol_dt": avg_vol_dt,
        "signal_action": signal_action,
        "regime": reg,
        "anomalie": ano,
        "score_ia": score,
        "synthese": syn,
    }


@st.cache_data(ttl=300)
def scan_bvmt_opportunities(tickers_list, horizon_days=15, db_path="data/bvmt.db"):
    rows = []
    for tk in tickers_list:
        if str(tk).upper() in ("PX1", "PX2", "TUNINDEX", "TUNINDEX20"):
            continue
        res = run_ai_analysis(tk, horizon_days=horizon_days, db_path=db_path)
        if res:
            rows.append({
                "Valeur BVMT": res["ticker"],
                "Signal IA": res["signal_action"],
                "Score IA (/100)": res["score_ia"],
                "Dernier Cours (TND)": round(res["last_price"], 3),
                f"Cible J+{horizon_days} (TND)": round(res["target_median"], 3),
                "Gain Net Frais (%)": round(res["net_move_pct"], 2),
                "Prob. Gain Net (%)": round(res["prob_net_profit"], 1),
                "Cible +7% Net (TND)": res["take_profit_7_price"],
                "Liquidité BVMT": res["liq_grade"],
                "RSI (14j)": round(res["rsi_14"], 0),
            })
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values("Score IA (/100)", ascending=False).reset_index(drop=True)


@st.cache_data(ttl=300)
def run_bvmt_backtest(ticker: str, horizon_days: int = 15, db_path: str = "data/bvmt.db"):
    conn = sqlite3.connect(db_path)
    try:
        df = pd.read_sql_query(
            "SELECT date, close, volume FROM prices WHERE UPPER(ticker) = ? ORDER BY date",
            conn,
            params=(ticker.upper(),)
        )
    finally:
        conn.close()

    if df.empty:
        return None

    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df["volume"] = pd.to_numeric(df["volume"], errors="coerce").fillna(0.0)
    df = df.dropna(subset=["close"]).reset_index(drop=True)

    min_hist = 22
    if len(df) < min_hist + horizon_days + 5:
        return None

    closes = df["close"].values
    vols = df["volume"].values

    max_end = len(df) - horizon_days
    step = max(1, (max_end - min_hist) // 24)
    test_indices = list(range(min_hist, max_end, step))[-24:]

    dir_hits = 0
    buy_signals = 0
    buy_hits = 0
    in_band_hits = 0
    abs_pct_errors = []

    np.random.seed(42)
    for idx in test_indices:
        sub_c = closes[:idx + 1]
        sub_v = vols[:idx + 1]
        p0 = float(sub_c[-1])
        p_actual = float(closes[idx + horizon_days])
        if p0 <= 0 or p_actual <= 0:
            continue

        all_rets = np.diff(np.log(np.maximum(sub_c, 1e-6)))
        act_mask = sub_v[1:] > 0
        act_rets = all_rets[act_mask] if np.sum(act_mask) >= 10 else all_rets

        mu_l = float(np.mean(all_rets[-min(120, len(all_rets)):]))
        mu_s = float(np.mean(all_rets[-min(20, len(all_rets)):]))
        mu_a = float(np.clip(0.60 * mu_l + 0.40 * mu_s, -0.0035, 0.0035))
        sig = float(np.std(act_rets[-min(90, len(act_rets)):])) if len(act_rets) > 1 else 0.012
        sig = float(np.clip(sig, 0.004, 0.045))

        shocks = np.clip((mu_a - 0.5 * sig ** 2) + sig * np.random.normal(0, 1, (400, horizon_days)), -0.0628, 0.0591)
        sim_end = p0 * np.exp(np.sum(shocks, axis=1))

        pred_med = float(np.median(sim_end))
        p05 = float(np.percentile(sim_end, 5))
        p95 = float(np.percentile(sim_end, 95))
        prob_up = float(np.mean(sim_end > p0) * 100.0)

        pred_dir = pred_med >= p0
        actual_dir = p_actual >= p0
        if pred_dir == actual_dir:
            dir_hits += 1

        if prob_up >= 58.0 and pred_med > p0:
            buy_signals += 1
            if p_actual > p0:
                buy_hits += 1

        if p05 <= p_actual <= p95:
            in_band_hits += 1

        abs_pct_errors.append(abs(p_actual - pred_med) / p_actual * 100.0)

    n = len(abs_pct_errors)
    if n < 5:
        return None

    dir_acc = round(dir_hits / n * 100.0, 1)
    buy_acc = round(buy_hits / buy_signals * 100.0, 1) if buy_signals > 0 else dir_acc
    band_cov = round(in_band_hits / n * 100.0, 1)
    mape = round(float(np.mean(abs_pct_errors)), 2)

    if dir_acc >= 65.0 and mape <= 5.0:
        verdict = "Haute Fiabilité Historique sur ce titre BVMT"
    elif dir_acc >= 52.0:
        verdict = "Fiabilité Satisfaisante (Modèle bien calibré)"
    else:
        verdict = "Titre à comportement erratique — Privilégier le corridor de risque"

    return {
        "samples": n,
        "dir_accuracy": dir_acc,
        "buy_accuracy": buy_acc,
        "buy_signals_count": buy_signals,
        "band_coverage": band_cov,
        "mape": mape,
        "verdict": verdict,
    }

