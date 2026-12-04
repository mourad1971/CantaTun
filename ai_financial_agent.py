import re
import sqlite3
import numpy as np
import pandas as pd
import streamlit as st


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
    return ctx


@st.cache_data(ttl=300, show_spinner=False)
def _load_ai_knowledge_base(db_path: str = "data/bvmt.db"):
    conn = sqlite3.connect(db_path)
    try:
        comp = pd.read_sql_query("SELECT ticker, name, COALESCE(sector, 'Autres') AS sector FROM companies", conn)
        prices = pd.read_sql_query("SELECT ticker, date, close, volume FROM prices ORDER BY date ASC", conn)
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
        vol_ann = float(rets.std() * np.sqrt(252) * 100.0) if len(rets) >= 2 else 0.0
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

def _run_budget_simulator_3_proposals(budget_tnd, capacity_profile, account_type, horizon_years, df_kb, macros):
    import sqlite3 as _sq
    bct = _safe_num(macros.get("bct_rate", macros.get("bct", 7.0)), 7.0)
    inf = _safe_num(macros.get("tn_infl", macros.get("inflation", 5.6)), 5.6)

    if "CEA" in account_type:
        law_block = (
            "#### \u2696\ufe0f Cadre L\u00e9gal & Fiscal Tunisien \u2014 Compte \u00c9pargne en Actions (CEA)\n"
            "- **Avantage fiscal (Loi de Finances / IRPP) :** D\u00e9duction des sommes d\u00e9pos\u00e9es de l'assiette imposable (dans la limite des plafonds l\u00e9gaux en vigueur, sous r\u00e9serve du minimum d'imp\u00f4t).\n"
            "- **R\u00e8gle d'affectation obligatoire :** Minimum **80 %** investis en actions cot\u00e9es \u00e0 la BVMT (ou parts de FCP CEA) et reliquat en BTA / liquidit\u00e9s.\n"
            "- **Contrainte de d\u00e9tention :** Blocage des fonds pendant **5 ans** \u00e0 compter du 1er janvier de l'ann\u00e9e suivant celle du d\u00e9p\u00f4t."
        )
    else:
        law_block = (
            "#### \u2696\ufe0f Cadre L\u00e9gal & Fiscal Tunisien \u2014 Compte Titres Ordinaire (CTO)\n"
            "- **Libert\u00e9 totale & Liquidit\u00e9 :** Aucun blocage de dur\u00e9e ni contrainte minimale d'investissement en actions (0 % \u00e0 100 % libre).\n"
            "- **Fiscalit\u00e9 des dividendes :** Retenue \u00e0 la source lib\u00e9ratoire de **10 %** sur les dividendes distribu\u00e9s par les soci\u00e9t\u00e9s cot\u00e9es tunisiennes.\n"
            "- **Plus-values de cession :** Exon\u00e9ration sous conditions de d\u00e9tention ou imposition au taux sp\u00e9cifique applicable."
        )

    df_s = df_kb.copy()
    for col in ["close", "perf_3m", "volatility"]:
        if col in df_s.columns:
            df_s[col] = df_s[col].apply(lambda x: _safe_num(x, 0.0))
    df_s = df_s[(df_s["close"] > 0) & (df_s["avg_cap"] >= 5000) & (df_s["volatility"] > 0.1) & (~df_s["ticker"].isin(["PX1", "TUNINDEX", "TUNINDEX20"]))]
    top_low_vol = df_s.sort_values(by=["volatility", "perf_3m"], ascending=[True, False]).head(5).to_dict("records")
    top_perf = df_s.sort_values(by=["perf_3m"], ascending=False).head(5).to_dict("records")

    opcvm_list = []
    try:
        _c = _sq.connect("data/bvmt.db")
        _rows = _c.execute("SELECT name, manager, perf_1y FROM opcvm WHERE date = (SELECT MAX(date) FROM opcvm) ORDER BY perf_1y DESC").fetchall()
        _c.close()
        _cea = [r for r in _rows if "cea" in str(r[0]).lower()]
        opcvm_list = (_cea[:3] if _cea else _rows[:3]) if "CEA" in account_type else _rows[:3]
    except Exception:
        pass

    w_core, w_fcp, w_dyn = (0.50, 0.35, 0.15) if "Prudent" in capacity_profile else ((0.25, 0.25, 0.50) if "Dynamique" in capacity_profile else (0.40, 0.35, 0.25))

    p1_lines = "\n".join([f"  - **{r['ticker']}** ({r['name']}) : **{(budget_tnd / max(1, len(top_low_vol))):,.2f} TND** ({100/max(1,len(top_low_vol)):.0f}%) | Cours `{r['close']:.3f} TND` | Volatilit\u00e9 `{r['volatility']:.1f}%`" for r in top_low_vol])
    fcp_lines = "\n".join([f"  - **{r[0]}** (*{r[1]}*) : **{(budget_tnd * w_fcp / max(1, len(opcvm_list))):,.2f} TND** | Perf. 1 an : **{_safe_num(r[2]):+.3f} %**" for r in opcvm_list]) if opcvm_list else "  - Allocation FCP / OPCVM selon disponibilit\u00e9"
    act_hyb_lines = "\n".join([f"  - **{r['ticker']}** ({r['name']}) : **{(budget_tnd * (1 - w_fcp) / max(1, len(top_low_vol[:3]))):,.2f} TND** | Cours `{r['close']:.3f} TND`" for r in top_low_vol[:3]])
    p3_txt = (
        f"  - **Socle D\u00e9fensif ({w_core*100:.0f}%) :** {', '.join([r['ticker'] for r in top_low_vol[:2]])} (**{budget_tnd * w_core:,.2f} TND**)\n"
        f"  - **Poche OPCVM ({w_fcp*100:.0f}%) :** {opcvm_list[0][0] if opcvm_list else 'FCP CEA'} (**{budget_tnd * w_fcp:,.2f} TND**)\n"
        f"  - **Moteur Croissance ({w_dyn*100:.0f}%) :** {', '.join([r['ticker'] for r in top_perf[:2]])} (**{budget_tnd * w_dyn:,.2f} TND**)"
    )

    return (
        f"### \U0001f9ee Simulation IA \u03b2TAQ.AI \u2014 3 Propositions ({budget_tnd:,.2f} TND | {account_type})\n"
        f"**Param\u00e8tres :** Budget **{budget_tnd:,.2f} TND** | Profil **{capacity_profile}** | Horizon **{horizon_years} ans** | BCT `{bct:.2f}%` | Inflation `{inf:.2f}%`\n\n"
        f"{law_block}\n\n---\n"
        f"#### \U0001f947 Proposition 1 : Portefeuille Direct Actions BVMT (Faible Volatilit\u00e9)\n{p1_lines}\n\n"
        f"#### \U0001f948 Proposition 2 : Strat\u00e9gie Hybride (Actions BVMT + OPCVM / FCP)\n{act_hyb_lines}\n{fcp_lines}\n\n"
        f"#### \U0001f949 Proposition 3 : Allocation C\u0153ur / Satellite ({capacity_profile})\n{p3_txt}\n\n"
        f"*\u26a0\ufe0f Frais d'interm\u00e9diation BVMT estim\u00e9s : ~0,60 % par ordre. Simulation quantitative \u00e0 titre informatif.*"
    )

