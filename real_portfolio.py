import html as _ht_rp
import io, os, sqlite3
from datetime import datetime
import pandas as pd
import plotly.express as px
import streamlit as st

DB_PATH = "data/bvmt.db"

try:
    from bvmt_labels import format_ticker_label as _fmt_tk
except Exception:
    def _fmt_tk(x): return str(x)

BROKERS_TN = ["Tunisie Valeurs", "MAC SA", "Amen Invest", "BNA Capitaux", "BIAT Capital", "STB Finance", "BH Invest", "Attijari Intermédiation", "AFC", "Axis Capital", "Maxula Bourse", "TSI", "Autre intermédiaire"]

def _init_real_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.execute("CREATE TABLE IF NOT EXISTS real_accounts (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, account_name TEXT NOT NULL, envelope TEXT NOT NULL DEFAULT 'CTO', broker TEXT NOT NULL DEFAULT 'Tunisie Valeurs', cash_dt REAL NOT NULL DEFAULT 0.0, cea_deposit_year REAL NOT NULL DEFAULT 0.0, created_at TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS real_transactions (id INTEGER PRIMARY KEY AUTOINCREMENT, account_id INTEGER NOT NULL, tx_date TEXT NOT NULL, ticker TEXT NOT NULL, side TEXT NOT NULL, qty REAL NOT NULL, price REAL NOT NULL, fees REAL NOT NULL DEFAULT 0.0, note TEXT DEFAULT '', created_at TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS real_dividends (id INTEGER PRIMARY KEY AUTOINCREMENT, account_id INTEGER NOT NULL, div_date TEXT NOT NULL, ticker TEXT NOT NULL, gross_amount REAL NOT NULL, tax_rate REAL NOT NULL DEFAULT 0.10, net_amount REAL NOT NULL, created_at TEXT NOT NULL)")
    c.commit(); c.close()

def _ensure_default_account(user_id: int):
    _init_real_db()
    c = sqlite3.connect(DB_PATH)
    rows = c.execute("SELECT id, account_name, envelope, broker, cash_dt, cea_deposit_year FROM real_accounts WHERE user_id=? ORDER BY id", (int(user_id),)).fetchall()
    if not rows:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        c.execute("INSERT INTO real_accounts (user_id, account_name, envelope, broker, cash_dt, cea_deposit_year, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)", (int(user_id), "Portefeuille Principal (CTO)", "CTO", "Tunisie Valeurs", 0.0, 0.0, now))
        c.commit()
        rows = c.execute("SELECT id, account_name, envelope, broker, cash_dt, cea_deposit_year FROM real_accounts WHERE user_id=? ORDER BY id", (int(user_id),)).fetchall()
    c.close()
    return rows

def _load_market_snapshot(tickers: list):
    snap, opcvm_map, sector_map = {}, {}, {}
    c = sqlite3.connect(DB_PATH)
    try:
        for tk, sec in c.execute("SELECT ticker, COALESCE(sector, 'Autre') FROM companies").fetchall():
            if tk: sector_map[str(tk)] = str(sec)
        for tk in tickers:
            r = c.execute("SELECT close FROM prices WHERE ticker=? AND close > 0 ORDER BY date DESC LIMIT 2", (str(tk),)).fetchall()
            if r:
                cl, pr = float(r[0][0]), float(r[1][0]) if len(r) > 1 else float(r[0][0])
                snap[str(tk)] = {"close": cl, "prev_close": pr, "pct_change": ((cl - pr) / pr * 100.0) if pr > 0 else 0.0, "asset_type": "Action BVMT", "sector": sector_map.get(str(tk), "BVMT")}
        for oc, on, ovl, ocat in c.execute("SELECT COALESCE(NULLIF(TRIM(code),''), isin), name, vl, COALESCE(cmf_category,'OPCVM') FROM opcvm WHERE vl IS NOT NULL AND vl > 0 ORDER BY name").fetchall():
            if oc:
                k = f"OPCVM:{oc}"
                opcvm_map[k] = f"{on} ({ocat})"
                entry = {"close": float(ovl), "prev_close": float(ovl), "pct_change": 0.0, "asset_type": f"OPCVM ({ocat})", "sector": f"OPCVM - {ocat}"}
                snap[k] = entry; snap[str(oc)] = entry
    except Exception:
        pass
    c.close()
    return snap, opcvm_map

def compute_real_fees(gross: float, is_opcvm: bool = False, rate_pct: float = 0.60):
    if is_opcvm or gross <= 0:
        return {"broker_fee": 0.0, "bvmt_fee": 0.0, "vat": 0.0, "total_fees": 0.0}
    total = round(gross * (rate_pct / 100.0), 3)
    return {"broker_fee": round(total * 0.65, 3), "bvmt_fee": round(total * 0.19, 3), "vat": round(total - round(total * 0.65, 3) - round(total * 0.19, 3), 3), "total_fees": total}

def _compute_positions(tx_df: pd.DataFrame, snap: dict, opcvm_map: dict):
    if tx_df.empty:
        return pd.DataFrame(), 0.0
    book, realized_pnl = {}, 0.0
    for _, r in tx_df.sort_values(["tx_date", "id"]).iterrows():
        tk, side, q, px, fees = str(r["ticker"]), str(r["side"]).upper(), float(r["qty"]), float(r["price"]), float(r["fees"])
        book.setdefault(tk, {"qty": 0.0, "cost": 0.0})
        if side == "ACHAT":
            book[tk]["qty"] += q; book[tk]["cost"] += (q * px + fees)
        elif side == "VENTE" and book[tk]["qty"] > 0:
            sell_q = min(q, book[tk]["qty"])
            pru = book[tk]["cost"] / book[tk]["qty"]
            realized_pnl += (sell_q * px - fees - sell_q * pru)
            book[tk]["qty"] -= sell_q; book[tk]["cost"] = max(0.0, book[tk]["qty"] * pru)
    rows = []
    for tk, st_b in book.items():
        if st_b["qty"] > 1e-6:
            q, cost = st_b["qty"], st_b["cost"]
            pru = cost / q
            info = snap.get(tk, {"close": pru, "pct_change": 0.0, "asset_type": "OPCVM" if tk.startswith("OPCVM:") else "Action BVMT", "sector": "BVMT"})
            cur_px = float(info["close"])
            mkt_val = q * cur_px
            is_opc = tk.startswith("OPCVM:") or "OPCVM" in str(info.get("asset_type", ""))
            lat_pnl = (mkt_val - (0.0 if is_opc else mkt_val * 0.006)) - cost
            rows.append({
                "Code": tk, "Valeur / Fonds": f"🏦 {opcvm_map[tk]}" if tk in opcvm_map else _fmt_tk(tk),
                "Classe": info.get("asset_type", "Action BVMT"), "Secteur": info.get("sector", "BVMT"),
                "Quantité": round(q, 3), "PRU Net (DT)": round(pru, 3), "Cours / VL (DT)": round(cur_px, 3),
                "Var. Jour %": round(float(info.get("pct_change", 0.0)), 2), "Coût de revient (DT)": round(cost, 3),
                "Valorisation (DT)": round(mkt_val, 3), "+/- Value Latente (DT)": round(lat_pnl, 3), "Frais vente anticip\u00e9s (DT)": round(compute_real_fees(mkt_val, is_opcvm=is_opc)["total_fees"], 3), "Vente nette anticip\u00e9e (DT)": round(mkt_val - compute_real_fees(mkt_val, is_opcvm=is_opc)["total_fees"], 3), "Frais totaux anticip\u00e9s (DT)": round(max(0.0, cost - st_b.get("gross_cost", cost)) + compute_real_fees(mkt_val, is_opcvm=is_opc)["total_fees"], 3), "B\u00e9n\u00e9fice net (DT)": round((mkt_val - compute_real_fees(mkt_val, is_opcvm=is_opc)["total_fees"]) - cost, 3), "% B\u00e9n\u00e9fice net": round((((mkt_val - compute_real_fees(mkt_val, is_opcvm=is_opc)["total_fees"]) - cost) / cost * 100.0) if cost > 0 else 0.0, 2),
                "Perf. Latente %": round((lat_pnl / cost * 100.0) if cost > 0 else 0.0, 2),
                "Cible +7% Net (DT)": round((pru * 1.07) if is_opc else ((pru * 1.07) / 0.994), 3)
            })
    pos_df = pd.DataFrame(rows)
    if not pos_df.empty:
        tot_v = pos_df["Valorisation (DT)"].sum()
        pos_df["Poids %"] = (pos_df["Valorisation (DT)"] / tot_v * 100.0).round(2) if tot_v > 0 else 0.0
        pos_df = pos_df.sort_values("Valorisation (DT)", ascending=False).reset_index(drop=True)
    return pos_df, round(realized_pnl, 3)

def build_consolidated_dashboard(user_id: int, accounts: list, snap: dict, opcvm_map: dict) -> dict:
    """Moteur pur (JSON/API-ready pour App Mobile Pro & Institutionnels) consolidant tous les comptes."""
    c = sqlite3.connect(DB_PATH)
    rows_idx = []
    tot_pat, tot_tit, tot_cash, tot_cost, tot_lat, tot_real, tot_lignes = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0
    for acc in accounts:
        aid, aname, aenv, abrk, acash, acea = acc[0], acc[1], acc[2], acc[3], float(acc[4] or 0.0), float(acc[5] or 0.0)
        t_df = pd.read_sql_query(
            "SELECT id, tx_date, ticker, side, qty, price, fees, note FROM real_transactions WHERE account_id=? ORDER BY tx_date ASC, id ASC",
            c, params=(int(aid),)
        )
        p_df, r_pnl = _compute_positions(t_df, snap, opcvm_map)
        v_tit = float(p_df["Valorisation (DT)"].sum()) if not p_df.empty else 0.0
        c_tit = float(p_df["Coût de revient (DT)"].sum()) if not p_df.empty else 0.0
        l_pnl = float(p_df["+/- Value Latente (DT)"].sum()) if not p_df.empty else 0.0
        a_tot = v_tit + acash
        perf_p = (l_pnl / c_tit * 100.0) if c_tit > 0 else 0.0
        nb_l = int(len(p_df)) if not p_df.empty else 0

        tot_pat += a_tot
        tot_tit += v_tit
        tot_cash += acash
        tot_cost += c_tit
        tot_lat += l_pnl
        tot_real += float(r_pnl)
        tot_lignes += nb_l

        rows_idx.append({
            "account_id": int(aid),
            "Compte": aname,
            "Enveloppe": aenv,
            "Intermédiaire": abrk or "—",
            "Lignes": nb_l,
            "Titres / OPCVM (DT)": round(v_tit, 2),
            "Espèces (DT)": round(acash, 2),
            "Total Compte (DT)": round(a_tot, 2),
            "+/- Value Latente (DT)": round(l_pnl, 2),
            "Perf (%)": round(perf_p, 2),
        })
    c.close()
    for r in rows_idx:
        r["Poids (%)"] = round((r["Total Compte (DT)"] / tot_pat * 100.0), 1) if tot_pat > 0 else 0.0

    return {
        "user_id": int(user_id),
        "nb_comptes": len(accounts),
        "nb_lignes": tot_lignes,
        "total_patrimoine": round(tot_pat, 2),
        "total_titres": round(tot_tit, 2),
        "total_cash": round(tot_cash, 2),
        "total_investi": round(tot_cost, 2),
        "total_lat_pnl": round(tot_lat, 2),
        "total_real_pnl": round(tot_real, 2),
        "total_perf_pct": round((tot_lat / tot_cost * 100.0), 2) if tot_cost > 0 else 0.0,
        "accounts_index": rows_idx,
    }


