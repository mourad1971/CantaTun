import os, re, time, hmac, hashlib, secrets, sqlite3
from urllib.parse import quote
import streamlit as st
import auth_manager, captcha_security

def _mask_email(em: str) -> str:
    if "@" not in (em or ""): return ""
    u, d = em.split("@", 1)
    return (u[:2] + "***@" + d) if len(u) > 2 else ("***@" + d)

def _mask_phone(ph: str) -> str:
    dig = "".join(c for c in (ph or "") if c.isdigit())
    return ("***" + dig[-4:]) if len(dig) >= 4 else ""

def find_user_by_identifier(ident: str, db_path: str = "data/bvmt.db"):
    q = (ident or "").strip().lower()
    if not q: return None
    conn = sqlite3.connect(db_path, timeout=5)
    row = conn.execute("SELECT id, username, full_name, email, phone, is_active FROM users WHERE LOWER(username)=? OR LOWER(COALESCE(email,''))=?", (q, q)).fetchone()
    if not row:
        dig = "".join(c for c in q if c.isdigit())
        if len(dig) >= 8:
            for r in conn.execute("SELECT id, username, full_name, email, phone, is_active FROM users WHERE COALESCE(phone,'')<>''"):
                p_d = "".join(c for c in str(r[4]) if c.isdigit())
                if len(p_d) >= 8 and p_d[-8:] == dig[-8:]: row = r; break
    conn.close()
    if not row or int(row[5] or 0) != 1: return None
    return {"id": row[0], "username": row[1], "full_name": row[2], "email": row[3] or "", "phone": row[4] or ""}
def validate_strong_password(pw: str) -> tuple[bool, str]:
    if len(pw or "") < 10 or not any(c.isupper() for c in pw) or not any(c.islower() for c in pw) or not any(c.isdigit() for c in pw) or not any(not c.isalnum() for c in pw):
        return False, "Mot de passe faible : 10 caractères min. (1 majuscule, 1 minuscule, 1 chiffre, 1 spécial)."
    return True, "OK"

def issue_otp(scope: str, channel: str, email: str, phone: str) -> tuple[bool, str, str]:
    code = f"{secrets.randbelow(1000000):06d}"
    st.session_state[f"{scope}_hash"] = hashlib.sha256(code.encode()).hexdigest()
    st.session_state[f"{scope}_exp"], st.session_state[f"{scope}_tries"] = time.time() + 600, 0
    if channel == "email":
        if "@" not in (email or ""): return False, "Aucune adresse e-mail enregistrée sur ce compte.", ""
        ok, msg = captcha_security.send_signup_otp_email(email.strip())
        if ok and st.session_state.get("otp_hash"):
            st.session_state[f"{scope}_hash"] = st.session_state["otp_hash"]
        return ok, msg, ""
    dig = "".join(c for c in (phone or "") if c.isdigit())
    if len(dig) == 8: dig = "216" + dig
    if len(dig) < 10: return False, "Aucun numéro WhatsApp valide enregistré sur ce compte.", ""
    wa_txt = quote(f"βTAQ.AI — Code de sécurité : {code} (valable 10 min).")
    return True, f"Code WhatsApp généré pour {_mask_phone(dig)} (valable 10 min).", f"https://wa.me{dig}?text={wa_txt}"

def check_otp(scope: str, code_in: str) -> tuple[bool, str]:
    if time.time() > float(st.session_state.get(f"{scope}_exp", 0)):
        return False, "Code expiré (10 min). Générez un nouveau code."
    tries = int(st.session_state.get(f"{scope}_tries", 0)) + 1
    st.session_state[f"{scope}_tries"] = tries
    if tries > 5: return False, "Trop de tentatives (5 max). Demandez un nouveau code."
    h_exp = st.session_state.get(f"{scope}_hash", "")
    h_got = hashlib.sha256((code_in or "").strip().encode()).hexdigest()
    if h_exp and hmac.compare_digest(h_exp, h_got):
        for k in (f"{scope}_hash", f"{scope}_exp", f"{scope}_tries"): st.session_state.pop(k, None)
        return True, "Code vérifié."
    return False, "Code OTP incorrect."