def _generate_ai_answer(prompt: str, df_kb: pd.DataFrame, macros: dict) -> str:
    if df_kb.empty:
        return "La base de données de marché est actuellement vide. Veuillez lancer une synchronisation."

    q = prompt.strip()
    q_up = q.upper()
    q_low = q.lower()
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
                    f"- **Levier Fiscal CEA :** L'investissement via un **Compte \u00c9pargne en Actions (CEA)** permet de d\u00e9duire les sommes investies de l'assiette imposable (IRPP) sous r\u00e9serve du blocage r\u00e9glementaire de 5 ans, amplifiant significativement le rendement net apr\u00e8s imp\u00f4t."
                )
        except Exception:
            pass


    # Detecter les tickers mentionnes dans la question
    all_tickers = df_kb["ticker"].tolist()
    found_tickers = []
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
        brut = qte * px; frais_a = brut * 0.006; total_a = brut + frais_a; pru_net = total_a / qte; cible_7 = (pru_net * 1.07) / 0.994
        return f"### 🧮 Simulation d'Ordre Net — **{tk}**\n- **Brut ({qte} × {px:.3f} DT) :** `{brut:,.2f} TND`\n- **Frais (0,60 %) :** `{frais_a:,.3f} TND`\n- **Coût Total & PRU Net :** **`{total_a:,.2f} TND`** (`{pru_net:.3f} TND`/action)\n- **Cible Vente (+7 % Net) :** **`{cible_7:.3f} TND`**"

    # Cas 1 : Comparaison de deux valeurs
    if len(found_tickers) >= 2:
        t1, t2 = found_tickers[0], found_tickers[1]
        r1 = df_kb[df_kb["ticker"] == t1].iloc[0]
        r2 = df_kb[df_kb["ticker"] == t2].iloc[0]
        return (
            f"### ⚖️ Comparatif Analytique : **{t1}** vs **{t2}**\n\n"
            f"| Indicateur | **{t1}** ({r1['name']}) | **{t2}** ({r2['name']}) |\n"
            f"| :--- | :---: | :---: |\n"
            f"| **Secteur** | {r1['sector']} | {r2['sector']} |\n"
            f"| **Dernier Cours** | `{r1['close']:.3f} TND` | `{r2['close']:.3f} TND` |\n"
            f"| **Variation Séance** | `{r1['var_1d']:+.2f} %` | `{r2['var_1d']:+.2f} %` |\n"
            f"| **Performance 1 Mois** | `{r1['perf_1m']:+.2f} %` | `{r2['perf_1m']:+.2f} %` |\n"
            f"| **Performance 3 Mois** | `{r1['perf_3m']:+.2f} %` | `{r2['perf_3m']:+.2f} %` |\n"
            f"| **Volatilité Annualisée** | `{r1['volatility']:.1f} %` | `{r2['volatility']:.1f} %` |\n"
            f"| **Liquidité Moy. (TND/j)** | `{r1['avg_cap']:,.0f}` | `{r2['avg_cap']:,.0f}` |\n\n"
            f"**Synthèse IA :** Sur les 3 derniers mois, **{t1 if r1['perf_3m'] >= r2['perf_3m'] else t2}** affiche le meilleur momentum (`{max(r1['perf_3m'], r2['perf_3m']):+.2f}%`), tandis que **{t1 if r1['volatility'] <= r2['volatility'] else t2}** présente le profil le moins volatil (`{min(r1['volatility'], r2['volatility']):.1f}%`)."
        )

    # Cas 2 : Diagnostic approfondi d'une valeur
    if len(found_tickers) == 1:
        tk = found_tickers[0]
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
            f"- **Profil de Risque :** **{profil_risque}** (Volatilité annualisée : `{r['volatility']:.1f}%` | Liquidité moyenne : `{r['avg_cap']:,.0f} TND/jour`)\n"
            f"- **Contexte Macro 2026 :** Avec un taux directeur BCT à **{bct_val}** et une inflation à **{inf_val}**, privilégiez une entrée fractionnée en intégrant les frais d'intermédiation (`0,6 %`) et le plafond réglementaire UCITS (`10 %` max par ligne)."
        )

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
    if any(k in q_low for k in ["stable", "défensif", "defensif", "faible risque", "prudent"]):
        sub = stocks_only[stocks_only["volatility"] > 0].sort_values("volatility", ascending=True).head(5)
        tit_list = "🛡️ Top 5 des valeurs les moins volatiles (Profil Prudent)"
    else:
        sub = stocks_only.sort_values("perf_3m", ascending=False).head(5)
        tit_list = "🚀 Top 5 des valeurs les plus performantes sur 3 mois"

    rows_md = "\n".join([f"- **{r['ticker']}** ({r['name']}) - Cours : `{_safe_num(r.get('close')):.3f} TND` | 3M : `{_safe_num(r.get('perf_3m')):+.2f}%` | Volatilit? : `{_safe_num(r.get('volatility')):.1f}%`" for _, r in sub.iterrows()])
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

    st.markdown("""<style>
    html body [data-testid="stAppViewContainer"] div[data-testid="stDownloadButton"] button, html body [data-testid="stAppViewContainer"] div[data-testid="stDownloadButton"] [data-testid="stBaseButton-primary"], html body [data-testid="stAppViewContainer"] div[data-testid="stDownloadButton"] button * {
        background-color: #0B192C !important; color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important;
        border: 1.5px solid #D4AF37 !important; border-radius: 8px !important; font-weight: 700 !important;
    }
    </style>""", unsafe_allow_html=True)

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
        avail_tickers = sorted(df_kb["ticker"].dropna().unique().tolist()) if (not df_kb.empty and "ticker" in df_kb.columns) else ["BIAT", "SFBT", "DELICE"]
        reb_plan = st.session_state.get("ia_rebalance_plan")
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
        live_bpct = float(u_r[2]) if u_r and u_r[2] is not None else 0.60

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
                        sharpe_map[tk_g] = float(((rets.mean() * 252) - (tmm_val / 100.0)) / (rets.std() * (252 ** 0.5)))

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

    st.markdown("""<style>
    html body [data-testid="stAppViewContainer"] div[data-testid="stDownloadButton"] button, html body [data-testid="stAppViewContainer"] div[data-testid="stDownloadButton"] [data-testid="stBaseButton-primary"], html body [data-testid="stAppViewContainer"] div[data-testid="stDownloadButton"] button * {
        background-color: #0B192C !important; color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important;
        border: 1.5px solid #D4AF37 !important; border-radius: 8px !important; font-weight: 700 !important;
    }
    </style>""", unsafe_allow_html=True)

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
        avail_tickers = sorted(df_kb["ticker"].dropna().unique().tolist()) if (not df_kb.empty and "ticker" in df_kb.columns) else ["BIAT", "SFBT", "DELICE"]
        reb_plan = st.session_state.get("ia_rebalance_plan")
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
        live_bpct = float(u_r[2]) if u_r and u_r[2] is not None else 0.60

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
                        sharpe_map[tk_g] = float(((rets.mean() * 252) - (tmm_val / 100.0)) / (rets.std() * (252 ** 0.5)))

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
    import re, unicodedata
    from fpdf import FPDF

    class AuditBrandPDF(FPDF):
        def header(self):
            self.set_fill_color(11, 25, 44)
            self.rect(0, 0, 210, 30, "F")
            self.set_fill_color(212, 175, 55)
            self.rect(0, 30, 210, 1.5, "F")
            self.set_xy(10, 6)
            self.set_text_color(212, 175, 55)
            self.set_font("Symbol", "", 18)
            self.cell(4.5, 10, "b", new_x="RIGHT", new_y="TOP")
            self.set_font("Helvetica", "B", 16)
            self.cell(15, 10, "TAQ", new_x="RIGHT", new_y="TOP")
            self.set_text_color(16, 185, 129)
            self.cell(12, 10, ".AI", new_x="RIGHT", new_y="TOP")
            self.set_text_color(255, 255, 255)
            self.set_font("Helvetica", "B", 11)
            self.cell(0, 10, " | AUDIT QUANTITATIF & REEQUILIBRAGE DE PORTEFEUILLE", new_x="LMARGIN", new_y="NEXT")
            self.set_x(10)
            self.set_font("Helvetica", "", 8.5)
            self.set_text_color(203, 213, 225)
            self.cell(0, 6, f"Bourse, Technologie & Analyse Quantitative | www.btaq.tn | Edition : {pd.Timestamp.now().strftime('%d/%m/%Y %H:%M')}", new_x="LMARGIN", new_y="NEXT")
            self.ln(8)

        def footer(self):
            self.set_y(-16)
            self.set_draw_color(212, 175, 55)
            self.line(10, self.get_y(), 200, self.get_y())
            self.set_font("Helvetica", "I", 8)
            self.set_text_color(100, 116, 139)
            self.cell(165, 8, "2026 bTAQ.AI - 01 Rue 13 Aout 1956, Carthage Byrsa, 2025 Tunis | www.btaq.tn | contact@btaq.tn", align="L")
            self.cell(0, 8, f"Page {self.page_no()}/{{nb}}", align="R")

    pdf = AuditBrandPDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_text_color(15, 23, 42)
    for raw in markdown_text.splitlines():
        clean = re.sub(r"[#*`]", "", raw).strip()
        clean = unicodedata.normalize("NFKD", clean).encode("ascii", "ignore").decode("ascii")
        if not clean:
            pdf.ln(3)
        elif clean.startswith("Audit Quantitatif") or clean.startswith("Plan d'Arbitrage") or clean.startswith("Detail de vos"):
            pdf.set_font("Helvetica", "B", 11)
            pdf.set_text_color(11, 25, 44)
            pdf.set_x(10); pdf.multi_cell(190, 6.5, clean, new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", "", 9.5)
            pdf.set_text_color(30, 41, 59)
        else:
            pdf.set_font("Helvetica", "", 9.5)
            pdf.set_x(10); pdf.multi_cell(190, 5.5, clean, new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())
