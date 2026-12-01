"""Génère des données FICTIVES (valeurs DEMO) pour tester l'application. Ne pas utiliser pour l'analyse réelle."""
import numpy as np, pandas as pd
rng = np.random.default_rng(42)
dates = pd.bdate_range("2022-01-03", "2025-12-31")
rows = []
for tk, mu, sg in [("DEMO_A", .0004, .010), ("DEMO_B", .0002, .014), ("DEMO_C", .0005, .008)]:
    px = 10 * np.exp(np.cumsum(rng.normal(mu, sg, len(dates))))
    for d, c in zip(dates, px):
        rows.append([tk, d.strftime("%d/%m/%Y"), c * .995, c * 1.01, c * .99, c, int(rng.integers(500, 20000))])
pd.DataFrame(rows, columns=["VALEUR", "SEANCE", "OUVERTURE", "PLUS_HAUT", "PLUS_BAS", "CLOTURE",
                            "QUANTITE_NEGOCIEE"]).to_csv("demo_prix.csv", index=False)
fin = []
for tk, base in [("DEMO_A", 100), ("DEMO_B", 60), ("DEMO_C", 200)]:
    for i, y in enumerate(range(2020, 2025)):
        ca = base * 1e6 * (1.06 ** i)
        fin.append([tk, y, ca, ca * .09, ca * 1.4, ca * .6, ca * .5, ca * .12, .4, 10e6 * base / 100])
pd.DataFrame(fin, columns=["ticker", "annee", "chiffre_affaires", "resultat_net", "total_actif",
                           "capitaux_propres", "dettes", "flux_exploitation", "dividende_par_action",
                           "nombre_actions"]).to_csv("demo_financiers.csv", index=False)
print("demo_prix.csv et demo_financiers.csv créés")

