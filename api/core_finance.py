"""Logique métier extraite de app.py (qui ne peut pas être importé : il exécute Streamlit).
Pour éviter deux copies, app.py pourra plus tard importer ces deux fonctions d'ici."""
from typing import Optional

import pandas as pd

import db_manager


def liquidity_metrics(ticker: str) -> Optional[dict]:
    with db_manager.get_db_connection() as conn:
        df = pd.read_sql_query(
            "SELECT date AS seance, close AS cloture, volume AS quantite FROM prices "
            "WHERE UPPER(ticker) = ? ORDER BY date",
            conn, params=(ticker.upper(),),
        )
    if df.empty or len(df) < 5:
        return None
    df["quantite"] = pd.to_numeric(df["quantite"], errors="coerce").fillna(0)
    df["cloture"] = pd.to_numeric(df["cloture"], errors="coerce").fillna(0)
    df["capitaux_tnd"] = df["quantite"] * df["cloture"]

    total = len(df)
    actives = int((df["quantite"] > 0).sum())
    taux_presence = actives / total * 100
    cap_moy = df["capitaux_tnd"].mean()

    score = round(min(taux_presence, 100.0) * 0.60 + min(cap_moy / 50000.0 * 100.0, 100.0) * 0.40, 1)
    if score >= 70:
        niveau, statut = "high", "Très liquide (Exécution facile)"
    elif score >= 40:
        niveau, statut = "medium", "Liquidité modérée (Ordres fractionnés conseillés)"
    else:
        niveau, statut = "low", "Faible liquidité (Risque de blocage à la revente)"

    return {
        "score": score, "niveau": niveau, "statut": statut,
        "taux_presence": round(taux_presence, 1),
        "seances_actives": actives, "total_seances": total,
        "vol_moy_titres": round(df["quantite"].mean(), 0),
        "cap_moy_tnd": round(cap_moy, 2),
    }


def simulate_bvmt_trade(prix_achat: float, quantite: int, prix_vente_cible: float,
                        dividende_brut: float = 0.0, taux_courtage: float = 0.008) -> dict:
    brut_achat = prix_achat * quantite
    taux_frais = (taux_courtage + 0.0015) * 1.19
    frais_achat = brut_achat * taux_frais
    cout_total = brut_achat + frais_achat

    brut_vente = prix_vente_cible * quantite
    frais_vente = brut_vente * taux_frais
    net_vente = brut_vente - frais_vente

    div_net = dividende_brut * quantite * 0.90
    gain = (net_vente - cout_total) + div_net
    return {
        "montant_brut_achat": round(brut_achat, 3),
        "frais_achat": round(frais_achat, 3),
        "cout_total_achat": round(cout_total, 3),
        "frais_vente": round(frais_vente, 3),
        "dividende_net": round(div_net, 3),
        "gain_net_tnd": round(gain, 3),
        "rendement_net_pct": round(gain / cout_total * 100, 2) if cout_total > 0 else 0.0,
        "prix_point_mort": round((cout_total / (1 - taux_frais)) / quantite, 3) if quantite > 0 else 0.0,
    }