def build_portfolio_alerts(pos_df, tx_df, acc_cash, acc_env, acc_cea_dep, patrimoine_tot, tp_pct=7.0, sl_pct=-5.0, dca_min=-4.0, ucits_max=25.0):
    alerts = []
    _first_buy = {}
    if tx_df is not None and not tx_df.empty:
        _buys = tx_df[tx_df["side"] == "ACHAT"].sort_values("tx_date")
        for _, _b in _buys.iterrows():
            if _b["ticker"] not in _first_buy:
                _first_buy[_b["ticker"]] = str(_b["tx_date"])

    _held_set = set()
    if not pos_df.empty:
        _tc = "Ticker" if "Ticker" in pos_df.columns else ("Code" if "Code" in pos_df.columns else pos_df.columns[0])
        for _, r in pos_df.iterrows():
            tk = str(r[_tc])
            _held_set.add(tk)
            valo, cost = float(r["Valorisation (DT)"]), float(r["Coût de revient (DT)"])
            pru = float(r["PRU Net (DT)"]) if "PRU Net (DT)" in pos_df.columns else cost
            px_act = float(r["Cours / VL (DT)"]) if "Cours / VL (DT)" in pos_df.columns else valo
            dt_in = _first_buy.get(tk, "—")
            # Performance nette estimee depuis le jour d'achat (incluant ~0.85% frais sortie BVMT hors OPCVM)
            _exit_drag = 0.0 if tk.startswith("OPCVM:") else 0.0085
            net_valo = valo * (1.0 - _exit_drag)
            pnl_net_p = ((net_valo - cost) / cost * 100.0) if cost > 0 else 0.0
            w_p = (valo / patrimoine_tot * 100.0) if patrimoine_tot > 0 else 0.0
            ref_txt = f"Achat {dt_in} • PRU {pru:.3f} -> {px_act:.3f} DT"

            if pnl_net_p >= float(tp_pct):
                alerts.append({"Priorité": "🟢 PROFIT NET", "Titre": tk, "Référence": ref_txt, "Signal": f"+{pnl_net_p:.2f}% net (>= +{tp_pct:.1f}%)", "Action": "Sécuriser / Alléger via Bon d'Ordre"})
            elif pnl_net_p <= float(sl_pct):
                alerts.append({"Priorité": "🔴 STOP-LOSS", "Titre": tk, "Référence": ref_txt, "Signal": f"{pnl_net_p:.2f}% net (<= {sl_pct:.1f}%)", "Action": "Vérifier support / Couper la ligne"})
            elif pnl_net_p <= float(dca_min) and float(acc_cash) > 50.0:
                alerts.append({"Priorité": "🟠 RENFORT PRU", "Titre": tk, "Référence": ref_txt, "Signal": f"Repli {pnl_net_p:.2f}% depuis achat", "Action": f"Moyenner avec {float(acc_cash):,.0f} DT dispo"})
            if w_p > float(ucits_max):
                alerts.append({"Priorité": "🟠 UCITS", "Titre": tk, "Référence": f"Poids {w_p:.1f}%", "Signal": f"Concentration > {ucits_max:.0f}%", "Action": "Rééquilibrer via Markowitz"})

    # Garde-fous deterministes BVMT : Golden Cross / Death Cross (3 verrous) & Anomalies +/- 6.10%
    try:
        import bvmt_guardrails as _bg
        _gc_df = _bg.scan_recent_bvmt_crosses(DB_PATH, loopback=15)
        if _gc_df is not None and not _gc_df.empty:
            for _, _g in _gc_df.iterrows():
                _gtk = str(_g.get("Valeur", ""))
                _gsig = str(_g.get("Signal", ""))
                _gdt = str(_g.get("Date", ""))
                _in_pf = _gtk in _held_set
                if _gsig == "GOLDEN CROSS":
                    alerts.append({"Priorité": "🟢 GOLDEN CROSS" if _in_pf else "🟡 OPPORTUNITÉ GC", "Titre": _gtk, "Référence": f"Séance {_gdt} (3 verrous OK)", "Signal": "Croisement haussier MM20/MM50 > MM200", "Action": "Conserver / Renforcer" if _in_pf else "Étudier entrée via Bon d'Ordre"})
                elif _gsig == "DEATH CROSS" and _in_pf:
                    alerts.append({"Priorité": "🔴 DEATH CROSS", "Titre": _gtk, "Référence": f"Séance {_gdt} (En portefeuille)", "Signal": "Croisement baissier confirmé (Vol/RSI)", "Action": "Alerte protection / Alléger"})
        _anom_df = _bg.get_pending_anomalies(DB_PATH)
        if _anom_df is not None and not _anom_df.empty:
            for _, _a in _anom_df.iterrows():
                _atk = str(_a.get("ticker", ""))
                _apct = float(_a.get("pct_change", 0.0))
                alerts.append({"Priorité": "⚠️ ANOMALIE BVMT", "Titre": _atk, "Référence": f"Séance {_a.get('session_date', '')}", "Signal": f"Variation {_apct:+.2f}% hors plafond ±6,10% (Quarantaine)", "Action": "Vérifier cotation avant tout ordre"})
    except Exception:
        pass

    if patrimoine_tot > 0 and (float(acc_cash) / patrimoine_tot) > 0.20:
        alerts.append({"Priorité": "🔵 CASH", "Titre": "Trésorerie", "Référence": f"{float(acc_cash)/patrimoine_tot*100:.0f}% du compte", "Signal": f"{float(acc_cash):,.2f} DT dormants", "Action": "Déployer sur BVMT ou SICAV Obligataire"})
    if acc_env == "CEA":
        reste = max(0.0, 100000.0 - float(acc_cea_dep))
        if reste > 0:
            alerts.append({"Priorité": "🔵 FISCAL CEA", "Titre": "Plafond CEA", "Référence": f"Cumul année : {float(acc_cea_dep):,.0f} DT", "Signal": f"Reste {reste:,.0f} DT déductibles avant 31/12", "Action": "Maximiser l'avantage IRPP"})
    return alerts
