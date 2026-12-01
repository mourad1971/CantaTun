# Rapport d'inspection – bvmt_app
Généré le 27/11/2026 à 21:34 – dossier : C:\Users\DELL\Desktop\bvmt_app\bvmt_app

**Résumé :** ÉLEVÉ : 1 | MOYEN : 4 | FAIBLE : 29 | INFO : 7

## Carte des fichiers
- ai_engine.py : 118 lignes, 2 fonctions
- analytics.py : 245 lignes, 14 fonctions, dépend de : db
- app.py : 1885 lignes, 17 fonctions, dépend de : ai_engine, analytics, auth_manager, db, db_manager, db_security, import_data, market_sync, messaging, portfolio, screening, virtual_portfolio
- auth_manager.py : 289 lignes, 18 fonctions
- bvmt_eod_updater.py : 176 lignes, 5 fonctions, dépend de : db
- bvmt_fundamentals_updater.py : 128 lignes, 4 fonctions, dépend de : db
- config_sources.py : 49 lignes, 0 fonctions
- connectors/__init__.py : 1 lignes, 0 fonctions
- connectors/opcvm_connector.py : 51 lignes, 1 fonctions, dépend de : config_sources
- connectors/paid_apis.py : 36 lignes, 2 fonctions, dépend de : config_sources
- daily_sync.py : 94 lignes, 1 fonctions, dépend de : market_sync
- db.py : 50 lignes, 1 fonctions
- db_manager.py : 37 lignes, 4 fonctions
- db_security.py : 107 lignes, 3 fonctions
- fetch_yahoo.py : 120 lignes, 4 fonctions, dépend de : import_data
- import_data.py : 158 lignes, 7 fonctions, dépend de : db
- make_demo_data.py : 20 lignes, 0 fonctions
- market_sync.py : 205 lignes, 10 fonctions
- messaging.py : 239 lignes, 4 fonctions, dépend de : screening
- portfolio.py : 76 lignes, 6 fonctions, dépend de : db
- screening.py : 64 lignes, 3 fonctions, dépend de : analytics
- virtual_portfolio.py : 277 lignes, 6 fonctions

## Sécurité du code
- [ÉLEVÉ] Requête SQL construite par assemblage de texte  (auth_manager.py:243)
    Pourquoi : Risque d'injection SQL si une valeur vient de l'utilisateur ou d'un fichier.
    Correctif : Utiliser des paramètres : execute("... WHERE x = ?", (valeur,)).
- [MOYEN] HTML assemblé avec des valeurs variables (unsafe_allow_html) × 2  (app.py: lignes 317, 441)
    Pourquoi : Si une valeur vient de la base, d'un fichier importé ou d'un champ saisi, elle peut injecter du code dans la page.
    Correctif : Appliquer html.escape(valeur) à tout texte non maîtrisé avant de l'insérer dans le HTML.
- [FAIBLE] Erreur ignorée en silence  (app.py:204)
    Pourquoi : Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.
    Correctif : Au minimum, afficher ou enregistrer l'erreur.
- [FAIBLE] Erreur ignorée en silence  (app.py:223)
    Pourquoi : Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.
    Correctif : Au minimum, afficher ou enregistrer l'erreur.
- [FAIBLE] Erreur ignorée en silence  (app.py:234)
    Pourquoi : Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.
    Correctif : Au minimum, afficher ou enregistrer l'erreur.
- [FAIBLE] Erreur ignorée en silence  (app.py:273)
    Pourquoi : Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.
    Correctif : Au minimum, afficher ou enregistrer l'erreur.
- [FAIBLE] Erreur ignorée en silence  (app.py:633)
    Pourquoi : Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.
    Correctif : Au minimum, afficher ou enregistrer l'erreur.
- [FAIBLE] Erreur ignorée en silence  (app.py:737)
    Pourquoi : Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.
    Correctif : Au minimum, afficher ou enregistrer l'erreur.
- [FAIBLE] Erreur ignorée en silence  (app.py:1166)
    Pourquoi : Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.
    Correctif : Au minimum, afficher ou enregistrer l'erreur.
- [FAIBLE] Erreur ignorée en silence  (app.py:1592)
    Pourquoi : Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.
    Correctif : Au minimum, afficher ou enregistrer l'erreur.
- [FAIBLE] Erreur ignorée en silence  (app.py:1756)
    Pourquoi : Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.
    Correctif : Au minimum, afficher ou enregistrer l'erreur.
