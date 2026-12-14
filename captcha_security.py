import io, os, random, time, smtplib, hashlib, py_compile
from email.message import EmailMessage
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import streamlit as st

_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_DISPOSABLE = {"yopmail.com", "tempmail.com", "guerrillamail.com", "mailinator.com", "10minutemail.com", "trashmail.com", "throwawaymail.com", "fakeinbox.com", "getnada.com"}

def _get_secret(k: str, default=""):
    val = os.getenv(k)
    if val:
        return val
    try:
        return st.secrets.get(k, default)
    except Exception:
        return default

def _new_code(n: int = 6) -> str:
    return "".join(random.SystemRandom().choice(_CHARS) for _ in range(n))

def _render_captcha_png(code: str) -> bytes:
    w, h = 175, 46
    img = Image.new("RGB", (w, h), (11, 25, 44))
    draw = ImageDraw.Draw(img)
    rng = random.SystemRandom()
    for _ in range(4):
        draw.line([(rng.randint(0, w), rng.randint(0, h)), (rng.randint(0, w), rng.randint(0, h))], fill=(45, 80, 125), width=1)
    for _ in range(45):
        draw.point((rng.randint(0, w - 1), rng.randint(0, h - 1)), fill=(170, 145, 55))
    font = None
    for fp in ("arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"):
        try:
            font = ImageFont.truetype(fp, 26)
            break
        except Exception:
            continue
    for i, ch in enumerate(code):
        col = (245, 200, 66) if i % 2 == 0 else (255, 255, 255)
        if font is not None:
            ch_img = Image.new("RGBA", (30, 38), (0, 0, 0, 0))
            ImageDraw.Draw(ch_img).text((4, 3), ch, font=font, fill=col)
        else:
            tiny = Image.new("RGBA", (10, 14), (0, 0, 0, 0))
            ImageDraw.Draw(tiny).text((1, 1), ch, fill=col)
            ch_img = tiny.resize((24, 34), Image.Resampling.NEAREST)
        ch_rot = ch_img.rotate(rng.randint(-10, 10), expand=1)
        img.paste(ch_rot, (9 + i * 26, rng.randint(4, 8)), ch_rot)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

