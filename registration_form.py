import random, re, requests
import streamlit as st
import auth_manager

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

@st.cache_data(ttl=86400, show_spinner=False)
def _detect_default_dial() -> str:
    try:
        hdrs = st.context.headers
        xff = hdrs.get("X-Forwarded-For") or hdrs.get("x-forwarded-for") or ""
        ip = xff.split(",")[0].strip() if xff else ""
        if ip and not ip.startswith(("10.", "192.168.", "172.", "127.")):
            r = requests.get(f"https://ipwho.is{ip}", timeout=2.5)
            if r.status_code == 200 and r.json().get("success"):
                cc = str(r.json().get("calling_code") or "")
                if cc and not cc.startswith("+"):
                    cc = "+" + cc
                if any(d[0] == cc for d in DIAL_CODES):
                    return cc
    except Exception:
        pass
    return "+216"

def _validate_tn_tax_or_rne(val: str) -> bool:
    clean = re.sub(r"[\s/\-]+", "", val.strip().upper())
    return bool(re.match(r"^\d{7}[A-Z][ABPND][MCSE]\d{3}$", clean) or re.match(r"^\d{7}[A-Z]$", clean))

def _validate_password_strength(pw: str) -> list:
    errs = []
    if len(pw) < 10: errs.append("10 caractères min.")
    if not re.search(r"[A-Z]", pw): errs.append("1 majuscule")
    if not re.search(r"[a-z]", pw): errs.append("1 minuscule")
    if not re.search(r"\d", pw): errs.append("1 chiffre")
    if not re.search(r"[^A-Za-z0-9]", pw): errs.append("1 caractère spécial")
    return errs

def render_registration_form(create_session_fn):
    if "captcha_a" not in st.session_state or "captcha_b" not in st.session_state:
        st.session_state["captcha_a"] = random.randint(4, 19)
        st.session_state["captcha_b"] = random.randint(3, 15)

    _, col_r2, _ = st.columns([0.4, 2.2, 0.4])
    with col_r2:
        st.markdown("#### 📝 Créer un compte client (Particulier ou Société)")
        st.caption("Renseignez vos coordonnées normalisées pour activer votre accès Découverte gratuit et l'édition conforme de vos factures Pro.")
        acc_type = st.radio("Type de souscripteur", ["Particulier", "Société"], horizontal=True, key="reg_acc_type")
        dial_keys = [d[0] for d in DIAL_CODES]
        def_dial = _detect_default_dial()
        def_idx = dial_keys.index(def_dial) if def_dial in dial_keys else 0

        with st.form("register_form"):
            st.markdown("###### 1. Identité & Contact")
            rc1, rc2 = st.columns(2)
            reg_u = rc1.text_input("Identifiant souhaité *", placeholder="ex: karim_invest")
            reg_fn = rc2.text_input("Nom complet / Représentant légal *", placeholder="ex: Karim Ben Salem")
            ec1, ec2, ec3 = st.columns([1.4, 0.9, 1.1])
            reg_email = ec1.text_input("Adresse Email *", placeholder="ex: contact@domaine.tn")
            reg_dial = ec2.selectbox("Indicatif pays *", dial_keys, index=def_idx, format_func=lambda k: dict(DIAL_CODES)[k])
            reg_phone_num = ec3.text_input("Numéro mobile / fixe *", placeholder="ex: 98 000 000")

            st.markdown("###### 2. Adresse Postale Normalisée")
            ac1, ac2, ac3 = st.columns([2.2, 0.9, 1.2])
            reg_rue = ac1.text_input("Rue / Avenue / Résidence *", placeholder="ex: 14 Avenue Habib Bourguiba")
            reg_cp = ac2.text_input("Code postal *", placeholder="ex: 1001")
            reg_ville = ac3.text_input("Ville / Gouvernorat *", placeholder="ex: Tunis")

            reg_comp, reg_tax, reg_hq = "", "", ""
            if acc_type == "Société":
                st.markdown("###### 3. Informations Légales (Normes RNE / MF)")
                sc1, sc2 = st.columns(2)
                reg_comp = sc1.text_input("Raison sociale officielle *", placeholder="ex: Carthage Investissement SA")
                reg_tax = sc2.text_input("Matricule Fiscal (MF) ou RNE *", placeholder="ex: 1234567/A/M/000 ou 1234567A")
                reg_hq = st.text_input("Adresse complète du siège social *", placeholder="ex: Rue du Lac Léman, 1053 Tunis")

            st.markdown("###### 4. Sécurité & Contrôle Anti-Robot")
            pc1, pc2 = st.columns(2)
            reg_pw = pc1.text_input("Mot de passe haute sécurité *", type="password")
            reg_pw2 = pc2.text_input("Confirmer le mot de passe *", type="password")
            st.caption("🔒 Minimum **10 caractères**, incluant **1 majuscule**, **1 minuscule**, **1 chiffre** et **1 caractère spécial** (`@`, `#`, `!`, `$`).")
            ca, cb = st.session_state["captcha_a"], st.session_state["captcha_b"]
            cap_ans = st.text_input(f"🤖 Vérification anti-robot : Combien font {ca} + {cb} ? *", placeholder="Résultat en chiffres")
            submitted = st.form_submit_button("Créer mon compte sécurisé", type="primary", width="stretch")

            if submitted:
                errors = []
                u_clean, fn_clean, em_clean = reg_u.strip().lower(), reg_fn.strip(), reg_email.strip().lower()
                digits_tel = re.sub(r"\D", "", reg_phone_num)
                rue_clean, cp_clean, ville_clean = reg_rue.strip(), reg_cp.strip(), reg_ville.strip()
                if not cap_ans.strip().isdigit() or int(cap_ans.strip()) != (ca + cb):
                    st.session_state["captcha_a"] = random.randint(4, 19)
                    st.session_state["captcha_b"] = random.randint(3, 15)
                    errors.append("🤖 Vérification anti-robot échouée : réponse incorrecte.")
                if not re.match(r"^[a-z0-9_]{4,24}$", u_clean):
                    errors.append("Identifiant invalide (4 à 24 caractères : lettres minuscules, chiffres ou `_`).")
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
                    if not _validate_tn_tax_or_rne(reg_tax): errors.append("Matricule Fiscal / RNE non conforme aux normes tunisiennes.")
                    if len(reg_hq.strip()) < 8: errors.append("Adresse du siège social obligatoire.")
                pw_errs = _validate_password_strength(reg_pw)
                if pw_errs: errors.append("Mot de passe faible : manque " + ", ".join(pw_errs) + ".")
                elif reg_pw != reg_pw2: errors.append("Les deux mots de passe ne correspondent pas.")
                if errors:
                    for e in errors: st.error(e)
                else:
                    ok_r, msg_r = auth_manager.register_client_profile(u_clean, fn_clean, reg_pw, acc_type, em_clean, f"{reg_dial} {digits_tel}", f"{rue_clean}, {cp_clean} {ville_clean}", reg_comp.strip(), reg_tax.strip().upper(), reg_hq.strip())
                    if ok_r:
                        st.session_state.pop("captcha_a", None); st.session_state.pop("captcha_b", None)
                        st.success("Compte sécurisé créé ! Connexion...")
                        st.session_state["auth_user"] = auth_manager.authenticate_user(u_clean, reg_pw)
                        create_session_fn(st.session_state["auth_user"])
                        st.query_params["page"] = "Abonnement"
                        try:
                            import cloud_sync; cloud_sync.push_db_to_github(f"Inscription {u_clean}")
                        except Exception: pass
                        st.rerun()
                    else: st.error(msg_r)
