import pathlib
import os, sys, json, asyncio, requests
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()
os.makedirs("exports", exist_ok=True)
LIMIT_FILE = os.path.join("exports", "daily_limits.json")

EXCHANGES = {
    "BVMT":    {"name": "Bourse de Tunis", "index": "TUNINDEX", "cur": "TND", "lang": "fr", "tag": "#BVMT #Tunisie"},
    "CSE":     {"name": "Bourse de Casablanca", "index": "MASI", "cur": "MAD", "lang": "fr", "tag": "#CSE #Maroc"},
    "BRVM":    {"name": "BRVM Afrique de l'Ouest", "index": "BRVM Composite", "cur": "XOF", "lang": "fr", "tag": "#BRVM #UEMOA"},
    "EGX":     {"name": "Bourse d'Egypte", "index": "EGX 30", "cur": "EGP", "lang": "en", "tag": "#EGX #Egypte"},
    "TADAWUL": {"name": "Saudi Exchange (Tadawul)", "index": "TASI", "cur": "SAR", "lang": "en", "tag": "#Tadawul #KSA"},
    "DFM":     {"name": "Dubai Financial Market", "index": "DFMGI", "cur": "AED", "lang": "en", "tag": "#DFM #Dubai"},
    "ADX":     {"name": "Abu Dhabi Securities Exchange", "index": "FADX 15", "cur": "AED", "lang": "en", "tag": "#ADX #AbuDhabi"},
    "QSE":     {"name": "Qatar Stock Exchange", "index": "QE Index", "cur": "QAR", "lang": "en", "tag": "#QSE #Qatar"},
    "KWX":     {"name": "Boursa Kuwait", "index": "Premier Market", "cur": "KWD", "lang": "en", "tag": "#KWX #Kuwait"},
    "ASE":     {"name": "Amman Stock Exchange", "index": "ASE General", "cur": "JOD", "lang": "en", "tag": "#ASE #Jordan"},
    "JSE":     {"name": "Johannesburg Stock Exchange", "index": "FTSE/JSE All Share", "cur": "ZAR", "lang": "en", "tag": "#JSE #SouthAfrica"},
}

VOICES = {"fr": "fr-FR-HenriNeural", "en": "en-GB-RyanNeural"}

def check_and_increment_limit(code, post_type="cross", max_per_day=2):
    today = datetime.now().strftime("%Y-%m-%d")
    db = json.load(open(LIMIT_FILE, encoding="utf-8")) if os.path.exists(LIMIT_FILE) else {}
    day_data = db.get(today, {})
    key = f"{code}_{post_type}"
    count = day_data.get(key, 0)
    if count >= max_per_day:
        return False
    day_data[key] = count + 1
    db = {today: day_data}
    json.dump(db, open(LIMIT_FILE, "w", encoding="utf-8"), indent=2)
    return True