def render_visual_captcha_widget() -> tuple[str, str]:
    if "sec_cap_code" not in st.session_state:
        st.session_state["sec_cap_code"] = _new_code()
    st.markdown("<div style='text-align:center;color:#0B192C;font-size:13px;font-weight:700;background:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;padding:6px 10px;margin:4px 0 8px 0;'>🛡️ Recopiez les 6 caractères du visuel ci-dessous, puis saisissez le code OTP reçu par e-mail (après 1er clic)</div>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns([0.95, 1.25, 1.45])
    c1.markdown("<div style='height:26px;'></div>", unsafe_allow_html=True)
    c1.image(_render_captcha_png(st.session_state["sec_cap_code"]), width=145)
    cap_in = c2.text_input("Code anti-robot (6 car.) *", max_chars=6, placeholder="Ex: K7M9P2", key="sec_cap_input").strip().upper()
    otp_in = c3.text_input("Code OTP e-mail (6 chiffres)", max_chars=6, placeholder="Reçu après 1er clic", key="reg_otp_in").strip()
    return cap_in, otp_in

def verify_visual_captcha(user_txt: str) -> tuple[bool, str]:
    lock = float(st.session_state.get("sec_cap_lock", 0))
    if time.time() < lock:
        return False, f"Trop de tentatives. Réessayez dans {int(lock - time.time())}s."
    exp = st.session_state.get("sec_cap_code", "")
    if not user_txt or user_txt != exp:
        st.session_state["sec_cap_code"] = _new_code()
        fails = int(st.session_state.get("sec_cap_fails", 0)) + 1
        st.session_state["sec_cap_fails"] = fails
        if fails >= 5:
            st.session_state["sec_cap_lock"], st.session_state["sec_cap_fails"] = time.time() + 60, 0
        return False, "Code CAPTCHA incorrect. Un nouveau visuel a été généré."
    st.session_state["sec_cap_fails"] = 0
    return True, "OK"

def _smtp_send(host: str, port: int, user: str, pwd: str, msg: EmailMessage) -> bool:
    if not (host and user and pwd):
        return False
    if int(port) == 465:
        with smtplib.SMTP_SSL(host, 465, timeout=10) as s:
            s.login(user, pwd); s.send_message(msg)
    else:
        with smtplib.SMTP(host, int(port), timeout=10) as s:
            s.starttls(); s.login(user, pwd); s.send_message(msg)
    return True

def send_signup_otp_email(to_email: str) -> tuple[bool, str]:
    em = (to_email or "").strip().lower()
    if "@" not in em or "." not in em.split("@")[-1]:
        return False, "Adresse e-mail invalide."
    if em.split("@")[-1] in _DISPOSABLE:
        return False, f"Les adresses e-mail jetables (@{em.split('@')[-1]}) sont interdites."
    otp = "".join(random.SystemRandom().choice("0123456789") for _ in range(6))
    st.session_state["otp_hash"] = hashlib.sha256(otp.encode()).hexdigest()
    st.session_state["otp_email"], st.session_state["otp_exp"], st.session_state["otp_tries"] = em, time.time() + 600, 0
    last_err = ""
    for pfx in ("", "BACKUP_"):
        h = str(_get_secret(f"{pfx}SMTP_HOST")).strip().replace("https://", "").replace("http://", "")
        if h == "gmail.com":
            h = "smtp.gmail.com"
        u = str(_get_secret(f"{pfx}SMTP_USER")).strip()
        pw = str(_get_secret(f"{pfx}SMTP_PASS")).replace(" ", "").strip()
        p_cfg = int(_get_secret(f"{pfx}SMTP_PORT", 465))
        if h and u and pw:
            for p_try in (p_cfg, 587 if p_cfg == 465 else 465):
                try:
                    msg = EmailMessage()
                    msg["Subject"], msg["From"], msg["To"] = "βTAQ.AI — Code de vérification", u, em
                    msg.set_content(f"Votre code de vérification βTAQ.AI est : {otp} (valable 10 minutes).\nÉquipe βTAQ.AI (www.btaq.tn)")
                    if _smtp_send(h, p_try, u, pw, msg):
                        return True, f"Un code à 6 chiffres a été envoyé à {em}."
                except Exception as e:
                    last_err = str(e)
    if not last_err and os.name == "nt":
        return True, f"[Mode Test Local sans SMTP] Code OTP généré : {otp}"
    return False, f"Échec d'envoi SMTP ({last_err or 'vérifiez les Secrets SMTP'})."

def verify_signup_otp(email: str, code_input: str) -> tuple[bool, str]:
    if time.time() > float(st.session_state.get("otp_exp", 0)):
        for k in ("otp_hash", "otp_email", "otp_exp", "otp_tries"):
            st.session_state.pop(k, None)
        return False, "Le code OTP a expiré (10 min). Cliquez à nouveau pour en recevoir un."
    if (email or "").strip().lower() != st.session_state.get("otp_email", ""):
        return False, "L'adresse e-mail a été modifiée depuis l'envoi du code."
    st.session_state["otp_tries"] = int(st.session_state.get("otp_tries", 0)) + 1
    if st.session_state["otp_tries"] > 5:
        return False, "Trop de tentatives OTP."
    if hashlib.sha256((code_input or "").strip().encode()).hexdigest() != st.session_state.get("otp_hash", ""):
        return False, "Code de vérification e-mail incorrect."
    for k in ("otp_hash", "otp_email", "otp_exp", "otp_tries"):
        st.session_state.pop(k, None)
    return True, "OK"


_DIAL_BY_CC = {"TN": "+216", "FR": "+33", "MA": "+212", "DZ": "+213", "LY": "+218", "EG": "+20", "BE": "+32", "CH": "+41", "CA": "+1", "US": "+1", "GB": "+44", "DE": "+49", "IT": "+39", "ES": "+34", "AE": "+971", "SA": "+966", "QA": "+974"}

def detect_ip_country_dial() -> tuple[str, str]:
    if "_ip_geo" in st.session_state:
        return st.session_state["_ip_geo"]
    cc, dial = "TN", "+216"
    try:
        hdrs = getattr(getattr(st, "context", None), "headers", {}) or {}
        xff = str(hdrs.get("X-Forwarded-For", "")).split(",")[0].strip()
        url = f"https://ipapi.co{xff}/json/" if xff and not xff.startswith(("127.", "10.", "192.168.")) else "https://ipapi.co"
        req = urllib.request.Request(url, headers={"User-Agent": "bTAQ-AI/2.0"})
        with urllib.request.urlopen(req, timeout=2.5) as r:
            data = json.loads(r.read().decode("utf-8", errors="ignore"))
        c_code = str(data.get("country_code", "")).upper()
        c_call = str(data.get("country_calling_code", "")).strip()
        if c_code:
            cc = c_code
            dial = c_call if c_call.startswith("+") else _DIAL_BY_CC.get(c_code, "+216")
    except Exception:
        pass
    st.session_state["_ip_geo"] = (cc, dial)
    return cc, dial
