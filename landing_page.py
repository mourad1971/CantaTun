import sqlite3
import streamlit as st



    st.markdown('<div style="margin-top:18px; margin-bottom:105px; padding:18px 20px; background:#F8FAFC; border:1px solid #E2E8F0; border-radius:12px;"><div style="text-align:center; font-size:13px; font-weight:800; color:#0B192C; letter-spacing:0.5px; margin-bottom:12px; text-transform:uppercase;">Espace Partenaires Institutionnels &amp; Sponsors Officiels (4 Emplacements Disponibles)</div><div style="display:grid; grid-template-columns:repeat(4, 1fr); gap:14px; margin-bottom:16px;"><div style="background:#FFFFFF; border:1.5px dashed #CBD5E1; border-radius:10px; padding:14px 10px; text-align:center;"><div style="font-size:11px; font-weight:800; color:#D4AF37;">EMPLACEMENT 01</div><div style="font-size:13px; font-weight:700; color:#0B192C; margin:4px 0;">Banque Partenaire</div><div style="font-size:11px; color:#64748B;">Logo &amp; Lien Direct</div></div><div style="background:#FFFFFF; border:1.5px dashed #CBD5E1; border-radius:10px; padding:14px 10px; text-align:center;"><div style="font-size:11px; font-weight:800; color:#D4AF37;">EMPLACEMENT 02</div><div style="font-size:13px; font-weight:700; color:#0B192C; margin:4px 0;">Soci&eacute;t&eacute; de Gestion OPCVM</div><div style="font-size:11px; color:#64748B;">Mise en avant FCP / CEA</div></div><div style="background:#FFFFFF; border:1.5px dashed #CBD5E1; border-radius:10px; padding:14px 10px; text-align:center;"><div style="font-size:11px; font-weight:800; color:#D4AF37;">EMPLACEMENT 03</div><div style="font-size:13px; font-weight:700; color:#0B192C; margin:4px 0;">Interm&eacute;diaire en Bourse</div><div style="font-size:11px; color:#64748B;">Courtage &amp; Comptes Titres</div></div><div style="background:#FFFFFF; border:1.5px dashed #CBD5E1; border-radius:10px; padding:14px 10px; text-align:center;"><div style="font-size:11px; font-weight:800; color:#D4AF37;">EMPLACEMENT 04</div><div style="font-size:13px; font-weight:700; color:#0B192C; margin:4px 0;">Compagnie Assurance</div><div style="font-size:11px; color:#64748B;">&Eacute;pargne &amp; Pr&eacute;voyance</div></div></div><div style="display:flex; justify-content:center; align-items:center; gap:14px; padding:10px 0; border-top:1px solid #E2E8F0;"><span style="font-size:12px; font-weight:700; color:#0B192C;">Suivez <span style="color:#D4AF37;">&#946;</span>TAQ<span style="color:#10B981;">.AI</span> :</span><a href="https://linkedin.com" target="_blank" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#0B192C; color:#FFFFFF; text-decoration:none; font-weight:800; font-size:13px;">in</a><a href="https://facebook.com" target="_blank" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#0B192C; color:#FFFFFF; text-decoration:none; font-weight:800; font-size:14px;">f</a><a href="https://instagram.com" target="_blank" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#0B192C; color:#FFFFFF; text-decoration:none; font-weight:700; font-size:11px;">IG</a><a href="https://x.com" target="_blank" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#0B192C; color:#FFFFFF; text-decoration:none; font-weight:800; font-size:13px;">X</a><a href="mailto:contact@btaq.tn" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#10B981; color:#FFFFFF; text-decoration:none; font-weight:800; font-size:13px;">@</a></div><div style="text-align:center; padding-top:10px; color:#475569; font-size:0.84rem;"><strong><span style="color:#D4AF37;">&#946;</span>TAQ<span style="color:#10B981;">.AI</span> &mdash; Bourse, Technologie &amp; Analyse Quantitative</strong><br><span style="font-size:0.78rem; color:#64748B;">&copy; 2026 &beta;TAQ.AI &mdash; Tous droits r&eacute;serv&eacute;s &bull; 01 Rue 13 Ao&ucirc;t 1956, Carthage Byrsa, 2025 Tunis &bull; <a href="https://btaq.tn" target="_blank" style="color:#0B192C; font-weight:600; text-decoration:none;">www.btaq.tn</a> &bull; contact@btaq.tn</span></div></div>', unsafe_allow_html=True)
