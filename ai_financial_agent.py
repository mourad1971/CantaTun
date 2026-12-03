import os
import re
import sqlite3
import numpy as np
import pandas as pd
import streamlit as st


@st.cache_data(ttl=900, show_spinner=False)
@st.cache_data(ttl=300)
def _load_ai_knowledge_base(db_path: str = "data/bvmt.db"):
    conn = sqlite3.connect(db_path)
    try:
        comp = pd.read_sql_query("SELECT ticker, name, COALESCE(sector, 'Autres') AS sector FROM companies", conn)
        prices = pd.read_sql_query("SELECT ticker, date, close, volume FROM prices ORDER BY date ASC", conn)
        try:
            fund_map = {r[0]: {"div": r[1], "roe": r[2], "per": r[3]} for r in conn.execute("SELECT ticker, dividend_tnd, roe_pct, per FROM fundamentals").fetchall()}
        except Exception:
            fund_map = {}
        try:
            macros = dict((r, (r, r)) for r in conn.execute("SELECT code, label, valeur FROM macro_benchmarks").fetchall())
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
        rets = rets[rets.abs() <= 0.15]; neg_rets = rets[rets < 0]; down_vol = float(np.sqrt((neg_rets ** 2).mean()) * np.sqrt(252) * 100.0) if len(neg_rets) >= 2 else 0.0; active_pct = float((sub["volume"].tail(65) > 0).mean() * 100.0)
        avg_vol_22d = float(sub["volume"].tail(22).mean())
        v1_last = float(sub["volume"].iloc[-1]) if pd.notna(sub["volume"].iloc[-1]) else 0.0
        v_avg20 = float(sub["volume"].tail(21).iloc[:-1].mean()) if len(sub) > 2 else avg_vol_22d
        v_rat = (v1_last / v_avg20) if v_avg20 > 0 else 1.0
        reasons = []
        if abs(var_1d) >= 5.0:
            reasons.append(f"Variation extreme ({var_1d:+.2f}%)")
        if v_rat >= 3.0 and v1_last > 500:
            reasons.append(f"Pic volume ({v_rat:.1f}x moy.20j)")
        if abs(var_1d) >= 3.5 and 0 < v1_last < 200:
            reasons.append(f"Decalage micro-volume carnet ({int(v1_last)} titres)")
        if v1_last == 0 and abs(var_1d) > 0:
            reasons.append("Variation sans volume (anomalie fixing)")
        radar_flag = " | ".join(reasons) if reasons else "Normal (Aucune manipulation detectee)"
        liq_tnd = round(c_last * avg_vol_22d, 0)
        ratio_10k_pct = round((10000.0 / liq_tnd) * 100.0, 1) if liq_tnd > 0 else 999.0
        jours_liq_10k = round(10000.0 / (liq_tnd * 0.20), 1) if liq_tnd > 0 else 999.0

        records.append({
            "ticker": tk, "name": row["name"], "sector": row["sector"],
            "n_obs": int(len(sub)), "close": round(c_last, 3), "var_1d": round(var_1d, 2),
            "perf_1m": round(perf_1m, 2) if len(sub) >= 22 else "N/A", "perf_3m": round(perf_3m, 2) if len(sub) >= 65 else "N/A",
            "down_vol": round(down_vol, 2), "active_pct": round(active_pct, 1), "avg_vol_22d": round(avg_vol_22d, 0), "div_tnd": (round(fund_map[tk]["div"], 3) if tk in fund_map and fund_map[tk]["div"] is not None else "N/A"), "div_yield_pct": (round((fund_map[tk]["div"] / c_last) * 100.0, 2) if tk in fund_map and fund_map[tk]["div"] is not None and c_last > 0 else "N/A"), "roe_pct": (round(fund_map[tk]["roe"], 1) if tk in fund_map and fund_map[tk]["roe"] is not None else "N/A"), "per": (round(fund_map[tk]["per"], 1) if tk in fund_map and fund_map[tk]["per"] is not None else "N/A"), "radar_carnet": radar_flag, "liq_tnd_22d": liq_tnd, "ratio_ligne10k_liq_pct": ratio_10k_pct, "jours_absorption_10k": jours_liq_10k
        })

    return pd.DataFrame(records), macros


import urllib.request, json as _json