- [FAIBLE] Erreur ignorée en silence  (auth_manager.py:101)
    Pourquoi : Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.
    Correctif : Au minimum, afficher ou enregistrer l'erreur.
- [FAIBLE] Erreur ignorée en silence  (auth_manager.py:189)
    Pourquoi : Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.
    Correctif : Au minimum, afficher ou enregistrer l'erreur.
- [FAIBLE] Erreur ignorée en silence  (auth_manager.py:244)
    Pourquoi : Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.
    Correctif : Au minimum, afficher ou enregistrer l'erreur.
- [FAIBLE] Erreur ignorée en silence  (db_security.py:67)
    Pourquoi : Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.
    Correctif : Au minimum, afficher ou enregistrer l'erreur.
- [FAIBLE] Erreur ignorée en silence  (db_security.py:86)
    Pourquoi : Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.
    Correctif : Au minimum, afficher ou enregistrer l'erreur.
- [FAIBLE] Erreur ignorée en silence  (market_sync.py:65)
    Pourquoi : Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.
    Correctif : Au minimum, afficher ou enregistrer l'erreur.
- [FAIBLE] Erreur ignorée en silence  (messaging.py:13)
    Pourquoi : Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.
    Correctif : Au minimum, afficher ou enregistrer l'erreur.
- [FAIBLE] Erreur ignorée en silence  (messaging.py:88)
    Pourquoi : Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.
    Correctif : Au minimum, afficher ou enregistrer l'erreur.
- [FAIBLE] Erreur ignorée en silence  (screening.py:43)
    Pourquoi : Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.
    Correctif : Au minimum, afficher ou enregistrer l'erreur.
- [INFO] HTML fixe de mise en forme (unsafe_allow_html) × 7  (app.py: lignes 95, 147, 164, 176, 391, 830, 1826)
    Pourquoi : Texte constant : sans risque en soi.
- [INFO] Accès réseau sortant
    Pourquoi : requests (bvmt_eod_updater.py, bvmt_fundamentals_updater.py); urllib (connectors/opcvm_connector.py, connectors/paid_apis.py, market_sync.py); yfinance (fetch_yahoo.py)
    Correctif : Vérifier que ces appels ne se produisent que quand vous le décidez.

## Configuration
- [MOYEN] L'application n'est pas explicitement limitée à votre ordinateur  (.streamlit/config.toml)
    Pourquoi : Sans adresse d'écoute fixée, l'application peut être joignable depuis d'autres appareils du même réseau, et elle n'a aucun mot de passe. (Ignorez ce point si vous la lancez toujours avec --server.address localhost.)
    Correctif : Créer le fichier .streamlit\config.toml dans le dossier de l'application avec :
    [server]
    address = "localhost"
    
    [browser]
    gatherUsageStats = false

