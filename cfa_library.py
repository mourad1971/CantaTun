import os
from datetime import datetime
from fpdf import FPDF
import streamlit as st


def _clean_pdf_txt(s: str) -> str:
    s = str(s).replace("?", "-").replace("?", "-").replace("?", "x").replace("?", "'").replace("?", '"').replace("?", '"')
    s = "".join(ch for ch in s if ord(ch) < 256)
    return s.strip()

LIBRARY_BY_LEVEL = {
    1: {
        "titre": "Bibliothèque Académique — CFA Level I (Fondamentaux & Marché Tunisien)",
        "fiches": [
            (
                "📘 Chapitre 1 : Mathématiques Financières & Valeur Temps de l'Argent",
                "La valeur temps de l'argent repose sur le principe qu'un dinar reçu aujourd'hui peut être investi au taux sans risque (ancré sur le taux directeur de la BCT à 7,00 %) pour produire des intérêts. On distingue la capitalisation (valeur future VF = VA × (1+r)^n) et l'actualisation (VA = VF / (1+r)^n). Pour une suite d'annuités constantes C sur n périodes, VA = C × [1 - (1+r)^-n] / r. La VAN compare la somme des flux actualisés à l'investissement initial I0, tandis que le TRI est le taux qui annule la VAN."
            ),
            (
                "📗 Chapitre 2 : Lecture & Diagnostic des États Financiers (Normes IFRS / NCT)",
                "L'analyse financière s'articule autour de trois documents clés : le Bilan (patrimoine actif/passif), l'État de Résultat (formation du bénéfice net) et l'État des Flux de Trésorerie (exploitation, investissement, financement). Les ratios essentiels sont le ROE (Résultat Net / Capitaux Propres), le ROA (Résultat Net / Actif Total), la marge nette, le ratio d'endettement (Dettes Financières / Capitaux Propres) et le Besoin en Fonds de Roulement (BFR = Stocks + Créances Clients - Dettes Fournisseurs)."
            ),
            (
                "📙 Chapitre 3 : Marchés Obligataires & Bons du Trésor Assimilables (BTA)",
                "Une obligation est un titre de créance caractérisé par sa valeur nominale, son taux facial (coupon), sa maturité et son taux de rendement à l'échéance (YTM). Lorsque les taux du marché montent, le prix des obligations existantes baisse. La Duration de Macaulay mesure la durée de vie moyenne pondérée des flux, et la Duration Modifiée estime la variation en pourcentage du prix pour une variation de 1 % des taux."
            ),
            (
                "📕 Chapitre 4 : Organisation & Réglementation de la Bourse de Tunis (BVMT / CMF)",
                "La place financière de Tunis s'articule autour de trois piliers : la BVMT (entreprise de marché assurant la cotation centralisée et le calcul du TUNINDEX), le Conseil du Marché Financier (CMF, autorité de régulation et de protection de l'épargne) et Tunisie Clearing (dépositaire central). Chaque transaction supporte une commission d'intermédiation (autour de 0,6 % HT) et les dividendes sont soumis à une retenue à la source standard de 10 %."
            )
        ],
        "references": [
            ("CFA Institute — Quantitative Methods & Financial Statement Analysis (Level I Curriculum)", "Référentiel international officiel sur l'actualisation, les statistiques descriptives et l'analyse comptable."),
            ("Pierre Vernimmen — Finance d'Entreprise (Dalloz)", "Ouvrage de référence francophone sur le diagnostic financier, le BFR, la rentabilité et la structure financière."),
            ("Loi n° 94-117 portant réorganisation du marché financier & Règlement Général de la BVMT", "Textes fondamentaux régissant la cotation, l'information financière et la protection des investisseurs en Tunisie."),
            ("Banque Centrale de Tunisie (BCT) — Statistiques Financières & Rapports Annuels", "Données macroéconomiques de référence (taux directeur, inflation IPC, masse monétaire et émissions BTA).")
        ]
    },
    2: {
        "titre": "Bibliothèque Académique — CFA Level II (Évaluation d'Actifs, DCF & Dérivés)",
        "fiches": [
            (
                "📘 Chapitre 1 : Modèles d'Actualisation des Dividendes (DDM & Gordon-Shapiro)",
                "La valeur intrinsèque d'une action correspond à la valeur actuelle de ses flux futurs pour l'actionnaire. Dans le modèle de Gordon-Shapiro, P0 = D1 / (k - g), où D1 = D0(1+g) est le dividende attendu l'année prochaine, k le coût des fonds propres et g le taux de croissance perpétuel. Le taux de croissance soutenable s'estime par g = ROE × (1 - Taux de distribution). Pour les entreprises en forte croissance initiale, on utilise un modèle DDM à deux ou trois phases."
            ),
            (
                "📗 Chapitre 2 : Valorisation par les Flux de Trésorerie Disponibles (DCF / FCFF)",
                "La méthode DCF évalue la Valeur d'Entreprise (VE) en actualisant les Free Cash Flows to the Firm (FCFF = EBIT(1-IS) + Amortissements - CAPEX - ΔBFR) au Coût Moyen Pondéré du Capital (WACC). La valeur terminale représente souvent plus de 60 % de la valorisation totale et exige une grande rigueur sur le choix de g perpétuel. On déduit ensuite la dette nette (Dette Totale - Trésorerie) pour obtenir la valeur des fonds propres."
            ),
            (
                "📙 Chapitre 3 : Modèle MEDAF (CAPM) & Multiples Sectoriels BVMT",
                "Selon le MEDAF, E(Ri) = Rf + βi × [E(Rm) - Rf]. Le Bêta mesure la sensibilité historique du titre par rapport au TUNINDEX. En complément des méthodes intrinsèques, l'évaluation par les comparables utilise le PER, le P/B (privilégié pour les banques et assurances tunisiennes) et le multiple VE/EBITDA (indépendant de la structure d'endettement)."
            ),
            (
                "📕 Chapitre 4 : Produits Dérivés & Couverture du Risque de Change (TND / EUR / USD)",
                "Les contrats à terme (Forwards / Futures) et les options (Call, Put) permettent aux entreprises cotées de verrouiller leurs marges face aux fluctuations des devises. Par parité des taux d'intérêt couverte, le cours à terme Forward = Spot × (1 + r_domestique) / (1 + r_étrangère)."
            )
        ],
        "references": [
            ("CFA Institute — Equity Valuation, Corporate Issuers & Derivatives (Level II Curriculum)", "Méthodologies avancées d'évaluation intrinsèque (DCF, DDM, Residual Income) et valorisation des options."),
            ("Aswath Damodaran — Investment Valuation (Wiley)", "La bible mondiale de l'évaluation d'entreprises, de l'estimation des primes de risque et des multiples sectoriels."),
            ("Brealey, Myers & Allen — Principes de Gestion Financière (Pearson)", "Référence académique sur le MEDAF, le coût du capital (WACC) et la structure optimale du capital."),
            ("Bulletins Officiels & Notes d'Opérations (Visas CMF / BVMT)", "Prospectus d'introduction en bourse et d'augmentation de capital publiés sur la place de Tunis.")
        ]
    },
    3: {
        "titre": "Bibliothèque Académique — CFA Level III (Gestion de Portefeuille, UCITS & Risque)",
        "fiches": [
            (
                "📘 Chapitre 1 : Théorie Moderne du Portefeuille & Frontière Efficiente de Markowitz",
                "Harry Markowitz démontre que le risque d'un portefeuille ne dépend pas seulement de la volatilité individuelle des titres, mais surtout de leur covariance (corrélation). En combinant des actifs imparfaitement corrélés sur la BVMT, on trace la Frontière Efficiente qui maximise le rendement espéré pour chaque niveau de risque. Le portefeuille tangent (maximisant le Ratio de Sharpe) représente l'allocation optimale risquée."
            ),
            (
                "📗 Chapitre 2 : Gestion Institutionnelle & Contraintes Prudentielles UCITS (5/10/40)",
                "Les fonds de placement collectifs (OPCVM) et portefeuilles institutionnels obéissent à des règles strictes de dispersion des risques : aucune ligne ne peut excéder 10 % de l'actif net, et le cumul des positions comprises entre 5 % et 10 % ne doit pas dépasser 40 % du portefeuille total. L'évaluation de la liquidité quotidienne est cruciale sur un marché émergent."
            ),
            (
                "📙 Chapitre 3 : Ingénierie Patrimoniale & Fiscalité Tunisienne (CTO vs CEA)",
                "L'investisseur tunisien arbitre entre le Compte Titres Ordinaire (CTO, liquidité totale sans contrainte de durée) et le Compte Épargne en Actions (CEA, offrant un avantage fiscal significatif à l'impôt sur le revenu sous réserve de blocage légal des fonds et d'une allocation minimale en actions cotées)."
            ),
            (
                "📕 Chapitre 4 : Gestion des Risques Extrêmes (VaR, Stress Tests) & Finance Comportementale",
                "La Value at Risk (VaR) estime la perte maximale probable sur un horizon donné avec un intervalle de confiance (95 % ou 99 %). Elle est complétée par les simulations de Monte Carlo et l'analyse du Drawdown maximal. Enfin, la finance comportementale prévient les biais cognitifs (aversion aux pertes, excès de confiance, effet moutonnier) grâce à une discipline d'investissement systématique."
            )
        ],
        "references": [
            ("CFA Institute — Portfolio Management & Wealth Planning (Level III Curriculum)", "Allocation stratégique d'actifs, gestion institutionnelle, mesure de performance et finance comportementale."),
            ("John C. Hull — Gestion des Risques et Institutions Financières (Pearson)", "Ouvrage de référence sur la VaR, les simulations de Monte Carlo, le risque de liquidité et la régulation prudentielle."),
            ("Code de l'IRPP et de l'IS (Tunisie) & Réglementation des OPCVM (CMF)", "Cadre légal régissant le Compte Épargne en Actions (CEA), la fiscalité des plus-values et les ratios prudentiels des SICAV/FCP."),
            ("Daniel Kahneman — Système 1 / Système 2 : Les deux vitesses de la pensée", "Fondements scientifiques de la finance comportementale et des biais de décision sous incertitude.")
        ]
    }
}