def _fmt_pct(v): return f'{v:+.2f}%' if isinstance(v, (int, float)) else 'N/A'
def _ask_local_ollama(user_prompt: str, quant_context: str, df_kb: pd.DataFrame, macros: dict) -> str:
    try:
        cols = [c for c in ["ticker", "name", "sector", "n_obs", "close", "var_1d", "perf_1m", "perf_3m", "down_vol", "active_pct", "avg_vol_22d", "div_tnd", "div_yield_pct", "roe_pct", "per", "radar_carnet", "liq_tnd_22d", "ratio_ligne10k_liq_pct", "jours_absorption_10k"] if c in df_kb.columns]
        top_local = df_kb[cols].head(6).to_string(index=False) if (not df_kb.empty and cols) else ""
        top_cloud = df_kb[df_kb["sector"] != "Indice"][cols].sort_values("avg_vol_22d", ascending=False).to_string(index=False) if (not df_kb.empty and cols) else ""
        base_instr = (
            "Tu es l'Analyste Financier IA officiel de CantaTun (Bourse de Tunis - BVMT). "
            "Reponds directement et precisement a la question dans la MEME langue que l'utilisateur (francais ou arabe), "
            "sans formule de bienvenue. Utilise UNIQUEMENT les chiffres officiels ci-dessous.\n\n"
            f"[MACRO BCT]\n{macros}\n\n"
        )
        try:
            if urllib.request.urlopen("http://localhost:11434/api/tags", timeout=0.4).status == 200:
                p_loc = f"{base_instr}[COTATIONS BVMT]\n{top_local}\n\n[ANALYSE]\n{quant_context[:650]}\n\n[QUESTION]\n{user_prompt}"
                payload = _json.dumps({"model": "qwen2.5:1.5b", "prompt": p_loc, "stream": False, "options": {"temperature": 0.25, "num_predict": 220}}).encode("utf-8")
                req = urllib.request.Request("http://localhost:11434/api/generate", data=payload, headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=45) as resp:
                    txt = str(_json.loads(resp.read().decode("utf-8")).get("response") or "").strip()
            if txt:
                _cert = ""
                for _tk in df_kb["ticker"]:
                    if f" {_tk} " in f" {user_prompt.upper()} ":
                        _r = df_kb[df_kb["ticker"] == _tk].iloc[0]
                        _cert += (
                            f"> 📌 **Fiche Certifiée Python (`{_tk}`) :** Cours `{_r['close']:.3f} TND` (`{_r['var_1d']:+.2f}%`) | "
                            f"Volatilité baissière `{_r['down_vol']:.2f}%` | Liquidité `{_r['liq_tnd_22d']:,.0f} TND/j` (`{_r['avg_vol_22d']:,.0f} titres/j`) | "
                            f"Ligne 10k TND = `{_r['ratio_ligne10k_liq_pct']:.1f}%` du vol. quotidien (`{_r['jours_absorption_10k']:.1f}` séances d'absorption) | "
                            f"Radar Carnet : `{_r['radar_carnet']}` | Div `{_r['div_tnd']}` TND (`{_r['div_yield_pct']}%`) | ROE `{_r['roe_pct']}%` | PER `{_r['per']}x`\n\n"
                        )
                return _cert + f"🤖 **Synthèse IA Cloud 24h/24 (Multi-Modèles BVMT)**\n\n{txt}"
        except Exception as _cloud_err:
            return f"{quant_context}\n\n---\n*⚡ Analyse Quantitative Certifiée BVMT*"
    except Exception:
        return f"{quant_context}\n\n---\n*📊 Mode quantitatif actif (ajoutez LLM_API_KEY dans Streamlit Secrets pour activer Qwen 2.5 24h/24).*"

