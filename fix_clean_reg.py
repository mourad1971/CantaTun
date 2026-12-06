import py_compile

with open("app.py", "r", encoding="utf-8") as f:
    lines = f.read().splitlines()

start = next(i for i, l in enumerate(lines) if "import captcha_security as _cap_sec" in l)
end = next(i for i, l in enumerate(lines) if l.strip() == "st.stop()" and i > start)

clean_block = '''        import captcha_security as _cap_sec
        _cap_user = _cap_sec.render_visual_captcha_widget()
        _otp_code_in = st.text_input("📧 Code OTP reçu par e-mail (6 chiffres — requis après 1er clic)", max_chars=6, key="reg_otp_in")
        _consent = legal_footer.render_signup_consent()
        if st.form_submit_button("Créer mon compte sécurisé", type="primary", width='stretch'):
            _cap_ok, _cap_msg = _cap_sec.verify_visual_captcha(_cap_user)
            if not _consent.get("accepted"):
                st.error("⚠️ Acceptez les 6 Chartes de Gouvernance βTAQ.AI (v2.0 - 2026).")
            elif not _cap_ok:
                st.error(f"🛡️ {_cap_msg}")
            elif reg_pw != reg_pw2:
                st.error("Les deux mots de passe ne correspondent pas.")
            elif not st.session_state.get("otp_hash") or st.session_state.get("otp_email") != reg_email.strip().lower():
                _sent, _smsg = _cap_sec.send_signup_otp_email(reg_email)
                st.info(f"📩 {_smsg}") if _sent else st.error(f"❌ {_smsg}")
            else:
                _otp_ok, _otp_msg = _cap_sec.verify_signup_otp(reg_email, _otp_code_in)
                if not _otp_ok:
                    st.error(f"📧 {_otp_msg}")
                else:
                    ok_r, msg_r = auth_manager.register_client_profile(
                        reg_u, reg_fn, reg_pw, acc_type, reg_email, reg_phone, reg_addr, reg_comp, reg_tax, reg_hq, target_prof
                    )
                    if ok_r:
                        legal_footer.save_signup_consent_to_db(reg_email, _consent)
                        st.success("Compte sécurisé créé avec succès ! Connexion en cours...")
                        st.session_state["auth_user"] = auth_manager.authenticate_user(reg_u, reg_pw)
                        _create_persistent_session(st.session_state["auth_user"])
                        st.rerun()
                    else:
                        st.error(msg_r)
    legal_footer.render_legal_footer()
    st.stop()'''

lines[start:end + 1] = clean_block.splitlines()
with open("app.py", "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")

py_compile.compile("app.py", doraise=True)
print("APP_COMPILATION_100_POURCENT_OK")
