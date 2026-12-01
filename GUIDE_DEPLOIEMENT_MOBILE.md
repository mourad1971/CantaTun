# Guide de Déploiement en Ligne & Accès Mobile — CantaTun

## 1. Test immédiat sur votre téléphone en réseau local (Wi-Fi)
1. Sur votre PC, lancez : `streamlit run app.py --server.address 0.0.0.0`
2. Repérez votre adresse IP locale (`ipconfig` dans PowerShell -> ex. `192.168.1.25`).
3. Sur le navigateur de votre smartphone (connecté au même Wi-Fi), ouvrez : `http://192.168.1.25:8501`.

## 2. Mise en ligne publique (HTTPS) sur Streamlit Community Cloud (Gratuit) ou VPS
1. Créez un dépôt **privé** sur GitHub et poussez :
   - `app.py`, `virtual_portfolio.py`, `messaging.py`, `db_security.py`, `analytics.py`, `portfolio.py`, `screening.py`, `market_sync.py`, `daily_sync.py`, `import_data.py`, `auth_manager.py`, `config_sources.py`
   - Le dossier `connectors/`
   - Le dossier `.streamlit/config.toml`
   - `requirements.txt` et `.gitignore`
   - Le dossier `data/bvmt.db` (après exécution de `db_security.py` pour qu'il soit propre et sans fichiers `-wal`).
2. Sur **share.streamlit.io** (ou **Render / Railway / VPS Ubuntu**) :
   - Sélectionnez votre dépôt GitHub et indiquez le fichier principal : `app.py`.
   - Dans **Settings -> Secrets**, ajoutez vos futures clés API payantes BVMT / CMF au format TOML :
     ```toml
     BVMT_API_KEY = "votre_cle_officielle_bvmt"
     CMF_API_KEY = "votre_cle_officielle_cmf"
     ```
3. Cliquez sur **Deploy** : votre plateforme obtient une URL sécurisée `https://streamlit.app` (ou votre nom de domaine personnalisé).

## 3. Installer l'application sur l'écran d'accueil Mobile (iOS & Android)
- **Sur Android (Chrome) :** Ouvrez l'URL HTTPS -> menu `⋮` en haut à droite -> **Ajouter à l'écran d'accueil** -> **Installer**.
- **Sur iPhone / iPad (Safari) :** Ouvrez l'URL HTTPS -> bouton **Partager** (`□↑`) -> **Sur l'écran d'accueil** -> **Ajouter**.
- L'application s'ouvre ensuite en plein écran comme une application mobile native avec votre logo et le thème Vert Émeraude.