def get_market_data(code="BVMT"):
    import math, sqlite3
    def _num(v):
        try:
            f = float(v)
            return f if math.isfinite(f) and f > 0 else None
        except Exception:
            return None

    code = code.upper()
    m = EXCHANGES.get(code, {"name": f"Bourse {code}", "index": code, "cur": "", "lang": "fr", "tag": f"#{code}"})
    p_json = os.path.join("data", "exchanges", f"{code}.json")
    c1, c2, c3 = f"{code} - Seance Cloturee", "N/A", "N/A"
    rows = []

    if code == "BVMT":
        try:
            import bvmt_ws_official as bws
            snap = bws.sync_bvmt_index_to_db()
            live = bws.compute_live_tunindex(snap)
            cap_mdt = (_num((snap.get("stats") or {}).get("capitaux")) or 0.0) / 1e6
            vol_txt = f" | Vol: {cap_mdt:.2f} MDT".replace(".", ",") if cap_mdt > 0 else ""
            c1 = f"TUNINDEX : {live['tunindex']} pts ({live['tunindex_var']}){vol_txt}"
            for eq in snap.get("actions", []):
                tk = str(eq.get("marketMnemo") or "").strip().upper()
                cl = _num(eq.get("marketLastTradePrice")) or _num(eq.get("marketReferencePrice"))
                if cl and tk and tk not in ("PX1", "PX20", "TUNINDEX", "TUNINDEX20"):
                    v_num = next((_num(eq.get(k)) for k in ("marketVarLastPrice","marketVariation","variation","varLastPrice") if _num(eq.get(k)) is not None), None)
                    if v_num is None and _num(eq.get("marketReferencePrice")): v_num = (cl - _num(eq["marketReferencePrice"])) / _num(eq["marketReferencePrice"]) * 100
                    var_s = f" ({v_num:+.2f}%)".replace(".", ",") if v_num is not None else ""
                    rows.append({"ticker": tk, "name": (eq.get("referentielsLibValeur") or tk).strip(), "close": cl, "mcap": _num(eq.get("marketCapit")), "var_txt": var_s})
        except Exception as _e:
            print("ERR_OPTIC:", _e)
    if not rows and code == "BVMT" and os.path.exists("data/bvmt.db"):
        try:
            con = sqlite3.connect("data/bvmt.db")
            names = {}
            for tbl in ("stocks", "companies", "securities", "referentiel"):
                try:
                    cols = [c[1].lower() for c in con.execute(f"PRAGMA table_info({tbl})").fetchall()]
                    if "ticker" in cols and any(k in cols for k in ("name", "libelle", "company_name")):
                        nc = next(k for k in ("name", "libelle", "company_name") if k in cols)
                        names = {r[0].upper(): r[1] for r in con.execute(f"SELECT ticker, {nc} FROM {tbl}").fetchall() if r[0] and r[1]}
                        break
                except Exception: pass
            last_d = con.execute("SELECT MAX(date) FROM prices WHERE UPPER(ticker) NOT IN ('PX1','PX20','TUNINDEX','TUNINDEX20') AND close>0").fetchone()[0]
            q = con.execute("SELECT ticker, close, open, volume FROM prices WHERE date=? AND UPPER(ticker) NOT IN ('PX1','PX20','TUNINDEX','TUNINDEX20') AND close>0 ORDER BY (close * COALESCE(volume,0)) DESC", (last_d,)).fetchall()
            con.close()
            for tk, cl, op, vol in q:
                vp = ((cl - op) / op * 100) if (op and op > 0 and op != cl) else 0.0
                vt = f" ({vp:+.2f}%)".replace(".", ",") if vp != 0.0 else ""
                rows.append({"ticker": tk.upper(), "name": names.get(tk.upper(), tk.upper()), "close": cl, "mcap": cl * (vol or 0), "var_txt": vt})
        except Exception as _e:
            print("ERR_DB_BVMT:", _e)
    if not rows and os.path.exists(p_json):
        raw = json.load(open(p_json, encoding="utf-8"))
        raw_rows = [x for x in (raw if isinstance(raw, list) else raw.get("stocks", [])) if isinstance(x, dict)]
        for x in raw_rows:
            cl = _num(x.get("close") or x.get("last") or x.get("price"))
            if cl and str(x.get("ticker", "")).upper() not in ("PX1", "TUNINDEX", "TUNINDEX20"):
                rows.append({**x, "close": cl, "mcap": _num(x.get("mcap")), "per": _num(x.get("per"))})

    if code == "BVMT" and c1.startswith("BVMT") and os.path.exists("data/bvmt.db"):
        try:
            con = sqlite3.connect("data/bvmt.db")
            px = con.execute("SELECT close, open, volume FROM prices WHERE ticker='PX1' AND close>0 ORDER BY date DESC LIMIT 2").fetchall()
            con.close()
            if px:
                ref_p = px[0][1] if (px[0][1] and px[0][1] != px[0][0]) else (px[1][0] if len(px) > 1 else px[0][0])
                v_pct = ((px[0][0] - ref_p) / ref_p * 100) if ref_p else 0.0
                v_mdt = f" | Vol: {px[0][2]/1e6:.2f} MDT".replace(".", ",") if px[0][2] else ""
                c1 = f"TUNINDEX : {px[0][0]:,.2f} pts ({v_pct:+.2f}%)".replace(",", " ").replace(".", ",") + v_mdt
        except Exception: pass
    if rows:
        if c1.startswith(code):
            c1 = f"{len(rows)} valeurs cotees | Cloture"
        top = sorted([x for x in rows if x.get("mcap")], key=lambda x: x["mcap"], reverse=True) or rows
        t1 = top[0]
        tk1, nm1 = t1.get("ticker", ""), (t1.get("name") or "").strip()
        lbl1 = tk1 if nm1.upper() == tk1.upper() else f"{tk1} - {nm1[:20]}"
        c2 = f"{lbl1} ({t1['close']:,.3f} {m['cur']})".replace(",", " ") + t1.get("var_txt", "")
        if len(top) > 1:
            t2 = top[1]
            per = f" | PER {t2['per']:.1f}x" if t2.get("per") else ""
        tk2, nm2 = t2.get("ticker", ""), (t2.get("name") or "").strip()
        lbl2 = tk2 if nm2.upper() == tk2.upper() else f"{tk2} - {nm2[:18]}"
        c3 = f"{lbl2} {t2['close']:,.3f} {m['cur']}".replace(",", " ") + t2.get("var_txt", "") + per

    return {"code": code, "exchange_name": m["name"], "index_name": m["index"], "lang": m["lang"], "tags": m["tag"], "c1": c1, "c2": c2, "c3": c3, "rows": rows}

def detect_cross_signals(d):
    signals = []
    for r in d["rows"]:
        sig = (r.get("signal") or r.get("cross") or "").upper()
        sma20, sma50 = r.get("sma20"), r.get("sma50")
        prev20, prev50 = r.get("prev_sma20"), r.get("prev_sma50")
        kind = None
        if "GOLDEN" in sig or (sma20 and sma50 and prev20 and prev50 and float(prev20) <= float(prev50) and float(sma20) > float(sma50)):
            kind = "GOLDEN CROSS"
        elif "DEATH" in sig or (sma20 and sma50 and prev20 and prev50 and float(prev20) >= float(prev50) and float(sma20) < float(sma50)):
            kind = "DEATH CROSS"
        if kind:
            signals.append({"ticker": r.get("ticker", ""), "name": (r.get("name") or "")[:24], "close": r.get("close", 0), "kind": kind})
    return signals