def render_public_vitrine():
    # === 1. BLOC HERO INSTITUTIONNEL ===
    st.markdown(
        '<div style="background:linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%); color:#ffffff; '
        'padding:26px 28px; border-radius:14px; margin-bottom:14px; box-sizing:border-box; width:100%; '
        'box-shadow:0 6px 18px rgba(15,23,42,0.12);">'
        '<div style="display:inline-block; background:#1d4ed8; color:#ffffff; font-size:11px; '
        'font-weight:700; letter-spacing:0.6px; padding:4px 12px; border-radius:20px; margin-bottom:10px;">'
        '<div style="display:flex; align-items:center; gap:14px; margin-bottom:6px;"><svg width="46" height="46" viewBox="0 0 64 64" xmlns="http://w3.org"><rect width="64" height="64" rx="14" fill="#0B192C" stroke="#D4AF37" stroke-width="2.5"/><text x="11" y="47" font-family="Georgia, serif" font-size="44" font-weight="bold" fill="#D4AF37">&#946;</text><line x1="39" y1="15" x2="39" y2="31" stroke="#10B981" stroke-width="2"/><rect x="36.5" y="19" width="5" height="8" fill="#10B981" rx="1"/><line x1="47" y1="21" x2="47" y2="43" stroke="#D4AF37" stroke-width="2"/><rect x="44.5" y="26" width="5" height="11" fill="#D4AF37" rx="1"/></svg><div><div style="font-size:28px; font-weight:900; letter-spacing:0.8px; line-height:1.1;"><span style="color:#D4AF37;">&#946;</span><span style="color:#FFFFFF;">TAQ</span><span style="color:#10B981;">.AI</span></div><div style="font-size:12.5px; font-weight:600; color:#CBD5E1; letter-spacing:0.4px;">Bourse, Technologie &amp; Analyse Quantitative &bull; Tunisie &bull; MENA &bull; Afrique</div></div></div><div style="display:inline-block; background:rgba(212,175,55,0.18); border:1px solid #D4AF37; color:#FDE68A; font-size:11px; font-weight:700; letter-spacing:0.6px; padding:4px 12px; border-radius:20px; margin:8px 0 10px 0;">PLACE FINANCI&Egrave;RE DE TUNIS (BVMT) &bull; OPCVM &bull; MENA &amp; AFRIQUE</div>'
        '<p style="color:#e2e8f0 !important; -webkit-text-fill-color:#e2e8f0 !important; font-size:14px; '
        'margin:0 0 16px 0; line-height:1.55;">'
        'Terminal complet d\'aide à la décision dédié aux investisseurs tunisiens : '
        '<strong>IA Prévisionnelle calibrée BVMT &amp; backtestée</strong>, optimisation sous contraintes '
        '<strong>UCITS (5/10/40)</strong>, simulation fiscale réelle <strong>CTO / CEA</strong> et '
        '<strong>Académie Finance CFA</strong>.</p>'
        '<div style="display:grid; grid-template-columns:repeat(2, 1fr); gap:10px; width:100%; box-sizing:border-box;">'
        '<div style="background:rgba(255,255,255,0.14); border:1px solid rgba(255,255,255,0.28); border-radius:8px; padding:10px 14px;">'
        '<div style="font-size:14.5px; font-weight:800; color:#1e3a8a !important; -webkit-text-fill-color:#1e3a8a !important;">100 % BVMT</div>'
        '<div style="font-size:11.5px; color:#475569 !important; -webkit-text-fill-color:#475569 !important;">Actions, Indices &amp; OPCVM Tunisiens</div></div>'
        '<div style="background:rgba(255,255,255,0.14); border:1px solid rgba(255,255,255,0.28); border-radius:8px; padding:10px 14px;">'
        '<div style="font-size:14.5px; font-weight:800; color:#059669 !important; -webkit-text-fill-color:#059669 !important;">17 Secteurs</div>'
        '<div style="font-size:11.5px; color:#475569 !important; -webkit-text-fill-color:#475569 !important;">Rotation &amp; Force Relative</div></div>'
        '<div style="background:rgba(255,255,255,0.14); border:1px solid rgba(255,255,255,0.28); border-radius:8px; padding:10px 14px;">'
        '<div style="font-size:14.5px; font-weight:800; color:#1e3a8a !important; -webkit-text-fill-color:#1e3a8a !important;">CTO &amp; CEA</div>'
        '<div style="font-size:11.5px; color:#475569 !important; -webkit-text-fill-color:#475569 !important;">Fiscalité &amp; frais (0,60 %) intégrés</div></div>'
        '<div style="background:rgba(255,255,255,0.14); border:1px solid rgba(255,255,255,0.28); border-radius:8px; padding:10px 14px;">'
        '<div style="font-size:14.5px; font-weight:800; color:#d97706 !important; -webkit-text-fill-color:#d97706 !important;">IA Backtestée</div>'
        '<div style="font-size:11.5px; color:#475569 !important; -webkit-text-fill-color:#475569 !important;">1 500 trajectoires calibrées BVMT</div></div>'
        '</div></div>',
        unsafe_allow_html=True
    )

    cta1, cta2, _ = st.columns([1.4, 1.4, 2.2])
    if cta1.button("✨ Créer un compte gratuit (Free)", type="primary", width='stretch'):
        st.session_state["public_view"] = "register"
        st.rerun()
    if cta2.button("🔑 Accéder à mon espace", width='stretch'):
        st.session_state["public_view"] = "login"
        st.rerun()

    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

    # === 2. ARCHITECTURE & PILIERS DE VALEUR (GRILLE 2x2 UNIFIEE) ===
    st.markdown("<div style='font-size:18.5px; font-weight:800; color:#1e3a8a; background-color:#f8fafc; border-left:4px solid #1e3a8a; padding:6px 12px; border-radius:0 6px 6px 0; line-height:1.3; margin-top:14px; margin-bottom:4px;'>💎 Architecture Analytique &amp; Piliers de Valeur</div>", unsafe_allow_html=True)
    st.caption("Une ingénierie financière conçue sur mesure pour la micro-structure, la liquidité et la fiscalité de la Bourse de Tunis.")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(
            '<div style="background:#ffffff; border:1px solid #e2e8f0; border-top:3px solid #1e3a8a; border-radius:10px; padding:16px; margin-bottom:12px; min-height:142px;">'
            '<div style="color:#0f172a; font-weight:700; font-size:15px; margin-bottom:6px;">🤖 IA Prévisionnelle Calibrée BVMT &amp; Backtestée</div>'
            '<p style="color:#475569; font-size:13.5px; line-height:1.5; margin:0;">1 500 trajectoires contraintes par les <strong>seuils de réservation (±6,09 %)</strong>, filtrage des séances sans cotation, comparaison au <strong>TMM BCT</strong> et <strong>Audit Historique vérifié</strong>.</p></div>',
            unsafe_allow_html=True
        )
        st.markdown(
            '<div style="background:#ffffff; border:1px solid #e2e8f0; border-top:3px solid #1e3a8a; border-radius:10px; padding:16px; min-height:142px;">'
            '<div style="color:#0f172a; font-weight:700; font-size:15px; margin-bottom:6px;">💼 Simulateur &amp; Compte Virtuel CTO / CEA</div>'
            '<p style="color:#475569; font-size:13.5px; line-height:1.5; margin:0;">Exécution réaliste intégrant les <strong>frais réels tunisiens</strong> (courtage 0,60 %, commission BVMT, RUS, TVA 19 %), séparation fiscale CTO/CEA et alertes de <strong>prise de profit à +7 % net</strong>.</p></div>',
            unsafe_allow_html=True
        )
    with c2:
        st.markdown(
            '<div style="background:#ffffff; border:1px solid #e2e8f0; border-top:3px solid #1e3a8a; border-radius:10px; padding:16px; margin-bottom:12px; min-height:142px;">'
            '<div style="color:#0f172a; font-weight:700; font-size:15px; margin-bottom:6px;">⚖️ Optimiseur Quantitatif UCITS &amp; Markowitz</div>'
            '<p style="color:#475569; font-size:13.5px; line-height:1.5; margin:0;">Allocation optimale sous règles prudentielles <strong>UCITS (5/10/40)</strong>, Frontière Efficiente, maximisation du Ratio de Sharpe et plan d\'arbitrage chiffré en <strong>Dinars Tunisiens (TND)</strong>.</p></div>',
            unsafe_allow_html=True
        )
        st.markdown(
            '<div style="background:#ffffff; border:1px solid #e2e8f0; border-top:3px solid #1e3a8a; border-radius:10px; padding:16px; min-height:142px;">'
            '<div style="color:#0f172a; font-weight:700; font-size:15px; margin-bottom:6px;">🎓 Académie Finance CFA &amp; Radar Quotidien</div>'
            '<p style="color:#475569; font-size:13.5px; line-height:1.5; margin:0;">Parcours progressif aux standards <strong>CFA</strong> (3 niveaux, examens chronométrés) et <strong>Radar quotidien des opportunités</strong> réservé aux abonnés Investisseur Pro.</p></div>',
            unsafe_allow_html=True
        )

    # === 3. APERCU EN DIRECT DU PALMARES IA BVMT ===
    try:
        import ai_engine
        conn_v = sqlite3.connect("data/bvmt.db")
        tks_v = [r[0] for r in conn_v.execute("SELECT DISTINCT ticker FROM prices WHERE ticker NOT IN ('PX1','PX2','TUNINDEX','TUNINDEX20') LIMIT 18").fetchall()]
        conn_v.close()
        df_top_v = ai_engine.scan_bvmt_opportunities(tks_v, horizon_days=15)
        if not df_top_v.empty:
            st.markdown("<div style='font-size:18.5px; font-weight:800; color:#1e3a8a; background-color:#f8fafc; border-left:4px solid #1e3a8a; padding:6px 12px; border-radius:0 6px 6px 0; line-height:1.3; margin-top:14px; margin-bottom:4px;'>📡 Aperçu en direct — Top 3 des Opportunités IA BVMT du jour</div>", unsafe_allow_html=True)
            cols_show = [col for col in ["Valeur BVMT", "Signal IA", "Score IA (/100)", "Dernier Cours (TND)", "Liquidité BVMT"] if col in df_top_v.columns]
            st.dataframe(df_top_v[cols_show].head(3), width='stretch', hide_index=True)
    except Exception:
        pass

    st.markdown("---")

    # === 4. BAROMETRE DES OPCVM ===
    try:
        co = sqlite3.connect("data/bvmt.db")
        opcvm_rows = co.execute("SELECT name, perf_1y, perf_3y FROM opcvm WHERE date = (SELECT MAX(date) FROM opcvm) AND perf_1y IS NOT NULL ORDER BY perf_1y DESC LIMIT 4").fetchall()
        co.close()
    except Exception:
        opcvm_rows = []

    if opcvm_rows:
        st.markdown("<div style='font-size:18.5px; font-weight:800; color:#1e3a8a; background-color:#f8fafc; border-left:4px solid #1e3a8a; padding:6px 12px; border-radius:0 6px 6px 0; line-height:1.3; margin-top:14px; margin-bottom:4px;'>🏦 Baromètre des OPCVM &amp; Fonds Tunisiens</div>", unsafe_allow_html=True)
        st.caption("Performances historiques constatées sur les principaux fonds suivis.")
        ocols = st.columns(len(opcvm_rows))
        for idx_o, (oname, p1y, p3y) in enumerate(opcvm_rows):
            p3_txt = f"{p3y:+.2f} %" if p3y is not None else "?"
            ocols[idx_o].markdown(
                f'<div style="background:#ffffff; border:1px solid #e2e8f0; border-radius:10px; padding:12px 14px;">'
                f'<div style="font-size:13px; font-weight:700; color:#0f172a; margin-bottom:6px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;" title="{oname}">{oname}</div>'
                f'<div style="display:flex; justify-content:space-between; font-size:12px; padding-top:6px; border-top:1px solid #f1f5f9;">'
                f'<span>1 an : <strong style="color:#16a34a;">{p1y:+.2f} %</strong></span><span>3 ans : <strong>{p3_txt}</strong></span>'
                f'</div></div>',
                unsafe_allow_html=True
            )
        st.markdown("---")

    # === 5. A LA UNE ("LIRE PLUS ->") ===
    st.markdown("<div style='font-size:18.5px; font-weight:800; color:#1e3a8a; background-color:#f8fafc; border-left:4px solid #1e3a8a; padding:6px 12px; border-radius:0 6px 6px 0; line-height:1.3; margin-top:14px; margin-bottom:4px;'>📰 À la Une — Point de Presse, Lois &amp; Analyse Macro-Économique</div>", unsafe_allow_html=True)
    st.caption("Dernières analyses économiques, veille réglementaire et conjoncture financière. Cliquez sur « Lire plus » pour créer un accès gratuit.")
    try:
        import press_and_news
        press_and_news._init_press_tables("data/bvmt.db")
        c_vit = sqlite3.connect("data/bvmt.db")
        ed_vit = c_vit.execute("SELECT id, created_at, rubrique, secteur_impacte, impact_type, titre FROM editorial_news ORDER BY id DESC LIMIT 3").fetchall()
        c_vit.close()
        live_vit = press_and_news._fetch_live_economic_press()[:3]
        for eid, dt, rub, sec, imp, tit in ed_vit:
            with st.container(border=True):
                c_txt, c_btn = st.columns([4.6, 1])
                c_txt.markdown(f"<div style='font-size:12px; color:#64748b; margin-bottom:2px;'>{imp} &nbsp;|&nbsp; <b>{rub}</b> &nbsp;•&nbsp; {sec} <i>({dt})</i></div><div style='font-size:14.5px; font-weight:600; color:#0f172a;'>{tit}</div>", unsafe_allow_html=True)
                if c_btn.button("Lire plus →", key=f"vit_ed_{eid}", type="tertiary", width='stretch'):
                    st.session_state["public_view"] = "register"
                    st.rerun()
        for idx_l, it in enumerate(live_vit):
            with st.container(border=True):
                c_txt, c_btn = st.columns([4.6, 1])
                c_txt.markdown(f"<div style='font-size:12px; color:#64748b; margin-bottom:2px;'>{it['impact']} &nbsp;|&nbsp; <b>{it['categorie']}</b> &nbsp;•&nbsp; {it['secteur']} <i>({it['date']})</i></div><div style='font-size:14.5px; font-weight:600; color:#0f172a;'>{it['titre']}</div>", unsafe_allow_html=True)
                if c_btn.button("Lire plus →", key=f"vit_lv_{idx_l}", type="tertiary", width='stretch'):
                    st.session_state["public_view"] = "register"
                    st.rerun()
    except Exception:
        pass

    st.markdown("---")

    # === 6. FORMULES D'ACCES (5 OFFRES ALIGNEES) ===
    st.markdown("<div style='font-size:18.5px; font-weight:800; color:#1e3a8a; background-color:#f8fafc; border-left:4px solid #1e3a8a; padding:6px 12px; border-radius:0 6px 6px 0; line-height:1.3; margin-top:14px; margin-bottom:8px;'>💳 Formules d'Accès</div>", unsafe_allow_html=True)
    cols = st.columns(5)
    plans = [
        ("👤 DÉCOUVERTE", "Accès Gratuit", "0 TND", "/ mois", ["Vue d'ensemble & 17 secteurs", "Point de Presse, Lois & Macro", "Cotations & indicateurs de risque"], "Démarrer", False),
        ("🎓 ÉTUDIANT (-50 %)", "Pack Étudiant", "24,5 TND", "/ mois", ["Accès complet Pro + CFA", "Carte d'étudiant valide requise", "Idéal étudiants & chercheurs"], "Offre Étudiant", False),
        ("⭐ POPULAIRE", "Pro Mensuel", "49 TND", "/ mois", ["Toutes les sociétés cotées", "IA Prévisionnelle & Top 10", "Optimiseur UCITS & Screening"], "Offre Mensuelle", True),
        ("🏆 ÉCONOMIE", "Pro Annuel", "450 TND", "/ an (2 mois offerts)", ["Tous les avantages Pro", "Économie de 138 TND / an", "Support prioritaire & nouveautés"], "Offre Annuelle", False),
        ("\U0001f3db\ufe0f INSTITUTIONNEL", "Pack Institutionnel", "149 TND", "/ mois", ["Multi-portefeuilles & API", "Analyse liquidit\u00e9 & OPCVM", "Visibilit\u00e9 Partenaire"], "Offre Pro Desk", False),
    ]
    for idx, (badge, titre, prix, unite, feats, btn_txt, is_primary) in enumerate(plans):
        with cols[idx]:
            with st.container(border=True):
                st.markdown(f"<div style='font-size:11px; font-weight:700; color:#1e3a8a;'>{badge}</div>", unsafe_allow_html=True)
                st.markdown(f"**{titre}**")
                st.markdown(f"<span style='font-size:17px; font-weight:800; color:#0f172a;'>{prix}</span> <span style='font-size:12px; color:#64748b;'>{unite}</span>", unsafe_allow_html=True)
                st.markdown(chr(10).join([f"- {x}" for x in feats]))
                if st.button(btn_txt, key=f"plan_5_{idx}", type="primary" if is_primary else "secondary", width='stretch'):
                    st.session_state["public_view"] = "register"
                    st.rerun()

    # === 7. PIED DE PAGE INSTITUTIONNEL EN 3 COLONNES ===
    st.markdown(
        '<div style="margin-top:28px; padding:22px 24px; background:#f8fafc; border-top:2px solid #1e3a8a; border-radius:10px; color:#475569; font-size:12.5px; line-height:1.6;">'
        '<div style="display:grid; grid-template-columns: repeat(3, 1fr); gap:20px; padding-bottom:14px; border-bottom:1px solid #e2e8f0;">'
        '<div><div style="font-size:13.5px; font-weight:700; color:#0f172a; margin-bottom:4px;">🏛️ βTAQ.AI</div><div>Terminal d\'analyse quantitative, sectorielle et prévisionnelle dédié à la Bourse des Valeurs Mobilières de Tunis (BVMT) et aux OPCVM.</div></div>'
        '<div><div style="font-size:13.5px; font-weight:700; color:#0f172a; margin-bottom:4px;">📐 Standards &amp; Méthodologie</div><div>Modélisation hybride calibrée BVMT (1 500 trajectoires, seuils ±6,09 %, backtest historique) • Allocation UCITS (5/10/40) • Fiscalité tunisienne (CTO/CEA, frais 0,60 %).</div></div>'
        '<div><div style="font-size:13.5px; font-weight:700; color:#0f172a; margin-bottom:4px;">🛡️ Sécurité &amp; Gouvernance</div><div>Architecture à isolation de comptes (CTO / CEA), sauvegarde chiffrée des portefeuilles et synchronisation automatisée des données de marché.</div></div>'
        '</div>'
        '<div style="padding-top:12px; font-size:11.5px; color:#64748b;">ℹ️ <b>Avertissement réglementaire :</b> βTAQ.AI est un outil d\'aide à l\'analyse quantitative et financière. Les indicateurs, simulations et projections fournis sont présentés à titre purement informatif et ne constituent pas un conseil en investissement personnalisé.</div>'
        '</div>',
        unsafe_allow_html=True
    )

    # === 8. ASSISTANT VITRINE & RESPIRATION BAS DE PAGE ===
    try:
        import importlib, vitrine_assistant
        importlib.reload(vitrine_assistant)
        vitrine_assistant.render_vitrine_assistant()
    except Exception:
        pass
        st.markdown(
        '<div style="margin-top:10px; padding:14px 18px; background:#F8FAFC; border:1px solid #E2E8F0; border-radius:12px;"><div style="text-align:center; font-size:13px; font-weight:800; color:#0B192C; letter-spacing:0.5px; margin-bottom:12px; text-transform:uppercase;">Espace Partenaires Institutionnels &amp; Sponsors Officiels (4 Emplacements Disponibles)</div><div style="display:grid; grid-template-columns:repeat(4, 1fr); gap:14px; margin-bottom:18px;"><div style="background:#FFFFFF; border:1.5px dashed #CBD5E1; border-radius:10px; padding:16px 10px; text-align:center;"><div style="font-size:11px; font-weight:800; color:#D4AF37;">EMPLACEMENT 01</div><div style="font-size:13px; font-weight:700; color:#0B192C; margin:4px 0;">Banque Partenaire</div><div style="font-size:11px; color:#64748B;">Logo &amp; Lien Direct</div></div><div style="background:#FFFFFF; border:1.5px dashed #CBD5E1; border-radius:10px; padding:16px 10px; text-align:center;"><div style="font-size:11px; font-weight:800; color:#D4AF37;">EMPLACEMENT 02</div><div style="font-size:13px; font-weight:700; color:#0B192C; margin:4px 0;">Soci&eacute;t&eacute; de Gestion OPCVM</div><div style="font-size:11px; color:#64748B;">Mise en avant FCP / CEA</div></div><div style="background:#FFFFFF; border:1.5px dashed #CBD5E1; border-radius:10px; padding:16px 10px; text-align:center;"><div style="font-size:11px; font-weight:800; color:#D4AF37;">EMPLACEMENT 03</div><div style="font-size:13px; font-weight:700; color:#0B192C; margin:4px 0;">Interm&eacute;diaire en Bourse</div><div style="font-size:11px; color:#64748B;">Courtage &amp; Comptes Titres</div></div><div style="background:#FFFFFF; border:1.5px dashed #CBD5E1; border-radius:10px; padding:16px 10px; text-align:center;"><div style="font-size:11px; font-weight:800; color:#D4AF37;">EMPLACEMENT 04</div><div style="font-size:13px; font-weight:700; color:#0B192C; margin:4px 0;">Compagnie Assurance</div><div style="font-size:11px; color:#64748B;">&Eacute;pargne &amp; Pr&eacute;voyance</div></div></div><div style="display:flex; justify-content:center; align-items:center; gap:14px; padding:10px 0; border-top:1px solid #E2E8F0;"><span style="font-size:12px; font-weight:700; color:#0B192C;">Suivez <span style="color:#D4AF37;">&#946;</span>TAQ<span style="color:#10B981;">.AI</span> :</span><a href="https://linkedin.com" target="_blank" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#0B192C; color:#FFFFFF; text-decoration:none; font-weight:800; font-size:13px;">in</a><a href="https://facebook.com" target="_blank" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#0B192C; color:#FFFFFF; text-decoration:none; font-weight:800; font-size:14px;">f</a><a href="https://instagram.com" target="_blank" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#0B192C; color:#FFFFFF; text-decoration:none; font-weight:700; font-size:11px;">IG</a><a href="https://x.com" target="_blank" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#0B192C; color:#FFFFFF; text-decoration:none; font-weight:800; font-size:13px;">X</a><a href="mailto:contact@btaq.tn" style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; background:#10B981; color:#FFFFFF; text-decoration:none; font-weight:800; font-size:13px;">@</a></div><div style="text-align:center; padding-top:10px; color:#475569; font-size:0.84rem;"><strong><span style="color:#D4AF37;">&#946;</span>TAQ<span style="color:#10B981;">.AI</span> &mdash; Bourse, Technologie &amp; Analyse Quantitative</strong><br><span style="font-size:0.78rem; color:#64748B;">&copy; 2026 &beta;TAQ.AI &mdash; Tous droits r&eacute;serv&eacute;s &bull; 01 Rue 13 Ao&ucirc;t 1956, Carthage Byrsa, 2025 Tunis &bull; <a href="https://btaq.tn" target="_blank" style="color:#0B192C; font-weight:600; text-decoration:none;">www.btaq.tn</a> &bull; contact@btaq.tn</span></div></div>',
        unsafe_allow_html=True
    )
