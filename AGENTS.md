# AGENTS.md — Règles de Développement & Protection Production (βTAQ.AI / CantaTun)

## 1. Architecture & Environnement Technique
- **Racine projet** : `C:\Users\DELL\Desktop\CantaTun` | **Production** : `https://streamlit.app` (`mourad1971/CantaTun`)
- **Interpréteur Python** : `C:\Users\DELL\OneDrive\bvmt_app\venv\Scripts\python.exe`
- **Base de données** : `data/bvmt.db` (SQLite) — **Interdiction absolue** de supprimer ou réinitialiser les tables existantes sans sauvegarde préalable.
- **Déploiement** : Exclusivement via `sync_cantatun_online.py` après validation syntaxique (`py_compile`) et suppression des fichiers temporaires (`.bak`, scripts de patch).

## 2. Charte Graphique & Identité Corporative
- **Palette stricte** : Bleu Nuit `#0B192C` | Or Financier `#D4AF37` | Fond clair cartes `#FFFFFF` / `#F8FAFC`.
- **Mentions officielles** : `www.btaq.tn` | `01 Rue 13 Août 1956, Carthage Byrsa, 2025 Tunis`.
- **Conformité légale** : Préserver les 16 articles (CMF, CGV Multi-Postes, Publicité B2B, Loi n° 2004-63) dans `legal_footer.py`.

## 3. Invariants Quantitatifs & Règles Métier (Non Négociables)
- **Exclusion des indices** : Toujours filtrer `COALESCE(sector, '') <> 'Indice'` (`PX1`, `PX2`, `TUNINDEX`, `TUNINDEX20`) dans les classements actions et calculs de covariance.
- **Profondeur d'historique (`MIN_JOURS = 40`)** : Toute recommandation, classement (« Valeurs les plus stables », « Palmarès IA Top 10 ») ou optimisation de portefeuille exige **`nb_jours >= 40`**. Si `< 40` en diagnostic unitaire, afficher un avertissement explicite.
- **Liquidité & Filtrage BVMT (`risque_bvmt.py` / `ai_financial_agent.py`)** :
  - Séances sans volume `<= 25 %` | Séances sans variation `<= 45 %` | Volume moyen `>= 5 000 TND/j`.
  - Plafond par position : `<= 20 %` du volume moyen 20 séances et plafond réglementaire UCITS (`<= 10 %` / règle `5/10/40`).
  - Matrice de covariance à lissage partiel (`lambda = 0.4`) en préservant la variance propre.
  - Classement Prudent / Défensif : exiger une dynamique non baissière (`perf_3m >= 0` et `perf_1m >= -0.5`).
- **OPCVM (`opcvm_sync.py`, `opcvm_ui.py`, `opcvm_export.py`)** : Conserver les 108 fonds, classification CMF, filtre éligibilité CEA (`>= 80 %`) et regroupement Excel (`CEA / Mixte / Libre`).

## 4. Workflow ECC (Everything Claude Code)
1. **Planifier avant d'agir** : Identifier les fichiers impactés et vérifier l'indentation avant toute écriture.
2. **Modifications chirurgicales** : Toujours créer une copie `.bak` avant édition, vérifier avec `py_compile`, puis nettoyer les `.bak` avant `sync_cantatun_online.py`.
3. **Sécurité SQLite** : Utiliser systématiquement des requêtes SQL paramétrées (`?`) et ne jamais exposer de clés API, tokens GitHub ou mots de passe en clair.

## 5. Clause Légale Obligatoire (Tous Modules Existants & Futurs)
- **Mention finale systématique** : Tout rapport, diagnostic, simulation, projection ou export (écran Streamlit, PDF, Excel) doit impérativement se terminer par la mention :
  *« Remarque : Ces résultats sont fournis à titre purement indicatif et pédagogique et ne constituent en aucun cas un conseil en investissement personnalisé au sens de la réglementation du Conseil du Marché Financier (CMF). »*