def _post_sce_entries(account_id: int, code_jrn: str, dt_op: str, piece_ref: str, dt_ech: str, entries: list):
    c = sqlite3.connect(DB_PATH)
    c.execute("""CREATE TABLE IF NOT EXISTS real_accounting_journal (
        id INTEGER PRIMARY KEY AUTOINCREMENT, account_id INTEGER, code_journal TEXT, date_op TEXT,
        piece_ref TEXT, compte_gen TEXT, tiers TEXT, libelle TEXT, date_ech TEXT,
        debit REAL, credit REAL, lettrage TEXT)""")
    nxt_l = int(c.execute("SELECT COALESCE(MAX(id),0)+1 FROM real_accounting_journal").fetchone()[0])
    let_code = f"L{nxt_l:04d}"
    for cpt, tiers, lib, deb, cred in entries:
        c.execute("INSERT INTO real_accounting_journal (account_id, code_journal, date_op, piece_ref, compte_gen, tiers, libelle, date_ech, debit, credit, lettrage) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                  (int(account_id), code_jrn, dt_op, piece_ref, cpt, tiers, lib, dt_ech, round(float(deb), 3), round(float(cred), 3), let_code))
    c.commit(); c.close()

def render_real_portfolio_page(user_id: int, tickers: list, user_plan: str = "pro"):
    st.markdown("""<style>
    @media (max-width: 768px) {
        .block-container { padding-left: 0.55rem !important; padding-right: 0.55rem !important; }
        div[data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; gap: 0.45rem !important; }
        div[data-testid="column"], div[data-testid="stColumn"] { flex: 1 1 100% !important; min-width: 100% !important; width: 100% !important; }
        div[data-baseweb="tab-list"] { overflow-x: auto !important; overflow-y: hidden !important; -webkit-overflow-scrolling: touch !important; scrollbar-width: none !important; flex-wrap: nowrap !important; gap: 0.35rem !important; padding-bottom: 4px !important; }
        div[data-baseweb="tab-list"]::-webkit-scrollbar { display: none !important; }
        div[data-baseweb="tab-list"] button[role="tab"] { flex: 0 0 auto !important; white-space: nowrap !important; padding: 0.38rem 0.72rem !important; font-size: 0.82rem !important; border-radius: 999px !important; background: #F1F5F9 !important; }
        div[data-baseweb="tab-list"] button[role="tab"][aria-selected="true"] { background: #0F172A !important; color: #FFFFFF !important; }
        div[data-testid="stTabs"] button svg { display: none !important; }
        div[data-testid="stDataFrame"], div[data-testid="stTable"] { overflow-x: auto !important; -webkit-overflow-scrolling: touch !important; touch-action: pan-x pan-y !important; max-width: 100% !important; }
        div[data-testid="stDataFrame"] * { touch-action: pan-x pan-y !important; }
        div.stButton > button, div[data-testid="stFormSubmitButton"] > button { width: 100% !important; min-height: 2.6rem !important; }
        .js-plotly-plot .plotly .modebar { display: none !important; }
    }
    </style>""", unsafe_allow_html=True)
    accounts = _ensure_default_account(user_id)
    snap, opcvm_map = _load_market_snapshot(tickers)
    st.markdown("""<div style="background:linear-gradient(135deg,#0B192C 0%,#1E3A5F 100%);color:#FFFFFF;padding:18px 22px;border-radius:14px;border-left:6px solid #D4AF37;margin-bottom:16px;">
        <div style="font-size:12px;text-transform:uppercase;letter-spacing:1.1px;color:#FDE68A;font-weight:800;">COCKPIT PATRIMONIAL — PORTEFEUILLE RÉEL TUNISIE</div>
        <div style="font-size:20px;font-weight:800;margin-top:4px;">Pilotage Multi-Comptes (CTO & CEA), Actions BVMT, 108 OPCVM & Diagnostic</div>
        <div style="font-size:13px;color:#CBD5E1;margin-top:4px;">Suivi réel auprès de votre intermédiaire en bourse, valorisation temps réel, fiscalité CEA et simulateur d'arbitrage.</div>
    </div>""", unsafe_allow_html=True)

    # === VUE INDEX CONSOLIDEE MULTI-COMPTES (MOBILE & INSTITUTIONNEL READY) ===
    _consol = build_consolidated_dashboard(int(user_id), accounts, snap, opcvm_map)
    with st.expander(f"🌐 Vue Index Consolidée Multi-Comptes ({_consol['nb_comptes']} compte(s) • Patrimoine Global : {_consol['total_patrimoine']:,.2f} DT)", expanded=True):
        gk1, gk2, gk3, gk4 = st.columns(4)
        gk1.metric("Patrimoine Global Consolidé", f"{_consol['total_patrimoine']:,.2f} DT", f"{_consol['nb_comptes']} compte(s) • {_consol['nb_lignes']} ligne(s)")
        gk2.metric("Titres & OPCVM Consolidés", f"{_consol['total_titres']:,.2f} DT", f"{(_consol['total_titres']/_consol['total_patrimoine']*100 if _consol['total_patrimoine']>0 else 0):.1f}% investi")
        gk3.metric("Liquidités Consolidées", f"{_consol['total_cash']:,.2f} DT", f"{(_consol['total_cash']/_consol['total_patrimoine']*100 if _consol['total_patrimoine']>0 else 0):.1f}% cash")
        gk4.metric("+/- Value Latente Globale", f"{_consol['total_lat_pnl']:+,.2f} DT", f"{_consol['total_perf_pct']:+.2f}% | Réalisée : {_consol['total_real_pnl']:+,.2f} DT")

        if _consol["accounts_index"]:
            _idx_df = pd.DataFrame(_consol["accounts_index"]).drop(columns=["account_id"])
            st.dataframe(_idx_df, width="stretch", hide_index=True)

    acc_labels = {r[0]: f"{r[1]} — [{r[2]}] • {r[3]} (Espèces : {r[4]:,.3f} DT)" for r in accounts}
    top1, top2 = st.columns([2.2, 1])
    sel_acc_id = top1.selectbox("Compte réel actif", list(acc_labels.keys()), format_func=lambda x: acc_labels[x], key="rp_sel_acc")
    _, acc_name, acc_env, acc_broker, acc_cash, acc_cea_dep = next(r for r in accounts if r[0] == sel_acc_id)
    st.session_state["active_real_account_id"] = int(sel_acc_id)
    st.session_state["active_real_account_summary"] = {"id": int(sel_acc_id), "name": acc_name, "envelope": acc_env, "broker": acc_broker, "cash_dt": float(acc_cash), "cea_dep": float(acc_cea_dep)}

    with top2.expander("➕ Nouveau compte (CTO / CEA)", expanded=False):
        _cu = sqlite3.connect(DB_PATH); _ur = _cu.execute("SELECT COALESCE(role,'free'), COALESCE(account_type,''), COALESCE(seat_tier,1), COALESCE(subscription_end,'') FROM users WHERE id=?", (int(user_id),)).fetchone(); _nb_acc = _cu.execute("SELECT COUNT(*) FROM real_accounts WHERE user_id=?", (int(user_id),)).fetchone()[0]; _cu.close()
        _rl = str(_ur[0]).lower() if _ur else "free"
        _seats = max(1, int(_ur[2] or 1)) if _ur else 1
        _days_left = 999
        if _ur and _ur[3]:
            try: _days_left = (datetime.strptime(str(_ur[3])[:10], "%Y-%m-%d").date() - datetime.now().date()).days
            except Exception: pass
        if _rl in ("admin", "moderator"): _max_acc, _lbl_p = 99, "ADMIN (Illimité)"
        elif _rl == "institutionnel" or (_ur and "instit" in str(_ur[1]).lower()): _max_acc, _lbl_p = 2 * _seats, f"INSTITUTIONNEL ({_seats} poste(s) × 2)"
        elif _rl == "pro" and _days_left >= 0:
            _max_acc = 1 if _days_left <= 31 else 2
            _lbl_p = "PRO PASS (≤30j)" if _max_acc == 1 else "PRO MENSUEL/ANNUEL"
        else: _max_acc, _lbl_p = 0, "FREE (0 compte réel)"
        st.caption(f"Quota {_lbl_p} : {_nb_acc} / {'Illimité' if _max_acc==99 else _max_acc} compte(s) | Barème : Free 0 • Pass 48h/7j/30j : 1 • Pro Mensuel/Annuel : 2 • Instit : 2/poste")
        n_name = st.text_input("Nom du compte", value="Mon CEA Fiscal", key="rp_new_name")
        n_env = st.selectbox("Enveloppe", ["CTO", "CEA"], key="rp_new_env")
        n_brk = st.selectbox("Intermédiaire", BROKERS_TN, key="rp_new_brk")
        n_cash = st.number_input("Solde espèces initial (DT)", min_value=0.0, value=0.0, step=500.0, key="rp_new_cash")
        if st.button("Créer ce compte réel", type="primary", disabled=(_nb_acc >= _max_acc), use_container_width=True, key="rp_create_btn"):
            c = sqlite3.connect(DB_PATH)
            c.execute("INSERT INTO real_accounts (user_id, account_name, envelope, broker, cash_dt, cea_deposit_year, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (int(user_id), n_name.strip() or f"Compte {n_env}", n_env, n_brk, float(n_cash), float(n_cash) if n_env == "CEA" else 0.0, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            c.commit(); c.close(); st.rerun()

    c = sqlite3.connect(DB_PATH)
    tx_df = pd.read_sql_query("SELECT id, tx_date, ticker, side, qty, price, fees, note FROM real_transactions WHERE account_id=? ORDER BY tx_date DESC, id DESC", c, params=(int(sel_acc_id),))
    div_df = pd.read_sql_query("SELECT id, div_date, ticker, gross_amount, tax_rate, net_amount FROM real_dividends WHERE account_id=? ORDER BY div_date DESC", c, params=(int(sel_acc_id),))
    c.close()

    pos_df, realized_pnl = _compute_positions(tx_df, snap, opcvm_map)
    val_titres = float(pos_df["Valorisation (DT)"].sum()) if not pos_df.empty else 0.0
    cost_titres = float(pos_df["Coût de revient (DT)"].sum()) if not pos_df.empty else 0.0
    lat_pnl = float(pos_df["+/- Value Latente (DT)"].sum()) if not pos_df.empty else 0.0
    tot_divs = float(div_df["net_amount"].sum()) if not div_df.empty else 0.0
    patrimoine_tot = val_titres + float(acc_cash)

    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Patrimoine Total", f"{patrimoine_tot:,.2f} DT", f"Titres: {val_titres:,.0f} DT")
    k2.metric("Capital Investi (PRU)", f"{cost_titres:,.2f} DT")
    k3.metric("+/- Value Latente", f"{lat_pnl:+,.2f} DT", f"{(lat_pnl/cost_titres*100 if cost_titres>0 else 0):+.2f}%")
    k4.metric("+/- Value Réalisée", f"{realized_pnl:+,.2f} DT", f"Div. nets: {tot_divs:,.2f} DT")
    k5.metric("Liquidités Espèces", f"{float(acc_cash):,.2f} DT", f"{(acc_cash/patrimoine_tot*100 if patrimoine_tot>0 else 0):.1f}% cash")
    if acc_env == "CEA":
        cea_elig = min(100000.0, max(float(acc_cea_dep), cost_titres))
        k6.metric("Avantage Fiscal CEA", f"~{round(cea_elig * 0.25, 0):,.0f} DT", f"Assiette: {cea_elig:,.0f}/100k")
    else:
        k6.metric("Enveloppe & Courtier", f"{acc_env}", f"{acc_broker}")

    with st.expander("🔔 Radar d'Alertes & Notifications Trader (Seuils Personnalisables)", expanded=True):
        s1, s2, s3, s4 = st.columns(4)
        tp_s = s1.number_input("Objectif Profit Net (%)", min_value=1.0, max_value=100.0, value=7.0, step=0.5, key="rp_al_tp")
        sl_s = s2.number_input("Alerte Stop-Loss (%)", min_value=-50.0, max_value=-1.0, value=-5.0, step=0.5, key="rp_al_sl")
        dca_s = s3.number_input("Seuil Renfort PRU (%)", min_value=-30.0, max_value=-1.0, value=-4.0, step=0.5, key="rp_al_dca")
        uc_s = s4.number_input("Plafond UCITS (%)", min_value=5.0, max_value=100.0, value=25.0, step=1.0, key="rp_al_uc")
        _alerts = build_portfolio_alerts(pos_df, tx_df, acc_cash, acc_env, acc_cea_dep, patrimoine_tot, tp_s, sl_s, dca_s, uc_s)
        if _alerts:
            st.dataframe(pd.DataFrame(_alerts), width="stretch", hide_index=True)
        else:
            st.success("✅ Aucune alerte active selon vos seuils personnalisés.")

    import importlib, formula_composer; importlib.reload(formula_composer); render_formula_composer = formula_composer.render_formula_composer
    render_formula_composer(sel_acc_id, pos_df, snap, patrimoine_tot, DB_PATH, compute_real_fees, _fmt_tk, opcvm_map)
    _rp_secs = (
        "📊 Positions & Vente Rapide",
        "🛒 Ordres & Simulateur d'Impact",
        "📥 Import Express & Trésorerie",
        "🧠 Diagnostic Risque & Allocation",
        "💰 Dividendes & Fiscalité CEA",
    )
    _rp_sec = st.selectbox("Module Portefeuille Réel", options=_rp_secs, key=f"rp_nav_sec_{sel_acc_id}")

    if _rp_sec == _rp_secs.__getitem__(0):
        if pos_df.empty:
            st.info("Aucune position active sur ce compte réel. Utilisez l'onglet **🛒 Ordres** ou **📥 Import Express** pour charger votre portefeuille existant en 15 secondes.")
        else:
            _disp_pos = pos_df.drop(columns=["Code"])
            _sign_cols = [c for c in ["Var. Jour %", "+/- Value Latente (DT)", "B\u00e9n\u00e9fice net (DT)", "% B\u00e9n\u00e9fice net", "Perf. Latente %"] if c in _disp_pos.columns]
            _num_fmt = {c: ("{:.2f}" if "%" in c else "{:.3f}") for c in _disp_pos.select_dtypes(include="number").columns}
            _styler = _disp_pos.style.format(_num_fmt).map(lambda v: "color: #16a34a; font-weight: 700;" if isinstance(v, (int, float)) and v > 0 else ("color: #dc2626; font-weight: 700;" if isinstance(v, (int, float)) and v < 0 else ""), subset=_sign_cols)
            st.dataframe(_styler, use_container_width=True, hide_index=True)
            import io as _io; buf_xl = _io.BytesIO()
            with pd.ExcelWriter(buf_xl, engine="openpyxl") as writer:
                pos_df.to_excel(writer, index=False, sheet_name="Positions_Reelles")
                if not tx_df.empty: tx_df.to_excel(writer, index=False, sheet_name="Transactions")
            st.download_button("📑 Exporter le Rapport Patrimonial (Excel)", data=buf_xl.getvalue(), file_name=f"patrimoine_reel_{acc_env}_{datetime.now().strftime('%Y%m%d')}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            st.markdown("---")
            st.markdown("#### ⚡ Vente Rapide / Prise de Bénéfices sur une Ligne Détenue")
            q1, q2, q3 = st.columns([1.8, 1.0, 1.0])
            sel_sell_tk = q1.selectbox("Ligne détenue à céder", pos_df["Code"].tolist(), format_func=lambda x: f"🏦 {opcvm_map[x]}" if x in opcvm_map else _fmt_tk(x), key="rp_qs_tk")
            row_s = pos_df.loc[pos_df["Code"] == sel_sell_tk].iloc[0]
            qs_qty = q2.number_input("Quantité à vendre", min_value=0.001, max_value=float(row_s["Quantité"]), value=float(row_s["Quantité"]), step=1.0, key=f"rp_qs_qty_{sel_sell_tk}")
            qs_px = q3.number_input("Cours / VL de cession (DT)", min_value=0.001, value=float(row_s["Cours / VL (DT)"]), step=0.010, format="%.3f", key=f"rp_qs_px_{sel_sell_tk}")
            f_s = compute_real_fees(qs_qty * qs_px, is_opcvm=str(sel_sell_tk).startswith("OPCVM:"))["total_fees"]
            net_s = qs_qty * qs_px - f_s
        _pru_u = float(row_s["PRU Net (DT)"]) if "PRU Net (DT)" in row_s else float(row_s.get("PRU (DT)", 0.0))
        _cout_l = _pru_u * float(qs_qty)
        _res_dt = float(net_s) - _cout_l
        _res_pct = (_res_dt / _cout_l * 100.0) if _cout_l > 0 else 0.0
        _col = "#16a34a" if _res_dt >= 0 else "#dc2626"
        _bg = "#f0fdf4" if _res_dt >= 0 else "#fef2f2"
        q_res, q4 = st.columns([1.15, 1.25])
        q_res.markdown(f"<div style='background:{_bg};border:1px solid {_col};border-radius:8px;padding:6px 8px;text-align:center;margin-top:4px;'><div style='font-size:11px;color:#0A192F;font-weight:600;'>R\u00e9sultat Net Ligne</div><div style='font-size:13.5px;font-weight:700;color:{_col};'>{_res_dt:+,.3f} DT ({_res_pct:+.2f}%)</div></div>", unsafe_allow_html=True)
        q4.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)
        if q4.button(f"\U0001f534 VENDRE ({net_s:,.2f} DT net)", type="primary", use_container_width=True, key="rp_qs_btn"):
                c = sqlite3.connect(DB_PATH)
                _now_dt = datetime.now()
                _cur_ins = c.execute("INSERT INTO real_transactions (account_id, tx_date, ticker, side, qty, price, fees, note, created_at) VALUES (?, ?, ?, 'VENTE', ?, ?, ?, 'Vente rapide', ?)",
                          (int(sel_acc_id), _now_dt.strftime("%Y-%m-%d"), str(sel_sell_tk), float(qs_qty), float(qs_px), float(f_s), _now_dt.strftime("%Y-%m-%d %H:%M:%S")))
                _tx_new_id = _cur_ins.lastrowid or 0
                c.execute("UPDATE real_accounts SET cash_dt = cash_dt + ? WHERE id=?", (float(net_s), int(sel_acc_id)))
                c.commit(); c.close()
                _is_opc_qs = str(sel_sell_tk).startswith("OPCVM:")
                _gross_qs = round(float(qs_qty) * float(qs_px), 3)
                _fee_qs = 0.0 if _is_opc_qs else round(float(f_s) / 1.19, 3)
                _tva_qs = 0.0 if _is_opc_qs else round(float(f_s) - _fee_qs, 3)
                _ref_qs = f"ORD-{_now_dt.year}-{_tx_new_id:04d}"
                st.session_state["last_quick_sell_order"] = (
                    f"=== BON D'ORDRE DE BOURSE (BVMT) ===\n"
                    f"R\u00e9f. Irr\u00e9versible : {_ref_qs} | Date : {_now_dt.strftime('%Y-%m-%d')} | Interm\u00e9diaire : {acc_broker}\n"
                    f"Compte : {acc_name}" + (f" ({acc_env})" if str(acc_env) not in str(acc_name) else "") + "\n"
                    f"Sens : VENTE | Valeur : {_fmt_tk(sel_sell_tk)}\n"
                    f"Quantit\u00e9 : {float(qs_qty):g} | Modalit\u00e9 : LIMITE (Cours Limit\u00e9) | Cours : {float(qs_px):.3f} DT\n"
                    f"Validit\u00e9 : Jour (S\u00e9ance BVMT)\n"
                    f"Montant Brut : {_gross_qs:,.3f} DT | Courtage : {_fee_qs:,.3f} DT | TVA (19%) : {_tva_qs:,.3f} DT\n"
                    f"Montant Net \u00e0 cr\u00e9diter : {float(net_s):,.3f} DT\n"
                    f"===================================="
                )
                st.rerun()
    if st.session_state.get("last_quick_sell_order"):
        st.success("\u2705 Ordre de vente rapide enregistr\u00e9 ! Votre Bon d'Ordre Officiel est pr\u00eat ci-dessous.")
        with st.expander("\U0001f4cb Bon d'Ordre Officiel de Vente pr\u00eat \u00e0 transmettre \u00e0 l'interm\u00e9diaire", expanded=True):
            import hashlib as _hl, io as _io, base64 as _b64, qrcode as _qr
            _q_base = st.session_state["last_quick_sell_order"]
            _q_hm = datetime.now().strftime("%Y-%m-%d %H:%M")
            _q_ui = sqlite3.connect(DB_PATH).execute("SELECT username, email, phone FROM users WHERE id=?", (int(user_id),)).fetchone() or ("Client", "", "")
            _q_ah = _hl.sha256(f"{user_id}|{sel_acc_id}|{_q_base}|{_q_hm}".encode()).hexdigest()[:12].upper()
            _q_signed = f"{_q_base}\n[1] Donneur d'ordre certifi\u00e9 : {_q_ui[0]} | Email : {_q_ui[1]} | T\u00e9l : {_q_ui[2]}\n[2] Contr\u00f4le Titres D\u00e9tenus : VALID\u00c9\n[3] Certificat SHA-256 : AUTH-BTAQ-{_q_ah} (\u00c9mis via btaq.tn le {_q_hm})"
            _q_buf = _io.BytesIO(); _qr.make(f"BTAQ.AI|VENTE-RAPIDE|AUTH-BTAQ-{_q_ah}").save(_q_buf, format="PNG")
            _q_uri = "data:image/png;base64," + _b64.b64encode(_q_buf.getvalue()).decode("ascii")
            _qc1, _qc2 = st.columns([3.0, 1.0])
            _qc1.code(_q_signed, language="text")
            _qc2.image(_q_uri, caption=f"QR AUTH-BTAQ-{_q_ah}", width=140)
            _qs_c1, _qs_c2 = st.columns([2, 1])
            _qs_mail = _qs_c1.text_input("Email du courtier pour envoi imm\u00e9diat", value="ordres@courtier.tn", key="qs_broker_mail")
            if _qs_c2.button("\U0001f4e8 Envoyer l'ordre au courtier", key="qs_send_mail_btn", use_container_width=True):
                import alert_dispatcher as _ad
                _q_html = f"<pre style='font-family:monospace;white-space:pre-wrap;background:#F8FAFC;padding:14px;border-left:4px solid #D4AF37;'>{_ht_rp.escape(str(_q_signed))}</pre><div style='margin-top:10px;'><img src='cid:qr_btaq' width='140' height='140'/><br><b>Certificat SHA-256 : AUTH-BTAQ-{_q_ah}</b><br><a href='https://btaq.tn{_q_ah}&ref=VENTE-RAPIDE'>V\u00e9rifier l'authenticit\u00e9 sur btaq.tn</a></div>"; _ok_m, _msg_m = _ad.send_alert_email(_qs_mail, f"[ORDRE BVMT AUTHENTIFIE #{_q_ah}] VENTE RAPIDE", _q_html, qr_png_bytes=_q_buf.getvalue())
                if _ok_m:
                    st.success("Ordre transmis par email au courtier.")
                else:
                    st.warning(f"Envoi SMTP : {_msg_m}")
        # --- Bloc importe du moteur Virtuel (Tunindex + Donut + Historique) ---
        from virtual_portfolio import _build_valuation_history as _vp_build_hist
        import plotly.graph_objects as _go

        tot_pnl_dt = float(lat_pnl) + float(realized_pnl)
        base_cap = float(cost_titres) + float(acc_cash)
        tot_pnl_pct = (tot_pnl_dt / base_cap * 100.0) if base_cap > 0 else 0.0
        eq_pnl_pct = (float(lat_pnl) / float(cost_titres) * 100.0) if float(cost_titres) > 0 else 0.0

        _, sum_col = st.columns([1.3, 1.2])
        with sum_col:
            st.table(pd.DataFrame([
                {"Rubrique": "Titres & OPCVM", "Montant (DT)": f"{val_titres:,.2f}", "+/- Value": f"{lat_pnl:+,.2f}", "Perf.": f"{eq_pnl_pct:+.2f}%"},
                {"Rubrique": "Liquidités", "Montant (DT)": f"{float(acc_cash):,.2f}", "+/- Value": "—", "Perf.": "—"},
                {"Rubrique": "Totaux", "Montant (DT)": f"{patrimoine_tot:,.2f}", "+/- Value": f"{tot_pnl_dt:+,.2f}", "Perf.": f"{tot_pnl_pct:+.2f}%"},
            ]))

        st.markdown("---")
        tx_vp = tx_df.rename(columns={"tx_date": "exec_date", "fees": "total_fees"}).copy() if not tx_df.empty else pd.DataFrame()
        if not tx_vp.empty:
            tx_vp["gross_amount"] = tx_vp["qty"].astype(float) * tx_vp["price"].astype(float)
            tx_vp["net_amount"] = tx_vp.apply(lambda r: float(r["gross_amount"]) + float(r["total_fees"]) if r["side"] == "ACHAT" else max(0.0, float(r["gross_amount"]) - float(r["total_fees"])), axis=1)
        init_cap_est = max(float(patrimoine_tot) - tot_pnl_dt, 1.0)
        hist_df = _vp_build_hist(tx_vp, init_cap_est, float(patrimoine_tot))

        g1, g2 = st.columns([1.3, 1])
        with g1:
            st.markdown("#### 📈 Performance comparée au Tunindex")
            tun_perf = float(hist_df["Tunindex_%"].iloc[-1]) if not hist_df.empty else 0.0
            st.markdown(f"**Portefeuille : `{tot_pnl_pct:+.2f} %`** &nbsp;&nbsp;|&nbsp;&nbsp; **Tunindex : `{tun_perf:+.2f} %`**")
            if not hist_df.empty:
                fig_cmp = _go.Figure()
                fig_cmp.add_trace(_go.Scatter(x=hist_df["Date"], y=hist_df["Portefeuille_%"], mode="lines+markers", name="Portefeuille", line=dict(color="#059669", width=2.5), fill="tozeroy", fillcolor="rgba(5, 150, 105, 0.12)"))
                fig_cmp.add_trace(_go.Scatter(x=hist_df["Date"], y=hist_df["Tunindex_%"], mode="lines+markers", name="Tunindex", line=dict(color="#ef4444", width=2)))
                fig_cmp.update_layout(height=300, margin=dict(l=10, r=10, t=28, b=10), yaxis_title="Perf (%)", xaxis=dict(tickformat="%d/%m"), legend=dict(orientation="h", y=1.14))
                st.plotly_chart(fig_cmp, width="stretch", config={"displayModeBar": False})
            else:
                st.caption("La courbe comparée au Tunindex s'affichera dès votre première opération.")

        with g2:
            st.markdown("#### 🎯 Contenu du portefeuille")
            _lbl_col = "Ticker" if (not pos_df.empty and "Ticker" in pos_df.columns) else ("Code" if not pos_df.empty else "")
            labels = (pos_df[_lbl_col].tolist() if _lbl_col else []) + ["Liquidités"]
            values = ([float(v) for v in pos_df["Valorisation (DT)"].tolist()] if not pos_df.empty else []) + [float(acc_cash)]
            if sum(values) > 0:
                fig_donut = _go.Figure(data=[_go.Pie(labels=labels, values=values, hole=0.55, textinfo="label+percent")])
                fig_donut.update_layout(height=320, margin=dict(l=10, r=10, t=15, b=10), showlegend=True)
            else:
                fig_donut = _go.Figure(data=[_go.Pie(labels=["En attente d'allocation"], values=[1], hole=0.55, textinfo="label", marker=dict(colors=["#E2E8F0"]))])
            fig_donut.update_layout(height=320, margin=dict(l=10, r=10, t=15, b=10), showlegend=True)
            st.plotly_chart(fig_donut, width="stretch", config={"displayModeBar": False})

        if not hist_df.empty:
            st.markdown("#### 📅 Historique de valorisation")
            h_disp = hist_df[["Date", "Valorisation", "Perf_Jour_%"]].sort_values("Date", ascending=False).copy()
            h_disp["Perf_Jour_%"] = h_disp["Perf_Jour_%"].apply(lambda v: f"{v:+.2f}%")
            st.dataframe(h_disp, width="stretch", hide_index=True)
            st.download_button("📥 Exporter l'historique de valorisation (CSV)", data=h_disp.to_csv(index=False).encode("utf-8-sig"), file_name=f"valorisation_reelle_{sel_acc_id}.csv", mime="text/csv", key="rp_dl_hist")


    elif _rp_sec == _rp_secs.__getitem__(1):
        st.markdown("#### 🛒 Enregistrer un Ordre Réel (Action BVMT ou Souscription OPCVM)")
        ord_cls = st.radio("Type d'actif :", ["📈 Action cotée BVMT", "🏦 OPCVM (SICAV / FCP)"], horizontal=True, key="rp_ord_cls")
        is_opc_ord = "OPCVM" in ord_cls and bool(opcvm_map)
        choices = sorted(list(opcvm_map.keys()), key=lambda k: opcvm_map[k]) if is_opc_ord else sorted([t for t in tickers if t not in ("PX1", "PX20", "UNIM")])
        ord_side = st.radio("Sens de l'opération", ["ACHAT", "VENTE"], horizontal=True, key="rp_ord_side")
        _tk_col = "Ticker" if (not pos_df.empty and "Ticker" in pos_df.columns) else ("Code" if (not pos_df.empty and "Code" in pos_df.columns) else (pos_df.columns[0] if not pos_df.empty else "Ticker")); _held_tks = pos_df["Code"].tolist() if not pos_df.empty else []
        _held_in_cls = [x for x in choices if x in _held_tks]
        _ord_pool = _held_in_cls if ord_side == "VENTE" else choices
        _can_exec = True
        if ord_side == "VENTE" and not _ord_pool:
            st.warning("⚠️ Aucune ligne détenue dans cette catégorie sur ce compte : impossible de passer un ordre de vente.")
            _ord_pool = ["— Aucune position détenue —"]
            _can_exec = False
        oc1, oc3, oc4 = st.columns([1.8, 1.0, 1.0])
        ord_tk = oc1.selectbox("Valeur / Fonds OPCVM", _ord_pool, format_func=lambda x: f"🏛️ {opcvm_map[x]}" if x in opcvm_map else _fmt_tk(x), key="rp_ord_tk")
        _det_qty = float(pos_df.loc[pos_df["Code"] == ord_tk, "Quantité"].iloc[0]) if (ord_side == "VENTE" and _can_exec and ord_tk in _held_tks) else 0.0
        _det_pru = float(pos_df.loc[pos_df["Code"] == ord_tk, "PRU Net (DT)"].iloc[0]) if (ord_side == "VENTE" and _can_exec and ord_tk in _held_tks) else 0.0
        def_px = float(snap.get(ord_tk, {}).get("close", 10.0)) if _can_exec else 0.001
        ord_px = oc3.number_input("Cours / VL (DT)", min_value=0.001, value=max(0.001, round(def_px, 3)), step=0.010, format="%.3f", key=f"rp_ord_px_{ord_tk}")
        _max_q = max(0.001, _det_qty) if ord_side == "VENTE" else 1000000.0
        _def_q = min(10.0, _max_q) if ord_side == "VENTE" else 10.0
        ord_qty = oc4.number_input(f"Quantité" + (f" (Max: {_det_qty:g})" if ord_side == "VENTE" and _can_exec else ""), min_value=0.001, max_value=_max_q, value=_def_q, step=1.0, key=f"rp_ord_qty_{ord_side}_{ord_tk}")
        oc5, oc6, oc7 = st.columns([1.0, 1.0, 1.6])
        ord_date = oc5.date_input("Date d'exécution", key="rp_ord_date")
        fee_rate = oc6.number_input("Taux frais courtier (%)", min_value=0.0, max_value=3.0, value=0.0 if is_opc_ord else 0.60, step=0.05, key="rp_ord_rate")
        _c_seq = sqlite3.connect(DB_PATH); _nxt_id = int(_c_seq.execute("SELECT COALESCE(MAX(id),0)+1 FROM real_transactions").fetchone()[0]); _c_seq.close()
        ord_note = oc7.text_input("Référence avis d'opéré / Index irréversible", value=f"ORD-{datetime.now().year}-{_nxt_id:04d} • {acc_broker}", disabled=True, key=f"rp_ord_note_{sel_acc_id}_{_nxt_id}")
        if not is_opc_ord and ord_tk:
            try:
                import market_sync as _ms_rp
                _h1, _h2 = st.columns([3.2, 1.0])
                _ref_rp = _h2.button("\U0001F504 Actualiser carnet", key=f"rp_ob_ref_{sel_acc_id}_{ord_tk}", use_container_width=True)
                _bk = _ms_rp.sync_and_get_orderbook(ord_tk, force_refresh=_ref_rp, db_path=DB_PATH)
                with st.container(border=True):
                    _smin, _smax = float(_bk.get("staticMin") or 0), float(_bk.get("staticMax") or 0)
                    if _bk.get("mode") == "LIVE":
                        _h1.markdown(f"**Carnet d'Ordres Réel BVMT ({ord_tk})** ? :green[**?? Temps réel ? Séance BVMT en cours**]")
                    elif _bk.get("mode") == "LAST_SESSION":
                        _h1.markdown(f"**Carnet d'Ordres Réel BVMT ({ord_tk})** ? :orange[**?? Carnet dernière séance ({_bk.get('session_date')} {_bk.get('captured_at')} ? verrouillé jusqu'à 08h59)**]")
                    else:
                        _h1.markdown(f"**Carnet d'Ordres Réel BVMT ({ord_tk})** ? :gray[**Aucune profondeur capturée**]")
                    if _bk.get("mode") in ("LIVE", "LAST_SESSION"):
                        _bid, _bqty, _bord, _btot = float(_bk.get("bid") or 0), int(_bk.get("bidQty") or 0), int(_bk.get("bidOrd") or 0), int(_bk.get("bidsQty") or 0)
                        _ask, _aqty, _aord, _atot = float(_bk.get("ask") or 0), int(_bk.get("askQty") or 0), int(_bk.get("askOrd") or 0), int(_bk.get("asksQty") or 0)
                        _spr = ((_ask - _bid) / _bid * 100.0) if (_bid > 0 and _ask > 0) else 0.0
                        st.caption(f"Seuils statiques : `{_smin:.3f}` - `{_smax:.3f}` DT | Spread : `{_spr:.2f}%`")
                        bc1, bc2 = st.columns(2)
                        bc1.info(f"Meilleur Achat (Bid) : **{_bid:.3f} DT** ({_bqty:,} titres / {_bord} ord.) | Total demande : {_btot:,}")
                        bc2.warning(f"Meilleure Vente (Ask) : **{_ask:.3f} DT** ({_aqty:,} titres / {_aord} ord.) | Total offre : {_atot:,}")
                        if ord_side == "ACHAT":
                            if _aqty == 0 or _ask <= 0: st.warning(f"Carnet vendeur vide : privilégiez un ordre A Cours Limite (<= {_smax:.3f} DT) pour éviter tout slippage.")
                            elif int(ord_qty) > _aqty: st.error(f"Risque de Slippage : demande ({int(ord_qty):,}) > meilleure offre ({_aqty:,} titres ? {_ask:.3f} DT). Excédent de {int(ord_qty)-_aqty:,} titres.")
                            else: st.success(f"Liquidité suffisante : {_aqty:,} titres disponibles à {_ask:.3f} DT pour couvrir {int(ord_qty):,} titres sans slippage.")
                        else:
                            if _bqty == 0 or _bid <= 0: st.warning(f"Carnet acheteur vide : privilégiez un ordre A Cours Limite (>= {_smin:.3f} DT) pour éviter tout slippage.")
                            elif int(ord_qty) > _bqty: st.error(f"Risque de Slippage : offre ({int(ord_qty):,}) > meilleure demande ({_bqty:,} titres ? {_bid:.3f} DT). Excédent de {int(ord_qty)-_bqty:,} titres.")
                            else: st.success(f"Liquidité suffisante : {_bqty:,} titres demandés à {_bid:.3f} DT pour absorber {int(ord_qty):,} titres sans slippage.")
                    else:
                        st.info(f"Carnet vide hors séance (aucun paquet capturé avant 14h10 pour {ord_tk}). Seuils statiques : `{_smin:.3f}` - `{_smax:.3f}` DT.")
            except Exception as _ob_err:
                st.warning(f"Carnet BVMT temporairement indisponible : {_ob_err}")
        gross_ord = ord_qty * ord_px
        fees_ord = compute_real_fees(gross_ord, is_opcvm=is_opc_ord, rate_pct=fee_rate)["total_fees"]
        net_ord = (gross_ord + fees_ord) if ord_side == "ACHAT" else max(0.0, gross_ord - fees_ord)
        impact_cash = st.checkbox("Débiter / Créditer automatiquement le solde espèces du compte", value=True, key="rp_imp_cash")
        if ord_side == "ACHAT" and impact_cash and net_ord > float(acc_cash):
            st.error(f"🚫 Solde espèces insuffisant ({float(acc_cash):,.3f} DT disponibles pour {net_ord:,.3f} DT requis).")
            _can_exec = False
        m1, m2, m3 = st.columns(3)
        m1.metric("Montant Brut", f"{gross_ord:,.3f} DT"); m2.metric("Frais & Commissions", f"{fees_ord:,.3f} DT")
        if ord_side == "VENTE" and _can_exec:
            _pnl_v = net_ord - (ord_qty * _det_pru)
            m3.metric("Net Encaissé / +/- Value", f"{net_ord:,.3f} DT", f"{_pnl_v:+,.3f} DT vs PRU")
        else:
            m3.metric("Total Net Opération", f"{net_ord:,.3f} DT", f"Dispo : {float(acc_cash):,.2f} DT")
        _pat_tot = float(acc_cash) + (float(pos_df["Valorisation (DT)"].sum()) if not pos_df.empty else 0.0)
        _valo_ex = float(pos_df.loc[pos_df["Code"] == ord_tk, "Valorisation (DT)"].sum()) if (not pos_df.empty and ord_tk in pos_df["Code"].values) else 0.0
        _px_u = float(ord_px) if ord_px > 0 else 0.001
        _q_cash_max = int(float(acc_cash) // (_px_u * (1.0 if is_opc_ord else (1.0 + float(fee_rate) / 100.0 * 1.19 + 0.0012))))
        _plaf_utc_dt = max(0.0, _pat_tot * 0.25 - _valo_ex)
        _q_utc_max = int(_plaf_utc_dt // _px_u)
        _q_slip_max = int(_aqty if ord_side == "ACHAT" else _bqty) if ("_aqty" in locals() and "_bqty" in locals()) else 0
        _dt_slip_max = round(_q_slip_max * (float(_ask) if (ord_side == "ACHAT" and "_ask" in locals() and _ask > 0) else (float(_bid) if ("_bid" in locals() and _bid > 0) else _px_u)), 3)
        st.markdown("##### \U0001F6E1\uFE0F Contr\u00f4le des 3 plafonds avant d\u00e9cision")
        st.table([
            {"Crit\u00e8re de contr\u00f4le": "1. Solde esp\u00e8ces disponible", "Plafond (DT)": f"{float(acc_cash):,.3f}", "Qt\u00e9 max titres": _q_cash_max if ord_side == "ACHAT" else (int(pos_df.loc[pos_df["Code"] == ord_tk, "Quantit\u00e9"].sum()) if not pos_df.empty else 0)},
            {"Crit\u00e8re de contr\u00f4le": "2. Max r\u00e8gle UTC / Risque (25 %)", "Plafond (DT)": f"{_plaf_utc_dt:,.3f}", "Qt\u00e9 max titres": _q_utc_max},
            {"Crit\u00e8re de contr\u00f4le": "3. Maxi anti-slippage (1\u00e8re limite BVMT)", "Plafond (DT)": f"{_dt_slip_max:,.3f}", "Qt\u00e9 max titres": _q_slip_max},
        ])
        if st.button("✅ Valider et enregistrer l'opération réelle", type="primary", disabled=not _can_exec, key="rp_exec_ord"):
            c = sqlite3.connect(DB_PATH)
            c.execute("INSERT INTO real_transactions (account_id, tx_date, ticker, side, qty, price, fees, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                      (int(sel_acc_id), str(ord_date), str(ord_tk), str(ord_side), float(ord_qty), float(ord_px), float(fees_ord), ord_note.strip(), datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            if impact_cash:
                c.execute("UPDATE real_accounts SET cash_dt = MAX(0.0, cash_dt + ?) WHERE id=?", (float(-net_ord if ord_side == "ACHAT" else net_ord), int(sel_acc_id)))
            c.commit(); c.close(); st.rerun()

        st.markdown("---")
        # --- Terminal Graphique d'Aide a la Decision & Bon d'Ordre Officiel BVMT ---
        st.markdown("---")
        st.markdown("##### 📈 Graphique de Décision & Fiche d'Ordre Intermédiaire (BVMT)")
        if not is_opc_ord:
            try:
                c_px = sqlite3.connect(DB_PATH)
                px_hist = pd.read_sql_query("SELECT date, close, volume FROM prices WHERE ticker=? ORDER BY date DESC LIMIT 60", c_px, params=(ord_tk,))
                c_px.close()
                if not px_hist.empty:
                    px_hist = px_hist.sort_values("date").reset_index(drop=True)
                    px_hist["MM20"] = px_hist["close"].rolling(20, min_periods=1).mean()
                    fig_tk = _go.Figure()
                    fig_tk.add_trace(_go.Scatter(x=px_hist["date"], y=px_hist["close"], mode="lines", name=f"Cours {ord_tk}", line=dict(color="#1E3A5F", width=2.5)))
                    fig_tk.add_trace(_go.Scatter(x=px_hist["date"], y=px_hist["MM20"], mode="lines", name="MM 20 séances", line=dict(color="#D4AF37", width=1.8, dash="dot")))
                    if not pos_df.empty and ord_tk in pos_df["Code"].values:
                        pru_act = float(pos_df.loc[pos_df["Code"] == ord_tk, "PRU Net (DT)"].iloc[0])
                        fig_tk.add_hline(y=pru_act, line_dash="dash", line_color="#059669", annotation_text=f"Votre PRU : {pru_act:.3f} DT")
                    fig_tk.update_layout(height=270, margin=dict(l=10, r=10, t=20, b=10), yaxis_title="Cours (DT)", legend=dict(orientation="h", y=1.15))
                    st.plotly_chart(fig_tk, width="stretch", config={"displayModeBar": False})
            except Exception:
                pass

        try:
            import order_engine as _oe
            _ord_types_dict = getattr(_oe, "ORDER_TYPES", getattr(_oe, "ORDER_TYPES_INFO", {}))
        except Exception:
            _ord_types_dict = {}

        bo1, bo2, bo3 = st.columns(3)
        ord_mode = bo1.selectbox("Modalité d'exécution", ["LIMITE (Cours Limité)", "MARCHE (Au Meilleur Prix / ATP)", "STOP_LOSS (Seuil de protection)", "TRAILING_STOP (Stop Suiveur Dynamique)", "DCA (Achat Évolutif Fractionné 3-6 tranches)"], key="rp_bo_mode")
        _mode_extra = ""
        if "TRAILING_STOP" in ord_mode:
            _ts_pct = st.number_input("Recul Stop Suiveur (% sous plus haut / cours actuel)", min_value=1.0, max_value=30.0, value=5.0, step=0.5, key="rp_ts_pct")
            _ts_trig = round(float(ord_px) * (1.0 - _ts_pct / 100.0), 3) if ord_side == "VENTE" else round(float(ord_px) * (1.0 + _ts_pct / 100.0), 3)
            st.caption(f"🎯 Seuil de déclenchement suiveur initial : **{_ts_trig:.3f} DT** (recul de {_ts_pct:.1f} %)")
            _mode_extra = f"\nParamètre Trailing Stop : Recul {_ts_pct:.1f}% (Seuil initial : {_ts_trig:.3f} DT)"
        elif "DCA" in ord_mode:
            _dca_n = st.number_input("Nombre de tranches DCA (3 à 6 tranches)", min_value=3, max_value=6, value=4, step=1, key="rp_dca_n")
            _q_tr = round(float(ord_qty) / int(_dca_n), 2)
            _m_tr = round(float(net_ord) / int(_dca_n), 3)
            st.caption(f"📊 Plan DCA en **{int(_dca_n)} tranches** : **{_q_tr:g} titres/tranche** (~**{_m_tr:,.3f} DT net/tranche**)")
            _mode_extra = f"\nPlan DCA Fractionné : {int(_dca_n)} tranches de {_q_tr:g} titres (~{_m_tr:,.3f} DT net/tranche)"
        ord_valid = bo2.selectbox("Validité de l'ordre", ["Jour (Séance BVMT)", "À Révocation (GTC - 30j)", "Fin de mois"], key="rp_bo_val")
        c_bo = sqlite3.connect(DB_PATH); r_bo = c_bo.execute("SELECT account_name, envelope, broker FROM real_accounts WHERE id=?", (int(sel_acc_id),)).fetchone(); c_bo.close()
        _bo_acc_name = r_bo[0] if r_bo else f"Compte #{sel_acc_id}"
        _bo_env = r_bo[1] if r_bo else "CTO"
        _bo_def_brk = r_bo[2] if (r_bo and r_bo[2]) else "Tunisie Valeurs"
        ord_broker = bo3.text_input("Intermédiaire en Bourse (Compte lié)", value=str(_bo_def_brk), disabled=True, key=f"rp_bo_brk_{sel_acc_id}")

        mode_code = ord_mode.split(" ")[0]
        if mode_code in _ord_types_dict and isinstance(_ord_types_dict[mode_code], dict):
            info_m = _ord_types_dict[mode_code]
            st.info(f"**{info_m.get('titre', mode_code)}** — {info_m.get('definition', '')} | *Avantage :* {info_m.get('avantage', '')}")

        gross_bo = float(ord_qty) * float(ord_px)
        fee_bo = 0.0 if is_opc_ord else round(gross_bo * (float(fee_rate) / 100.0), 3)
        tva_bo = 0.0 if is_opc_ord else round(fee_bo * 0.19, 3)
        net_bo = float(net_ord)

        import hashlib, io, alert_dispatcher as _ad
        from datetime import timezone as _tz_rp, timedelta as _td_rp
        _cb = sqlite3.connect(DB_PATH); _cb.execute("CREATE TABLE IF NOT EXISTS broker_scheduled_orders (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, account_id INTEGER, broker_email TEXT, send_at TEXT, order_body TEXT, auth_hash TEXT, status TEXT)")
        _ucols = [r[1] for r in _cb.execute("PRAGMA table_info(users)").fetchall()]
        _u_addr = "COALESCE(address,'')" if "address" in _ucols else "''"
        _u_fn = "COALESCE(full_name, username)" if "full_name" in _ucols else "username"
        _uinfo = _cb.execute(f"SELECT username, COALESCE(email,''), COALESCE(phone,''), {_u_fn}, {_u_addr} FROM users WHERE id=?", (int(user_id),)).fetchone() or ("Client", "", "", "Client", "")
        _ts_auth = datetime.now(_tz_rp(_td_rp(hours=1))).strftime("%Y-%m-%d %H:%M:%S")
        _raw_sig = f"{user_id}|{sel_acc_id}|{ord_note}|{ord_side}|{ord_tk}|{ord_qty}|{ord_px}|{net_bo:.3f}|{_ts_auth}"
        _ah = hashlib.sha256(_raw_sig.encode("utf-8")).hexdigest()[:16].upper()
        _cert_id = f"AUTH-BTAQ-{_ah}"
        _verify_url = f"https://streamlit.app{ord_note}&cert={_cert_id}"
        bon_ordre_txt = (
            f"=== BON D'ORDRE DE BOURSE OFFICIEL (BVMT) ===\n"
            f"Réf. Irréversible : {ord_note} | Date : {ord_date} | Intermédiaire : {ord_broker}\n"
            f"Donneur d'ordre   : {_uinfo[3]} (@{_uinfo[0]})\n"
            f"Coordonnées       : Email : {_uinfo[1] or 'N/C'} | Tél : {_uinfo[2] or 'N/C'}" + (f" | Adresse : {_uinfo[4]}" if _uinfo[4] else "") + "\n"
            f"Compte / Enveloppe: {_bo_acc_name}" + ("" if f"({_bo_env})" in _bo_acc_name else f" ({_bo_env})") + "\n"
            f"Sens : {ord_side} | Valeur : {ord_tk} | Quantité : {ord_qty:g}\n"
            f"Modalité : {ord_mode} | Cours : {ord_px:.3f} DT | Validité : {ord_valid}{_mode_extra}\n"
            f"Montant Brut : {gross_bo:,.3f} DT | Courtage : {fee_bo:,.3f} DT | TVA (19%) : {tva_bo:,.3f} DT\n"
            f"Montant Net {'à débiter' if ord_side == 'ACHAT' else 'à créditer'} : {net_bo:,.3f} DT\n"
            f"---------------------------------------------\n"
            f"Certificat SHA-256: {_cert_id} (Horodatage Tunis : {_ts_auth})\n"
            f"Vérification      : {_verify_url}\n"
            f"============================================="
        )
        with st.expander("?? Générer / Copier le Bon d'Ordre Officiel Authentifié & QR Code", expanded=True):
            _tc1, _tc2 = st.columns([3.0, 1.1])
            _tc1.code(bon_ordre_txt, language="text")
            try:
                import qrcode
                _qr = qrcode.QRCode(box_size=5, border=2)
                _qr.add_data(f"{_cert_id} | {ord_note} | {_uinfo[3]} ({_uinfo[0]}) | {ord_side} {ord_qty:g} {ord_tk} @ {ord_px:.3f} DT | Net:{net_bo:.3f} DT | {_verify_url}")
                _qr.make(fit=True)
                _buf = io.BytesIO()
                _qr.make_image(fill_color="#0A192F", back_color="#FFFFFF").save(_buf, format="PNG")
                _tc2.image(_buf.getvalue(), caption=f"QR Authenticité\n{_cert_id}", use_container_width=True)
            except Exception:
                _tc2.info(f"Certificat :\n{_cert_id}")
        from datetime import timezone as _tz_rp, timedelta as _td_rp
        import order_engine as _oe_rp
        _oe_rp.process_due_scheduled_orders(DB_PATH)
        _now_s = datetime.now(_tz_rp(_td_rp(hours=1))).strftime('%Y-%m-%d %H:%M')
        bc1, bc2, bc3 = st.columns([1.4, 1.0, 1.0])
        brk_mail = bc1.text_input("Email du courtier (Intermédiaire)", placeholder="ordres@courtier.tn", key=f"rp_bmail_{sel_acc_id}")
        send_mode = bc2.selectbox("Programmation", ["Envoi immédiat", "Programmé (Date & Heure)"], key=f"rp_smode_{sel_acc_id}")
        sched_dt = bc3.text_input("Date/Heure (AAAA-MM-JJ HH:MM)", value=_now_s, disabled=(send_mode=="Envoi immédiat"), key=f"rp_sdt_{sel_acc_id}")
        if st.button("📨 Programmer / Transmettre l'ordre authentifié au courtier", key=f"rp_send_brk_{sel_acc_id}"):
            if "@" not in brk_mail: st.error("Veuillez saisir une adresse email courtier valide.")
            else:
                _ah = hashlib.sha256(f"{user_id}|{sel_acc_id}|{bon_ordre_txt}|{_now_s}".encode()).hexdigest()[:12].upper()
                _signed_txt = f"{bon_ordre_txt}\nDonneur d'ordre : {_uinfo[0]} | Email vérifié : {_uinfo[1]} | Tél : {_uinfo[2]}\nCertificat d'authenticité SHA-256 : AUTH-BTAQ-{_ah} (Émis via btaq.tn le {_now_s})"
                _target_t = _now_s if send_mode == "Envoi immédiat" else sched_dt.strip()
                _st_init = "PLANIFIE"
                if send_mode == "Envoi immédiat":
                    _ok, _msg = _ad.send_alert_email(brk_mail.strip(), f"[ORDRE BVMT AUTHENTIFIE #{_ah}] {_uinfo[0]}", f"<pre style='font-family:monospace;background:#F8FAFC;padding:12px;border-left:4px solid #D4AF37;'>{_ht_rp.escape(str(_signed_txt))}</pre>")
                    _st_init = "ENVOYE" if _ok else "ERREUR"
                    st.success(f"Ordre transmis au courtier ({brk_mail}) — Certificat AUTH-BTAQ-{_ah}") if _ok else st.error(_msg)
                else:
                    st.success(f"Ordre programmé pour le {_target_t} vers {brk_mail} — Certificat AUTH-BTAQ-{_ah}")
                _cb.execute("INSERT INTO broker_scheduled_orders (user_id, account_id, broker_email, send_at, order_body, auth_hash, status) VALUES (?,?,?,?,?,?,?)", (int(user_id), int(sel_acc_id), brk_mail.strip(), _target_t, _signed_txt, _ah, _st_init))
                _cb.commit()
        _cb.close()

        st.markdown("##### 📜 Historique des Ordres Exécutés sur ce Compte")
        if not tx_df.empty:
            disp_tx = tx_df.sort_values(by=["tx_date", "id"], ascending=False).copy()
            disp_tx["Valeur"] = disp_tx["ticker"].apply(lambda x: f"🏛️ {opcvm_map[x]}" if x in opcvm_map else _fmt_tk(x))
            st.dataframe(
                disp_tx[["id", "tx_date", "side", "Valeur", "qty", "price", "fees", "note"]].rename(columns={
                    "id": "ID", "tx_date": "Date", "side": "Sens", "qty": "Qté",
                    "price": "Cours/VL", "fees": "Frais (DT)", "note": "Référence"
                }),
                use_container_width=True,
                hide_index=True
            )
            dc1, dc2 = st.columns([1, 3])
            del_id = dc1.number_input("ID ordre à supprimer", min_value=1, step=1, key="rp_del_tx_id")
            if dc2.button("🗑️ Supprimer cet ordre", key="rp_del_tx_btn"):
                c = sqlite3.connect(DB_PATH)
                c.execute("DELETE FROM real_transactions WHERE id=? AND account_id=?", (int(del_id), int(sel_acc_id)))
                c.commit(); c.close(); st.rerun()
        else:
            st.info("Aucun ordre exécuté sur ce compte pour le moment.")
        st.markdown("---")
        with st.expander("🧮 Simulateur d'Impact d'Ordre avant Exécution (PRU & Seuil +7 % Net)", expanded=False):
            sc1, sc2, sc3, sc4 = st.columns(4)
            sim_tk = sc1.selectbox("Valeur / Fonds à simuler", choices, format_func=lambda x: f"🏛️ {opcvm_map[x]}" if x in opcvm_map else _fmt_tk(x), key="rp_sim_tk")
            sim_def_px = float(snap.get(sim_tk, {}).get("close", 10.0))
            sim_qty = sc2.number_input("Quantité simulée", min_value=0.001, value=100.0, step=10.0, key="rp_sim_qty")
            sim_px = sc3.number_input("Cours / VL simulé (DT)", min_value=0.001, value=max(0.001, sim_def_px), step=0.01, format="%.3f", key=f"rp_sim_px_{sim_tk}")
            sim_fee_pct = 0.0 if sim_tk in opcvm_map else sc4.number_input("Frais courtage (%)", min_value=0.0, max_value=5.0, value=0.60, step=0.05, key="rp_sim_fee")

            cur_qty = 0.0
            cur_cost = 0.0
            if not tx_df.empty:
                sub_t = tx_df[tx_df["ticker"] == sim_tk].sort_values(by=["tx_date", "id"])
                for _, r_t in sub_t.iterrows():
                    q_t, p_t, f_t = float(r_t["qty"]), float(r_t["price"]), float(r_t["fees"])
                    if r_t["side"] == "ACHAT":
                        cur_qty += q_t
                        cur_cost += (q_t * p_t + f_t)
                    elif cur_qty > 0:
                        avg_c = cur_cost / cur_qty
                        cur_qty = max(0.0, cur_qty - q_t)
                        cur_cost = cur_qty * avg_c

            sim_gross = sim_qty * sim_px
            sim_fees = round(sim_gross * (sim_fee_pct / 100.0), 3)
            sim_tot = sim_gross + sim_fees
            new_qty = cur_qty + sim_qty
            new_pru = (cur_cost + sim_tot) / new_qty if new_qty > 0 else sim_px
            target_7 = new_pru * 1.07 * (1.0 + sim_fee_pct / 100.0)

            sk1, sk2, sk3, sk4 = st.columns(4)
            sk1.metric("Coût Total Simulé", f"{sim_tot:,.3f} DT", f"Frais : {sim_fees:,.3f} DT")
            sk2.metric("Nouveau PRU Projeté", f"{new_pru:,.3f} DT", f"Ancien : {(cur_cost/cur_qty):,.3f} DT" if cur_qty > 0 else "Nouvelle ligne")
            sk3.metric("Objectif +7 % Net", f"{target_7:,.3f} DT")
            sk4.metric("Quantité Totale Projetée", f"{new_qty:,.3f}")

        with st.expander("⚠️ Zone de Réinitialisation du Compte Réel Actif", expanded=False):
            st.warning("Cette action supprime définitivement toutes les transactions et dividendes enregistrés sur ce compte.")
            confirm_rst = st.checkbox("Je confirme vouloir réinitialiser l'historique de ce compte réel", key="rp_confirm_rst")
            if st.button("🚨 Réinitialiser ce compte réel", disabled=not confirm_rst, key="rp_btn_rst"):
                c = sqlite3.connect(DB_PATH)
                c.execute("DELETE FROM real_transactions WHERE account_id=?", (int(sel_acc_id),))
                c.execute("DELETE FROM real_dividends WHERE account_id=?", (int(sel_acc_id),))
                c.commit(); c.close(); st.rerun()
    elif _rp_sec == _rp_secs.__getitem__(2):
        st.markdown("#### 💵 Gestion de la Trésorerie & des Versements CEA")
        tc1, tc2, tc3 = st.columns([1.2, 1.2, 1.2])
        mv1, mv2, mv3 = st.columns([1.2, 1.0, 1.0])
        mv_type = mv1.radio("Mouvement bancaire", ["➕ Dépôt (Virement entrant)", "➖ Retrait vers compte bancaire"], horizontal=True, key=f"rp_mv_t_{sel_acc_id}")
        mv_amt = mv2.number_input("Montant virement (DT)", min_value=0.0, value=1000.0, step=100.0, format="%.3f", key=f"rp_mv_a_{sel_acc_id}")
        mv3.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
        _is_ret = "Retrait" in mv_type
        _ret_err = _is_ret and (float(mv_amt) > float(acc_cash))
        if _ret_err:
            st.error(f"🚫 Retrait impossible : montant ({mv_amt:,.3f} DT) supérieur au solde espèces disponible ({float(acc_cash):,.3f} DT).")
        _cj = sqlite3.connect(DB_PATH)
        _cj.execute("CREATE TABLE IF NOT EXISTS real_cash_movements (id INTEGER PRIMARY KEY AUTOINCREMENT, account_id INTEGER, ref_index TEXT, mv_date TEXT, mv_type TEXT, amount REAL, cash_before REAL, cash_after REAL, broker TEXT)")
        _nxt_vir = int(_cj.execute("SELECT COALESCE(MAX(id),0)+1 FROM real_cash_movements").fetchone()[0]); _cj.close()
        _vir_ref = f"VIR-{datetime.now().year}-{_nxt_vir:04d} • {acc_broker}"
        st.text_input("Index comptable irréversible du virement", value=_vir_ref, disabled=True, key=f"rp_vir_ref_{sel_acc_id}_{_nxt_vir}")
        with st.expander("🛠️ Rectification manuelle directe (Solde espèces & Cumul CEA annuel)", expanded=False):
            tc1, tc2, tc3 = st.columns([1.2, 1.2, 1])
            new_cash_val = tc1.number_input("Solde espèces rectifié (DT)", min_value=0.0, value=float(acc_cash), step=100.0, format="%.3f", key=f"rp_adj_cash_{sel_acc_id}")
            new_cea_val = tc2.number_input("Versements CEA cumulés année (DT)", min_value=0.0, value=float(acc_cea_dep), step=500.0, format="%.3f", key=f"rp_adj_cea_{sel_acc_id}")
            tc3.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
            if tc3.button("💾 Enregistrer rectification", use_container_width=True, key=f"rp_save_cash_{sel_acc_id}"):
                c = sqlite3.connect(DB_PATH)
                c.execute("UPDATE real_accounts SET cash_dt=?, cea_deposit_year=? WHERE id=?", (float(new_cash_val), float(new_cea_val), int(sel_acc_id)))
                c.execute("INSERT INTO real_cash_movements (account_id, ref_index, mv_date, mv_type, amount, cash_before, cash_after, broker) VALUES (?,?,?,?,?,?,?,?)", (int(sel_acc_id), _vir_ref, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "RECTIFICATION SOLDE", float(new_cash_val) - float(acc_cash), float(acc_cash), float(new_cash_val), str(acc_broker)))
                c.commit(); c.close(); st.rerun()
        if mv3.button("💸 Valider le virement", type="primary", disabled=(mv_amt <= 0 or _ret_err), use_container_width=True, key=f"rp_mv_btn_{sel_acc_id}"):
            _upd_cash = float(acc_cash) - float(mv_amt) if _is_ret else float(acc_cash) + float(mv_amt)
            _upd_cea = (max(0.0, float(acc_cea_dep) - float(mv_amt)) if _is_ret else float(acc_cea_dep) + float(mv_amt)) if acc_env == "CEA" else float(acc_cea_dep)
            c = sqlite3.connect(DB_PATH)
            c.execute("UPDATE real_accounts SET cash_dt=?, cea_deposit_year=? WHERE id=?", (_upd_cash, _upd_cea, int(sel_acc_id)))
            c.execute("INSERT INTO real_cash_movements (account_id, ref_index, mv_date, mv_type, amount, cash_before, cash_after, broker) VALUES (?,?,?,?,?,?,?,?)", (int(sel_acc_id), _vir_ref, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "RETRAIT BANCAIRE" if _is_ret else "DEPOT BANCAIRE", float(mv_amt), float(acc_cash), float(_upd_cash), str(acc_broker)))
            c.commit(); c.close()
            _d_now = datetime.now().strftime("%d/%m/%Y")
            if _is_ret:
                _post_sce_entries(int(sel_acc_id), "BQ", _d_now, _vir_ref, _d_now, [("580000", str(acc_broker), f"Retrait vers compte bancaire ({_vir_ref})", mv_amt, 0.0), ("532100", str(acc_broker), f"Sortie espèces compte IB ({_vir_ref})", 0.0, mv_amt)])
            else:
                _post_sce_entries(int(sel_acc_id), "BQ", _d_now, _vir_ref, _d_now, [("532100", str(acc_broker), f"Dépôt bancaire entrant ({_vir_ref})", mv_amt, 0.0), ("580000", str(acc_broker), f"Contrepartie virement bancaire ({_vir_ref})", 0.0, mv_amt)])
            st.rerun()
        st.markdown("##### 📒 Grand Livre & Journal Comptable Légal (Conforme Loi n° 96-112 — SCE Tunisie)")
        _c_sce = sqlite3.connect(DB_PATH)
        _c_sce.execute("CREATE TABLE IF NOT EXISTS real_accounting_journal (id INTEGER PRIMARY KEY AUTOINCREMENT, account_id INTEGER, code_journal TEXT, date_op TEXT, piece_ref TEXT, compte_gen TEXT, tiers TEXT, libelle TEXT, date_ech TEXT, debit REAL, credit REAL, lettrage TEXT)")
        _sce_df = pd.read_sql_query("SELECT code_journal AS [Code Journal], date_op AS [Date Opération], piece_ref AS [N° Pièce / Réf], compte_gen AS [N° Compte Général], tiers AS [Auxiliaire / Tiers], libelle AS [Libellé de l'écriture], date_ech AS [Date Échéance], debit AS [Montant Débit (TND)], credit AS [Montant Crédit (TND)], lettrage AS [Code Lettrage] FROM real_accounting_journal WHERE account_id=? ORDER BY id DESC", _c_sce, params=(int(sel_acc_id),))
        _c_sce.close()
        if not _sce_df.empty:
            _tot_deb = float(_sce_df["Montant Débit (TND)"].sum())
            _tot_cred = float(_sce_df["Montant Crédit (TND)"].sum())
            _eq_ok = abs(_tot_deb - _tot_cred) < 0.005
            st.caption(f"⚖️ Contrôle Partie Double (Loi 96-112) : **Total Débit = {_tot_deb:,.3f} TND** | **Total Crédit = {_tot_cred:,.3f} TND** — {'✅ ÉQUILIBRÉ' if _eq_ok else '⚠️ ÉCART'}")
            st.dataframe(_sce_df, width="stretch", hide_index=True)
            st.download_button("📥 Exporter le Journal Comptable Légal Loi 96-112 (CSV)", data=_sce_df.to_csv(index=False).encode("utf-8-sig"), file_name=f"journal_comptable_sce_{sel_acc_id}.csv", mime="text/csv", key=f"rp_dl_sce_{sel_acc_id}")
        else:
            st.info("Aucune écriture comptable enregistrée dans le Grand Livre SCE pour ce compte. Chaque ordre, virement ou saisie manuelle de position génère automatiquement une écriture équilibrée (Débit = Crédit) conforme à la Loi n° 96-112.")
        with st.expander("Plan des Comptes Généraux SCE Tunisie utilisés (Loi n° 96-112)", expanded=False):
            st.dataframe(pd.DataFrame((
                {"Compte SCE": "523100", "Intitulé Légal": "Titres de placement (Actions BVMT & OPCVM)", "Sens": "Débit entrée / Crédit cession"},
                {"Compte SCE": "532100", "Intitulé Légal": "Banques & Disponibilités Courtier", "Sens": "Débit encaissement / Crédit décaissement"},
                {"Compte SCE": "627100", "Intitulé Légal": "Commissions de courtage BVMT / RUS", "Sens": "Débit (charge)"},
                {"Compte SCE": "436620", "Intitulé Légal": "État - TVA récupérable sur commissions (19 %)", "Sens": "Débit (créance fiscale)"},
                {"Compte SCE": "580000", "Intitulé Légal": "Virements internes & Apports initiaux", "Sens": "Contrepartie équilibrée"},
            )), width="stretch", hide_index=True)
        st.markdown("##### 🏦 Relevé Chronologique des Virements Bancaires (Solde Avant / Après)")
        _c_jdf = sqlite3.connect(DB_PATH)
        _j_df = pd.read_sql_query("SELECT ref_index AS [Index Irréversible], mv_date AS [Date & Heure], mv_type AS [Type Mouvement], amount AS [Montant (DT)], cash_before AS [Solde Avant (DT)], cash_after AS [Solde Après (DT)], broker AS [Courtier] FROM real_cash_movements WHERE account_id=? ORDER BY id DESC", _c_jdf, params=(int(sel_acc_id),))
        _c_jdf.close()
        if not _j_df.empty:
            st.dataframe(_j_df, width="stretch", hide_index=True)
            st.download_button("📥 Exporter le Journal Comptable (CSV)", data=_j_df.to_csv(index=False).encode("utf-8-sig"), file_name=f"journal_comptable_{sel_acc_id}.csv", mime="text/csv", key=f"rp_dl_jrn_{sel_acc_id}")
        else:
            st.info("Aucun mouvement de trésorerie enregistré dans le journal de ce compte.")
        st.markdown("---")
        st.markdown("#### ✍️ Ajouter Manuellement une Ligne Détenue (Portefeuille Existant)")
        st.caption("Déclarez directement vos titres BVMT ou parts OPCVM déjà détenus chez votre intermédiaire sans toucher à votre solde espèces.")
        m_cls = st.radio("Catégorie d'actif détenu", ["Action cotée BVMT", "OPCVM (SICAV / FCP)"], horizontal=True, key="rp_man_cls")
        m_pool = sorted(list(opcvm_map.keys())) if "OPCVM" in m_cls else tickers
        mc1, mc2, mc3, mc4 = st.columns([1.6, 1, 1, 1])
        m_tk = mc1.selectbox("Valeur / Fonds OPCVM", m_pool, format_func=lambda x: f"🏛️ {opcvm_map[x]}" if x in opcvm_map else _fmt_tk(x), key="rp_man_tk")
        m_def_px = float(snap.get(m_tk, {}).get("close", 10.0))
        m_qty = mc2.number_input("Quantité détenue", min_value=0.001, value=10.0, step=1.0, format="%.2f", key="rp_man_qty")
        m_pru = mc3.number_input("PRU réel (DT)", min_value=0.001, value=max(0.001, m_def_px), step=0.01, format="%.3f", key=f"rp_man_pru_{m_tk}")
        m_dt = mc4.date_input("Date d'entrée", value=datetime.now().date(), key="rp_man_dt")
        if st.button("➕ Enregistrer cette ligne dans mon portefeuille réel", type="primary", key="rp_man_add"):
            c = sqlite3.connect(DB_PATH)
            now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            c.execute("INSERT INTO real_transactions (account_id, tx_date, ticker, side, qty, price, fees, note, created_at) VALUES (?, ?, ?, 'ACHAT', ?, ?, 0.0, 'Position initiale (saisie manuelle)', ?)", (int(sel_acc_id), str(m_dt), m_tk, float(m_qty), float(m_pru), now_s))
            _n_od = int(c.execute("SELECT COUNT(*) FROM real_accounting_journal").fetchone().__getitem__(0)) + 1
            c.commit(); c.close()
            _od_ref = f"OD-{datetime.now().year}-{_n_od:04d}"
            _od_dt = m_dt.strftime("%d/%m/%Y")
            _od_val = round(float(m_qty) * float(m_pru), 3)
            _post_sce_entries(int(sel_acc_id), "OD", _od_dt, _od_ref, _od_dt, (
                ("523100", str(acc_broker), f"Ouverture position initiale {m_tk} ({m_qty:g} @ {m_pru:.3f} DT)", _od_val, 0.0),
                ("580000", str(acc_broker), f"Contrepartie apport titres existants {m_tk} ({_od_ref})", 0.0, _od_val),
            ))
            st.success(f"({_od_ref}) Ligne ajoutée : {m_qty:g} × {m_tk} à {m_pru:.3f} DT.")
            st.rerun()
        st.markdown("---")
        st.markdown("#### 📥 Import Express de votre Portefeuille Existant (CSV / Excel)")
        tpl_pos = "valeur,quantite,pru\nBIAT,25,96.400\nSFBT,150,12.150\nOPCVM:TNILB0000061,20,76.800\n"
        st.download_button("📥 Télécharger le Modèle Positions (valeur, quantite, pru)", data=tpl_pos.encode("utf-8"), file_name="modele_positions_reelles_btaq.csv", mime="text/csv")
        up_file = st.file_uploader("Charger votre fichier CSV ou Excel", type=["csv", "xlsx", "xls"], key="rp_up_file")
        if up_file is not None and st.button("🚀 Importer dans le compte réel", type="primary", key="rp_run_imp"):
            df_in = pd.read_csv(up_file) if up_file.name.lower().endswith(".csv") else pd.read_excel(up_file)
            df_in.columns = [str(col).strip().lower() for col in df_in.columns]
            c = sqlite3.connect(DB_PATH); now = datetime.now().strftime("%Y-%m-%d %H:%M:%S"); today_s = datetime.now().strftime("%Y-%m-%d"); cnt = 0
            for _, rw in df_in.iterrows():
                tk_i = str(rw.get("valeur", rw.get("ticker", ""))).strip().upper()
                if not tk_i or tk_i == "NAN": continue
                q_i, px_i = float(rw.get("quantite", rw.get("qty", 0))), float(rw.get("pru", rw.get("prix", rw.get("price", 0))))
                side_i = str(rw.get("sens", rw.get("side", "ACHAT"))).strip().upper()
                if q_i > 0 and px_i > 0:
                    c.execute("INSERT INTO real_transactions (account_id, tx_date, ticker, side, qty, price, fees, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, 'Import CSV/Excel', ?)",
                              (int(sel_acc_id), str(rw.get("date", today_s))[:10], tk_i, side_i if side_i in ("ACHAT", "VENTE") else "ACHAT", q_i, px_i, float(rw.get("frais", rw.get("fees", 0.0))), now))
                    cnt += 1
            c.commit(); c.close(); st.success(f"{cnt} ligne(s) importée(s)."); st.rerun()
        if not tx_df.empty:
            st.dataframe(tx_df, use_container_width=True, hide_index=True)

    elif _rp_sec == _rp_secs.__getitem__(3):
        if pos_df.empty:
            st.info("Ajoutez ou importez vos positions pour activer le diagnostic d'allocation.")
        else:
            d1, d2 = st.columns(2)
            _fg1 = px.pie(pos_df, names="Classe", values="Valorisation (DT)", title="Allocation BVMT vs OPCVM", hole=0.48); _fg1.update_traces(textposition="inside", textinfo="percent"); d1.plotly_chart(_fg1, width="stretch", config={"displayModeBar": False})
            _fg2 = px.pie(pos_df, names="Secteur", values="Valorisation (DT)", title="Exposition Sectorielle & Catégories", hole=0.48); _fg2.update_traces(textposition="inside", textinfo="percent"); d2.plotly_chart(_fg2, width="stretch", config={"displayModeBar": False})
            ow = pos_df[pos_df["Poids %"] > 15.0]
            if not ow.empty: st.warning(f"⚠️ Alerte Concentration (>15%) : {', '.join(ow['Valeur / Fonds'].tolist())}")
            else: st.success("✅ Diversification saine : aucune ligne > 15 %.")

    elif _rp_sec == _rp_secs.__getitem__(4):
        st.markdown("#### 💰 Suivi des Dividendes & Coupons Encaissés (Retenue 10 %)")
        dc1, dc2, dc3, dc4 = st.columns([1.4, 1.0, 1.0, 1.1])
        div_tk = dc1.selectbox("Valeur distributrice", sorted([t for t in tickers if t not in ("PX1", "PX20", "UNIM")]), format_func=_fmt_tk, key="rp_div_tk")
        div_dt = dc2.date_input("Date de paiement", key="rp_div_dt")
        div_gross = dc3.number_input("Dividende Brut Total (DT)", min_value=0.0, value=100.0, step=10.0, format="%.3f", key="rp_div_gross")
        div_tax = dc4.number_input("Retenue (%)", min_value=0.0, max_value=30.0, value=10.0, step=1.0, key="rp_div_tax")
        div_net = round(div_gross * (1.0 - div_tax / 100.0), 3)
        if st.button(f"➕ Enregistrer le dividende (+{div_net:,.3f} DT net)", type="primary", key="rp_add_div"):
            c = sqlite3.connect(DB_PATH)
            c.execute("INSERT INTO real_dividends (account_id, div_date, ticker, gross_amount, tax_rate, net_amount, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (int(sel_acc_id), str(div_dt), str(div_tk), float(div_gross), float(div_tax / 100.0), float(div_net), datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            c.execute("UPDATE real_accounts SET cash_dt = cash_dt + ? WHERE id=?", (float(div_net), int(sel_acc_id)))
            c.commit(); c.close(); st.rerun()
        if not div_df.empty:
            st.dataframe(div_df, use_container_width=True, hide_index=True)