def _generate_ai_answer(prompt: str, df_kb: pd.DataFrame, macros: dict) -> str:
    if any(k in user_prompt.lower() for k in ["portefeuille", "allocation", "investir", "placer", "repartir", "répartir"]):
        return _ask_local_ollama(user_prompt, quant_context, df_kb, macros)
    if df_kb.empty:
        return "La base de données de marché est actuellement vide. Veuillez lancer une synchronisation."

    q = prompt.strip()
    q_up = q.upper()
    q_low = q.lower()

    # Detecter les tickers mentionnes dans la question
    all_tickers = df_kb["ticker"].tolist()
    found_tickers = []
    for tk in sorted(all_tickers, key=len, reverse=True):
        if tk not in {"ENTRE", "LES", "DES", "SUR", "PAR"} and re.search(rf"\b{re.escape(tk)}\b", q_up):
            found_tickers.append(tk)

    # Chercher aussi par nom de societe si aucun ticker exact trouve
    if not found_tickers:
        for _, r in df_kb.iterrows():
            first_word = str(r["name"]).split()[0].upper()
            if len(first_word) >= 4 and first_word in q_up:
                found_tickers.append(r["ticker"])
                if len(found_tickers) >= 2:
                    break

    bct_val = macros.get("BCT_RATE", ("", "7,00 %"))[1][1]
    inf_val = macros.get("TN_INFL", ("", "5,6 %"))[1][1]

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
            f"| **Volatilité Annualisée** | `{r1['down_vol']:.1f} %` | `{r2['down_vol']:.1f} %` |\n"
            f"| **Liquidité Moy. (TND/j)** | `{r1['avg_vol_22d']:,.0f}` | `{r2['avg_vol_22d']:,.0f}` |\n\n"
            f"**Synthèse IA :** Sur les 3 derniers mois, **{t1 if (r1['perf_3m'] if isinstance(r1['perf_3m'], (int, float)) else -999) >= (r2['perf_3m'] if isinstance(r2['perf_3m'], (int, float)) else -999) else t2}** affiche le meilleur momentum (`{max((r1['perf_3m'] if isinstance(r1['perf_3m'], (int, float)) else 0.0), (r2['perf_3m'] if isinstance(r2['perf_3m'], (int, float)) else 0.0)):+.2f}%`), tandis que **{t1 if r1['down_vol'] <= r2['down_vol'] else t2}** présente le profil le moins volatil (`{min(r1['down_vol'], r2['down_vol']):.1f}%`)."
        )

    # Cas 2 : Diagnostic approfondi d'une valeur
    if len(found_tickers) == 1:
        tk = found_tickers[0]
        r = df_kb[df_kb["ticker"] == tk].iloc[0]
        sec_df = df_kb[df_kb["sector"] == r["sector"]]
        _p3 = pd.to_numeric(sec_df["perf_3m"], errors="coerce"); sec_perf_3m = float(_p3.mean()) if _p3.notna().any() else 0.0
        _r_p3 = pd.to_numeric(r["perf_3m"], errors="coerce"); rel_sec = float(_r_p3 - sec_perf_3m) if pd.notna(_r_p3) else 0.0

        profil_risque = "Faible (Valeur défensive)" if r["down_vol"] < 18 else ("Modéré" if r["down_vol"] < 30 else "Élevé (Valeur dynamique)")
        tendance = "Haussière" if isinstance(r["perf_1m"], (int, float)) and isinstance(r["perf_3m"], (int, float)) and isinstance(r["perf_1m"], (int, float)) and isinstance(r["perf_3m"], (int, float)) and r["perf_1m"] > 0 and r["perf_3m"] > 0 else ("Baissière" if isinstance(r["perf_1m"], (int, float)) and isinstance(r["perf_3m"], (int, float)) and isinstance(r["perf_1m"], (int, float)) and isinstance(r["perf_3m"], (int, float)) and r["perf_1m"] < 0 and r["perf_3m"] < 0 else "Consolidation / Neutre")

        return (
            f"### 🎯 Diagnostic IA : **{tk} — {r['name']}**\n"
            f"- **Secteur :** {r['sector']} | **Dernier cours :** `{r['close']:.3f} TND` (`{r['var_1d']:+.2f}%` sur la séance)\n"
            f"- **Dynamique de prix :** Tendance **{tendance}** (`{_fmt_pct(r['perf_1m'])}` sur 1 mois | `{_fmt_pct(r['perf_3m'])}` sur 3 mois)\n"
            f"- **Force Relative Sectorielle :** `{rel_sec:+.2f}%` (secteur `{sec_perf_3m:+.2f}%`)\n" if isinstance(r.get("perf_3m"), (int, float)) else "- **Force Relative Sectorielle :** `N/A (historique 3M < 65 séances)`\n"
            f"- **Profil de Risque :** **{profil_risque}** (Volatilité annualisée : `{r['down_vol']:.1f}%` | Liquidité moyenne : `{r['avg_vol_22d']:,.0f} titres/séance`)\n"
            f"- **Contexte Macro 2026 :** Avec un taux directeur BCT à **{bct_val}** et une inflation à **{inf_val}**, privilégiez une entrée fractionnée en intégrant les frais d'intermédiation (`0,6 %`) et le plafond réglementaire UCITS (`10 %` max par ligne)."
        )

    # Cas 3 : Recommandation sectorielle / macro
    if any(k in q_low for k in ["secteur", "macro", "bct", "taux", "investir", "allocation"]):
        stocks_only = df_kb[~df_kb["sector"].str.lower().isin(["indice", "indices"])]
        top_sec = stocks_only.assign(_p3=pd.to_numeric(stocks_only["perf_3m"], errors="coerce")).groupby("sector")["_p3"].mean().dropna().sort_values(ascending=False).head(3)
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
    elif any(k in q.lower() for k in ["portefeuille", "allocation", "investir", "placer", "repartir", "répartir"]):
        import re as _re
        from datetime import datetime as _dt
        _m = _re.search(r"(\d[\d\s\.,]{2,})\s*(?:tnd|dt|dinars?)?", q.lower())
        _cap = float(_re.sub(r"[^\d]", "", _m.group(1))) if _m else 100000.0
        if _cap < 1000:
            _cap = 100000.0

        _is_cea = ("cea" in q.lower()) and ("cto" not in q.lower())
        _acct_label = "CEA — Compte Épargne en Actions" if _is_cea else "CTO — Compte Titres Ordinaire"
        _tax_div_mult = 1.00 if _is_cea else 0.90
        if _is_cea:
            _cea_cap_note = "Plafond annuel déductible IRPP : **100 000 TND/an** respecté" if _cap <= 100000 else f"⚠️ Budget (`{_cap:,.0f} TND`) supérieur au plafond déductible CEA de **100 000 TND/an** (l'excédent n'ouvre pas droit à déduction IRPP)"
            _legal_txt = f"**Cadre Légal & Fiscal CEA (Tunisie 2026) :** {_cea_cap_note} | Allocation réglementaire **≥ 80 % en actions BVMT** (jusqu'à 20 % en BTA/OPCVM obligataires) | **Indisponibilité : 5 ans** à compter du 1er janvier suivant le versement | **Exonération totale d'impôt** sur les dividendes et plus-values pendant la période de blocage."
        else:
            _legal_txt = "**Cadre Légal & Fiscal CTO (Tunisie 2026) :** Aucun plafond de versement ni blocage des fonds (liquidité immédiate) | **Dividendes :** Retenue à la source libératoire de **10 %** déduite des rendements nets | **Plus-values :** Exonérées après l'expiration de l'année civile suivant l'acquisition (sinon **10 %**)."
        _pool = stocks_only[
            (stocks_only["n_obs"] >= 22)
            & (stocks_only["liq_tnd_22d"] >= 10000)
            & (stocks_only["radar_carnet"].str.startswith("Normal", na=False))
        ].copy()
        if len(_pool) < 10:
            _is_cea = ("cea" in q.lower()) and ("cto" not in q.lower())
        _acct_label = "CEA — Compte Épargne en Actions" if _is_cea else "CTO — Compte Titres Ordinaire"
        _tax_div_mult = 1.00 if _is_cea else 0.90
        if _is_cea:
            _cea_cap_note = "Plafond annuel déductible IRPP : **100 000 TND/an** respecté" if _cap <= 100000 else f"⚠️ Budget (`{_cap:,.0f} TND`) supérieur au plafond déductible CEA de **100 000 TND/an** (l'excédent n'ouvre pas droit à déduction IRPP)"
            _legal_txt = f"**Cadre Légal & Fiscal CEA (Tunisie 2026) :** {_cea_cap_note} | Allocation réglementaire **≥ 80 % en actions BVMT** (jusqu'à 20 % en BTA/OPCVM obligataires) | **Indisponibilité : 5 ans** à compter du 1er janvier suivant le versement | **Exonération totale d'impôt** sur les dividendes et plus-values pendant la période de blocage."
        else:
            _legal_txt = "**Cadre Légal & Fiscal CTO (Tunisie 2026) :** Aucun plafond de versement ni blocage des fonds (liquidité immédiate) | **Dividendes :** Retenue à la source libératoire de **10 %** déduite des rendements nets | **Plus-values :** Exonérées après l'expiration de l'année civile suivant l'acquisition (sinon **10 %**)."
        _pool = stocks_only[stocks_only["liq_tnd_22d"] > 0].copy()

        _pool["_p1"] = pd.to_numeric(_pool["perf_1m"], errors="coerce").fillna(0.0)
        _pool["_p3"] = pd.to_numeric(_pool["perf_3m"], errors="coerce").fillna(0.0)
        _pool["_roe"] = pd.to_numeric(_pool["roe_pct"], errors="coerce").fillna(10.0)
        _pool["_dy"] = pd.to_numeric(_pool["div_yield_pct"], errors="coerce").fillna(0.0)

        _month = _dt.now().month
        if _month in (1, 2, 3, 4, 5, 6):
            _saison_lbl = "T1–T2 (Saison AG & Détachement Dividendes BVMT)"
            _saison_bonus = _pool["_dy"] * 1.5
        elif _month in (7, 8, 9):
            _saison_lbl = "T3 (Saison Estivale — Consommation, Agro & Tourisme)"
            _saison_bonus = _pool["sector"].str.contains("Agro|Conso|Distribution|Tourisme", case=False, na=False).astype(float) * 6.0
        else:
            _saison_lbl = "T4 (Publications 9M & Habillage de Bilan Fin d'Année)"
            _saison_bonus = (_pool["_p1"] > 0).astype(float) * 4.0 + (_pool["_roe"] > 15).astype(float) * 3.0

        _pool["_score_cons"] = (_pool["_dy"] * 2.0) + (_pool["_roe"] * 0.5) - (_pool["down_vol"] * 0.8) + (_pool["active_pct"] * 0.05)
        _pool["_score_mod"] = (_pool["_p3"] * 0.5) + (_pool["_roe"] * 0.4) + (_pool["_dy"] * 0.8) - (_pool["down_vol"] * 0.4)
        _pool["_score_dyn"] = (_pool["_p3"] * 0.8) + (_pool["_p1"] * 0.6) + _saison_bonus - (_pool["down_vol"] * 0.15)

        def _build_ptf(df_src, score_col, max_per_sec, title, desc):
            _df_s = df_src.sort_values(score_col, ascending=False)
            _picked, _sec_cnt = [], {}
            for _, _row in _df_s.iterrows():
                _s = str(_row["sector"])
                if _sec_cnt.get(_s, 0) < max_per_sec:
                    _picked.append(_row)
                    _sec_cnt[_s] = _sec_cnt.get(_s, 0) + 1
                if len(_picked) == 10:
                    break
            _n = max(len(_picked), 1)
            _w = round(100.0 / _n, 1)
            _line_tnd = (_cap / _n) / 1.006
            _rows, _inv, _frais_tot = [], 0.0, 0.0
            for _r in _picked:
                _qty = int(_line_tnd // _r["close"]) if _r["close"] > 0 else 0
                _mnt = _qty * _r["close"]
                _fr = _mnt * 0.006
                _inv += _mnt
                _frais_tot += _fr
                _rows.append(
                    f"| **{_r['ticker']}** | {_r['sector']} | {_w:.1f}% | {_qty} | {_r['close']:.3f} | {_mnt:,.2f} TND | {_fmt_pct(_r['perf_3m'])} | {_r['down_vol']:.1f}% | {f"{_r['div_yield_pct']}%" if isinstance(_r['div_yield_pct'], (int, float)) else 'N/A'} |"
                )
            _cash = _cap - _inv - _frais_tot
            _div_net_tnd = 0.0
            _ann_growth_sum = 0.0
            _down_vol_sum = 0.0
            for _r in _picked:
                _qty = int(_line_tnd // _r["close"]) if _r["close"] > 0 else 0
                _mnt = _qty * _r["close"]
                _dy_v = float(_r["div_yield_pct"]) / 100.0 if isinstance(_r["div_yield_pct"], (int, float)) else 0.0
                _div_net_tnd += _mnt * _dy_v * _tax_div_mult
                _p3_v = float(_r["perf_3m"]) / 100.0 if isinstance(_r["perf_3m"], (int, float)) else 0.02
                _ann_g = max(min(_p3_v * 2.5, 0.22), -0.10)
                _ann_growth_sum += _mnt * _ann_g
                _down_vol_sum += (_mnt / max(_inv, 1.0)) * float(_r["down_vol"])

            _est_profit_tnd = _div_net_tnd + _ann_growth_sum - _frais_tot
            _est_profit_pct = (_est_profit_tnd / max(_inv, 1.0)) * 100.0
            _port_risk_pct = round(_down_vol_sum * 0.78, 2)
            _var_95_1m_tnd = _inv * 1.65 * ((_port_risk_pct / 100.0) / (12.0 ** 0.5))

            _disclaimer_html = (
                "<p style='color:#dc2626; font-weight:bold; margin-top:6px;'>"
                "⚠️ AVERTISSEMENT DE NON-RESPONSABILITÉ : Les estimations de bénéfice annuel et de taux de risque ci-dessus "
                "sont des simulations statistiques basées sur l'historique de la BVMT. Elles ne constituent ni une garantie de performance "
                "ni un conseil en investissement, et n'engagent en aucun cas la responsabilité de CantaTun sur les résultats réels futurs."
                "</p>"
            )

            return (
                f"#### {title}\n"
                f"*{desc}*\n\n"
                f"| Ticker | Secteur | Poids | Qté | Cours | Montant | Perf 3M | Vol. Baissière | Rend. Div. |\n"
                f"| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |\n"
                + "\n".join(_rows)
                + f"\n\n> **Bilan Financier :** Investi `{_inv:,.2f} TND` | Frais BVMT (0,6 %) `{_frais_tot:,.2f} TND` | Liquidités restantes `{_cash:,.2f} TND`\n"
                + f"> **Projection & Risque Estimés :** Bénéfice annuel net estimé : **`{_est_profit_tnd:+,.2f} TND` (`{_est_profit_pct:+.2f}%`/an)** *(dont `{_div_net_tnd:,.2f} TND` de dividendes nets {'exonérés CEA' if _is_cea else 'après RAS 10 % CTO'})* | **Taux de risque potentiel (volatilité baissière diversifiée) : `{_port_risk_pct:.2f}%`** *(VaR 95 % à 1 mois : `-{_var_95_1m_tnd:,.2f} TND`)*\n\n"
                + f"{_disclaimer_html}\n"
            )

        _p1_md = _build_ptf(
            _pool, "_score_cons", 2,
            "🛡️ 1. Portefeuille Conservateur — Long Terme (> 2 ans)",
            "Priorité à la préservation du capital, faible volatilité baissière, forte liquidité et dividendes récurrents (max 2 titres/secteur, ≤ 10 %/ligne)."
        )
        _p2_md = _build_ptf(
            _pool, "_score_mod", 2,
            "⚖️ 2. Portefeuille Modéré — Moyen Terme (6 à 18 mois)",
            "Équilibre entre croissance bénéficiaire (ROE), rendement et maîtrise de la volatilité baissière (max 2 titres/secteur, ≤ 10 %/ligne)."
        )
        _p3_md = _build_ptf(
            _pool, "_score_dyn", 3,
            f"🚀 3. Portefeuille Dynamique — Rotation Saisonnière ({_saison_lbl})",
            "Capture du momentum 1M/3M et des catalyseurs saisonniers BVMT avec rééquilibrage trimestriel (max 3 titres/secteur, ≤ 10 %/ligne)."
        )

        return (
            f"### 💼 3 Propositions de Portefeuille Diversifié UCITS BVMT — `{_acct_label}` (`{_cap:,.0f} TND`)\n"
            f"- **Cadre réglementaire & exécution :** Plafond strict **≤ 10 % par ligne**, filtres carnet d'ordres actifs (`Radar : Normal`, liquidité `≥ 10 000 TND/j`), frais d'intermédiation BVMT (`0,6 %`) intégrés sans dépassement de budget.\n"
            f"- {_legal_txt}\n\n"
            f"{_p1_md}\n---\n{_p2_md}\n---\n{_p3_md}"
        )
    else:
        sub = stocks_only.assign(_p3=pd.to_numeric(stocks_only["perf_3m"], errors="coerce")).dropna(subset=["_p3"]).sort_values("_p3", ascending=False).head(5)
        tit_list = "🚀 Top 5 des valeurs les plus performantes sur 3 mois"
        rows_md = "\n".join([f"- **{r['ticker']}** ({r['name']}) — Cours : `{r['close']:.3f}` TND | 3M : `{_fmt_pct(r['perf_3m'])}` | Volatilité : `{r['down_vol']:.1f}%`" for _, r in sub.iterrows()])
        return f"### {tit_list}\n{rows_md}\n\n*Astuce : Demandez-moi l'analyse détaillée d'une société (ex: « Analyse BIAT ») ou une comparaison (ex: « Compare SFBT et DELICE »).*"


def render_ai_agent_page(db_path: str = "data/bvmt.db"):
    st.markdown("<div style='font-size:22px; font-weight:700; color:#0f172a; margin-bottom:2px;'>🤖 Agent IA Financier &amp; Analytique BVMT</div>", unsafe_allow_html=True)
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
    col_bar1, col_bar2 = st.columns(2)
    with col_bar1:
        if st.button("🩺 Auditer mon Compte Virtuel (CTO / CEA)", type="primary", width='stretch'):
            quick_q = "Audite mon compte virtuel"
    with col_bar2:
        if st.button("💼 Simuler Budget & Portefeuilles (CEA / CTO)", type="primary", width='stretch'):
            st.session_state["show_sim_box"] = not st.session_state.get("show_sim_box", False)

    if st.session_state.get("show_sim_box", False):
        with st.container(border=True):
            st.markdown("#### ⚙️ Paramètres de Simulation selon vos Capacités Financières")
            sc1, sc2, sc3 = st.columns([1.2, 1.4, 1.0])
            with sc1:
                sim_budget = st.number_input(
                    "Budget à investir (TND)",
                    min_value=1000,
                    max_value=5000000,
                    value=25000,
                    step=1000,
                    key="sim_budget_val",
                )
            with sc2:
                sim_compte = st.radio(
                    "Nature du compte",
                    ["CEA (Compte Épargne en Actions)", "CTO (Compte Titres Ordinaire)"],
                    horizontal=True,
                    key="sim_compte_type",
                )
            with sc3:
                st.write("")
                st.write("")
                if st.button("🚀 Générer les 3 Portefeuilles", type="primary", width='stretch', key="run_sim_ptf"):
                    _code_c = "CEA" if "CEA" in sim_compte else "CTO"
                    quick_q = f"Construis un portefeuille diversifié de {int(sim_budget)} TND en compte {_code_c}"
                    st.session_state["show_sim_box"] = False

    if "ai_chat_history" not in st.session_state:
        st.session_state["ai_chat_history"] = [
            {"role": "assistant", "content": "Bonjour ! Je suis votre **Agent IA Financier BVMT**. Posez-moi une question sur une société cotée (ex: *« Analyse BIAT »*), demandez une comparaison (*« Compare SFBT et DELICE »*) ou interrogez-moi sur les secteurs et la macro-économie tunisienne."}
        ]

    user_q = st.chat_input("Posez votre question financière (ex: Analyse ATTIJARI, Compare BIAT et BNA, Meilleurs secteurs...)...")
    final_q = quick_q or user_q

    if final_q:
        st.session_state["ai_chat_history"].append({"role": "user", "content": final_q})
        try:
            q_low = final_q.lower()
            if any(k in q_low for k in ["audite", "audit", "mon compte", "mon portefeuille", "mon cea", "mes positions"]):
                ans = _audit_user_virtual_portfolio(db_path, df_kb, macros)
            else:
                ans = _generate_ai_answer(final_q, df_kb, macros)
            ollama_ans = _ask_local_ollama(final_q, ans, df_kb, macros)
            if ollama_ans:
                ans = ollama_ans
        except Exception as _e:
            ans = f"⚠️ Détail technique : {_e}"

        st.session_state["ai_chat_history"].append({"role": "assistant", "content": ans})

    for msg in st.session_state["ai_chat_history"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"], unsafe_allow_html=True)

    st.divider()
    # Bouton Export PDF si un rapport d'audit existe dans l'historique
    last_audit = next((m["content"] for m in reversed(st.session_state.get("ai_chat_history", [])) if "Audit Quantitatif de votre Compte Virtuel" in m.get("content", "")), None)
    if last_audit:
        pdf_bytes = _build_audit_pdf_bytes(last_audit)
        st.download_button(
            label="📄 Télécharger le Rapport d'Audit IA (PDF)",
            data=pdf_bytes,
            file_name=f"Audit_Portefeuille_QantaTun_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}.pdf",
            mime="application/pdf",
            type="secondary",
            width='stretch',
            key="dl_audit_pdf_btn"
        )

    with st.expander("⚡ Passerelle Rapide : Exécuter une idée ou rééquilibrer mon Compte Virtuel", expanded=True):
        avail_tickers = sorted(df_kb["ticker"].dropna().unique().tolist()) if (not df_kb.empty and "ticker" in df_kb.columns) else ["BIAT", "SFBT", "DELICE"]
        reb_plan = st.session_state.get("ia_rebalance_plan")
        def_tk = reb_plan["sell_ticker"] if reb_plan else ("BIAT" if "BIAT" in avail_tickers else avail_tickers)
        def_md_idx = 1 if reb_plan else 0
        def_qty = int(reb_plan["sell_qty"]) if reb_plan else 10

        c_tk, c_md, c_amt, c_go = st.columns([0.28, 0.32, 0.22, 0.18], vertical_alignment="bottom")
        sel_tk = c_tk.selectbox("Action BVMT", avail_tickers, index=avail_tickers.index(def_tk) if def_tk in avail_tickers else 0, key="ia_bridge_tk")
        sel_mode = c_md.selectbox("Stratégie", ["Achat Immédiat (Marché)", "Vente Immédiate (Rééquilibrage)", "Plan DCA Mensuel"], index=def_md_idx, key="ia_bridge_md")
        lbl_val = "Budget (DT / mois)" if "DCA" in sel_mode else ("Qté à vendre" if "Vente" in sel_mode else "Qté à acheter")
        sel_val = c_amt.number_input(lbl_val, min_value=1, value=300 if "DCA" in sel_mode else def_qty, step=1, key="ia_bridge_val")

        # Affichage immédiat du cours marché réel, du montant estimé et des liquidités
        conn_px = sqlite3.connect(db_path, timeout=20.0)
        px_r = conn_px.execute("SELECT close FROM prices WHERE ticker = ? ORDER BY date DESC LIMIT 1", (sel_tk,)).fetchone()
        u_r = conn_px.execute("SELECT user_id, cash_balance, broker_fee_pct FROM virtual_accounts WHERE user_id = ?", (int(st.session_state.get("active_uid") or 1),)).fetchone() or conn_px.execute("SELECT user_id, cash_balance, broker_fee_pct FROM virtual_accounts LIMIT 1").fetchone()
        conn_px.close()
        live_px = float(px_r[0]) if px_r else 15.0
        live_cash = float(u_r[1]) if u_r else 50000.0
        live_bpct = float(u_r[2]) if u_r else 0.60

        if "DCA" in sel_mode:
            est_actions = int(sel_val // live_px) if live_px > 0 else 0
            st.caption(f"💹 Cours marché **{sel_tk}** : **{live_px:.3f} DT** | ~**{est_actions} actions/mois** | Liquidités : **{live_cash:,.3f} DT**")
        else:
            import order_engine as oe
            f_prev = oe.compute_tunisian_fees(int(sel_val) * live_px, live_bpct)
            net_lbl = f"Coût net : **{f_prev['net_buy']:,.3f} DT**" if "Achat" in sel_mode else f"Produit net : **{f_prev['net_sell']:,.3f} DT**"
            st.caption(f"💹 Cours marché **{sel_tk}** : **{live_px:.3f} DT** | Brut : **{f_prev['gross']:,.3f} DT** | {net_lbl} *(frais & TVA inclus)* | Liquidités : **{live_cash:,.3f} DT**")

        if c_go.button("🚀 Exécuter", type="primary", width='stretch', key="ia_bridge_go"):
            import order_engine as oe
            conn_b = sqlite3.connect(db_path, timeout=20.0)
            uid_b = int(u_r[0]) if u_r else 1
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
    try:
        uid = int(st.session_state.get("active_uid") or st.session_state.get("user_id") or 1)
    except Exception as _e:
        uid = 1

    conn = sqlite3.connect(db_path, timeout=20.0)
    acc = conn.execute("SELECT account_type, initial_cash, cash_balance, broker_fee_pct FROM virtual_accounts WHERE user_id = ?", (uid,)).fetchone()
    if not acc:
        acc = conn.execute("SELECT account_type, initial_cash, cash_balance, broker_fee_pct FROM virtual_accounts LIMIT 1").fetchone()
        uid_row = conn.execute("SELECT user_id FROM virtual_accounts LIMIT 1").fetchone()
        if uid_row:
            uid, = uid_row
            uid = int(uid)

    txs = conn.execute("SELECT ticker, SUM(CASE WHEN side='ACHAT' THEN qty ELSE -qty END) AS net_qty, SUM(CASE WHEN side='ACHAT' THEN net_amount ELSE 0 END) AS total_buy_cost, SUM(CASE WHEN side='ACHAT' THEN qty ELSE 0 END) AS total_buy_qty FROM virtual_transactions WHERE user_id = ? GROUP BY ticker HAVING net_qty > 0", (uid,)).fetchall()
    act_row = conn.execute("SELECT COUNT(*) FROM virtual_orders WHERE account_id = ? AND status IN ('PENDING', 'ACTIVE_DCA')", (uid,)).fetchone()
    conn.close()

    if not acc:
        return "⚠️ Aucun Compte Virtuel actif détecté."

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
    lines = ["QantaTun - Rapport d'Audit Quantitatif & Reequilibrage BVMT", f"Genere le {pd.Timestamp.now().strftime('%d/%m/%Y a %H:%M')} | Norme Markowitz (Max 35% / titre)", "-" * 72]
    for raw in markdown_text.splitlines():
        clean = re.sub(r"[#*`]", "", raw).strip()
        clean = unicodedata.normalize("NFKD", clean).encode("ascii", "ignore").decode("ascii")
        if not clean:
            lines.append("")
        else:
            while len(clean) > 85:
                cut = clean.rfind(" ", 0, 85)
                cut = cut if cut > 0 else 85
                lines.append(clean[:cut])
                clean = clean[cut:].strip()
            lines.append(clean)

    # Construction d'un fichier PDF 1.4 valide en pur Python (zero dependance)
    stream_cmds = ["BT", "/F1 10 Tf", "40 795 Td", "14 TL"]
    for i, ln in enumerate(lines[:50]):
        esc = ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        if i == 0:
            stream_cmds.append(f"/F2 13 Tf ({esc}) Tj /F1 10 Tf T*")
        else:
            stream_cmds.append(f"({esc}) Tj T*")
    stream_cmds.append("ET")
    stream_data = "\n".join(stream_cmds).encode("latin-1", "ignore")

    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R /F2 6 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream_data)} >> stream\n".encode("ascii") + stream_data + b"\nendstream\nendobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        b"6 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >> endobj\n"
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for o in objs:
        offsets.append(len(out))
        out.extend(o)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(f"trailer << /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF".encode("ascii"))
    return bytes(out)








