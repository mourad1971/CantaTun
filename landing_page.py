import sqlite3
import streamlit as st



def render_public_vitrine():
    # === 1. BLOC HERO INSTITUTIONNEL (2 PANNEAUX) ===
    st.markdown('<div id="sec-hero" style="scroll-margin-top:64px;"></div>', unsafe_allow_html=True)
    _mb = {"BCT_RATE": ("7,00 %", "Maintenu (Conseil BCT)"), "TN_INFL": ("5,6 %", "Glissement annuel (IPC)"), "TN_PIB": ("+1,9 % | 88 j", "23,2 Mds TND devises"), "EUR_TND": ("3,38 TND", "Cours moyen BCT"), "TN_TMM": ("7,99 %", "Réf. Marché Monétaire"), "TN_BUDGET": ("78,2 Mrd TND", "Loi de Finances • Min. Fin."), "USD_TND": ("3,12 TND", "Cours moyen BCT")}
    try:
        _cm = sqlite3.connect("data/bvmt.db")
        for _rc, _rv, _rn in _cm.execute("SELECT code, valeur, note FROM macro_benchmarks").fetchall():
            _mb[str(_rc)] = (str(_rv), str(_rn or ""))
        _cm.close()
    except Exception:
        pass
    st.markdown(
        '<div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(360px, 1fr)); gap:16px; width:100%; margin-bottom:16px; box-sizing:border-box;">'
        '<div style="background:linear-gradient(135deg, #F8FAFC 0%, #E2E8F0 100%); color:#0F172A; border:1px solid #CBD5E1; border-left:5px solid #1E40AF; padding:22px 24px; border-radius:14px; box-sizing:border-box; box-shadow:0 4px 14px rgba(15,23,42,0.06);">'
        '<div style="display:flex; align-items:center; gap:12px; margin-bottom:8px;"><svg width="42" height="42" viewBox="0 0 64 64" xmlns="http://w3.org"><rect width="64" height="64" rx="14" fill="#0B192C" stroke="#D4AF37" stroke-width="2.5"/><text x="11" y="47" font-family="Georgia, serif" font-weight="bold" fill="#D4AF37">&#946;</text><line x1="39" y1="15" x2="39" y2="31" stroke="#10B981" stroke-width="2"/><rect x="36.5" y="19" width="5" height="8" fill="#10B981" rx="1"/><line x1="47" y1="21" x2="47" y2="43" stroke="#D4AF37" stroke-width="2"/><rect x="44.5" y="26" width="5" height="11" fill="#D4AF37" rx="1"/></svg><div><div style="font-size:24px; font-weight:900; letter-spacing:0.6px; line-height:1.1;"><span style="color:#B45309;">&#946;</span><span style="color:#0F172A;">TAQ</span><span style="color:#059669;">.AI</span></div><div style="font-size:12px; font-weight:600; color:#475569;">Bourse, Technologie &amp; Analyse Quantitative &bull; Tunisie &bull; MENA &bull; Afrique</div></div></div>'
        '<div style="display:inline-block; background:#EFF6FF; border:1px solid #93C5FD; color:#1E40AF; font-size:10.5px; font-weight:800; letter-spacing:0.5px; padding:4px 11px; border-radius:20px; margin:4px 0 10px 0;">PLACE FINANCI&Egrave;RE DE TUNIS (BVMT) &bull; OPCVM &bull; MENA &amp; AFRIQUE</div>'
        '<p style="color:#334155 !important; -webkit-text-fill-color:#334155 !important; font-size:13.5px; margin:0 0 14px 0; line-height:1.5;">Terminal complet d\'aide &agrave; la d&eacute;cision d&eacute;di&eacute; aux investisseurs tunisiens : <strong>IA Pr&eacute;visionnelle calibr&eacute;e BVMT &amp; backtest&eacute;e</strong>, optimisation sous contraintes <strong>UCITS (5/10/40)</strong>, simulation fiscale r&eacute;elle <strong>CTO / CEA</strong> et <strong>Acad&eacute;mie Finance CFA</strong>.</p>'
        '<div style="display:grid; grid-template-columns:repeat(2, 1fr); gap:9px; width:100%;">'
        '<div style="background:#FFFFFF; border:1px solid #CBD5E1; border-radius:8px; padding:9px 12px;"><div style="font-size:13.5px; font-weight:800; color:#1E3A8A;">100 % BVMT</div><div style="font-size:11px; color:#475569;">Actions, Indices &amp; OPCVM Tunisiens</div></div>'
        '<div style="background:#FFFFFF; border:1px solid #CBD5E1; border-radius:8px; padding:9px 12px;"><div style="font-size:13.5px; font-weight:800; color:#059669;">17 Secteurs</div><div style="font-size:11px; color:#475569;">Rotation &amp; Force Relative</div></div>'
        '<div style="background:#FFFFFF; border:1px solid #CBD5E1; border-radius:8px; padding:9px 12px;"><div style="font-size:13.5px; font-weight:800; color:#1E3A8A;">CTO &amp; CEA</div><div style="font-size:11px; color:#475569;">Fiscalit&eacute; &amp; frais (0,80 %) int&eacute;gr&eacute;s</div></div>'
        '<div style="background:#FFFFFF; border:1px solid #CBD5E1; border-radius:8px; padding:9px 12px;"><div style="font-size:13.5px; font-weight:800; color:#B45309;">IA Backtest&eacute;e</div><div style="font-size:11px; color:#475569;">1 500 trajectoires calibr&eacute;es BVMT</div></div>'
        '</div></div>'
        '<div style="background:linear-gradient(135deg, #F8FAFC 0%, #E2E8F0 100%); color:#0F172A; border:1px solid #CBD5E1; border-left:5px solid #059669; padding:22px 24px; border-radius:14px; box-sizing:border-box; box-shadow:0 4px 14px rgba(15,23,42,0.06);">'
        '<div style="display:flex; justify-content:space-between; align-items:center; gap:8px; margin-bottom:8px;">'
        '<div style="font-size:19px; font-weight:900; color:#0F172A;">&#127481;&#127475; Tunisie &Eacute;conomique en Chiffres</div>'
        '<span style="background:#ECFDF5; border:1px solid #6EE7B7; color:#065F46; font-size:10.5px; font-weight:800; padding:3px 10px; border-radius:999px;">REP&Egrave;RES MACRO &bull; BCT / INS / MF</span>'
        '</div>'
        '<p style="color:#334155 !important; -webkit-text-fill-color:#334155 !important; font-size:13px; margin:0 0 13px 0; line-height:1.45;">Indicateurs cl&eacute;s de conjoncture mon&eacute;taire, budg&eacute;taire et externe orientant l\'allocation d\'actifs et les rendements obligataires en Tunisie :</p>'
        '<div style="display:grid; grid-template-columns:repeat(2, 1fr); gap:9px; width:100%;">'
        f'<div style="background:#FFFFFF; border:1px solid #CBD5E1; border-radius:8px; padding:9px 12px;"><div style="font-size:11px; font-weight:700; color:#64748B; text-transform:uppercase;">TMM (March&eacute; Mon&eacute;taire)</div><div style="font-size:16px; font-weight:900; color:#1E40AF;">{_mb["TN_TMM"][0]} <span style="font-size:11px; font-weight:600; color:#475569;">({_mb["TN_TMM"][1]})</span></div></div>'
        f'<div style="background:#FFFFFF; border:1px solid #CBD5E1; border-radius:8px; padding:9px 12px;"><div style="font-size:11px; font-weight:700; color:#64748B; text-transform:uppercase;">Taux Directeur BCT</div><div style="font-size:16px; font-weight:900; color:#0F172A;">{_mb["BCT_RATE"][0]} <span style="font-size:11px; font-weight:600; color:#475569;">({_mb["BCT_RATE"][1]})</span></div></div>'
        f'<div style="background:#FFFFFF; border:1px solid #CBD5E1; border-radius:8px; padding:9px 12px;"><div style="font-size:11px; font-weight:700; color:#64748B; text-transform:uppercase;">Inflation (Glissement Annuel)</div><div style="font-size:16px; font-weight:900; color:#B45309;">{_mb["TN_INFL"][0]} <span style="font-size:11px; font-weight:600; color:#475569;">({_mb["TN_INFL"][1]})</span></div></div>'
        f'<div style="background:#FFFFFF; border:1px solid #CBD5E1; border-radius:8px; padding:9px 12px;"><div style="font-size:11px; font-weight:700; color:#64748B; text-transform:uppercase;">Croissance PIB &amp; R&eacute;serves</div><div style="font-size:15px; font-weight:900; color:#059669;">{_mb["TN_PIB"][0]} <span style="font-size:11px; font-weight:600; color:#475569;">({_mb["TN_PIB"][1]})</span></div></div>'
        f'<div style="background:#FFFFFF; border:1px solid #CBD5E1; border-radius:8px; padding:9px 12px;"><div style="font-size:11px; font-weight:700; color:#64748B; text-transform:uppercase;">Budget de l\'&Eacute;tat (LF 2026)</div><div style="font-size:16px; font-weight:900; color:#1E3A8A;">{_mb["TN_BUDGET"][0]} <span style="font-size:11px; font-weight:600; color:#475569;">({_mb["TN_BUDGET"][1]})</span></div></div>'
        f'<div style="background:#FFFFFF; border:1px solid #CBD5E1; border-radius:8px; padding:9px 12px;"><div style="font-size:11px; font-weight:700; color:#64748B; text-transform:uppercase;">Parit&eacute;s de R&eacute;f&eacute;rence BCT</div><div style="font-size:14.5px; font-weight:900; color:#0F172A;">{_mb["EUR_TND"][0]} <span style="color:#94A3B8;">|</span> {_mb["USD_TND"][0]}</div></div>'
        f'<div style="background:#FFFFFF; border:1px solid #CBD5E1; border-radius:8px; padding:9px 12px;"><div style="font-size:11px; font-weight:700; color:#64748B; text-transform:uppercase;">Billets &amp; Monnaies (BMC)</div><div style="font-size:15.5px; font-weight:900; color:#0F172A;">{_mb.get("TN_BMC", ("29 346 MDT", "Au 14/12/2026 • BCT"))[0]} <span style="font-size:11px; font-weight:600; color:#475569;">({_mb.get("TN_BMC", ("29 346 MDT", "Au 14/12/2026 • BCT"))[1]})</span></div></div>'
        f'<div style="background:#FFFFFF; border:1px solid #CBD5E1; border-radius:8px; padding:9px 12px;"><div style="font-size:11px; font-weight:700; color:#64748B; text-transform:uppercase;">Volume Refinancement BCT</div><div style="font-size:15.5px; font-weight:900; color:#1E40AF;">{_mb.get("TN_REFIN", ("5 788 MDT", "Au 15/12/2026 • BCT"))[0]} <span style="font-size:11px; font-weight:600; color:#475569;">({_mb.get("TN_REFIN", ("5 788 MDT", "Au 15/12/2026 • BCT"))[1]})</span></div></div>'
        '</div></div></div>',
        unsafe_allow_html=True
    )

    # === 2. ARCHITECTURE & PILIERS DE VALEUR (GRILLE 2x2 UNIFIEE) ===
    st.markdown("<div id='sec-piliers' style='scroll-margin-top:64px; font-size:18.5px; font-weight:800; color:#1e3a8a; background-color:#f8fafc; border-left:4px solid #1e3a8a; padding:6px 12px; border-radius:0 6px 6px 0; line-height:1.3; margin-top:14px; margin-bottom:4px;'>💎 Architecture Analytique &amp; Piliers de Valeur</div>", unsafe_allow_html=True)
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
            '<p style="color:#475569; font-size:13.5px; line-height:1.5; margin:0;">Exécution réaliste intégrant les <strong>frais réels tunisiens</strong> (courtage 0,80 % négociable, commission BVMT, RUS, TVA 19 %), séparation fiscale CTO/CEA et alertes de <strong>prise de profit à +7 % net</strong>.</p></div>',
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
    st.markdown('<div id=\"sec-palmares\" style=\"scroll-margin-top:64px;\"></div>', unsafe_allow_html=True)
    try:
        import ai_engine
        conn_v = sqlite3.connect("data/bvmt.db")
        tks_v = [r[0] for r in conn_v.execute("SELECT DISTINCT ticker FROM prices WHERE ticker NOT IN ('PX1','PX2','TUNINDEX','TUNINDEX20') LIMIT 18").fetchall()]
        conn_v.close()
        df_top_v = ai_engine.scan_bvmt_opportunities(tks_v, horizon_days=15)
        if not df_top_v.empty:
            st.markdown("<div style='font-size:18.5px; font-weight:800; color:#1e3a8a; background-color:#f8fafc; border-left:4px solid #1e3a8a; padding:6px 12px; border-radius:0 6px 6px 0; line-height:1.3; margin-top:14px; margin-bottom:4px;'>📡 Aperçu en direct — Dynamique Quantitative & Liquidité BVMT</div>", unsafe_allow_html=True)
            cols_show = [col for col in ["Valeur BVMT", "Tendance Quantitative", "Score IA (/100)", "Dernier Cours (TND)", "Liquidité BVMT"] if col in df_top_v.columns]
            st.dataframe(df_top_v[cols_show].head(3), width='stretch', hide_index=True)
    except Exception:
        pass

    st.markdown("<hr style='margin:6px 0; border:none; border-top:1px solid #E2E8F0;'>", unsafe_allow_html=True)

    # === 4. BAROMETRE DES OPCVM ===
    st.markdown('<div id=\"sec-opcvm\" style=\"scroll-margin-top:64px;\"></div>', unsafe_allow_html=True)
    try:
        co = sqlite3.connect("data/bvmt.db")
        opcvm_rows = co.execute("SELECT name, perf_1y, perf_3y FROM opcvm WHERE date = (SELECT MAX(date) FROM opcvm) AND perf_1y IS NOT NULL ORDER BY perf_1y DESC LIMIT 4").fetchall()
        co.close()
    except Exception:
        opcvm_rows = []

    if opcvm_rows:
        st.markdown("<div style='font-size:18.5px; font-weight:800; color:#1e3a8a; background-color:#f8fafc; border-left:4px solid #1e3a8a; padding:6px 12px; border-radius:0 6px 6px 0; line-height:1.3; margin-top:14px; margin-bottom:4px;'>🏦 Baromètre des OPCVM &amp; Fonds Tunisiens</div>", unsafe_allow_html=True)
        st.caption("Performances historiques constatées (les performances passées ne préjugent pas des résultats futurs).")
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
        st.markdown("<hr style='margin:6px 0; border:none; border-top:1px solid #E2E8F0;'>", unsafe_allow_html=True)

    # === 5. A LA UNE ("LIRE PLUS ->") ===
    st.markdown("<div id='sec-alaune' style='scroll-margin-top:64px; font-size:18.5px; font-weight:800; color:#1e3a8a; background-color:#f8fafc; border-left:4px solid #1e3a8a; padding:6px 12px; border-radius:0 6px 6px 0; line-height:1.3; margin-top:14px; margin-bottom:4px;'>📰 À la Une — Point de Presse, Lois &amp; Analyse Macro-Économique</div>", unsafe_allow_html=True)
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

    st.markdown("<hr style='margin:6px 0; border:none; border-top:1px solid #E2E8F0;'>", unsafe_allow_html=True)

    # === 6. FORMULES D'ACCES (6 OFFRES AVEC PASS PRO 48H/7J/30J) ===
    st.markdown("<div id='sec-offres' style='scroll-margin-top:64px; font-size:18.5px; font-weight:800; color:#1e3a8a; background-color:#f8fafc; border-left:4px solid #1e3a8a; padding:6px 12px; border-radius:0 6px 6px 0; line-height:1.3; margin-top:14px; margin-bottom:8px;'>&#128179; Formules d'Acc&egrave;s (Abonnements &amp; Pass Pro 48h / 7j / 30j)</div>", unsafe_allow_html=True)
    st.markdown("<style>.btaq-plans-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;} .btaq-partners-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:14px;} @media(max-width:768px){.btaq-plans-grid{grid-template-columns:repeat(2,1fr)!important;gap:8px!important;} .btaq-partners-grid{grid-template-columns:repeat(2,1fr)!important;gap:8px!important;}}</style>", unsafe_allow_html=True)
    plans = [
        ("&#127793; D&Eacute;COUVERTE", "Acc&egrave;s Gratuit", "0 TND", "/ mois", ["Vue d'ensemble &amp; 17 secteurs", "Point de Presse, Lois &amp; Macro", "Cotations &amp; indicateurs de risque"], "D&eacute;marrer", False),
        ("&#9889; PASS PRO FLEXIBLE", "Pass Pro 48h / 7j / 30j", "7,9 TND", "d&egrave;s 48h", ["48h (7,9 TND) &bull; 7j (19,9 TND) &bull; 30j (29,9 TND)", "Acc&egrave;s Pro &amp; IA complet sans engagement", "100 % d&eacute;ductible sur le Pro Mensuel"], "Choisir un Pass Pro", True),
        ("&#127891; &Eacute;TUDIANT (-50 %)", "Pack &Eacute;tudiant", "24,5 TND", "/ mois", ["Acc&egrave;s complet Pro + CFA", "Carte d'&eacute;tudiant valide requise", "Id&eacute;al &eacute;tudiants &amp; chercheurs"], "Offre &Eacute;tudiant", False),
        ("&#11088; POPULAIRE", "Pro Mensuel", "49 TND", "/ mois", ["Toutes les soci&eacute;t&eacute;s cot&eacute;es", "IA Pr&eacute;visionnelle &amp; Top 10", "Optimiseur UCITS &amp; Screening"], "Offre Mensuelle", True),
        ("&#127942; &Eacute;CONOMIE", "Pro Annuel", "450 TND", "/ an (2 mois offerts)", ["Tous les avantages Pro", "&Eacute;conomie de 138 TND / an", "Support prioritaire &amp; nouveaut&eacute;s"], "Offre Annuelle", False),
        ("&#127963; INSTITUTIONNEL", "Pack Institutionnel", "149 TND", "/ mois", ["Multi-portefeuilles &amp; API", "Analyse liquidit&eacute; &amp; OPCVM", "Visibilit&eacute; Partenaire"], "Offre Pro Desk", False),
    ]
    cards_html = ""
    for badge, titre, prix, unite, feats, btn_txt, is_primary in plans:
        b_bg = "#0F172A" if is_primary else "#F8FAFC"
        b_col = "#FFFFFF" if is_primary else "#0F172A"
        b_brd = "#0F172A" if is_primary else "#CBD5E1"
        lis = "".join([f"<li style='margin-bottom:3px;'>{x}</li>" for x in feats])
        cards_html += f"<div style='background:#FFFFFF;border:1px solid #CBD5E1;border-radius:10px;padding:12px;display:flex;flex-direction:column;justify-content:space-between;box-shadow:0 1px 3px rgba(15,23,42,0.05);'><div><div style='font-size:10.5px;font-weight:700;color:#1e3a8a;margin-bottom:3px;'>{badge}</div><div style='font-size:14.5px;font-weight:800;color:#0f172a;margin-bottom:3px;'>{titre}</div><div style='margin-bottom:6px;'><span style='font-size:16.5px;font-weight:800;color:#0f172a;'>{prix}</span> <span style='font-size:11.5px;color:#64748b;'>{unite}</span></div><ul style='padding-left:16px;margin:4px 0 10px 0;font-size:12.5px;line-height:1.45;color:#334155;'>{lis}</ul></div><a href='?view=register' target='_self' style='display:block;text-align:center;background:{b_bg};color:{b_col};border:1px solid {b_brd};border-radius:7px;padding:7px 8px;font-size:12px;font-weight:700;text-decoration:none;'>{btn_txt}</a></div>"
    st.markdown(f"<div class='btaq-plans-grid'>{cards_html}</div>", unsafe_allow_html=True)

    # === 7. PIED DE PAGE INSTITUTIONNEL EN 3 COLONNES ===
    st.markdown(
        '<div style="margin-top:28px; padding:22px 24px; background:#f8fafc; border-top:2px solid #1e3a8a; border-radius:10px; color:#475569; font-size:12.5px; line-height:1.6;">'
        '<div style="display:grid; grid-template-columns: repeat(3, 1fr); gap:20px; padding-bottom:14px; border-bottom:1px solid #e2e8f0;">'
        '<div><div style="font-size:13.5px; font-weight:700; color:#0f172a; margin-bottom:4px;">🏛️ βTAQ.AI</div><div>Terminal d\'analyse quantitative, sectorielle et prévisionnelle dédié à la Bourse des Valeurs Mobilières de Tunis (BVMT) et aux OPCVM.</div></div>'
        '<div><div style="font-size:13.5px; font-weight:700; color:#0f172a; margin-bottom:4px;">📐 Standards &amp; Méthodologie</div><div>Modélisation hybride calibrée BVMT (1 500 trajectoires, seuils ±6,09 %, backtest historique) • Allocation UCITS (5/10/40) • Fiscalité tunisienne (CTO/CEA, frais 0,80 % négociable).</div></div>'
        '<div><div style="font-size:13.5px; font-weight:700; color:#0f172a; margin-bottom:4px;">🛡️ Sécurité &amp; Gouvernance</div><div>Architecture à isolation de comptes (CTO / CEA), sauvegarde chiffrée des portefeuilles et synchronisation automatisée des données de marché.</div></div>'
        '</div>'
        '<div style="padding-top:12px; font-size:11.5px; color:#64748b;">ℹ️ <b>Avertissement réglementaire :</b> βTAQ.AI est un outil d\'aide à l\'analyse quantitative et financière. Les indicateurs, simulations et projections fournis sont présentés à titre purement informatif et ne constituent pas un conseil en investissement personnalisé.</div>'
        '</div>',
        unsafe_allow_html=True
    )

    st.markdown('---')
    with st.expander('\U0001f310 Espace Communautaire, Guide D\u00e9butant & Newsletter \u03b2TAQ.AI', expanded=False):
        _tf, _tg, _tn = st.tabs(['\U0001f4ac Forum \u00c9conomique (Membres)', '\U0001f4d6 Guide D\u00e9butant & Plan du Site', '\U0001f4e8 Newsletter BVMT'])
        with _tf:
            _u_ok = st.session_state.get('auth_user')
            if not _u_ok:
                st.warning('\U0001f512 Le Forum \u00c9conomique est r\u00e9serv\u00e9 aux membres inscrits. Connectez-vous ou cr\u00e9ez un compte gratuit pour acc\u00e9der aux discussions.')
            else:
                import sqlite3 as _sqf
                with _sqf.connect('data/bvmt.db', timeout=10) as _cf:
                    _cf.execute('CREATE TABLE IF NOT EXISTS forum_posts(id INTEGER PRIMARY KEY AUTOINCREMENT, author TEXT, topic TEXT, message TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)')
                    with st.form('lp_forum_form', clear_on_submit=True):
                        _ft = st.selectbox('Th\u00e8me', ['March\u00e9 BVMT', 'Fiscalit\u00e9 & CEA', 'Analyse Technique & IA', 'Macro\u00e9conomie Tunisie'])
                        _fm = st.text_area('Votre analyse ou question', height=80)
                        if st.form_submit_button('Publier sur le forum') and _fm.strip():
                            _au_n = _u_ok.get('full_name') or _u_ok.get('username') or 'Membre'
                            _cf.execute('INSERT INTO forum_posts(author,topic,message) VALUES(?,?,?)', (_au_n, _ft, _fm.strip()))
                            st.success('Message publi\u00e9 !')
                    for _au, _tp, _ms, _dt in _cf.execute('SELECT author, topic, message, created_at FROM forum_posts ORDER BY id DESC LIMIT 8').fetchall():
                        st.info(f'**{_tp}** \u2022 *{_au}* ({str(_dt)[:16]})\n\n{_ms}')
        with _tg:
            st.markdown('#### \U0001f9ed Manuel D\u00e9butant : Premiers Pas sur \u03b2TAQ.AI (Web & Mobile)\n1. **Suivre le march\u00e9 en direct** : Consultez le bandeau officiel BVMT (TUNINDEX, TUNINDEX20) et les **5 tableaux Palmar\u00e8s** en haut de page.\n2. **Analyser une action** : Ouvrez l\u2019**Annuaire & Fiches Boursi\u00e8res** ou la **Projection IA** (Golden/Death Cross et sc\u00e9narios probabilistes).\n3. **Optimiser sa fiscalit\u00e9 (CEA)** : Utilisez le **Simulateur CEA** pour calculer votre \u00e9conomie d\u2019imp\u00f4t en Tunisie.\n4. **S\u2019entra\u00eener sans risque** : Testez vos ordres sur le **Compte Virtuel** avant le **Portefeuille R\u00e9el**.\n5. **Synchronisation Mobile** : Retrouvez vos alertes et ordres sur l\u2019application mobile **\u03b2TAQ.AI**.\n\n#### \U0001f5fa\ufe0f Plan du Site (Sitemap)\n- **Accueil & March\u00e9 Live** : Synth\u00e8se BVMT, Macro Tunisie, 5 Palmar\u00e8s, Fiches Valeurs, Forum & Newsletter.\n- **Espace Analyse & IA** : Projection IA (1\u201330 jours), Scanner Golden/Death Cross, Indicateurs Techniques (RSI, MACD, Bollinger, ATR).\n- **Gestion de Portefeuille** : Simulateur Fiscal CEA, Compte Virtuel, Portefeuille R\u00e9el, Carnet d\u2019Ordres & Frais BVMT.\n- **Espace Client & Mobile** : Profil utilisateur, Alertes temps r\u00e9el, S\u00e9curit\u00e9 & D\u00e9connexion auto (15 min).')
        with _tn:
            with st.form('lp_newsletter_form', clear_on_submit=True):
                _n1, _n2 = st.columns([2, 1])
                _ne = _n1.text_input('Votre adresse e-mail', placeholder='exemple@domaine.tn')
                _nf = _n2.selectbox('Fr\u00e9quence', ['Briefing Quotidien BVMT', 'Synth\u00e8se Hebdomadaire IA'])
                if st.form_submit_button('S\u2019inscrire \u00e0 la Newsletter') and '@' in _ne:
                    import sqlite3 as _sqn
                    with _sqn.connect('data/bvmt.db', timeout=10) as _cn:
                        _cn.execute('CREATE TABLE IF NOT EXISTS newsletter_subscribers(id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT UNIQUE, frequency TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)')
                        _cn.execute('INSERT OR REPLACE INTO newsletter_subscribers(email, frequency) VALUES(?, ?)', (_ne.strip().lower(), _nf))
                    st.success('Inscription confirm\u00e9e \u00e0 la Newsletter \u03b2TAQ.AI !')

    # === 8. ESPACE PARTENAIRES INSTITUTIONNELS & FOOTER COMPLET ===
    st.markdown('<div id=\"sec-partenaires\" style=\"scroll-margin-top:64px;\"></div>', unsafe_allow_html=True)
    st.markdown('''<div style="margin-top:16px;padding:18px 22px;background:#F8FAFC;border:1px solid #CBD5E1;border-radius:12px;">
    <div style="text-align:center;font-size:12px;font-weight:800;color:#0B192C;letter-spacing:0.6px;margin-bottom:12px;text-transform:uppercase;">Espace Partenaires Institutionnels &amp; Sponsors Officiels (4 Emplacements Disponibles)</div>
    <div class="btaq-partners-grid">
      <div style="background:#FFFFFF;border:1.5px dashed #CBD5E1;border-radius:10px;padding:14px 10px;text-align:center;"><div style="font-size:11px;font-weight:800;color:#D4AF37;">EMPLACEMENT 01</div><div style="font-size:13px;font-weight:700;color:#0B192C;margin:4px 0;">Banque Partenaire</div><div style="font-size:11px;color:#64748B;">Présentation institutionnelle</div></div>
      <div style="background:#FFFFFF;border:1.5px dashed #CBD5E1;border-radius:10px;padding:14px 10px;text-align:center;"><div style="font-size:11px;font-weight:800;color:#D4AF37;">EMPLACEMENT 02</div><div style="font-size:13px;font-weight:700;color:#0B192C;margin:4px 0;">Soci&eacute;t&eacute; de Gestion OPCVM</div><div style="font-size:11px;color:#64748B;">Présentation institutionnelle</div></div>
      <div style="background:#FFFFFF;border:1.5px dashed #CBD5E1;border-radius:10px;padding:14px 10px;text-align:center;"><div style="font-size:11px;font-weight:800;color:#D4AF37;">EMPLACEMENT 03</div><div style="font-size:13px;font-weight:700;color:#0B192C;margin:4px 0;">Interm&eacute;diaire en Bourse</div><div style="font-size:11px;color:#64748B;">Information institutionnelle</div></div>
      <div style="background:#FFFFFF;border:1.5px dashed #CBD5E1;border-radius:10px;padding:14px 10px;text-align:center;"><div style="font-size:11px;font-weight:800;color:#D4AF37;">EMPLACEMENT 04</div><div style="font-size:13px;font-weight:700;color:#0B192C;margin:4px 0;">Compagnie Assurance</div><div style="font-size:11px;color:#64748B;">&Eacute;pargne &amp; Pr&eacute;voyance</div></div>
    </div>
    <div style="text-align:center;padding-top:10px;border-top:1px solid #E2E8F0;color:#475569;font-size:0.84rem;"><strong><span style="color:#D4AF37;">&#946;</span>TAQ<span style="color:#10B981;">.AI</span> &mdash; Bourse, Technologie &amp; Analyse Quantitative</strong><br><span style="font-size:0.78rem;color:#64748B;">&copy; 2026 &beta;TAQ.AI &mdash; Tous droits r&eacute;serv&eacute;s &bull; 01 Rue 13 Ao&ucirc;t 1956, Carthage Byrsa, 2025 Tunis &bull; <a href="https://btaq.tn" target="_blank" style="color:#0B192C;font-weight:600;text-decoration:none;">www.btaq.tn</a> &bull; contact@btaq.tn</span></div>
    </div>''', unsafe_allow_html=True)
    import importlib, social_bar; importlib.reload(social_bar); from social_bar import get_social_bar_html
    st.markdown(get_social_bar_html(), unsafe_allow_html=True)
    from legal_footer import render_legal_footer
    render_legal_footer()
    try:
        import importlib, vitrine_assistant
        importlib.reload(vitrine_assistant)
        vitrine_assistant.render_vitrine_assistant()
    except Exception:
        pass