def render_forgot_password_box(db_path: str = "data/bvmt.db"):
    with st.expander("🔑 Mot de passe oublié ? Réinitialisation sécurisée (E-mail ou WhatsApp)", expanded=bool(st.session_state.get("fp_open"))):
        ident = st.text_input("Votre Identifiant, E-mail ou Téléphone *", key="fp_ident")
        ch = st.radio("Canal d'envoi du code OTP :", ["📧 Adresse E-mail", "💬 WhatsApp"], horizontal=True, key="fp_ch")
        if st.button("📩 Envoyer le code OTP à 6 chiffres", key="fp_send", width="stretch"):
            u = find_user_by_identifier(ident, db_path)
            if not u: st.error("Aucun compte actif trouvé avec cet identifiant, e-mail ou téléphone.")
            else:
                ok, msg, wa_url = issue_otp("fp_otp", "email" if "E-mail" in ch else "wa", u["email"], u["phone"])
                if ok:
                    st.session_state["fp_uid"], st.session_state["fp_open"], st.session_state["fp_wa"] = u["id"], True, wa_url
                    st.success(f"{msg} ({_mask_email(u['email']) if 'E-mail' in ch else _mask_phone(u['phone'])})")
                else: st.error(msg)
        if st.session_state.get("fp_wa"):
            st.link_button("📲 Recevoir / Ouvrir mon code sur WhatsApp", st.session_state["fp_wa"], width="stretch")
        if st.session_state.get("fp_uid") and st.session_state.get("fp_otp_hash"):
            c_in = st.text_input("Code OTP reçu (6 chiffres) *", max_chars=6, key="fp_code")
            np1 = st.text_input("Nouveau mot de passe fort *", type="password", key="fp_np1")
            np2 = st.text_input("Confirmer le nouveau mot de passe *", type="password", key="fp_np2")
            if st.button("✅ Valider et réinitialiser mon mot de passe", type="primary", key="fp_save", width="stretch"):
                ok_c, msg_c = check_otp("fp_otp", c_in)
                ok_p, msg_p = validate_strong_password(np1)
                if not ok_c: st.error(msg_c)
                elif not ok_p: st.error(msg_p)
                elif np1 != np2: st.error("Les deux mots de passe ne correspondent pas.")
                else:
                    ok_u, msg_u = auth_manager.change_user_password(int(st.session_state["fp_uid"]), np1, db_path)
                    if ok_u:
                        for k in ("fp_uid", "fp_open", "fp_wa"): st.session_state.pop(k, None)
                        st.success("Mot de passe réinitialisé ! Vous pouvez maintenant vous connecter.")
                    else: st.error(msg_u)

def apply_verified_account_security_update(uid: int, new_username: str, new_email: str, new_pw: str, db_path: str = "data/bvmt.db") -> tuple[bool, str]:
    nu, ne = (new_username or "").strip(), (new_email or "").strip().lower()
    if len(nu) < 3 or not re.match(r"^[A-Za-z0-9_.-]+$", nu):
        return False, "Identifiant invalide (3 caractères min. : lettres, chiffres, _, ., -)."
    if ne and "@" not in ne:
        return False, "Format d'adresse e-mail invalide."
    conn = sqlite3.connect(db_path, timeout=5)
    try:
        if conn.execute("SELECT 1 FROM users WHERE LOWER(username)=? AND id<>?", (nu.lower(), uid)).fetchone():
            return False, "Cet identifiant est déjà utilisé par un autre compte."
        if ne and conn.execute("SELECT 1 FROM users WHERE LOWER(COALESCE(email,''))=? AND id<>?", (ne, uid)).fetchone():
            return False, "Cette adresse e-mail est déjà associée à un autre compte."
        conn.execute("UPDATE users SET username=?, email=? WHERE id=?", (nu, ne, uid))
        conn.commit()
    finally:
        conn.close()
    if new_pw:
        ok_p, msg_p = auth_manager.change_user_password(uid, new_pw, db_path)
        if not ok_p: return False, msg_p
    return True, "Paramètres de sécurité mis à jour avec succès."
