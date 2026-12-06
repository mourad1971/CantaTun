import py_compile

# 1. Corriger le script anti-autofill dans app.py (ne plus mettre one-time-code sur tous les inputs)
with open("app.py", "r", encoding="utf-8") as f:
    code = f.read()

code = code.replace("i.setAttribute('autocomplete','one-time-code');", "i.setAttribute('autocomplete','off');", 1)

# 2. Ne plus re-bloquer sur le CAPTCHA une fois que le code OTP a deja ete envoye au 1er clic
old_cap_chk = '''            _cap_ok, _cap_msg = _cap_sec.verify_visual_captcha(_cap_user)
            if not _consent.get("accepted"):
                st.error("⚠️ Acceptez les 6 Chartes de Gouvernance βTAQ.AI (v2.0 - 2026).")
            elif not _cap_ok:'''

new_cap_chk = '''            _otp_pending = bool(st.session_state.get("otp_hash")) and (st.session_state.get("otp_email") == reg_email.strip().lower())
            _cap_ok, _cap_msg = (True, "OK") if _otp_pending else _cap_sec.verify_visual_captcha(_cap_user)
            if not _consent.get("accepted"):
                st.error("⚠️ Acceptez les 6 Chartes de Gouvernance βTAQ.AI (v2.0 - 2026).")
            elif not _cap_ok:'''

assert old_cap_chk in code, "Bloc _cap_ok introuvable"
code = code.replace(old_cap_chk, new_cap_chk, 1)

with open("app.py", "w", encoding="utf-8") as f:
    f.write(code)

py_compile.compile("app.py", doraise=True)
print("CAPTCHA_ET_OTP_CLEAN_LOCAL_OK")
