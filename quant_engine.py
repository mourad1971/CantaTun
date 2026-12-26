import math
import numpy as np

MARKET_PROFILES = {
    "MEA": {"bpd": 1.0, "annual_days": 252, "default_ccy": "TND"},
    "US": {"bpd": 1.0, "annual_days": 252, "default_ccy": "USD"},
    "EUROPE": {"bpd": 1.0, "annual_days": 252, "default_ccy": "EUR"},
    "LONDON": {"bpd": 1.0, "annual_days": 252, "default_ccy": "GBP"},
    "CRYPTO": {"bpd": 24.0, "annual_days": 365, "default_ccy": "USDT"},
    "ASIA": {"bpd": 1.0, "annual_days": 252, "default_ccy": "JPY"},
    "AUSTRALIA": {"bpd": 1.0, "annual_days": 252, "default_ccy": "AUD"},
    "AUSTRIA": {"bpd": 1.0, "annual_days": 252, "default_ccy": "EUR"},
    "SOUTH_AMERICA": {"bpd": 1.0, "annual_days": 252, "default_ccy": "BRL"},
}

def _infer_bpd(timestamps=None, region="MEA", bpd=None):
    if bpd is not None and bpd > 0:
        return float(bpd)
    if timestamps is not None and len(timestamps) > 2:
        ts = np.asarray(timestamps, dtype=float)
        dt = float(np.median(np.diff(ts[:20000])))
        if dt > 0:
            return max(1.0, 86400.0 / dt)
    return float(MARKET_PROFILES.get(region.upper(), MARKET_PROFILES["MEA"])["bpd"])
def kalman_trend_score(closes, timestamps=None, region="MEA", q=1e-4, noise_days=20, bpd=None):
    c = np.asarray(closes, dtype=float)
    if len(c) < 5 or np.any(c <= 0):
        return {"score": 0.0, "direction": "NEUTRAL", "slope": 0.0, "z_slope": 0.0}
    _bpd = _infer_bpd(timestamps, region, bpd)
    std_n = max(3, int(round(noise_days * _bpd)))
    z = np.log(c)
    level, vel, p11, p12, p22 = z[0], 0.0, 1.0, 0.0, 1.0
    slopes = np.zeros(len(z))
    for i in range(len(z)):
        level += vel
        p11, p12, p22 = p11 + 2 * p12 + p22 + q, p12 + p22, p22 + q
        s_inv = 1.0 / (p11 + 1.0)
        k1, k2 = p11 * s_inv, p12 * s_inv
        err = z[i] - level
        level += k1 * err
        vel += k2 * err
        p11, p12, p22 = p11 - k1 * p11, p12 - k1 * p12, p22 - k2 * p12
        slopes[i] = vel
    win = slopes[-std_n:] if len(slopes) >= std_n else slopes
    sd = float(np.std(win)) or 1e-6
    z_slope = float(slopes[-1] / sd)
    score = float(np.clip(math.tanh(z_slope / 2.0) * 100.0, -100.0, 100.0))
    direction = "BULLISH" if z_slope > 0.5 else ("BEARISH" if z_slope < -0.5 else "NEUTRAL")
    return {"score": round(score, 2), "direction": direction, "slope": round(float(slopes[-1]), 6), "z_slope": round(z_slope, 3)}
def ou_reversion_signal(closes, timestamps=None, region="MEA", z_in=2.0, fit_days=10, hl_max_days=1.5, bpd=None):
    c = np.asarray(closes, dtype=float)
    _bpd = _infer_bpd(timestamps, region, bpd)
    z_floor = int(z_in * z_in) + 8
    n = max(z_floor, int(round(2.0 * _bpd)))
    w = max(5, int(round(fit_days * _bpd)))
    hl_max = max(4.0, float(hl_max_days) * _bpd)
    if len(c) < max(n, w) + 2 or np.any(c <= 0):
        return {"signal": "HOLD", "z_score": 0.0, "half_life_bars": None, "mean_target": float(c[-1]) if len(c) else 0.0}
    win = c[-n:]
    mean_p, std_p = float(np.mean(win)), float(np.std(win)) or 1e-6
    z_score = float((c[-1] - mean_p) / std_p)
    x = np.log(c[-(w + 1):])
    dx, x_lag = np.diff(x), x[:-1]
    beta = float(np.cov(dx, x_lag)[0, 1] / (np.var(x_lag) or 1e-9))
    phi = np.clip(1.0 + beta, 1e-4, 0.9999)
    half_life = float(np.clip(-math.log(2.0) / math.log(phi), 0.0, 4.0 * hl_max))
    sig = "HOLD"
    if half_life <= hl_max and z_score <= -z_in:
        sig = "MEAN_REVERT_BUY"
    elif half_life <= hl_max and z_score >= z_in:
        sig = "MEAN_REVERT_SELL"
    return {"signal": sig, "z_score": round(z_score, 3), "half_life_bars": round(half_life, 2), "mean_target": round(mean_p, 4)}
def risk_and_killswitch(closes, equity_curve=None, eq_n=10, max_dd_limit=0.12):
    c = np.asarray(closes, dtype=float)
    if len(c) < 5 or np.any(c <= 0):
        return {"var_95": 0.0, "cvar_95": 0.0, "max_drawdown": 0.0, "status": "ACTIVE"}
    rets = np.diff(np.log(c))
    var_95 = float(np.percentile(rets, 5))
    tail = rets[rets <= var_95]
    cvar_95 = float(np.mean(tail)) if len(tail) else var_95
    peaks = np.maximum.accumulate(c)
    dd = float(np.min((c - peaks) / peaks))
    status = "STAND_DOWN" if abs(dd) >= max_dd_limit else "ACTIVE"
    if equity_curve is not None and len(equity_curve) > eq_n:
        eq = np.asarray(equity_curve, dtype=float)
        if eq[-1] < float(np.mean(eq[-eq_n:])):
            status = "STAND_DOWN"
    return {"var_95_pct": round(var_95 * 100, 2), "cvar_95_pct": round(cvar_95 * 100, 2), "max_dd_pct": round(dd * 100, 2), "status": status}

def compute_market_brief_metrics(ticker, exchange, closes, region="MEA", currency=None, timestamps=None):
    c = np.asarray(closes, dtype=float)
    prof = MARKET_PROFILES.get(region.upper(), MARKET_PROFILES["MEA"])
    ccy = currency or prof["default_ccy"]
    k = kalman_trend_score(c, timestamps=timestamps, region=region)
    ou = ou_reversion_signal(c, timestamps=timestamps, region=region)
    rk = risk_and_killswitch(c)
    last = float(c[-1]) if len(c) else 0.0
    chg_1d = round(((c[-1] / c[-2]) - 1.0) * 100, 2) if len(c) >= 2 else 0.0
    win20 = c[-20:] if len(c) >= 20 else c
    sup, res = (round(float(np.min(win20)), 4), round(float(np.max(win20)), 4)) if len(win20) else (0.0, 0.0)
    return {"ticker": ticker, "exchange": exchange, "region": region.upper(), "currency": ccy, "now": {"price": round(last, 4), "chg_1d_pct": chg_1d}, "kalman": k, "ou": ou, "risk": rk, "levels": {"support_20": sup, "resistance_20": res, "ou_target": ou["mean_target"]}}
