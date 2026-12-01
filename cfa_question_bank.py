import random

PALIERS_LABELS = [
    "Palier 1 — Facile (Fondamentaux & Définitions)",
    "Palier 2 — Intermédiaire (Ratios & Mécanismes)",
    "Palier 3 — Appliqué BVMT (Calculs & Marché Tunisien)",
    "Palier 4 — Avancé (Modélisation & Évaluation)",
    "Palier 5 — Expert (Gestion des Risques & UCITS)",
    "Palier 6 — Très Complexe (Cas Croisés Niveau Examen CFA)"
]


def _make_dynamic_calc_questions(level: int, palier_idx: int) -> list:
    """Genere des exercices chiffres aleatoires inedits a chaque passage d'examen."""
    out = []
    # 1. Actualisation / Valeur Temps de l'Argent
    fv = random.choice([1000, 1500, 2000, 2500, 5000])
    r_pct = random.choice([6, 7, 8, 9, 10])
    n_yr = random.choice([1, 2, 3])
    pv = round(fv / ((1 + r_pct / 100.0) ** n_yr), 2)
    wrong1 = round(fv * (1 + r_pct / 100.0 * n_yr), 2)
    wrong2 = round(fv / (1 + (r_pct + 2) / 100.0), 2)
    out.append((
        f"Quelle est la valeur actuelle (VA) d'un flux certain de {fv:,} TND encaissé dans {n_yr} an(s) avec un taux d'actualisation de {r_pct} % ?".replace(",", " "),
        [f"{pv:,.2f} TND".replace(",", " "), f"{wrong1:,.2f} TND".replace(",", " "), f"{wrong2:,.2f} TND".replace(",", " ")],
        f"{pv:,.2f} TND".replace(",", " ")
    ))

    # 2. PER & Rendement dividende BVMT
    cours = random.choice([12.0, 18.0, 24.0, 30.0, 45.0, 60.0])
    bpa = random.choice([1.2, 1.5, 2.0, 3.0, 4.0])
    per = round(cours / bpa, 1)
    out.append((
        f"Une action cotée sur la BVMT s'échange à {cours:.3f} TND pour un Bénéfice Par Action (BPA) de {bpa:.3f} TND. Quel est son PER ?",
        [f"{per:.1f}x", f"{round(per * 1.4, 1):.1f}x", f"{round(bpa / cours * 100, 1):.1f}x"],
        f"{per:.1f}x"
    ))

    # 3. Gordon-Shapiro (DDM)
    d1 = random.choice([1.6, 2.4, 3.2, 4.0, 4.8, 6.0])
    g = random.choice([3, 4, 5])
    k = g + random.choice([6, 8, 10])
    p0 = round(d1 / ((k - g) / 100.0), 3)
    out.append((
        f"Selon le modèle de Gordon-Shapiro, si le dividende attendu D1 = {d1:.3f} TND, k = {k} % et g = {g} %, quelle est la valeur intrinsèque P0 ?",
        [f"{p0:.3f} TND", f"{round(d1 / (k / 100.0), 3):.3f} TND", f"{round(p0 * 0.75, 3):.3f} TND"],
        f"{p0:.3f} TND"
    ))

    # 4. MEDAF / CAPM
    rf = 7.0
    beta = random.choice([0.70, 0.85, 1.10, 1.25, 1.40])
    erp = random.choice([5.0, 5.5, 6.0])
    ke = round(rf + beta * erp, 2)
    out.append((
        f"Avec un taux sans risque BCT Rf = 7,00 %, une prime de risque marché de {erp:.1f} % et un Bêta de {beta:.2f}, quel est le coût des fonds propres selon le MEDAF ?",
        [f"{ke:.2f} %", f"{round(rf + erp, 2):.2f} %", f"{round(beta * erp, 2):.2f} %"],
        f"{ke:.2f} %"
    ))

    # 5. Ratio de Sharpe
    rp = random.choice([11.0, 13.0, 15.0, 17.0, 19.0])
    vol = random.choice([8.0, 10.0, 12.0, 16.0])
    sharpe = round((rp - 7.0) / vol, 2)
    out.append((
        f"Un portefeuille BVMT réalise {rp:.1f} % de rendement annuel avec une volatilité de {vol:.1f} % (taux sans risque = 7,0 %). Quel est son Ratio de Sharpe ?",
        [f"{sharpe:.2f}", f"{round(rp / vol, 2):.2f}", f"{round((rp + 7.0) / vol, 2):.2f}"],
        f"{sharpe:.2f}"
    ))

    # 6. Taux de croissance soutenable g = ROE * (1 - payout)
    roe = random.choice([12, 15, 16, 18, 20])
    payout = random.choice([30, 40, 50])
    g_sust = round(roe * (1 - payout / 100.0), 2)
    out.append((
        f"Une entreprise affiche un ROE de {roe} % et distribue {payout} % de ses bénéfices en dividendes. Quel est son taux de croissance soutenable (g) ?",
        [f"{g_sust:.2f} %", f"{round(roe * payout / 100.0, 2):.2f} %", f"{roe:.2f} %"],
        f"{g_sust:.2f} %"
    ))

    # 7. Duration & sensibilité obligataire
    dur = random.choice([3.5, 4.2, 5.0, 6.5])
    dtaux = random.choice([0.5, 1.0, 1.5])
    dprix = round(-dur * dtaux, 2)
    out.append((
        f"Une obligation souveraine (BTA) a une Duration Modifiée de {dur:.1f} ans. Si les taux montent de +{dtaux:.1f} %, comment varie son prix ?",
        [f"{dprix:+.2f} %", f"{abs(dprix):+.2f} %", f"{round(dprix / 2, 2):+.2f} %"],
        f"{dprix:+.2f} %"
    ))

    # 8. Frais de courtage BVMT
    ordre = random.choice([1000, 2500, 4000, 5000, 10000])
    frais = round(ordre * 0.006, 3)
    out.append((
        f"Pour un ordre d'achat de {ordre:,} TND sur la BVMT avec un taux de courtage de 0,6 % hors TVA, quel est le montant de la commission ?".replace(",", " "),
        [f"{frais:.3f} TND", f"{round(frais * 10, 3):.3f} TND", f"{round(frais / 2, 3):.3f} TND"],
        f"{frais:.3f} TND"
    ))
    return out