def _build_library_polycopie_pdf(level: int) -> bytes:
    import textwrap, unicodedata
    from datetime import datetime
    from fpdf import FPDF

    def _asc(s: str) -> str:
        s = str(s).replace("?", "-").replace("?", "-").replace("?", "x").replace("?", "'")
        return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii").strip()

    lib = LIBRARY_BY_LEVEL.get(level, LIBRARY_BY_LEVEL[1])
    pdf = FPDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_fill_color(11, 25, 44)
    pdf.rect(0, 0, 210, 28, "F")
    pdf.set_fill_color(212, 175, 55)
    pdf.rect(0, 28, 210, 1.5, "F")
    pdf.set_xy(10, 6)
    pdf.set_text_color(212, 175, 55)
    pdf.set_font("Symbol", "", 18)
    pdf.cell(4.5, 9, "b", new_x="RIGHT", new_y="TOP")
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(14.5, 9, "TAQ", new_x="RIGHT", new_y="TOP")
    pdf.set_text_color(16, 185, 129)
    pdf.cell(11, 9, ".AI", new_x="RIGHT", new_y="TOP")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.cell(0, 9, f"  |  ACADEMIE FINANCE & BOURSE - CFA LEVEL {level}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(10)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.set_text_color(203, 213, 225)
    pdf.cell(0, 6, f"Support Pedagogique Officiel | www.btaq.tn | Edition : {datetime.now().strftime('%d/%m/%Y')}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(8)

    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(11, 25, 44)
    for seg in textwrap.wrap(_asc(lib["titre"]), width=82):
        pdf.set_x(10); pdf.cell(0, 7, seg, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    for chap_t, chap_txt in lib["fiches"]:
        pdf.set_font("Helvetica", "B", 10.5)
        pdf.set_text_color(11, 25, 44)
        for seg in textwrap.wrap(_asc(chap_t), width=85):
            pdf.set_x(10); pdf.cell(0, 6.5, seg, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(30, 41, 59)
        for seg in textwrap.wrap(_asc(chap_txt), width=92):
            pdf.set_x(10); pdf.cell(0, 5.5, seg, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)

    pdf.ln(4)
    pdf.set_draw_color(212, 175, 55)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(2)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(100, 116, 139)
    pdf.set_x(10)
    pdf.cell(0, 5, "2026 bTAQ.AI - 01 Rue 13 Aout 1956, Carthage Byrsa, 2025 Tunis | www.btaq.tn | contact@btaq.tn", new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def render_cfa_library_tab(unlocked_level: int):
    st.markdown("###### 📖 Bibliothèque Académique Ciblée par Niveau CFA (Cours Approfondis & Bibliographie)")
    st.caption("Supports de révision structurés, références académiques internationales et textes réglementaires tunisiens (CMF / BCT / BVMT).")
    sel_lib_lvl = st.radio("Choisissez le niveau de la bibliothèque :", list(range(1, 4)), format_func=lambda x: f"{'🔓' if x <= unlocked_level else '🔒'} Bibliothèque CFA Level {x}", horizontal=True, key="lib_lvl_radio")
    if sel_lib_lvl > unlocked_level:
        st.warning(f"🔒 **Bibliothèque Level {sel_lib_lvl} verrouillée :** Validez d'abord l'examen du **CFA Level {sel_lib_lvl - 1}** (seuil 50/60) pour accéder aux supports de cours et références du Level {sel_lib_lvl}.")
        return
    lib = LIBRARY_BY_LEVEL[sel_lib_lvl]
    col_h1, col_h2 = st.columns([3, 1.4])
    col_h1.markdown(f"##### {lib['titre']}")
    col_h2.download_button(f"📥 Polycopié PDF Level {sel_lib_lvl}", data=_build_library_polycopie_pdf(sel_lib_lvl), file_name=f"Polycopie_CFA_Level_{sel_lib_lvl}_BVMT.pdf", mime="application/pdf", type="primary", width='stretch')
    for chap_t, chap_txt in lib["fiches"]:
        with st.expander(chap_t, expanded=True):
            st.write(chap_txt)
    st.divider()
    st.markdown("##### 📚 Bibliothèque Académique, Réglementaire & PFE (Spécial Étudiants & Chercheurs BVMT)")
    t_reg, t_cfa, t_quant, t_pfe = st.tabs([
        "🏛️ Droit & Réglementation BVMT",
        "🎓 Manuels CFA & Corporate",
        "📊 Finance Quant & Python",
        "🚀 Sujets PFE & Formules Clés"
    ])
    with t_reg:
        for b_t, b_d in [
            ("Loi n° 94-117 du 14 novembre 1994 — Réorganisation du Marché Financier", "Texte fondateur : statut de la BVMT, missions du CMF, intermédiaires en bourse et protection de l'épargne."),
            ("Règlement Général de la Bourse des Valeurs Mobilières de Tunis (BVMT)", "Admission à la cote (Marché Principal & Alternatif), carnet d'ordres central, fixing vs continu et seuils de réservation."),
            ("Règlement Général du Conseil du Marché Financier (CMF)", "Obligations d'information financière, franchissements de seuils (5 %, 10 %, 20 %, 33 %, 50 %), OPA et OPR."),
            ("Régime Fiscal du Compte Épargne en Actions (CEA) — Code IRPP/IS", "Déduction fiscale des versements CEA, règle minimale de 80 % en actions cotées BVMT et blocage de 5 ans."),
            ("Banque Centrale de Tunisie (BCT) — Rapports Annuels & Statistiques Monétaires", "Séries historiques du TMM, taux directeur, inflation (IPC) et émissions de Bons du Trésor Assimilables (BTA).")
        ]:
            with st.container(border=True):
                st.markdown(f"**{b_t}**")
                st.caption(b_d)
    with t_cfa:
        for b_t, b_d in [
            ("CFA Institute — Curriculum Officiel (Levels I, II & III)", "Quantitative Methods, Financial Statement Analysis, Equity Valuation, Fixed Income et Portfolio Management."),
            ("Pierre Vernimmen — Finance d'Entreprise (Dalloz)", "Diagnostic financier, analyse des flux de trésorerie, BFR, rentabilité économique/financière et structure du capital."),
            ("Brealey, Myers & Allen — Principes de Gestion Financière (Pearson)", "Coût moyen pondéré du capital (WACC), actualisation des flux (DCF), politique de dividende et choix d'investissement."),
            ("Bodie, Kane & Marcus — Investments (McGraw-Hill)", "Théorie moderne du portefeuille (Markowitz), MEDAF / CAPM, modèle APT et efficience des marchés financiers."),
            ("John C. Hull — Options, Futures et autres actifs dérivés (Pearson)", "Valorisation des produits dérivés, modèles binomiaux et Black-Scholes, taux d'intérêt et gestion des risques.")
        ]:
            with st.container(border=True):
                st.markdown(f"**{b_t}**")
                st.caption(b_d)
    with t_quant:
        for b_t, b_d in [
            ("Yves Hilpisch — Python for Finance : Mastering Data-Driven Finance (O'Reilly)", "Calcul des rendements logarithmiques, frontière efficiente de Markowitz, simulation Monte Carlo et backtesting."),
            ("Ruey S. Tsay — Analysis of Financial Time Series (Wiley)", "Modélisation économétrique des séries boursières : stationnarité, ARIMA, modèles ARCH / GARCH et volatilité."),
            ("Philippe Jorion — Value at Risk : The New Benchmark for Managing Financial Risk", "Calcul de la VaR (paramétrique, historique, Monte Carlo), Expected Shortfall (CVaR) et stress-testing.")
        ]:
            with st.container(border=True):
                st.markdown(f"**{b_t}**")
                st.caption(b_d)
    with t_pfe:
        st.info("💡 **Astuce Ambassadeur :** Utilisez les données réelles et simulateurs de **βTAQ.AI** pour illustrer la partie empirique de votre PFE !")
        for p_t, p_d in [
            ("📌 Sujet PFE 1 : Optimisation de Portefeuille sous Contraintes sur le TUNINDEX", "Comparaison entre portefeuille équipondéré, tangence de Markowitz (Sharpe max) et parité des risques sur la BVMT. → *Onglet Portefeuille.*"),
            ("📌 Sujet PFE 2 : Sensibilité des Valeurs Bancaires Tunisiennes aux Variations du TMM", "Impact économétrique des décisions de politique monétaire de la BCT sur les marges et cours bancaires. → *Statistiques Sectorielles.*"),
            ("📌 Sujet PFE 3 : Gestion du Risque Extrême (VaR & CVaR) et Ordres Stop Évolutifs sur la BVMT", "Efficacité des ordres Trailing Stop et du Dollar-Cost Averaging (DCA) face aux cycles du marché tunisien. → *Compte Virtuel.*"),
            ("📌 Sujet PFE 4 : Politique de Dividendes et Réaction des Cours (Étude d'Événements)", "Mesure des rendements anormaux autour du détachement de dividende (SFBT, BIAT, ATTIJARI, DELICE). → *Analyse Fondamentale.*")
        ]:
            with st.container(border=True):
                st.markdown(f"**{p_t}**")
                st.markdown(p_d)

    st.markdown("###### 📚 Références Spécifiques au Niveau Sélectionné")
    for ref_t, ref_d in lib["references"]:
        with st.container(border=True):
            st.markdown(f"**{ref_t}**")
            st.caption(ref_d)

def _ensure_base_library_pdfs(doc_dir: str):
    docs = {
        "Guide_Fiscal_CEA_CTO_Tunisie.pdf": ("GUIDE FISCAL CEA & CTO TUNISIE", ["1. CEA : deduction IRPP jusqu'a 100 000 TND/an, min 60 % actions cotees, blocage 5 ans.", "2. CTO : aucune contrainte de blocage, retenue a la source 10 % sur dividendes."]),
        "Reglement_General_BVMT_Cotation.pdf": ("REGLEMENT GENERAL BVMT", ["1. Seance : Pre-ouverture 08h30-09h00, Continu 09h00-14h00, Cloture 14h05.", "2. Seuils de reservation : +/- 6,09 % max par seance."]),
        "Loi_94_117_Marche_Financier_CMF.pdf": ("LOI 94-117 & CMF TUNISIE", ["1. CMF : regulation du marche financier et protection de l'epargne.", "2. Compensation : Tunisie Clearing (STICODEVAM)."]),
        "Normes_OPCVM_UCITS_5_10_40.pdf": ("NORMES UCITS (5/10/40)", ["1. Max 10 % par emetteur et cumul des lignes > 5 % plafonne a 40 %."]),
        "BCT_Politique_Monetaire_TMM.pdf": ("BCT - POLITIQUE MONETAIRE & TMM", ["1. Loi 2016-35 : stabilite des prix, taux directeur BCT et TMM."]),
        "BCT_Reglementation_Changes.pdf": ("BCT - REGLEMENTATION DES CHANGES", ["1. Comptes en devises et dinars convertibles pour investisseurs."])
    }
    for fn, (tit, lns) in docs.items():
        fp = os.path.join(doc_dir, fn)
        if not os.path.exists(fp):
            pdf = FPDF(); pdf.add_page(); pdf.set_font("Helvetica", "B", 13); pdf.cell(0, 10, tit, ln=True); pdf.ln(3); pdf.set_font("Helvetica", "", 10)
            for l in lns: pdf.set_x(10); pdf.multi_cell(0, 6, _clean_pdf_txt(l)); pdf.ln(1)
            pdf.output(fp)

def _sync_official_portals_pdfs(doc_dir: str):
    import urllib.request, urllib.parse, re, ssl
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    imp = 0
    for pfx, url in [("BVMT", "https://tunis-stockexchange.com"), ("CMF", "https://cmf.tn"), ("BCT", "https://www.bct.gov.tn/bct/siteprod/index.jsp")]:
        try:
            html = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=8, context=ctx).read().decode("utf-8", errors="ignore")
            for href in re.findall(r"""href=["']([^"']+[.]pdf[^"']*)["']""", html, re.I):
                furl = urllib.parse.urljoin(url, href); fn = os.path.basename(urllib.parse.urlparse(furl).path); dst = os.path.join(doc_dir, f"{pfx}_{fn}")
                if fn.lower().endswith(".pdf") and not os.path.exists(dst):
                    data = urllib.request.urlopen(urllib.request.Request(furl, headers={"User-Agent": "Mozilla/5.0"}), timeout=10, context=ctx).read()
                    if data[:4] == b"%PDF" and len(data) > 2000: open(dst, "wb").write(data); imp += 1
        except Exception: pass
    return f"{imp} document(s) importe(s)." if imp else "Bibliotheque locale a jour."

def render_library_documents_and_glossary(is_admin: bool = False):
    import urllib.parse
    doc_dir = os.path.join("data", "library_docs"); os.makedirs(doc_dir, exist_ok=True); _ensure_base_library_pdfs(doc_dir)
    termes = [
        ("CMF (Conseil du Marche Financier)", "Autorite publique tunisienne de regulation du marche financier (cmf.tn)."),
        ("BVMT (Bourse de Tunis)", "Gestionnaire de la cote officielle (tunis-stockexchange.com) et des indices Tunindex."),
        ("BCT (Banque Centrale de Tunisie)", "Institution d'emission (bct.tn) pilotant le taux directeur et le TMM."),
        ("CEA (Compte Epargne en Actions)", "Deduction fiscale IRPP jusqu'a 100 000 DT/an, min 60 % actions cotees, blocage 5 ans."),
        ("CTO (Compte Titres Ordinaire)", "Compte boursier standard sans blocage ; retenue a la source 10 % sur dividendes."),
        ("Seuils de reservation BVMT", "Variation maximale quotidienne de +/- 6,09 % autour du cours de reference."),
        ("TMM (Taux du Marche Monetaire)", "Taux de reference publie par la BCT servant de taux sans risque."),
        ("Norme UCITS (5/10/40)", "Max 10 % par emetteur et cumul des lignes > 5 % plafonne a 40 %.")
    ]
    st.markdown("---")
    st.markdown("###### 🔎 Recherche Unifiée (1. Bibliothèque Locale → 2. Portails Tunisiens → 3. Bases Mondiales)")
    q_uni = st.text_input("Rechercher un document, texte réglementaire ou concept :", placeholder="Ex: pdf bct, cea, cmf, tunindex, capm...", key="lib_search_cascade")
    if q_uni.strip():
        toks = [w.lower() for w in q_uni.strip().split() if w.lower() not in ("pdf", "doc", "le", "la", "les", "de", "du", "des")] or [w.lower() for w in q_uni.strip().split()]
        mpdfs = [p for p in sorted(os.listdir(doc_dir)) if p.lower().endswith(".pdf") and any(t in p.lower() for t in toks)]
        mterms = [(tt, dd) for tt, dd in termes if any(t in tt.lower() or t in dd.lower() for t in toks)]
        st.markdown(f"**1️⃣ Bibliothèque Locale ({len(mpdfs)} PDF · {len(mterms)} définitions) :**")
        for fn in mpdfs:
            c1, c2 = st.columns([3.5, 1]); c1.markdown(f"📄 **{fn}**")
            c2.download_button("⬇️ Télécharger", data=open(os.path.join(doc_dir, fn), "rb").read(), file_name=fn, mime="application/pdf", key=f"udl_{fn}", width='stretch')
        for tt, dd in mterms:
            with st.container(border=True): st.markdown(f"📘 **{tt}**"); st.caption(dd)
        if not mpdfs and not mterms: st.warning("Aucun résultat local. Recherche directe sur les sources nationales et mondiales :")
        qe = urllib.parse.quote_plus(q_uni.strip())
        cl, cm = st.columns(2)
        with cl:
            st.markdown("**2️⃣ Portails Officiels Tunisiens :**")
            st.link_button("🏛️ Rechercher sur BVMT", f"https://google.com+{qe}", width='stretch')
            st.link_button("⚖️ Rechercher sur CMF", f"https://google.com+{qe}", width='stretch')
            st.link_button("🏦 Rechercher sur BCT", f"https://google.com+{qe}", width='stretch')
        with cm:
            st.markdown("**3️⃣ Bases Mondiales & Académiques :**")
            st.link_button("🎓 Rechercher sur CFA Institute", f"https://google.com+{qe}", width='stretch')
            st.link_button("📚 Rechercher sur Google Scholar", f"https://google.com{qe}", width='stretch')
            st.link_button("🌍 Rechercher sur Banque Mondiale", f"https://banquemondiale.org{qe}", width='stretch')

    t1, t2, t3 = st.tabs(["📂 Documents Officiels & PDF (BVMT / CMF / BCT)", "📖 Glossaire Boursier & Fiscal", "🔗 Liens Utiles & Références"])
    with t1:
        if is_admin:
            c1, c2 = st.columns([1.8, 2.2])
            if c1.button("🔄 Synchroniser (BVMT / CMF / BCT)", type="primary", width='stretch', key="btn_sync_lib"):
                with st.spinner("Synchronisation..."): st.info(_sync_official_portals_pdfs(doc_dir))
            up = c2.file_uploader("Importer PDF", type=["pdf"], key="lib_up_pdf", label_visibility="collapsed")
            if up: open(os.path.join(doc_dir, up.name), "wb").write(up.getbuffer()); st.success(f"'{up.name}' ajouté.")
        for fn in sorted([f for f in os.listdir(doc_dir) if f.lower().endswith(".pdf")]):
            c1, c2 = st.columns([3.5, 1]); c1.markdown(f"📄 **{fn}**")
            c2.download_button("⬇️ Télécharger", data=open(os.path.join(doc_dir, fn), "rb").read(), file_name=fn, mime="application/pdf", key=f"dl_{fn}", width='stretch')
    with t2:
        for tt, dd in termes:
            with st.container(border=True): st.markdown(f"**{tt}**"); st.caption(dd)
    with t3:
        liens = [
            ("🏛️ Bourse de Tunis (BVMT)", "Portail officiel : cours, bulletins et indices Tunindex.", "https://tunis-stockexchange.com"),
            ("⚖️ Conseil du Marché Financier (CMF)", "Réglementation boursière, visas et communiqués.", "https://cmf.tn"),
            ("🏦 Banque Centrale de Tunisie (BCT)", "Taux directeur, TMM et statistiques monétaires.", "https://www.bct.gov.tn/bct/siteprod/index.jsp"),
            ("📊 Institut National de la Statistique (INS)", "Inflation (IPC) et indicateurs macroéconomiques.", "https://ins.tn"),
            ("🎓 CFA Institute", "Référentiel officiel CFA Levels I, II & III.", "https://cfainstitute.org"),
            ("📈 Prof. Aswath Damodaran (NYU Stern)", "Base mondiale de valorisation et primes de risque.", "https://nyu.edu"),
            ("🌍 Banque Mondiale — Tunisie", "Indicateurs économiques et financiers sur la Tunisie.", "https://banquemondiale.org")
        ]
        for tl, dl, ul in liens:
            with st.container(border=True):
                cl1, cl2 = st.columns([3.5, 1.2]); cl1.markdown(f"**{tl}**"); cl1.caption(dl); cl2.link_button("↗️ Ouvrir", ul, width='stretch')

def render_cfa_library_tab(unlocked_level: int):
    st.markdown("###### 📖 Bibliothèque Académique Ciblée par Niveau CFA (Cours Approfondis & Bibliographie)")
    st.caption("Supports de révision structurés, références académiques internationales et textes réglementaires tunisiens (CMF / BCT / BVMT).")
    sel_lib_lvl = st.radio("Choisissez le niveau de la bibliothèque :", list(range(1, 4)), format_func=lambda x: f"{'🔓' if x <= unlocked_level else '🔒'} Bibliothèque CFA Level {x}", horizontal=True, key="lib_lvl_radio")
    if sel_lib_lvl > unlocked_level:
        st.warning(f"🔒 **Bibliothèque Level {sel_lib_lvl} verrouillée :** Validez d'abord l'examen du **CFA Level {sel_lib_lvl - 1}** (seuil 50/60) pour accéder aux supports de cours et références du Level {sel_lib_lvl}.")
        return
    lib = LIBRARY_BY_LEVEL[sel_lib_lvl]
    col_h1, col_h2 = st.columns([3, 1.4])
    col_h1.markdown(f"##### {lib['titre']}")
    col_h2.download_button(f"📥 Polycopié PDF Level {sel_lib_lvl}", data=_build_library_polycopie_pdf(sel_lib_lvl), file_name=f"Polycopie_CFA_Level_{sel_lib_lvl}_BVMT.pdf", mime="application/pdf", type="primary", width='stretch')
    for chap_t, chap_txt in lib["fiches"]:
        with st.expander(chap_t, expanded=True):
            st.write(chap_txt)
    st.divider()
    st.markdown("##### 📚 Bibliothèque Académique, Réglementaire & PFE (Spécial Étudiants & Chercheurs BVMT)")
    t_reg, t_cfa, t_quant, t_pfe = st.tabs([
        "🏛️ Droit & Réglementation BVMT",
        "🎓 Manuels CFA & Corporate",
        "📊 Finance Quant & Python",
        "🚀 Sujets PFE & Formules Clés"
    ])
    with t_reg:
        for b_t, b_d in [
            ("Loi n° 94-117 du 14 novembre 1994 — Réorganisation du Marché Financier", "Texte fondateur : statut de la BVMT, missions du CMF, intermédiaires en bourse et protection de l'épargne."),
            ("Règlement Général de la Bourse des Valeurs Mobilières de Tunis (BVMT)", "Admission à la cote (Marché Principal & Alternatif), carnet d'ordres central, fixing vs continu et seuils de réservation."),
            ("Règlement Général du Conseil du Marché Financier (CMF)", "Obligations d'information financière, franchissements de seuils (5 %, 10 %, 20 %, 33 %, 50 %), OPA et OPR."),
            ("Régime Fiscal du Compte Épargne en Actions (CEA) — Code IRPP/IS", "Déduction fiscale des versements CEA, règle minimale de 80 % en actions cotées BVMT et blocage de 5 ans."),
            ("Banque Centrale de Tunisie (BCT) — Rapports Annuels & Statistiques Monétaires", "Séries historiques du TMM, taux directeur, inflation (IPC) et émissions de Bons du Trésor Assimilables (BTA).")
        ]:
            with st.container(border=True):
                st.markdown(f"**{b_t}**")
                st.caption(b_d)
    with t_cfa:
        for b_t, b_d in [
            ("CFA Institute — Curriculum Officiel (Levels I, II & III)", "Quantitative Methods, Financial Statement Analysis, Equity Valuation, Fixed Income et Portfolio Management."),
            ("Pierre Vernimmen — Finance d'Entreprise (Dalloz)", "Diagnostic financier, analyse des flux de trésorerie, BFR, rentabilité économique/financière et structure du capital."),
            ("Brealey, Myers & Allen — Principes de Gestion Financière (Pearson)", "Coût moyen pondéré du capital (WACC), actualisation des flux (DCF), politique de dividende et choix d'investissement."),
            ("Bodie, Kane & Marcus — Investments (McGraw-Hill)", "Théorie moderne du portefeuille (Markowitz), MEDAF / CAPM, modèle APT et efficience des marchés financiers."),
            ("John C. Hull — Options, Futures et autres actifs dérivés (Pearson)", "Valorisation des produits dérivés, modèles binomiaux et Black-Scholes, taux d'intérêt et gestion des risques.")
        ]:
            with st.container(border=True):
                st.markdown(f"**{b_t}**")
                st.caption(b_d)
    with t_quant:
        for b_t, b_d in [
            ("Yves Hilpisch — Python for Finance : Mastering Data-Driven Finance (O'Reilly)", "Calcul des rendements logarithmiques, frontière efficiente de Markowitz, simulation Monte Carlo et backtesting."),
            ("Ruey S. Tsay — Analysis of Financial Time Series (Wiley)", "Modélisation économétrique des séries boursières : stationnarité, ARIMA, modèles ARCH / GARCH et volatilité."),
            ("Philippe Jorion — Value at Risk : The New Benchmark for Managing Financial Risk", "Calcul de la VaR (paramétrique, historique, Monte Carlo), Expected Shortfall (CVaR) et stress-testing.")
        ]:
            with st.container(border=True):
                st.markdown(f"**{b_t}**")
                st.caption(b_d)
    with t_pfe:
        st.info("💡 **Astuce Ambassadeur :** Utilisez les données réelles et simulateurs de **βTAQ.AI** pour illustrer la partie empirique de votre PFE !")
        for p_t, p_d in [
            ("📌 Sujet PFE 1 : Optimisation de Portefeuille sous Contraintes sur le TUNINDEX", "Comparaison entre portefeuille équipondéré, tangence de Markowitz (Sharpe max) et parité des risques sur la BVMT. → *Onglet Portefeuille.*"),
            ("📌 Sujet PFE 2 : Sensibilité des Valeurs Bancaires Tunisiennes aux Variations du TMM", "Impact économétrique des décisions de politique monétaire de la BCT sur les marges et cours bancaires. → *Statistiques Sectorielles.*"),
            ("📌 Sujet PFE 3 : Gestion du Risque Extrême (VaR & CVaR) et Ordres Stop Évolutifs sur la BVMT", "Efficacité des ordres Trailing Stop et du Dollar-Cost Averaging (DCA) face aux cycles du marché tunisien. → *Compte Virtuel.*"),
            ("📌 Sujet PFE 4 : Politique de Dividendes et Réaction des Cours (Étude d'Événements)", "Mesure des rendements anormaux autour du détachement de dividende (SFBT, BIAT, ATTIJARI, DELICE). → *Analyse Fondamentale.*")
        ]:
            with st.container(border=True):
                st.markdown(f"**{p_t}**")
                st.markdown(p_d)

    st.markdown("###### 📚 Références Spécifiques au Niveau Sélectionné")
    for ref_t, ref_d in lib["references"]:
        with st.container(border=True):
            st.markdown(f"**{ref_t}**")
            st.caption(ref_d)
    render_library_documents_and_glossary(is_admin=(st.session_state.get("auth_user", {}).get("role") == "admin"))