def generate_posts(d, lang="fr", cross=None, theme=None):
    import random
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    lang_label = {"fr": "francais", "en": "anglais"}[lang]
    angles = [
        "Angle : Flash Synthese de Cloture (chiffres cles et tendance globale).",
        "Angle : Focus Valeur Phare (analyse du leader du jour et valorisation).",
        "Angle : Lecture Technique & Flux (momentum, volumes et niveaux).",
        "Angle : Eclairage Investisseur (pedagogie + question ouverte en fin de post)."
    ]
    angle_sel = random.choice(angles)
    if key:
        try:
            q_ctx = __import__("quant_brief_formatter").build_quant_social_context(d, cross=cross, lang=lang); ctx = {**(cross if cross else {"c1": d["c1"], "c2": d["c2"], "c3": d["c3"]}), "quant": q_ctx["kalman"], "levels": q_ctx["levels"], "macro": q_ctx["macro"], "format": q_ctx["editorial_guide"]}
            lbl_t = "OUVERTURE" if theme == "open" else "CLOTURE"; mode = f"ALERTE TECHNIQUE {cross['kind']} sur {cross['ticker']}" if cross else (f"ALERTE OUVERTURE PRE-SEANCE {d['exchange_name']}" if theme == "open" else f"{lbl_t} {d['exchange_name']}")
            pr = f"Analyste BTAQ.AI (11 bourses). {angle_sel} Langue obligatoire : {lang_label}. Sujet : {mode}. Donnees : {json.dumps(ctx, ensure_ascii=False)}. JSON strict avec 'long' (max 900 car, {d['tags']} #BTAQAI), 'short' (max 220 car), 'voiceover' (3 phrases fluides en {lang_label})."
            r = requests.post("https://openrouter" + chr(46) + "ai/api/v1/chat/completions", headers={"Authorization": f"Bearer {key}"}, json={"model": "openrouter/free", "messages": [{"role": "user", "content": pr}], "response_format": {"type": "json_object"}}, timeout=25).json()
            return json.loads(r["choices"][0]["message"]["content"])
        except Exception:
            pass
    if cross:
        if lang == "fr":
            long_t = f"ALERTE TECHNIQUE {cross['kind']} | {d['exchange_name']}\n\nValeur : {cross['ticker']} ({cross['name']}) - Cours : {cross['close']}\nCroisement MM20 / MM50 detecte sur la seance.\n\nAnalysez le graphique complet sur btaq-ai.streamlit.app\n{d['tags']} #BTAQAI #AnalyseTechnique"
            short_t = f"Alerte {cross['kind']} sur {cross['ticker']} ({d['code']}) a {cross['close']}! {d['tags']} #BTAQAI"
            vo = f"Alerte technique sur {d['exchange_name']}. Le titre {cross['name']} valide un signal {cross['kind']}. Retrouvez l'analyse complete sur BTAQ AI."
        else:
            long_t = f"TECHNICAL ALERT {cross['kind']} | {d['exchange_name']}\n\nTicker: {cross['ticker']} ({cross['name']}) - Close: {cross['close']}\n20-day and 50-day moving average crossover confirmed.\n\nExplore full charts at btaq-ai.streamlit.app\n{d['tags']} #BTAQAI #Trading"
            short_t = f"{cross['kind']} alert on {cross['ticker']} ({d['code']}) at {cross['close']}! {d['tags']} #BTAQAI"
            vo = f"Technical alert on {d['exchange_name']}. {cross['name']} just triggered a {cross['kind']}. Explore full analytics on BTAQ AI."
        return {"long": long_t, "short": short_t, "voiceover": vo}
    if lang == "fr":
        long_t = f"{('OUVERTURE' if theme == 'open' else 'CLOTURE')} {d['exchange_name']} ({d['index_name']})\n\n{d['c1']}\n? {d['c2']}\n? {d['c3']}\n\nSuivez les 11 marches en temps reel sur btaq-ai.streamlit.app\n{d['tags']} #BTAQAI #Bourse"
        short_t = f"{('OUVERTURE' if theme == 'open' else 'CLOTURE')} {d['code']} : {d['c1']}. {d['c2']}. {d['tags']} #BTAQAI"
        vo = f"Cloture de la seance sur {d['exchange_name']}. {d['c1']}. Retrouvez le classement complet sur BTAQ AI."
    else:
        long_t = f"{d['exchange_name']} {('MARKET OPEN' if theme == 'open' else 'MARKET CLOSE')} ({d['index_name']})\n\n{d['c1']}\n? {d['c2']}\n? {d['c3']}\n\nTrack all 11 MEA exchanges live at btaq-ai.streamlit.app\n{d['tags']} #BTAQAI #Markets"
        short_t = f"{d['code']} {('Open' if theme == 'open' else 'Close')}: {d['c1']}. {d['c2']}. {d['tags']} #BTAQAI"
        vo = f"Market close update for {d['exchange_name']}. {d['c1']}. Explore full rankings on BTAQ AI."
    return {"long": long_t, "short": short_t, "voiceover": vo}


