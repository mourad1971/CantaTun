import db as _core_db
def _ex_db(uid=None, ex='BVMT'):
    tag = str(uid).split(':')[-1] if (uid and ':' in str(uid)) else ex
    return str(_core_db.resolve_exchange_db(tag))
"""Services Pro : Multi-Comptes CTO/CEA, Radar Alertes & Optimiseur Markowitz UCITS."""
import sqlite3, numpy as np, pandas as pd
from scipy.optimize import minimize
from ucits_markowitz_optimizer import _load_returns_matrix

DB_PATH = "data/bvmt.db"

def create_real_account(user_id: int, account_name: str, envelope: str, broker: str, initial_cash: float) -> dict:
    env = "CEA" if str(envelope).upper() == "CEA" else "CTO"
    with sqlite3.connect(_ex_db(locals().get('user_id'))) as c:
        cur = c.execute("INSERT INTO real_accounts(user_id, account_name, envelope, broker, cash_dt) VALUES (?,?,?,?,?)", (user_id, account_name.strip() or f"Compte {env}", env, broker.strip() or "Tunisie Valeurs", max(0.0, float(initial_cash))))
        c.commit()
        return {"ok": True, "account_id": cur.lastrowid}

def compute_trader_radar(account: dict, tp_pct: float = 7.0, sl_pct: float = -5.0, reinf_pct: float = -6.0, ucits_cap: float = 25.0) -> list:
    alerts = []
    tot = max(1.0, float(account.get("total_dt") or 0))
    cash = float(account.get("cash_dt") or 0)
    if tot > 0 and (cash / tot) * 100 >= 50:
        alerts.append({"priority": "HIGH", "ticker": "CASH", "ref": "Tresorerie", "signal": f"{cash:,.2f} DT dormants ({cash/tot*100:.0f}%)", "action": "Deployer sur BVMT ou SICAV Obligataire"})
    for p in account.get("positions", []):
        tk, pnl_p, val = p.get("ticker", ""), float(p.get("pnl_pct") or 0), float(p.get("value_dt") or 0)
        w_pct = (val / tot) * 100
        if pnl_p >= tp_pct:
            alerts.append({"priority": "TAKE_PROFIT", "ticker": tk, "ref": f"+{pnl_p:.2f}%", "signal": f"Objectif profit atteint (>= {tp_pct}%)", "action": "Vente rapide / Prise de benefices"})
        elif pnl_p <= sl_pct:
            alerts.append({"priority": "STOP_LOSS", "ticker": tk, "ref": f"{pnl_p:.2f}%", "signal": f"Seuil Stop-Loss franchi (<= {sl_pct}%)", "action": "Alleger ou couper la position"})
        elif pnl_p <= reinf_pct:
            alerts.append({"priority": "RENFORT", "ticker": tk, "ref": f"{pnl_p:.2f}%", "signal": f"Opportunite renfort PRU (<= {reinf_pct}%)", "action": "Renforcer a bon compte"})
        if w_pct > ucits_cap:
            alerts.append({"priority": "UCITS", "ticker": tk, "ref": f"{w_pct:.1f}%", "signal": f"Depassement plafond {ucits_cap}%", "action": "Reequilibrer la ligne"})
    return alerts

def run_markowitz_ucits(tickers: list, capital_tnd: float = 100000.0, rf_pct: float = 7.0, max_w_pct: float = 35.0, min_w_pct: float = 5.0) -> dict:
    tks = tuple(sorted(set(str(t).strip().upper() for t in tickers if str(t).strip())))
    if len(tks) < 2:
        return {"ok": False, "error": "Selectionnez au moins 2 valeurs BVMT."}
    ret = _load_returns_matrix(_ex_db(), tks)
    if ret is None or ret.empty or len(ret.columns) < 2:
        return {"ok": False, "error": "Historique insuffisant pour ces valeurs."}
    cols = list(ret.columns)
    n = len(cols)
    mu = ret.mean().values * 252.0
    cov = ret.cov().values * 252.0
    rf = rf_pct / 100.0
    lb = min(min_w_pct / 100.0, 1.0 / n)
    ub = max(max_w_pct / 100.0, 1.0 / n)
    bounds = [(lb, ub) for _ in range(n)]
    cons = [{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}]
    w0 = np.array([1.0 / n] * n)
    res_s = minimize(lambda w: -((np.dot(w, mu) - rf) / max(1e-6, np.sqrt(np.dot(w.T, np.dot(cov, w))))), w0, method="SLSQP", bounds=bounds, constraints=cons)
    res_m = minimize(lambda w: np.sqrt(np.dot(w.T, np.dot(cov, w))), w0, method="SLSQP", bounds=bounds, constraints=cons)
    ws = res_s.x if res_s.success else w0
    wm = res_m.x if res_m.success else w0
    er = float(np.dot(ws, mu) * 100)
    vol = float(np.sqrt(np.dot(ws.T, np.dot(cov, ws))) * 100)
    sharpe = float((er - rf_pct) / max(1e-4, vol))
    rows = [{"ticker": cols[i], "weight_pct": round(float(ws[i]*100), 2), "amount_tnd": round(float(ws[i]*capital_tnd), 2), "min_risk_pct": round(float(wm[i]*100), 2)} for i in range(n)]
    rows.sort(key=lambda x: x["weight_pct"], reverse=True)
    return {"ok": True, "expected_return_pct": round(er, 2), "volatility_pct": round(vol, 2), "sharpe": round(sharpe, 2), "max_conc_pct": round(max(r["weight_pct"] for r in rows), 1), "allocation": rows}
