import ipaddress, os, random, re, requests, sqlite3
import streamlit as st
import auth_manager

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bvmt.db")

DIAL_CODES = [
    ("+216", "🇹🇳 Tunisie (+216)"),
    ("+33",  "🇫🇷 France (+33)"),
    ("+213", "🇩🇿 Algérie (+213)"),
    ("+212", "🇲🇦 Maroc (+212)"),
    ("+218", "🇱🇾 Libye (+218)"),
    ("+1",   "🇺🇸 USA / Canada (+1)"),
    ("+44",  "🇬🇧 Royaume-Uni (+44)"),
    ("+49",  "🇩🇪 Allemagne (+49)"),
    ("+39",  "🇮🇹 Italie (+39)"),
    ("+971", "🇦🇪 Émirats Arabes Unis (+971)"),
    ("+966", "🇸🇦 Arabie Saoudite (+966)"),
    ("+41",  "🇨🇭 Suisse (+41)"),
    ("+32",  "🇧🇪 Belgique (+32)"),
]

def _first_public_ip(xff: str) -> str:
    for raw in (xff or "").split(","):
        try:
            ip_obj = ipaddress.ip_address(raw.strip())
            if ip_obj.is_global: return raw.strip()
        except ValueError: continue
    return ""

@st.cache_data(ttl=86400, show_spinner=False)
def _detect_default_dial() -> str:
    try:
        hdrs = st.context.headers
        ip = _first_public_ip(hdrs.get("X-Forwarded-For") or hdrs.get("x-forwarded-for") or "")
        if ip:
            r = requests.get(f"https://ipwho.is{ip}", timeout=2.5)
            if r.status_code == 200 and r.json().get("success"):
                cc = "+" + str(r.json().get("calling_code") or "").lstrip("+")
                if any(d[0] == cc for d in DIAL_CODES): return cc
    except Exception: pass
    return "+216"

def _normalize_phone(dial: str, raw: str) -> str:
    d, dd = re.sub(r"\D", "", raw or ""), dial.lstrip("+")
    if d.startswith("00" + dd): return d[len(dd)+2:]
    if d.startswith(dd) and len(d) > 8: return d[len(dd):]
    return d

def _validate_tax_id(dial: str, val: str) -> bool:
    c = re.sub(r"[\s/\-]+", "", (val or "").strip().upper())
    return bool(re.match(r"^\d{7}[A-Z][ABPND][MCSE]\d{3}$", c) or re.match(r"^\d{7}[A-Z]$", c)) if dial == "+216" else bool(re.match(r"^[A-Z0-9]{6,20}$", c))

def _username_exists(u: str) -> bool:
    try:
        cn = sqlite3.connect(DB_PATH, timeout=5)
        r = cn.execute("SELECT 1 FROM users WHERE lower(username)=?", (u.lower(),)).fetchone()
        cn.close(); return r is not None
    except Exception: return False