STATIC_POOL = {
    0: [  # Palier 1 : Facile
        ("Que signifie le sigle PER en analyse boursière ?", ["Price Earnings Ratio", "Profit Equity Return", "Portfolio Excess Risk"], "Price Earnings Ratio"),
        ("L'indice phare de la Bourse des Valeurs Mobilières de Tunis s'appelle :", ["TUNINDEX", "MASI", "EGX 30"], "TUNINDEX"),
        ("Quel organisme régule le marché financier en Tunisie ?", ["Le CMF (Conseil du Marché Financier)", "L'INS", "La Douane Tunisienne"], "Le CMF (Conseil du Marché Financier)"),
        ("Une obligation représente pour son détenteur :", ["Un titre de créance rémunéré par un coupon", "Une part du capital social", "Un bon de réduction commerciale"], "Un titre de créance rémunéré par un coupon"),
        ("La capitalisation boursière d'une société est égale à :", ["Cours de l'action × Nombre total d'actions", "Chiffre d'affaires × PER", "Dettes totales - Trésorerie"], "Cours de l'action × Nombre total d'actions"),
        ("Un marché boursier orienté à la hausse est qualifié de :", ["Bull Market", "Bear Market", "Illiquide"], "Bull Market"),
        ("La liquidité d'une action mesure :", ["La facilité à l'acheter ou la vendre rapidement sans décaler son cours", "Son bénéfice net", "Son taux d'imposition"], "La facilité à l'acheter ou la vendre rapidement sans décaler son cours"),
        ("Un OPCVM (SICAV ou FCP) permet à l'épargnant :", ["D'accéder à un portefeuille diversifié géré par des professionnels", "D'éviter tout risque de marché", "De supprimer l'inflation"], "D'accéder à un portefeuille diversifié géré par des professionnels"),
        ("Le dividende est :", ["La part du bénéfice net distribuée aux actionnaires", "Le salaire du directeur général", "Une taxe boursière"], "La part du bénéfice net distribuée aux actionnaires"),
        ("En Tunisie, le sigle CEA désigne :", ["Compte Épargne en Actions", "Certificat d'Épargne Annuel", "Compte Entreprise Associée"], "Compte Épargne en Actions"),
        ("L'inflation a pour effet :", ["D'éroder le pouvoir d'achat de la monnaie dans le temps", "D'augmenter automatiquement les dividendes", "De fixer le cours des actions"], "D'éroder le pouvoir d'achat de la monnaie dans le temps"),
        ("Un ordre au marché (Market Order) privilégie :", ["La rapidité d'exécution immédiate au prix disponible", "Un prix plafond garanti", "L'annulation automatique en fin de mois"], "La rapidité d'exécution immédiate au prix disponible")
    ],
    1: [  # Palier 2 : Intermédiaire
        ("Le ROE (Return on Equity) se calcule par le rapport :", ["Résultat Net / Capitaux Propres", "EBITDA / Chiffre d'Affaires", "Cours / Dividende"], "Résultat Net / Capitaux Propres"),
        ("Un PBR (Price-to-Book Ratio) inférieur à 1 indique que :", ["La valeur boursière est inférieure à la valeur comptable des fonds propres", "La société n'a aucune dette", "Le PER est négatif"], "La valeur boursière est inférieure à la valeur comptable des fonds propres"),
        ("Quelle est la relation entre le prix d'une obligation à taux fixe et les taux d'intérêt ?", ["Inverse (quand les taux montent, le prix baisse)", "Identique (ils montent ensemble)", "Aucune relation"], "Inverse (quand les taux montent, le prix baisse)"),
        ("Quel état financier synthétise les produits et charges d'un exercice ?", ["Le Compte de Résultat (État de Résultat)", "Le Bilan", "L'annexe statistique"], "Le Compte de Résultat (État de Résultat)"),
        ("L'EBITDA mesure :", ["La rentabilité opérationnelle avant intérêts, impôts et amortissements", "Le bénéfice net distribuable", "La dette bancaire à court terme"], "La rentabilité opérationnelle avant intérêts, impôts et amortissements"),
        ("Le Pay-Out Ratio représente :", ["La proportion du bénéfice net versée en dividendes", "Le poids des frais financiers", "La part des étrangers au capital"], "La proportion du bénéfice net versée en dividendes"),
        ("Le risque systématique d'un portefeuille actions :", ["Ne peut pas être éliminé par la diversification", "Disparaît avec 3 valeurs", "N'existe pas sur la BVMT"], "Ne peut pas être éliminé par la diversification"),
        ("Sur le secteur bancaire tunisien (BIAT, Attijari, Amen Bank), le PNB signifie :", ["Produit Net Bancaire", "Prêt Net Brut", "Prime Nette Boursière"], "Produit Net Bancaire"),
        ("Un ordre à cours limité à l'achat garantit :", ["De ne jamais payer un prix supérieur à la limite fixée", "D'être servi à 100 % immédiatement", "De vendre au plus haut"], "De ne jamais payer un prix supérieur à la limite fixée"),
        ("La retenue à la source standard sur les dividendes en Tunisie est de :", ["10 %", "0 %", "35 %"], "10 %"),
        ("Une hausse du taux directeur de la BCT tend généralement à :", ["Rendre les placements obligataires/monétaires plus rémunérateurs", "Faire baisser le coût du crédit", "Supprimer la volatilité"], "Rendre les placements obligataires/monétaires plus rémunérateurs"),
        ("Le rendement du dividende (Dividend Yield) est égal à :", ["Dividende par action / Cours de l'action", "Cours / Bénéfice par action", "EBITDA / Dette nette"], "Dividende par action / Cours de l'action")
    ],
    2: [
        ("Sur la BVMT, pourquoi comparer le PER d'une banque uniquement avec d'autres banques ?", ["Car les structures bilancielles diffèrent radicalement de l'industrie", "Car toutes les banques ont le même cours", "Par obligation du CMF"], "Car les structures bilancielles diffèrent radicalement de l'industrie"),
        ("Un titre passe de 10,000 TND à 12,500 TND puis retombe à 10,000 TND. La baisse lors de la 2e phase est de :", ["-20,00 %", "-25,00 %", "-15,00 %"], "-20,00 %"),
        ("L'avantage fiscal principal d'un Compte Épargne en Actions (CEA) en Tunisie repose sur :", ["Une déduction fiscale de l'assiette imposable sous conditions légales de blocage", "Une exonération totale de frais de courtage", "Un dividende doublé par l'État"], "Une déduction fiscale de l'assiette imposable sous conditions légales de blocage"),
        ("Si un titre peu liquide affiche un écart important entre le meilleur achat et la meilleure vente, on parle de :", ["Large Spread Bid-Ask (coût d'illiquidité)", "Split d'actions", "Arbitrage sans risque"], "Large Spread Bid-Ask (coût d'illiquidité)"),
        ("Un investisseur qui réinvestit systématiquement ses dividendes perçus bénéficie de :", ["L'effet de capitalisation composée des rendements", "Une réduction du nombre d'actions", "Une baisse du PER"], "L'effet de capitalisation composée des rendements"),
        ("Pourquoi le TUNINDEX est-il pondéré par la capitalisation boursière flottante ?", ["Pour refléter le poids réel des titres effectivement négociables sur le marché", "Pour favoriser uniquement les petites sociétés", "Pour figer l'indice à 10 000 points"], "Pour refléter le poids réel des titres effectivement négociables sur le marché"),
        ("Lors d'une attribution d'actions gratuites (1 pour 5), le cours théorique de l'action :", ["S'ajuste à la baisse de manière à laisser la richesse totale inchangée", "Augmente de 20 % automatiquement", "Reste bloqué pendant 1 an"], "S'ajuste à la baisse de manière à laisser la richesse totale inchangée")
    ],
    3: [
        ("Selon la décomposition de DuPont, le ROE se décompose en :", ["Marge Nette × Rotation des Actifs × Levier Financier", "PER × PBR × Bêta", "EBITDA × WACC × Inflation"], "Marge Nette × Rotation des Actifs × Levier Financier"),
        ("Le Free Cash Flow (Flux de Trésorerie Disponible) correspond à :", ["Flux de trésorerie opérationnel - Investissements (CAPEX)", "Résultat Net + Amortissements uniquement", "Chiffre d'affaires - Impôts"], "Flux de trésorerie opérationnel - Investissements (CAPEX)"),
        ("La Valeur d'Entreprise (Enterprise Value / VE) se calcule par :", ["Capitalisation Boursière + Dette Totale - Trésorerie Disponible", "Capitalisation Boursière - Dette", "Capitaux Propres + Dividendes"], "Capitalisation Boursière + Dette Totale - Trésorerie Disponible"),
        ("Pourquoi le multiple VE / EBITDA est-il privilégié pour comparer deux entreprises différemment endettées ?", ["Car l'EBITDA mesure la performance opérationnelle avant structure financière et impôts", "Car il ignore les ventes", "Parce qu'il est toujours inférieur à 5"], "Car l'EBITDA mesure la performance opérationnelle avant structure financière et impôts"),
        ("Dans le calcul du WACC (CMPC), le coût de la dette est multiplié par (1 - taux d'impôt) car :", ["Les charges d'intérêts sont déductibles fiscalement (économie d'impôt)", "La dette est sans risque", "Les dividendes sont déductibles"], "Les charges d'intérêts sont déductibles fiscalement (économie d'impôt)"),
        ("Une obligation cotant à 104 % de son nominal est dite :", ["Au-dessus du pair (avec prime)", "Au-dessous du pair (avec décote)", "En défaut de paiement"], "Au-dessus du pair (avec prime)"),
        ("La convexité d'une obligation classique sans option est :", ["Positive (amortit la baisse et amplifie la hausse des prix)", "Toujours négative", "Nulle"], "Positive (amortit la baisse et amplifie la hausse des prix)")
    ],
    4: [
        ("Selon la règle prudentielle UCITS (5/10/40), quel est le poids maximal autorisé sur une seule société ?", ["10 %", "5 %", "25 %"], "10 %"),
        ("Dans la règle UCITS (5/10/40), la somme cumulée des positions dépassant individuellement 5 % ne peut excéder :", ["40 % du portefeuille", "10 % du portefeuille", "80 % du portefeuille"], "40 % du portefeuille"),
        ("Entre deux obligations de même maturité, laquelle possède la Duration la plus élevée ?", ["L'obligation zéro-coupon", "L'obligation à coupon élevé de 10 %", "Elles sont identiques"], "L'obligation zéro-coupon"),
        ("La VaR (Value at Risk) journalière à 95 % de -1,6 % signifie que :", ["Il y a 95 % de probabilité que la perte sur 1 jour ne dépasse pas 1,6 %", "La perte maximale absolue est 1,6 %", "Le rendement moyen est 1,6 %"], "Il y a 95 % de probabilité que la perte sur 1 jour ne dépasse pas 1,6 %"),
        ("Quel biais comportemental pousse à vendre trop vite ses gagnants et conserver ses perdants ?", ["Disposition Effect (Aversion aux pertes)", "Biais d'ancrage uniquement", "Arbitrage statistique"], "Disposition Effect (Aversion aux pertes)"),
        ("Un coefficient de corrélation de -0,85 entre deux classes d'actifs permet :", ["Une forte réduction de la volatilité globale du portefeuille", "Une augmentation du risque spécifique", "Aucun effet sur le risque"], "Une forte réduction de la volatilité globale du portefeuille"),
        ("Un contrat à terme (Forward) sur EUR/TND permet à un importateur tunisien de :", ["Verrouiller dès aujourd'hui son taux de change futur et éliminer le risque de dépréciation", "Supprimer ses droits de douane", "Garantir son bénéfice net"], "Verrouiller dès aujourd'hui son taux de change futur et éliminer le risque de dépréciation")
    ],
    5: [
        ("Une société affiche un résultat net en hausse de +22 %, mais son Free Cash Flow est négatif depuis 3 ans. Un analyste CFA conclut prioritairement à :", ["Une faible qualité des bénéfices (Earnings Quality) due à une explosion du BFR ou du CAPEX", "Une sous-évaluation certaine", "Une capacité immédiate à doubler son dividende"], "Une faible qualité des bénéfices (Earnings Quality) due à une explosion du BFR ou du CAPEX"),
        ("Une obligation callable présente en cas de forte baisse des taux :", ["Une convexité négative (hausse de prix plafonnée par le prix de rappel)", "Une hausse illimitée supérieure à une obligation classique", "Une duration infinie"], "Une convexité négative (hausse de prix plafonnée par le prix de rappel)"),
        ("Le TRI d'un projet d'investissement peut produire des décisions erronées lorsque :", ["Les flux changent de signe plusieurs fois ou les projets sont mutuellement exclusifs d'échelles différentes", "La VAN est positive", "Le WACC est inférieur à 10 %"], "Les flux changent de signe plusieurs fois ou les projets sont mutuellement exclusifs d'échelles différentes"),
        ("Le rendement géométrique annualisé d'un portefeuille qui gagne +50 % l'an 1 et perd -40 % l'an 2 ressort à :", ["-5,13 % par an", "+5,00 % par an", "0,00 % par an"], "-5,13 % par an"),
        ("Dans un modèle DCF, une légère surestimation du taux de croissance perpétuel (g) lorsque (WACC - g) est étroit provoque :", ["Une explosion non linéaire de la valeur terminale biaisant toute l'évaluation", "Une baisse négligeable de la valeur", "Aucun impact sur P0"], "Une explosion non linéaire de la valeur terminale biaisant toute l'évaluation"),
        ("Une courbe des taux inversée (taux courts > taux longs) reflète généralement :", ["Des anticipations de ralentissement économique et de futures baisses de taux directeurs", "Une accélération de la croissance", "Une hausse garantie des matières premières"], "Des anticipations de ralentissement économique et de futures baisses de taux directeurs"),
        ("Un rachat d'actions propres financé par trésorerie est relutif sur le BPA lorsque :", ["Le rendement bénéficiaire (1 / PER) est supérieur au rendement après impôt de la trésorerie utilisée", "Le PER est supérieur à 50x", "La société est en perte nette"], "Le rendement bénéficiaire (1 / PER) est supérieur au rendement après impôt de la trésorerie utilisée")
    ]
}


def generate_dynamic_exam(level: int) -> list:
    exam_paliers = []
    for p_idx in range(6):
        dyn_qs = _make_dynamic_calc_questions(level, p_idx)
        stat_qs = list(STATIC_POOL.get(p_idx, []))
        random.shuffle(dyn_qs)
        random.shuffle(stat_qs)
        selected = dyn_qs + stat_qs[:7]
        random.shuffle(selected)
        formatted_qs = []
        for q_txt, opts, good in selected:
            shuffled_opts = list(opts)
            random.shuffle(shuffled_opts)
            formatted_qs.append((q_txt, shuffled_opts, good))
        exam_paliers.append({
            "palier_num": p_idx + 1,
            "palier_label": PALIERS_LABELS[p_idx],
            "questions": formatted_qs
        })
    return exam_paliers

