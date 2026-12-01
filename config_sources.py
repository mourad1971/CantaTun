# -*- coding: utf-8 -*-
"""
Registre centralis? et hi?rarchis? des flux de donn?es financi?res (Tunisie).
Les noms internes ci-dessous restent strictement c?t? serveur et ne sont jamais affich?s dans l'interface.
"""

# ==============================================================================
# 1. FUTURS FLUX OFFICIELS / PAYANTS (PRIORIT? 1 D?S ACTIVATION)
# ==============================================================================
PAID_APIS = {
    "bvmt_official": {
        "enabled": False,
        "base_url": "https://bvmt.com.tn",  # URL officielle ? confirmer lors de la souscription
        "api_key": "",                             # Coller ici votre cl? API BVMT
        "timeout": 10,
    },
    "cmf_official": {
        "enabled": False,
        "base_url": "https://cmf.tn",       # URL officielle CMF (?tats financiers & OPCVM)
        "api_key": "",                             # Coller ici votre cl? API CMF
        "timeout": 10,
    },
}

# ==============================================================================
# 2. FLUX PUBLICS ORGANIS?S PAR DOMAINE ET PAR ORDRE DE PRIORIT? (FALLBACK)
# ==============================================================================
PUBLIC_SOURCES = {
    "macro_indices": [
        {"name": "source_m1", "url": "https://macsa.com.tn", "priority": 1},
        {"name": "source_i1", "url": "https://ilboursa.com", "priority": 2},
        {"name": "source_b1", "url": "https://bvmt.com.tn", "priority": 3},
    ],
    "equities_eod": [
        {"name": "source_b1", "url": "https://bvmt.com.tn", "priority": 1},
        {"name": "source_i1", "url": "https://ilboursa.com/marches/aaz.aspx", "priority": 2},
        {"name": "source_t1", "url": "https://tunisievaleurs.com", "priority": 3},
    ],
    "opcvm_vl": [
        {"name": "source_m1", "url": "https://macsa.com.tn", "priority": 1},
        {"name": "source_t1", "url": "https://tunisievaleurs.com", "priority": 2},
        {"name": "source_c1", "url": "https://cmf.tn", "priority": 3},
    ],
    "fundamentals": [
        {"name": "source_b1", "url": "https://bvmt.com.tn", "priority": 1},
        {"name": "source_i1", "url": "https://ilboursa.com", "priority": 2},
        {"name": "source_t1", "url": "https://tunisievaleurs.com", "priority": 3},
    ],
}

