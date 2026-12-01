# Analyse financière BVMT (application locale)

## Installation
    pip install -r requirements.txt

## Lancement
    streamlit run app.py

## Données
1. Onglet « Import des données » : cours (export BVMT : SEANCE, VALEUR, OUVERTURE, PLUS_HAUT, PLUS_BAS, CLOTURE,
   QUANTITE_NEGOCIEE) puis états financiers annuels (voir colonnes dans l'onglet).
2. Les réimports mettent à jour les lignes existantes (pas de doublons).
3. Pour tester : `python make_demo_data.py` génère des données FICTIVES (DEMO_A/B/C) à importer.

Base : data/bvmt.db (SQLite, supprimer le fichier pour repartir de zéro).

## Modules
- **Screening** : filtres sur PER, PBR, rendement, ROE, marge, endettement, croissance, performance et volatilité 1 an.
- **Portefeuille** : transactions (saisie ou import CSV : date, valeur, sens, quantité, prix, frais), positions au coût
  moyen pondéré, plus-values latentes/réalisées, allocation, indice de performance hors flux.

