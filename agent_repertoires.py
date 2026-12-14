import sqlite3, datetime

def log_ai_query(repertoire: str, question: str, matched: bool, db_path: str = "data/bvmt.db"):
    try:
        conn = sqlite3.connect(db_path)
        conn.execute("""CREATE TABLE IF NOT EXISTS ai_audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, repertoire TEXT,
            question TEXT, matched INTEGER)""")
        conn.execute("INSERT INTO ai_audit_logs (created_at, repertoire, question, matched) VALUES (?, ?, ?, ?)",
                     (datetime.datetime.utcnow().isoformat(), repertoire, question[:500], int(matched)))
        conn.commit(); conn.close()
    except Exception:
        pass

def route_com_ou_pedago(q: str, df_kb=None):
    ql = q.lower().strip()
    com_kw = ["bonjour", "salut", "salam", "bonsoir", "merci", "qui es-tu", "qui es tu",
              "sens de la vie", "philosophie", "métaphysique", "metaphysique", "dieu", "destin", "bonheur", "rêve", "reve", "imaginaire"]
    if any(k in ql for k in com_kw) and len(ql.split()) <= 18:
        log_ai_query("COM", q, True)
        return ("### 🤝 Assistant βTAQ.AI — Accueil & Orientation\n\n"
                "Bonjour et bienvenue sur **βTAQ.AI**. Je suis votre assistant spécialisé dans l'analyse quantitative de la **Bourse de Tunis (BVMT)** et l'ingénierie financière.\n\n"
                "Pour vos réflexions philosophiques ou générales, je reste à votre écoute avec courtoisie, tout en recentrant nos échanges vers vos besoins concrets :\n"
                "- **Analyse de marché (BVMT / OPCVM)** : ex. *« Analyse BIAT »*, *« Valeurs les plus stables »*, *« Meilleurs FCP CEA »*\n"
                "- **Ingénierie financière & théorie** : ex. *« Explique le ratio de Sharpe »*, *« Formule Black-Scholes »*, *« Frontière efficiente de Markowitz »*")
    ped_kw = ["black-scholes", "black scholes", "markowitz", "frontière efficiente", "frontiere efficiente",
              "sharpe", "sortino", "capm", "medaf", "value at risk", "var ", "duration", "convexité", "convexite",
              "van ", "tri ", "actualisation", "volatilité implicite", "volatilite implicite", "delta", "gamma", "vega", "théorème", "theoreme", "formule", "quantique", "quantum", "baaquie", "feynman", "hamiltonien", "qubo", "qaoa", "ising"]
    if any(k in ql for k in ped_kw):
        log_ai_query("PEDAGO", q, True)
        if any(k in ql for k in ["quantique", "quantum", "baaquie", "feynman", "hamiltonien", "qubo", "qaoa", "ising"]):
            return ("### ⚛️ Répertoire Pédagogique — Finance Quantique (Quantum Finance)\n\n"
                    "- **Équation de Schrödinger financière (Baaquie) :** $\\frac{\\partial C}{\\partial t} = \\hat{H} C$ avec l'Hamiltonien $\\hat{H} = -\\frac{\\sigma^2}{2}\\frac{\\partial^2}{\\partial x^2} + \\left(\\frac{\\sigma^2}{2} - r\\right)\\frac{\\partial}{\\partial x} + r$.\n"
                    "- **Optimisation QUBO / Ising (Markowitz discret) :** $H(x) = q \\sum_{i,j} \\sigma_{ij} x_i x_j - \\sum_i \\mu_i x_i + \\lambda(\\sum_i x_i - K)^2$ ($x_i \\in \\{0,1\\}$) pour QAOA / recuit quantique.\n"
                    "- **Accélération Monte-Carlo (QAE) :** L'estimation d'amplitude quantique réduit la complexité de calcul de VaR/options de $\\mathcal{O}(1/\\epsilon^2)$ à $\\mathcal{O}(1/\\epsilon)$.")
        if "sharpe" in ql:
            return "### 🎓 Répertoire Pédagogique — Ratio de Sharpe\n\n- **Formule** : $S = \\frac{E(R_p) - R_f}{\\sigma_p}$\n- **Variables** : $E(R_p)$ rendement espéré du portefeuille, $R_f$ taux sans risque (ex. TMM / BTA), $\\sigma_p$ volatilité.\n- **Interprétation** : Mesure l'excès de rendement obtenu par unité de risque total pris."
        if "markowitz" in ql or "frontière" in ql or "frontiere" in ql:
            return "### 🎓 Répertoire Pédagogique — Théorie Moderne du Portefeuille (Markowitz)\n\n- **Variance du portefeuille** : $\\sigma_p^2 = w^T \\Sigma w$, où $w$ est le vecteur des poids et $\\Sigma$ la matrice de variance-covariance.\n- **Application βTAQ.AI** : Notre moteur `risque_bvmt.py` applique une matrice $\\Sigma$ à corrélations lissées (`0.4`) sous contrainte de liquidité."
        if "black" in ql:
            return "### 🎓 Répertoire Pédagogique — Modèle de Black-Scholes-Merton\n\n- **Call européen** : $C = S_0 N(d_1) - K e^{-rT} N(d_2)$ avec $d_1 = \\frac{\\ln(S_0/K) + (r + \\sigma^2/2)T}{\\sigma\\sqrt{T}}$ et $d_2 = d_1 - \\sigma\\sqrt{T}$."
        if "var" in ql or "value at risk" in ql:
            return "### 🎓 Répertoire Pédagogique — Value at Risk (VaR)\n\n- **VaR Paramétrique** : $\\text{VaR}_{\\alpha} = -(\\mu - z_{\\alpha}\\sigma) \\times V_0$ (ex. $z_{95\\%} = 1,645$, $z_{99\\%} = 2,326$)."
        return ("### 🎓 Répertoire Pédagogique — Ingénierie & Mathématiques Financières\n\n"
                "Votre question relève du domaine théorique et académique (distinct des cotations en temps réel de la BVMT).\n"
                "- **Concepts disponibles** : *Ratio de Sharpe, Frontière efficiente de Markowitz, Modèle Black-Scholes, Value at Risk (VaR), MEDAF/CAPM, Duration & Convexité*.")
    return None