## Dépendances
- [FAIBLE] 8 dépendance(s) sans version figée  (requirements.txt)
    Pourquoi : Une réinstallation future peut récupérer une version différente et casser l'application ou introduire du code non vérifié.
    Correctif : Remplacer par les versions exactes installées :
    streamlit==1.67.0
    pandas==3.1.1
    numpy==2.5.5
    plotly==7.2.0
    requests==2.34.2
    beautifulsoup4==4.15.0
    openpyxl==3.1.5
    statsmodels  (version installée introuvable : activez le venv avant l'inspection)
- [FAIBLE] Modules importés mais absents de requirements.txt
    Pourquoi : apscheduler, connectors, yfinance (dépendances indirectes possibles).
    Correctif : Les ajouter s'ils sont utilisés directement.

## Base de données
- [MOYEN] Aucune colonne devise / place de cotation  (data/bvmt.db)
    Pourquoi : Des valeurs en USD, EUR ou TND seraient mélangées sans conversion ; deux places peuvent partager un même ticker.
    Correctif : Ajouter une table companies avec devise et place de cotation, avant d'importer les données BVMT.
- [FAIBLE] Aucune contrainte de validité (CHECK) ni clé étrangère  (data/bvmt.db)
    Pourquoi : La base accepte des valeurs absurdes (quantité négative, sens inconnu, ticker inexistant).
    Correctif : Ajouter des contraintes CHECK (ex. quantity > 0, side IN ('ACHAT','VENTE')).
- [INFO] data/bvmt.db : 400 Ko, intégrité OK  (data/bvmt.db)
    Pourquoi : Tables : companies (78 lignes), prices (3197 lignes), financials (335 lignes), transactions (21 lignes), opcvm (28 lignes), users (4 lignes), payments (0 lignes), app_settings (10 lignes), sync_logs (13 lignes), virtual_accounts (2 lignes), virtual_transactions (7 lignes), user_sessions (0 lignes), support_threads (0 lignes), support_messages (0 lignes), platform_announcements (0 lignes), direct_messages (0 lignes), security_audit_log (3 lignes)
- [INFO] Chiffrement du fichier : non vérifiable ici  (data/bvmt.db)
    Pourquoi : SQLite ne chiffre pas ses fichiers ; protection possible par BitLocker (disque entier).

## Qualité des données
- [FAIBLE] 6 trou(s) de plus de 10 jours dans les séries  (prices)
    Pourquoi : Exemples : BHASS avant 2026-11-26 (59 j); HL avant 2026-10-26 (21 j); SITS avant 2026-10-16 (16 j); SCB avant 2026-10-28 (12 j); SITS avant 2026-11-06 (11 j)
- [FAIBLE] 83 ligne(s) sans nombre d'actions  (financials.shares)
    Pourquoi : BPA, PER et PBR impossibles à calculer.
- [FAIBLE] Transactions sur des valeurs sans cours en base  (transactions)
    Pourquoi : BNAAS
- [INFO] Historique court (moins de 60 séances)  (prices)
    Pourquoi : AL (44 séances), ASSAD (45 séances), AST (32 séances), BHASS (3 séances), BL (58 séances), BTE (52 séances), CELL (51 séances), HL (38 séances), ICF (47 séances), MAG (33 séances), MPBS (58 séances), NBL (55 séances), SCB (41 séances), SITS (12 séances), SMD (38 séances), SOMOC (55 séances), STA (58 séances), STPAP (56 séances), TAIR (49 séances), TINV (48 séances), TLS (59 séances), TRE (56 séances), UBCI (41 séances), UIB (59 séances), WIFAK (54 séances) : indicateurs techniques et corrélations peu fiables.

## Architecture
- [MOYEN] Connexion SQLite ouverte mais jamais fermée  (db.py)
    Pourquoi : Avec sqlite3, « with conn: » valide les écritures mais ne ferme pas la connexion : fuite de connexions et fichier parfois verrouillé sous Windows.
    Correctif : Utiliser contextlib.closing(sqlite3.connect(...)) ou appeler conn.close().
- [FAIBLE] Fonction(s) très longue(s) (> 80 lignes)  (ai_engine.py)
    Pourquoi : run_ai_analysis (92 lignes)
    Correctif : Découper en fonctions plus petites.
- [FAIBLE] Fichier volumineux (1885 lignes)  (app.py)
    Correctif : Le séparer en modules.
- [FAIBLE] Fonction(s) très longue(s) (> 80 lignes)  (messaging.py)
    Pourquoi : render_messaging_page (141 lignes)
    Correctif : Découper en fonctions plus petites.
- [FAIBLE] Fonction(s) très longue(s) (> 80 lignes)  (virtual_portfolio.py)
    Pourquoi : render_virtual_account_page (174 lignes)
    Correctif : Découper en fonctions plus petites.
- [FAIBLE] Aucun test automatique
    Pourquoi : Les corrections futures risquent de casser des calculs sans qu'on le voie.
    Correctif : Ajouter quelques tests (pytest) sur les calculs : rendement, ROE, positions du portefeuille.
- [INFO] 110 fichier(s) Python de sauvegarde/copie ignorés (5704 Ko)  (analytics_version_stable.py, app_version_stable.py, archives_backup, archives_backups, db_security_version_stable.py, deploy_ready, import_data_version_stable.py, market_sync_version_stable.py, messaging_version_stable.py, screening_version_stable.py, virtual_portfolio_version_stable.py)
    Pourquoi : Ces copies ne sont pas analysées une par une. Pour inspecter l'une d'elles : python inspect_app.py "chemin du dossier".
- [INFO] Fonctions documentées : 15/112
    Correctif : Ajouter une phrase de description par fonction.

## À traiter en priorité
1. [ÉLEVÉ] Requête SQL construite par assemblage de texte
2. [MOYEN] HTML assemblé avec des valeurs variables (unsafe_allow_html) × 2
3. [MOYEN] L'application n'est pas explicitement limitée à votre ordinateur
4. [MOYEN] Aucune colonne devise / place de cotation
5. [MOYEN] Connexion SQLite ouverte mais jamais fermée

Limites : analyse statique et contrôles de base ; ce n'est pas un test d'intrusion.