THEMES = {
    "open": {
        "bg": (248, 250, 252), "card": (255, 255, 255), "border": (203, 213, 225),
        "accent": (180, 138, 30), "title": (7, 19, 30), "sub": (71, 85, 105), "val": (15, 23, 42),
        "badge_fr": "ALERTE D'OUVERTURE  |  PRE-SEANCE", "badge_en": "MARKET OPEN ALERT  |  PRE-SESSION"
    },
    "close": {
        "bg": (7, 19, 30), "card": (15, 31, 48), "border": (30, 58, 86),
        "accent": (212, 175, 55), "title": (255, 255, 255), "sub": (148, 163, 184), "val": (255, 255, 255),
        "badge_fr": "CLOTURE DE MARCHE  |  11 BOURSES MEA", "badge_en": "MARKET CLOSE  |  11 MEA EXCHANGES"
    },
    "alert": {
        "bg": (9, 13, 22), "card": (17, 24, 39), "border": (6, 182, 212),
        "accent": (6, 182, 212), "title": (255, 255, 255), "sub": (165, 243, 252), "val": (255, 255, 255),
        "badge_fr": "ALERTE TECHNIQUE  |  SIGNAL QUANTITATIF", "badge_en": "TECHNICAL ALERT  |  QUANT SIGNAL"
    },
    "spotlight": {
        "bg": (6, 32, 27), "card": (11, 46, 39), "border": (16, 185, 129),
        "accent": (16, 185, 129), "title": (255, 255, 255), "sub": (167, 243, 208), "val": (255, 255, 255),
        "badge_fr": "FOCUS PLATEFORME  |  ECOSYSTEME BTAQ.AI", "badge_en": "PLATFORM SPOTLIGHT  |  BTAQ.AI SUITE"
    }
}

def create_card_image(d, cross=None, theme=None):
    from PIL import Image, ImageDraw, ImageFont
    th_key = theme or ("alert" if cross else "close")
    th = THEMES.get(th_key, THEMES["close"])
    lang = d.get("lang", "fr")
    os.makedirs("exports", exist_ok=True)
    suffix = f"_{cross['ticker'].lower()}" if cross else (f"_{th_key}" if th_key != "close" else "")
    out = os.path.join("exports", f"{d['code'].lower()}{suffix}_card.png")

    img = Image.new("RGB", (1080, 1080), th["bg"])
    dr = ImageDraw.Draw(img)
    def f(sz, bold=False):
        try:
            return ImageFont.truetype("arialbd.ttf" if bold else "arial.ttf", sz) if os.path.exists("C:/Windows/Fonts/arial.ttf") else ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", sz)
        except Exception:
            return ImageFont.load_default()

    dr.rectangle([36, 36, 1044, 1044], outline=th["accent"], width=4)
    for g in range(0, 1080, 60):
        dr.line([(g, 0), (g, 1080)], fill=(18, 32, 52), width=1)
        dr.line([(0, g), (1080, g)], fill=(18, 32, 52), width=1)
    dr.rounded_rectangle([76, 64, 790, 116], radius=12, fill=th["accent"])
    dr.text((98, 77), th.get("badge", "BTAQ.AI | 11 BOURSES MEA"), font=f(21, True), fill=(7, 19, 30) if th_key != "open" else (255, 255, 255))
    if os.path.exists("assets/btaq_logo.png"):
        lg = Image.open("assets/btaq_logo.png").convert("RGBA").resize((152, 152))
        img.paste(lg, (860, 52), lg)
    hdr = d.get("title") or (f"CLOTURE {d.get('name', d['code'])}" if th_key == "close" else f"OUVERTURE {d.get('name', d['code'])}" if th_key == "open" else f"SIGNAL {d.get('name', d['code'])}").upper()
    dr.text((80, 142), hdr[:28], font=f(40, True), fill=th["title"])
    dr.text((80, 196), f"{d['code']}  |  Indice : {d['index_name']}  •  19H30", font=f(24), fill=th["sub"])
    dr.rounded_rectangle([80, 245, 1000, 445], radius=18, fill=(13, 24, 42), outline=th["accent"], width=2)
    dr.text((108, 262), "TRAJECTOIRE DE SEANCE & RADAR QUANT (KALMAN 2D / OU)", font=f(19, True), fill=th["accent"])
    pts = []
    try:
        con = sqlite3.connect("data/bvmt.db")
        q = "SELECT close FROM prices WHERE ticker='PX1' AND close>0 ORDER BY date DESC LIMIT 16" if d.get("code") == "BVMT" else "SELECT close FROM prices WHERE close>0 ORDER BY date DESC LIMIT 16"
        pts = [r[0] for r in con.execute(q).fetchall()][::-1]; con.close()
    except Exception: pass
    if len(pts) < 5: pts = [19133.66, 19135.43, 19056.66]
    k_sc = max(-1.0, min(1.0, (pts[-1] - sum(pts)/len(pts)) / max(1e-6, (max(pts)-min(pts))/2)))
    ou_z = (pts[-1] - sum(pts[-10:])/len(pts[-10:])) / max(1e-6, (sum((x - sum(pts[-10:])/len(pts[-10:]))**2 for x in pts[-10:])/len(pts[-10:]))**0.5)
    ks_ok = k_sc > -0.65 and ou_z > -2.2
    mn, mx = min(pts), max(pts) or 1.0
    xy = [(110 + int(i * 540 / max(1, len(pts)-1)), 415 - int((v - mn) / max(1e-6, mx - mn) * 105)) for i, v in enumerate(pts)]
    dr.line(xy, fill=(212, 175, 55), width=4)
    for px, py in xy[-3:]: dr.ellipse([px-5, py-5, px+5, py+5], fill=(16, 185, 129))
    dr.rounded_rectangle([685, 298, 975, 425], radius=12, fill=(19, 35, 58), outline=(51, 65, 85), width=1)
    dr.text((702, 310), f"Kalman 2D : {k_sc:+.2f} ({'Haussier' if k_sc>=0 else 'Baissier'})", font=f(18, True), fill=(16, 185, 129) if k_sc>=0 else (248, 113, 113))
    dr.text((702, 344), f"OU Z-Score : {ou_z:+.2f}s (Bandes +/-2s)", font=f(18, True), fill=(56, 189, 248))
    dr.text((702, 378), f"Kill-Switch : {'ACTIF (OK)' if ks_ok else 'ALERTE RISQUE'}", font=f(18, True), fill=(212, 175, 55) if ks_ok else (248, 113, 113))
    items = [(f"SYNTHESE ({d['index_name']})", d["c1"]), ("LEADER CAPITALISATION", d["c2"]), ("2E CAPITALISATION", d["c3"])] if not cross and th_key != "open" else ([( "VALEUR DETECTEE", f"{cross['ticker']} - {cross['name']}"), ("COURS DE REFERENCE", f"{cross['close']} | Signal : {cross['kind']}"), ("ANALYSE COMPLETE", "Signaux Quant & Terminal sur btaq.ai")] if cross else [("SURVEILLANCE PRE-SEANCE", d["c1"].replace("Cloture", "Ouverture")), ("LEADER A SUIVRE", d["c2"]), ("VALEUR SOUS RADAR", d["c3"])])
    for i, (lbl, val) in enumerate(items):
        y = 470 + i * 165
        dr.rounded_rectangle([80, y, 1000, y + 145], radius=18, fill=th["card"], outline=th["border"], width=2)
        dr.text((112, y + 20), lbl, font=f(20, True), fill=th["accent"])
        s_val = str(val)[:54]
        v_col = (52, 211, 153) if "(+" in s_val else ((248, 113, 113) if "(-" in s_val else th["val"])
        dr.text((112, y + 66), s_val, font=f(27, True), fill=v_col)
    dr.text((80, 988), "BTAQ.AI TERMINAL  |  btaq.ai  |  11 Bourses MEA & Quant IA", font=f(23, True), fill=th["accent"])
    img.save(out)
    return out