def render_registration_form(create_session_fn):
    if "captcha_a" not in st.session_state or "captcha_b" not in st.session_state:
        st.session_state["captcha_a"] = random.randint(4, 19)
        st.session_state["captcha_b"] = random.randint(3, 15)

    _, col_main, _ = st.columns([0.25, 2.5, 0.25])
    with col_main:
        st.markdown("#### 📝 Créer un compte client (Particulier ou Société)")
        st.caption("Renseignez vos coordonnées normalisées pour activer votre accès Découverte gratuit et l'édition conforme de vos factures Pro.")
        st.markdown("#### ?? Cr?er un compte ?TAQ.AI ? Choisissez votre profil")
        st.caption("S?lectionnez votre cat?gorie pour adapter votre espace (Challenge Campus 2026, Optimisation Fiscale CEA ou Outils Quantitatifs Pro).")
        PROFILS_BTAQ = [
        "?? ?tudiant (Finance, Gestion, Commerce, ?conomie ? Challenge Campus 2026)",
        "?? Profession Lib?rale (M?decin, Avocat, Expert-Comptable, Architecte...)",
        "?? Salari? / Enseignant / Fonctionnaire",
        "?? Op?rateur Financier / Soci?t? (Courtier, OPCVM, Banque, Entreprise)"
        ]
        target_prof = st.selectbox("Votre profil cible *", PROFILS_BTAQ, key="reg_target_profile")
        acc_type = "Soci?t?" if "Op?rateur Financier" in target_prof else "Particulier"
        dial_keys = [d[0] for d in DIAL_CODES]
        def_dial = _detect_default_dial()
        def_idx = dial_keys.index(def_dial) if def_dial in dial_keys else 0

        with st.form("register_form", clear_on_submit=False):
            st.markdown("###### 1. Identité & Contact")
            r1_c1, r1_c2 = st.columns(2, gap="medium")
            reg_u = r1_c1.text_input("Identifiant *", placeholder="ex: karim_invest")
            reg_fn = r1_c2.text_input("Nom complet *", placeholder="ex: Karim Ben Salem")
            reg_email = st.text_input("Adresse Email *", placeholder="ex: contact@domaine.tn")
            r2_c1, r2_c2 = st.columns(2, gap="medium")
            reg_dial = r2_c1.selectbox("Indicatif pays *", dial_keys, index=def_idx, format_func=lambda k: dict(DIAL_CODES)[k])
            reg_phone_raw = r2_c2.text_input("Numéro de téléphone *", placeholder="ex: 98 000 000")

            st.markdown("###### 2. Adresse Postale Normalisée")
            reg_rue = st.text_input("Rue / Avenue / Résidence *", placeholder="ex: 14 Avenue Habib Bourguiba")
            r3_c1, r3_c2 = st.columns(2, gap="medium")
            reg_cp = r3_c1.text_input("Code postal *", placeholder="ex: 1001")
            reg_ville = r3_c2.text_input("Ville / Gouvernorat *", placeholder="ex: Tunis")

            reg_comp, reg_tax, reg_hq = "", "", ""
            if acc_type == "Société":
                st.markdown("###### 3. Informations Légales de la Société (RNE / MF)")
                r4_c1, r4_c2 = st.columns(2, gap="medium")
                reg_comp = r4_c1.text_input("Raison sociale *", placeholder="ex: Carthage Investissement SA")
                reg_tax = r4_c2.text_input("Matricule Fiscal / RNE *", placeholder="ex: 1234567/A/M/000")
                reg_hq = st.text_input("Adresse du siège social *", placeholder="ex: Rue du Lac Léman, 1053 Tunis")

            st.markdown("###### 4. Sécurité & Contrôle Anti-Robot")
            r5_c1, r5_c2 = st.columns(2, gap="medium")
            reg_pw = r5_c1.text_input("Mot de passe *", type="password")
            reg_pw2 = r5_c2.text_input("Confirmer le mot de passe *", type="password")
            st.caption("🔒 Minimum **10 caractères** : **1 majuscule**, **1 minuscule**, **1 chiffre** et **1 caractère spécial** (`@`, `#`, `!`, `$`).")
            ca, cb = st.session_state["captcha_a"], st.session_state["captcha_b"]
            cap_ans = st.text_input(f"🤖 Vérification anti-robot : Combien font {ca} + {cb} ? *", placeholder="Résultat en chiffres")
            submitted = st.form_submit_button("Créer mon compte sécurisé", type="primary", width="stretch")

            if submitted:
                errors = []
                u_clean, fn_clean, em_clean = reg_u.strip().lower(), reg_fn.strip(), reg_email.strip().lower()
                digits_tel = _normalize_phone(reg_dial, reg_phone_raw)
                rue_clean, cp_clean, ville_clean = reg_rue.strip(), reg_cp.strip(), reg_ville.strip()
                if not cap_ans.strip().isdigit() or int(cap_ans.strip()) != (ca + cb):
                    st.session_state["captcha_a"], st.session_state["captcha_b"] = random.randint(4, 19), random.randint(3, 15)
                    errors.append("🤖 Vérification anti-robot échouée : réponse incorrecte.")
                if not re.match(r"^[a-z0-9_]{4,24}$", u_clean):
                    errors.append("Identifiant invalide : 4 à 24 caractères (lettres minuscules, chiffres ou `_`).")
                elif _username_exists(u_clean):
                    errors.append(f"L'identifiant `{u_clean}` est déjà utilisé.")
                if len(fn_clean.split()) < 2 or len(fn_clean) < 5:
                    errors.append("Nom complet invalide : indiquez votre prénom et votre nom.")
                if not re.match(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", em_clean):
                    errors.append("Adresse Email non conforme.")
                if reg_dial == "+216" and not re.match(r"^[234579]\d{7}$", digits_tel):
                    errors.append("Numéro tunisien invalide : 8 chiffres commençant par 2, 3, 4, 5, 7 ou 9.")
                elif reg_dial != "+216" and not (7 <= len(digits_tel) <= 14):
                    errors.append("Numéro international invalide (7 à 14 chiffres).")
                if len(rue_clean) < 5 or len(ville_clean) < 2 or (reg_dial == "+216" and not re.match(r"^\d{4}$", cp_clean)) or not cp_clean:
                    errors.append("Adresse ou code postal invalide (4 chiffres en Tunisie).")
                if acc_type == "Société":
                    if len(reg_comp.strip()) < 2: errors.append("Raison sociale obligatoire.")
                    if not _validate_tax_id(reg_dial, reg_tax): errors.append("Matricule Fiscal / RNE non conforme aux normes.")
                    if len(reg_hq.strip()) < 8: errors.append("Adresse du siège social obligatoire.")
                ok_pw, msg_pw = auth_manager.validate_strong_password(reg_pw)
                if not ok_pw: errors.append(msg_pw)
                elif reg_pw != reg_pw2: errors.append("Les deux mots de passe ne correspondent pas.")
                if errors:
                    for e in errors: st.error(e)
                else:
                    ok_r, msg_r = auth_manager.register_client_profile(u_clean, fn_clean, reg_pw, acc_type, em_clean, f"{reg_dial} {digits_tel}", f"{rue_clean}, {cp_clean} {ville_clean}", reg_comp.strip(), reg_tax.strip().upper(), reg_hq.strip(), DB_PATH)
                    if ok_r:
                        st.session_state.pop("captcha_a", None); st.session_state.pop("captcha_b", None)
                        st.success("Compte sécurisé créé ! Connexion...")
                        user_obj = auth_manager.authenticate_user(u_clean, reg_pw, DB_PATH)
                        st.session_state["auth_user"] = user_obj
                        if user_obj and callable(create_session_fn): create_session_fn(user_obj)
                        st.query_params["page"] = "Abonnement"
                        try:
                            import cloud_sync; cloud_sync.push_db_to_github(f"Inscription {u_clean}")
                        except Exception: pass
                        st.rerun()
                    else: st.error(msg_r)