import os, re, json, sqlite3, smtplib, ssl, urllib.request, urllib.parse
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import streamlit as st

def _cfg(key: str, default: str = "") -> str:
    env_f = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.environ.get(key) and os.path.exists(env_f):
        for ln in open(env_f, encoding="utf-8"):
            if "=" in ln and not ln.strip().startswith("#"):
                k, v = ln.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
    val = os.environ.get(key, "")
    if not val:
        try: val = str(st.secrets.get(key, ""))
        except Exception: val = ""
    return val.strip() or default

def ensure_notification_schema(db_path: str = "data/bvmt.db"):
    con = sqlite3.connect(db_path)
    cols = [r[1] for r in con.execute("PRAGMA table_info(users)")]
    if "notify_email" not in cols:
        con.execute("ALTER TABLE users ADD COLUMN notify_email INTEGER DEFAULT 1")
    if "notify_whatsapp" not in cols:
        con.execute("ALTER TABLE users ADD COLUMN notify_whatsapp INTEGER DEFAULT 1")
    con.execute("""CREATE TABLE IF NOT EXISTS alert_dispatch_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT, alert_id INTEGER, username TEXT,
        ticker TEXT, channel TEXT, recipient TEXT, seance_date TEXT,
        sent_at TEXT, status TEXT, detail TEXT)""")
    con.commit()
    con.close()

def _norm_phone(phone: str) -> str:
    d = re.sub(r"\D", "", str(phone or ""))
    if len(d) == 8: d = "216" + d
    elif d.startswith("00"): d = d[2:]
    return d

def send_alert_email(to_email: str, subject: str, html_body: str, qr_png_bytes: bytes = None) -> tuple[bool, str]:
    host, port = _cfg("SMTP_HOST"), int(_cfg("SMTP_PORT", "587") or 587)
    user, pwd = _cfg("SMTP_USER"), _cfg("SMTP_PASS")
    sender = _cfg("SMTP_FROM") or user
    if not (host and user and pwd and to_email):
        return False, "SMTP non configure (SMTP_HOST/USER/PASS) ou email vide"
    msg = MIMEMultipart("related" if qr_png_bytes else "alternative")
    msg["Subject"], msg["From"], msg["To"] = subject, f"BTAQ.AI Alertes <{sender}>", to_email
    msg.attach(MIMEText(html_body, "html", "utf-8"))
    try:
        if qr_png_bytes:
            from email.mime.image import MIMEImage
            _img = MIMEImage(qr_png_bytes, _subtype="png")
            _img.add_header("Content-ID", "<qr_btaq>")
            _img.add_header("Content-Disposition", "inline", filename="certificat_btaq_qr.png")
            msg.attach(_img)
        ctx = ssl.create_default_context()
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=10, context=ctx) as s:
                s.login(user, pwd); s.sendmail(sender, [to_email], msg.as_string())
        else:
            with smtplib.SMTP(host, port, timeout=10) as s:
                s.starttls(context=ctx); s.login(user, pwd); s.sendmail(sender, [to_email], msg.as_string())
        return True, "Email envoye"
    except Exception as e:
        return False, f"Erreur SMTP: {e}"