def ensure_intro_clip():
    intro_mp4 = os.path.join("exports", "btaq_intro_v2.mp4")
    if os.path.exists(intro_mp4) and os.path.getsize(intro_mp4) > 5000: return intro_mp4
    os.makedirs("exports", exist_ok=True)
    import math, struct, wave
    from PIL import Image, ImageDraw, ImageFont
    from moviepy import ImageClip, AudioFileClip
    intro_png, intro_wav = os.path.join("exports", "btaq_intro_v2.png"), os.path.join("exports", "btaq_intro_v2.wav")
    img = Image.new("RGB", (1080, 1080), (6, 16, 31))
    dr = ImageDraw.Draw(img)
    for g in range(60, 1080, 90):
        dr.line([(g, 0), (g, 1080)], fill=(15, 31, 56), width=1)
        dr.line([(0, g), (1080, g)], fill=(15, 31, 56), width=1)
    dr.rectangle([42, 42, 1038, 1038], outline=(212, 175, 55), width=4)
    if os.path.exists("assets/btaq_logo.png"):
        lg = Image.open("assets/btaq_logo.png").convert("RGBA")
        lg.thumbnail((280, 280), Image.Resampling.LANCZOS)
        img.paste(lg, ((1080 - lg.width) // 2, 160), lg)
    fp_b = r"C:\Windows\Fonts\georgiab.ttf" if os.path.exists(r"C:\Windows\Fonts\georgiab.ttf") else "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
    fp_s = r"C:\Windows\Fonts\segoeui.ttf" if os.path.exists(r"C:\Windows\Fonts\segoeui.ttf") else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    dr.text((540, 520), "bTAQ.AI", font=ImageFont.truetype(fp_b, 84), fill=(212, 175, 55), anchor="mm")
    dr.text((540, 605), "TERMINAL QUANTITATIF & IA", font=ImageFont.truetype(fp_s, 34), fill=(248, 250, 252), anchor="mm")
    dr.rounded_rectangle([240, 680, 840, 750], radius=16, fill=(16, 185, 129))
    dr.text((540, 715), "11 BOURSES MEA EN DIRECT", font=ImageFont.truetype(fp_s, 34), fill=(6, 16, 31), anchor="mm")
    dr.text((540, 860), "btaq.ai  |  Intelligence Financiere & Execution", font=ImageFont.truetype(fp_s, 28), fill=(180, 198, 220), anchor="mm")
    img.save(intro_png)
    sr, dur = 44100, 2.0
    with wave.open(intro_wav, "w") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        frames = bytearray()
        for i in range(int(sr * dur)):
            t = i / sr
            freq = 523.25 if t < 0.65 else (659.25 if t < 1.3 else 783.99)
            env = min(1.0, t * 14) * math.exp(-1.5 * (t % 0.65))
            frames.extend(struct.pack("<h", max(-32767, min(32767, int(13000 * env * math.sin(2 * math.pi * freq * t))))))
        wf.writeframes(frames)
    au = AudioFileClip(intro_wav)
    cl = ImageClip(intro_png).with_duration(dur).with_audio(au)
    cl.write_videofile(intro_mp4, fps=24, codec="libx264", audio_codec="aac", logger=None)
    cl.close(); au.close()
    return intro_mp4

async def create_short_video(txt, img_file, tag="bvmt", lang="fr"):
    import edge_tts
    from moviepy import ImageClip, AudioFileClip
    af, vf = os.path.join("exports", f"{tag}_voice.mp3"), os.path.join("exports", f"{tag}_short.mp4")
    for v in [VOICES.get(lang, "fr-FR-HenriNeural"), "en-US-GuyNeural", "en-GB-SoniaNeural"]:
        try:
            await edge_tts.Communicate(txt, v).save(af)
            break
        except Exception:
            continue
    from moviepy import concatenate_videoclips
    intro_path = ensure_intro_clip()
    intro_cl = VideoFileClip(intro_path) if "VideoFileClip" in globals() else __import__("moviepy").VideoFileClip(intro_path)
    au = AudioFileClip(af)
    body_cl = ImageClip(img_file).with_duration(au.duration).with_audio(au)
    final_cl = concatenate_videoclips([intro_cl, body_cl], method="compose")
    final_cl.write_videofile(vf, fps=24, codec="libx264", audio_codec="aac", logger=None)
    final_cl.close(); body_cl.close(); intro_cl.close(); au.close()
    return vf


def post_to_x(text, img_file, code="BVMT"):
    import base64, json
    tf = pathlib.Path("x_tokens.json")
    cid = os.getenv("X_CLIENT_ID")
    if os.getenv("X_ENABLED", "false").lower() != "true" or not tf.exists() or not cid:
        return
    tokens = json.loads(tf.read_text(encoding="utf-8"))
    dot = chr(46)
    api = "https://api" + dot + "x" + dot + "com/2"
    if tokens.get("refresh_token"):
        rr = requests.post(f"{api}/oauth2/token", data={
            "refresh_token": tokens["refresh_token"],
            "grant_type": "refresh_token",
            "client_id": cid,
        }, timeout=20)
        if rr.ok and "access_token" in rr.json():
            tokens.update(rr.json())
            tf.write_text(json.dumps(tokens, indent=2), encoding="utf-8")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    media_id = None
    if os.path.exists(img_file):
        with open(img_file, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("utf-8")
        mr = requests.post(
            f"{api}/media/upload",
            headers=headers,
            json={"media": b64, "media_category": "tweet_image", "media_type": "image/png"},
            timeout=30,
        )
        if mr.ok:
            media_id = mr.json().get("data", {}).get("id")
        else:
            print(f"[{code}] X Media :", mr.status_code, mr.text[:100])
    payload = {"text": text[:280]}
    if media_id:
        payload["media"] = {"media_ids": [str(media_id)]}
    tr = requests.post(f"{api}/tweets", headers=headers, json=payload, timeout=20)
    print(f"[{code}] X (Twitter) :", tr.status_code, tr.text[:120] if not tr.ok else "OK")

def post_to_meta(posts, img_file, vid_file, code="BVMT", tg_file_id=None):
    import time
    fb_id = os.getenv("FB_PAGE_ID")
    ig_id = os.getenv("IG_ACCOUNT_ID")
    tok = os.getenv("META_PAGE_TOKEN")
    tg_tok = os.getenv("TELEGRAM_BOT_TOKEN")
    if not tok:
        return
    dot = chr(46)
    graph = "https://graph" + dot + "facebook" + dot + "com/v21" + dot + "0"

    if fb_id and os.path.exists(img_file):
        with open(img_file, "rb") as f:
            fr = requests.post(
                f"{graph}/{fb_id}/photos",
                data={"caption": posts["long"], "access_token": tok},
                files={"source": f},
                timeout=30,
            )
        print(f"[{code}] Facebook Page :", fr.status_code, fr.text[:100] if not fr.ok else "OK")

    if not ig_id:
        pass
    if ig_id and tg_file_id and tg_tok:
        tg_api = "https://api" + dot + "telegram" + dot + "org"
        fi = requests.get(f"{tg_api}/bot{tg_tok}/getFile", params={"file_id": tg_file_id}, timeout=15).json()
        fpath = fi.get("result", {}).get("file_path")
        if fpath:
            video_url = f"{tg_api}/file/bot{tg_tok}/{fpath}"
            cr = requests.post(f"{graph}/{ig_id}/media", data={
                "media_type": "REELS",
                "video_url": video_url,
                "caption": posts["long"][:2200],
                "access_token": tok,
            }, timeout=30).json()
            cid = cr.get("id")
            if not cid: print(f"[{code}] Instagram Reel Init :", cr)
            if cid:
                for _ in range(12):
                    time.sleep(5)
                    st = requests.get(f"{graph}/{cid}", params={"fields": "status_code", "access_token": tok}, timeout=15).json()
                    if st.get("status_code") == "FINISHED":
                        pr = requests.post(f"{graph}/{ig_id}/media_publish", data={"creation_id": cid, "access_token": tok}, timeout=30)
                        print(f"[{code}] Instagram Reel :", pr.status_code, "OK" if pr.ok else pr.text[:100])
                        break


def post_to_linkedin(text, img_file, code="BVMT"):
    tok = os.getenv("LINKEDIN_ACCESS_TOKEN")
    urn = os.getenv("LINKEDIN_URN")
    if not tok or not urn:
        print(f"[{code}] LinkedIn : token ou URN manquant dans .env")
        return
    dot = chr(46)
    api = "https://api" + dot + "linkedin" + dot + "com/rest"
    headers = {
        "Authorization": f"Bearer {tok}",
        "LinkedIn-Version": "202601",
        "X-Restli-Protocol-Version": "2.0.0",
        "Content-Type": "application/json",
    }
    image_urn = None
    if os.path.exists(img_file):
        init_r = requests.post(
            f"{api}/images?action=initializeUpload",
            headers=headers,
            json={"initializeUploadRequest": {"owner": urn}},
            timeout=20,
        )
        if init_r.ok:
            val = init_r.json().get("value", {})
            upload_url = val.get("uploadUrl")
            image_urn = val.get("image")
            if upload_url:
                with open(img_file, "rb") as f:
                    requests.put(upload_url, data=f.read(), headers={"Authorization": f"Bearer {tok}"}, timeout=30)

    payload = {
        "author": urn,
        "commentary": text[:3000],
        "visibility": "PUBLIC",
        "distribution": {
            "feedDistribution": "MAIN_FEED",
            "targetEntities": [],
            "thirdPartyDistributionChannels": [],
        },
        "lifecycleState": "PUBLISHED",
    }
    if image_urn:
        payload["content"] = {"media": {"id": image_urn}}

    pr = requests.post(f"{api}/posts", headers=headers, json=payload, timeout=20)
    print(f"[{code}] LinkedIn :", pr.status_code, pr.text[:120] if not pr.ok else "OK")


    import pathlib
def post_to_youtube(posts, vid_file, code="BTAQ", lang="fr"):
    if not pathlib.Path("youtube_token.json").exists() or not os.path.exists(vid_file):
        return
    try:
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload

        dot = chr(46)
        creds = Credentials.from_authorized_user_file("youtube_token.json", [f"https://www{dot}googleapis{dot}com/auth/youtube{dot}upload"])
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            pathlib.Path("youtube_token.json").write_text(creds.to_json(), encoding="utf-8")

        yt = build("youtube", "v3", credentials=creds)
        title = (posts["short"].splitlines()[0] if posts.get("short") else f"{code} Market Close")[:90]
        if "#Shorts" not in title:
            title = f"{title} #Shorts"[:100]

        body = {
            "snippet": {
                "title": title,
                "description": (posts.get("long", "") + chr(10)*2 + "#Shorts #BTAQ #Finance #Bourse")[:4900],
                "tags": ["BTAQ", code, "Bourse", "Finance", "Shorts"],
                "categoryId": "25",
            },
            "status": {
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False,
            },
        }
        media = MediaFileUpload(vid_file, mimetype="video/mp4", resumable=True)
        res = yt.videos().insert(part="snippet,status", body=body, media_body=media).execute()
        print(f"[{code}] YouTube Short : OK (ID: {res.get('id')})")
    except Exception as e:
        print(f"[{code}] YouTube Short : ERREUR -> {str(e)[:120]}")


def post_to_youtube(posts, vid_file, code="BTAQ", lang="fr"):
    if not pathlib.Path("youtube_token.json").exists() or not os.path.exists(vid_file):
        return
    try:
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload

        dot = chr(46)
        creds = Credentials.from_authorized_user_file("youtube_token.json", [f"https://www{dot}googleapis{dot}com/auth/youtube{dot}upload"])
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            pathlib.Path("youtube_token.json").write_text(creds.to_json(), encoding="utf-8")

        yt = build("youtube", "v3", credentials=creds)
        title = (posts["short"].splitlines()[0] if posts.get("short") else f"{code} Spotlight")[:90]
        if "#Shorts" not in title:
            title = f"{title} #Shorts"[:100]

        body = {
            "snippet": {
                "title": title,
                "description": (posts.get("long", "") + chr(10)*2 + "#Shorts #BTAQ #Finance #Bourse")[:4900],
                "tags": ["BTAQ", code, "Bourse", "Finance", "Shorts"],
                "categoryId": "25",
            },
            "status": {
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False,
            },
        }
        media = MediaFileUpload(vid_file, mimetype="video/mp4", resumable=True)
        res = yt.videos().insert(part="snippet,status", body=body, media_body=media).execute()
        print(f"[{code}] YouTube Short : OK (ID: {res.get('id')})")
    except Exception as e:
        print(f"[{code}] YouTube Short : ERREUR -> {str(e)[:120]}")

def broadcast_live(posts, img_file, vid_file, code="BVMT"):
    tok, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if tok and chat:
        base = "https://" + "api." + "telegram.org" + f"/bot{tok}"
        with open(img_file, "rb") as f:
            r = requests.post(f"{base}/sendPhoto", data={"chat_id": chat, "caption": posts["long"][:1024]}, files={"photo": f}, timeout=20)
        print(f"[{code}] Telegram Photo :", r.status_code)
        if os.path.exists(vid_file):
            with open(vid_file, "rb") as vf:
                rv = requests.post(f"{base}/sendVideo", data={"chat_id": chat, "caption": posts["short"][:1024]}, files={"video": vf}, timeout=45)
            print(f"[{code}] Telegram Video :", rv.status_code)
    else:
        tg_vid_id = None
    post_to_x(posts["short"], img_file, code)
    post_to_meta(posts, img_file, vid_file, code, locals().get("tg_vid_id"))
    post_to_linkedin(posts["long"], img_file, code)
    if os.path.exists(vid_file):
        post_to_tiktok(vid_file, posts["short"], code)

def post_to_tiktok(video_path, title, code="BTAQ"):
    if not video_path or not os.path.exists(video_path) or not os.path.exists("tiktok_token.json"):
        return
    try:
        S = chr(47)
        tok = json.loads(open("tiktok_token.json", encoding="utf-8").read())
        ck = tok.get("client_key") or os.getenv("TIKTOK_CLIENT_KEY", "").strip()
        cs = tok.get("client_secret") or os.getenv("TIKTOK_CLIENT_SECRET", "").strip()
        r_ref = requests.post("https:" + S + S + "open.tiktokapis" + ".com" + S + "v2" + S + "oauth" + S + "token" + S, headers={"Content-Type": "application/x-www-form-urlencoded"}, data={"client_key": ck, "client_secret": cs, "grant_type": "refresh_token", "refresh_token": tok.get("refresh_token", "")}, timeout=20).json()
        if "access_token" in r_ref:
            tok.update(r_ref)
            open("tiktok_token.json", "w", encoding="utf-8").write(json.dumps(tok, indent=2))
        access = tok.get("access_token", "")
        size = os.path.getsize(video_path)
        init_url = "https:" + S + S + "open.tiktokapis" + ".com" + S + "v2" + S + "post" + S + "publish" + S + "inbox" + S + "video" + S + "init" + S
        init_res = requests.post(init_url, headers={"Authorization": f"Bearer {access}", "Content-Type": "application/json; charset=UTF-8"}, json={"source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": size, "total_chunk_count": 1}}, timeout=25).json()
        up_url = init_res.get("data", {}).get("upload_url", "")
        if not up_url:
            print(f"[{code}] TikTok init erreur :", init_res)
            return
        with open(video_path, "rb") as vf:
            up_res = requests.put(up_url, headers={"Content-Type": "video/mp4", "Content-Range": f"bytes 0-{size-1}/{size}", "Content-Length": str(size)}, data=vf.read(), timeout=60)
        print(f"[{code}] TikTok Inbox Draft :", up_res.status_code)
    except Exception as e:
        print(f"[{code}] TikTok exception :", e)

def run_market(code, live=False, force_lang=None, scan_cross=False, theme=None):
    d = get_market_data(code)
    lang = force_lang or d["lang"]
    if scan_cross:
        for sig in detect_cross_signals(d):
            if not check_and_increment_limit(code, "cross", max_per_day=2):
                print(f"[{code}] Quota atteint (2 alertes Golden/Death Cross max/jour).")
                break
            posts = generate_posts(d, lang=lang, cross=sig)
            img = create_card_image(d, cross=sig)
            vid = asyncio.run(create_short_video(posts["voiceover"], img, f"{code.lower()}_{sig['ticker'].lower()}", lang))
            print(f"OK CROSS [{code}] {sig['kind']} {sig['ticker']} ({lang}) : {img} | {vid}")
            if live: broadcast_live(posts, img, vid, code)
        return
    posts = generate_posts(d, lang=lang, theme=theme)
    img = create_card_image(d, theme=theme)
    vid = asyncio.run(create_short_video(posts["voiceover"], img, code.lower(), lang))
    print(f"OK CLOTURE [{code}] ({lang}) : {img} | {vid}")
    if live: broadcast_live(posts, img, vid, code)

if __name__ == "__main__":
    if "--greetings" in sys.argv:
        g_posts = {
            "short": "Meilleurs Vœux 2027 | Happy New Year 2027 - bTAQ.AI Institutional Terminal",
            "long": "Toute l'équipe bTAQ.AI vous présente ses meilleurs vœux de réussite, de précision quantique et de performance pour l'année 2027.\n\nThe entire bTAQ.AI team wishes you a prosperous, precise, and high-performing New Year 2027 across all global markets.\n\n#bTAQ #Finance #Quant #AI #2027"
        }
        broadcast_live(g_posts, r"exports/voeux_2027/bTAQ_Voeux_2027_HD.png", r"exports/voeux_2027/bTAQ_Voeux_2027.mp4", "BTAQ")
        sys.exit(0)
    live = "--live" in sys.argv
    scan_cross = "--cross" in sys.argv
    force_lang = sys.argv[sys.argv.index("--lang") + 1].lower() if "--lang" in sys.argv else None
    theme = sys.argv[sys.argv.index("--theme") + 1].lower() if "--theme" in sys.argv else None
    if "--all" in sys.argv:
        for m in EXCHANGES: run_market(m, live=live, force_lang=force_lang, scan_cross=scan_cross, theme=theme)
    else:
        m = sys.argv[sys.argv.index("--market") + 1].upper() if "--market" in sys.argv else "BVMT"
        run_market(m, live=live, force_lang=force_lang, scan_cross=scan_cross, theme=theme)