def send_alert_whatsapp(phone: str, text_msg: str) -> tuple[bool, str]:
    num = _norm_phone(phone)
    if len(num) < 10: return False, "Numero WhatsApp invalide"
    wa_tok, wa_pid = _cfg("WHATSAPP_TOKEN"), _cfg("WHATSAPP_PHONE_ID")
    um_inst, um_tok = (_cfg("ULTRAMSG_INSTANCE_ID") or _cfg("ULTRAMSG_INSTANCE")), _cfg("ULTRAMSG_TOKEN")
    tw_sid, tw_tok, tw_from = _cfg("TWILIO_SID"), _cfg("TWILIO_TOKEN"), _cfg("TWILIO_FROM")
    try:
        if wa_tok and wa_pid:
            url = f"https://facebook.com{wa_pid}/messages"
            payload = json.dumps({"messaging_product": "whatsapp", "to": num, "type": "text", "text": {"body": text_msg}}).encode()
            req = urllib.request.Request(url, data=payload, headers={"Authorization": f"Bearer {wa_tok}", "Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=10)
            return True, "WhatsApp Meta envoye"
        if um_inst and um_tok:
            url = f"https://api.ultramsg.com/{um_inst}/messages/chat"
            data = urllib.parse.urlencode({"token": um_tok, "to": f"+{num}", "body": text_msg}).encode()
            urllib.request.urlopen(urllib.request.Request(url, data=data, headers={"User-Agent": "Mozilla/5.0"}), timeout=10)
            return True, "WhatsApp UltraMsg envoye"
        if tw_sid and tw_tok and tw_from:
            import base64
            url = f"https://twilio.com{tw_sid}/Messages.json"
            data = urllib.parse.urlencode({"From": f"whatsapp:{tw_from}", "To": f"whatsapp:+{num}", "Body": text_msg}).encode()
            auth = base64.b64encode(f"{tw_sid}:{tw_tok}".encode()).decode()
            urllib.request.urlopen(urllib.request.Request(url, data=data, headers={"Authorization": f"Basic {auth}"}), timeout=10)
            return True, "WhatsApp Twilio envoye"
        return False, "API WhatsApp non configuree (WHATSAPP_TOKEN ou ULTRAMSG ou TWILIO)"
    except Exception as e:
        return False, f"Erreur WhatsApp: {e}"
def dispatch_triggered_alerts(quotes_df, db_path: str = "data/bvmt.db") -> list[dict]:
    ensure_notification_schema(db_path)
    if quotes_df is None or quotes_df.empty: return []
    qmap = {}
    for _, r in quotes_df.iterrows():
        qmap[str(r["ticker"]).strip()] = {"close": float(r.get("close") or 0), "var": float(r.get("var_pct") or 0), "date": str(r.get("date") or datetime.now().strftime("%Y-%m-%d"))[:10]}
    con = sqlite3.connect(db_path)
    rows = con.execute("""SELECT a.id, a.username, a.ticker, a.condition_type, a.target_value, a.note,
        u.email, u.phone, COALESCE(u.notify_email,1), COALESCE(u.notify_whatsapp,1), COALESCE(u.is_active,1),
        COALESCE(u.role,'free'), COALESCE(u.account_type,''), COALESCE(u.subscription_end,'')
        FROM user_alerts a JOIN users u ON a.username = u.username""").fetchall()
    sent_items = []
    today_s = datetime.now().strftime("%Y-%m-%d")
    for aid, uname, tk, cond, target, note, email, phone, n_em, n_wa, active, role, atype, sub_end in rows:
        is_pro = str(role).lower() in ('admin', 'moderator', 'pro', 'institutionnel') or 'instit' in str(atype).lower()
        if str(role).lower() == 'pro' and sub_end and str(sub_end)[:10] < today_s: is_pro = False
        if not active or not is_pro or tk not in qmap: continue
        px, vp, sdt = qmap[tk]["close"], qmap[tk]["var"], qmap[tk]["date"]
        hit = (("Prix >=" in cond and px >= target) or ("Prix <=" in cond and px <= target) or
               ("Variation" in cond and ">=" in cond and vp >= target) or ("Variation" in cond and "<=" in cond and vp <= target))
        if not hit: continue
        msg_txt = f"Alerte BTAQ.AI | {tk} : Cours {px:.3f} TND ({vp:+.2f}%) - Condition: {cond} {target} ({note or 'Seuil atteint'})"
        html_txt = f"<div style='font-family:sans-serif;border-left:4px solid #D4AF37;padding:12px;background:#F8FAFC;color:#0B192C;'><b>Alerte March&eacute; &beta;TAQ.AI</b><br><br>Titre : <b>{tk}</b><br>Cours actuel : <b>{px:.3f} TND</b> ({vp:+.2f}%)<br>R&egrave;gle : {cond} <b>{target}</b><br>Note : {note or '-'}<br><small>S&eacute;ance du {sdt} - www.btaq.tn</small></div>"
        for ch, enabled, dest, fn in [("email", n_em, email, lambda: send_alert_email(email, f"[BTAQ.AI] Alerte {tk} ({px:.3f} TND)", html_txt)),
                                      ("whatsapp", n_wa, phone, lambda: send_alert_whatsapp(phone, msg_txt))]:
            if not enabled or not dest: continue
            ok, info = fn()
            con.execute("INSERT INTO alert_dispatch_logs (alert_id,username,ticker,channel,recipient,seance_date,sent_at,status,detail) VALUES (?,?,?,?,?,?,?,?,?)",
                        (aid, uname, tk, ch, dest, sdt, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "OK" if ok else "ERR", info))
            sent_items.append({"username": uname, "ticker": tk, "channel": ch, "ok": ok, "detail": info})
    con.commit(); con.close()
    return sent_items

def render_notification_settings(username: str, db_path: str = "data/bvmt.db"):
    ensure_notification_schema(db_path)
    con = sqlite3.connect(db_path)
    u = con.execute("SELECT email, phone, COALESCE(notify_email,1), COALESCE(notify_whatsapp,1), role, COALESCE(account_type,''), COALESCE(subscription_end,'') FROM users WHERE username=?", (username,)).fetchone()
    if not u:
        con.execute('INSERT OR IGNORE INTO users (username, email, role, notify_email, notify_whatsapp) VALUES (?, ?, ?, 1, 1)', (username, 'betaq.tn@gmail.com', 'admin'))
        con.commit()
        u = ('betaq.tn@gmail.com', '', 1, 1, 'admin')
    email, phone, n_em, n_wa, role = u
    with st.expander("🔔 Paramètres d'envoi Email & WhatsApp des alertes", expanded=True):
        c1, c2 = st.columns(2)
        new_em = c1.text_input("Adresse Email de réception", value=email or "", key="cfg_notif_em")
        _inds = ['+216 (TN - Tunisie)', '+213 (DZ - Algérie)', '+212 (MA - Maroc)', '+218 (LY - Libye)', '+20 (EG - Égypte)', '+222 (MR - Mauritanie)', '+966 (SA - Arabie Saoudite)', '+971 (AE - Émirats Arabes Unis)', '+974 (QA - Qatar)', '+965 (KW - Koweït)', '+973 (BH - Bahreïn)', '+968 (OM - Oman)', '+962 (JO - Jordanie)', '+961 (LB - Liban)', '+964 (IQ - Irak)', '+963 (SY - Syrie)', '+970 (PS - Palestine)', '+967 (YE - Yémen)', '+249 (SD - Soudan)', '+252 (SO - Somalie)', '+253 (DJ - Djibouti)', '+269 (KM - Comores)', '+221 (SN - Sénégal)', "+225 (CI - Côte d'Ivoire)", '+237 (CM - Cameroun)', '+223 (ML - Mali)', '+226 (BF - Burkina Faso)', '+227 (NE - Niger)', '+228 (TG - Togo)', '+229 (BJ - Bénin)', '+224 (GN - Guinée)', '+241 (GA - Gabon)', '+242 (CG - Congo)', '+243 (CD - RD Congo)', '+235 (TD - Tchad)', '+236 (CF - Centrafrique)', '+240 (GQ - Guinée Éq.)', '+220 (GM - Gambie)', '+245 (GW - Guinée-Bissau)', '+238 (CV - Cap-Vert)', '+239 (ST - Sao Tomé)', '+234 (NG - Nigeria)', '+233 (GH - Ghana)', '+254 (KE - Kenya)', '+255 (TZ - Tanzanie)', '+256 (UG - Ouganda)', '+250 (RW - Rwanda)', '+257 (BI - Burundi)', '+251 (ET - Éthiopie)', '+291 (ER - Érythrée)', '+211 (SS - Soudan du Sud)', '+27 (ZA - Afrique du Sud)', '+244 (AO - Angola)', '+258 (MZ - Mozambique)', '+260 (ZM - Zambie)', '+263 (ZW - Zimbabwe)', '+264 (NA - Namibie)', '+267 (BW - Botswana)', '+265 (MW - Malawi)', '+266 (LS - Lesotho)', '+268 (SZ - Eswatini)', '+261 (MG - Madagascar)', '+230 (MU - Maurice)', '+248 (SC - Seychelles)', '+231 (LR - Liberia)', '+232 (SL - Sierra Leone)', '+33 (FR - France)', '+1 (CA/US - Canada/USA)', '+44 (UK - Royaume-Uni)', '+49 (DE - Allemagne)', '+39 (IT - Italie)', '+41 (CH - Suisse)']
        _ph_raw = (phone or "").strip()
        _sel_idx, _loc_val = 0, ""
        for _idx, _opt in enumerate(_inds):
            _code = _opt.split()[0]
            if _ph_raw.startswith(_code):
                _sel_idx, _loc_val = _idx, _ph_raw[len(_code):].strip()
                break
        if not _loc_val and _ph_raw and not _ph_raw.startswith("+"):
            _loc_val = _ph_raw
        c2_ind, c2_num = c2.columns([1.15, 1.85])
        _ind_choice = c2_ind.selectbox("Indicatif", _inds, index=_sel_idx, key="cfg_notif_ind")
        _num_local = c2_num.text_input("Numéro", value=_loc_val, placeholder="22 953 005", key="cfg_notif_num")
        _digits_loc = "".join(c for c in _num_local if c.isdigit())
        new_ph = (_ind_choice.split()[0] + _digits_loc) if _digits_loc else ""
        c3, c4, c5 = st.columns([1, 1, 1.2])
        chk_em = c3.checkbox("Activer alertes Email", value=bool(n_em), key="chk_n_em")
        is_pro_u = (str(u[4]).lower() in ("admin","moderator","pro","institutionnel") or "instit" in str(u[5]).lower()) and not (str(u[4]).lower()=="pro" and u[6] and str(u[6])[:10] < datetime.now().strftime("%Y-%m-%d"))
        chk_wa = c4.checkbox("Activer alertes WhatsApp (Pro 1 mois+)", value=bool(n_wa) and is_pro_u, disabled=not is_pro_u, key="chk_n_wa")
        if c5.button("💾 Enregistrer préférences", key="btn_save_notif"):
            con.execute("UPDATE users SET email=?, phone=?, notify_email=?, notify_whatsapp=? WHERE username=?",
                        (new_em.strip(), _norm_phone(new_ph), int(chk_em), int(chk_wa), username))
            con.commit(); st.success("Préférences de notification enregistrées.")
        t1, t2 = st.columns(2)
        if t1.button("📧 Envoyer un Email test", key="btn_test_em"):
            ok, msg = send_alert_email(new_em.strip(), "[BTAQ.AI] Test de notification", "<b>Test réussi !</b> Vos alertes boursières BTAQ.AI sont actives.")
            (st.success if ok else st.warning)(msg)
        st.caption("ℹ️ Email (tous inscrits) : Récapitulatif séance à 15h00. | WhatsApp & alertes seuils : Abonnés Pro (1 mois+) à chaque seuil atteint.")
        if t2.button("💬 Envoyer un WhatsApp test", disabled=not is_pro_u, key="btn_test_wa"):
            ok, msg = send_alert_whatsapp(_norm_phone(new_ph), "Test BTAQ.AI : vos alertes boursieres WhatsApp sont bien configurees.")
            (st.success if ok else st.warning)(msg)
    con.close()

def dispatch_daily_recap_15h(quotes_df, db_path: str = "data/bvmt.db") -> int:
    ensure_notification_schema(db_path)
    now = datetime.now()
    if now.hour < 15 or quotes_df is None or quotes_df.empty: return 0
    sdt = now.strftime("%Y-%m-%d")
    top = quotes_df.sort_values(by="var_pct", ascending=False) if "var_pct" in quotes_df.columns else quotes_df
    rows_html = "".join(f"<tr><td><b>{r.get('ticker','')}</b></td><td>{float(r.get('close') or 0):.3f} TND</td><td>{float(r.get('var_pct') or 0):+.2f}%</td></tr>" for _, r in top.head(10).iterrows())
    html_body = f"<div style='font-family:sans-serif;border-left:4px solid #D4AF37;padding:12px;background:#F8FAFC;color:#0B192C;'><b>Récapitulatif Séance BVMT βTAQ.AI ({sdt} - 15h00)</b><br><br><table border='1' cellpadding='6' cellspacing='0' style='border-collapse:collapse;width:100%;'><tr><th>Titre</th><th>Clôture</th><th>Variation</th></tr>{rows_html}</table><br><small>Diffusion quotidienne à 15h00 pour tous les membres - www.btaq.tn</small></div>"
    con = sqlite3.connect(db_path)
    users = con.execute("SELECT username, email, COALESCE(notify_email,1), COALESCE(is_active,1) FROM users").fetchall()
    cnt = 0
    for uname, email, n_em, active in users:
        if not active or not n_em or not email: continue
        if con.execute("SELECT 1 FROM alert_dispatch_logs WHERE alert_id=0 AND username=? AND channel='email_15h' AND seance_date=? AND status='OK'", (uname, sdt)).fetchone(): continue
        ok, info = send_alert_email(email, f"[BTAQ.AI] Récapitulatif Séance BVMT du {sdt}", html_body)
        con.execute("INSERT INTO alert_dispatch_logs (alert_id,username,ticker,channel,recipient,seance_date,sent_at,status,detail) VALUES (0,?,'BVMT','email_15h',?,?,?,?,?)", (uname, email, sdt, now.strftime("%Y-%m-%d %H:%M:%S"), 'OK' if ok else 'ERR', info))
        if ok: cnt += 1
    con.commit(); con.close()
    return cnt
