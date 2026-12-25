import json, os, pathlib, textwrap, asyncio, requests
from PIL import Image, ImageDraw, ImageFont
from social_broadcaster import post_to_meta, post_to_linkedin, create_short_video, post_to_youtube, post_to_tiktok, post_to_tiktok

for l in pathlib.Path(".env").read_text(encoding="utf-8-sig").splitlines():
    if "=" in l and not l.strip().startswith("#"):
        k, v = l.split("=", 1); os.environ.setdefault(k.strip(), v.strip())

FEATURES = [
    ("Simulateur CEA Tunisie", "Optimisez votre fiscalite sur la BVMT avec le Compte Epargne en Actions et mesurez votre economie d'impot annuelle."),
    ("Portefeuille Virtuel Multi-Marches", "Testez vos strategies sans risque sur 11 places boursieres MEA avec carnet d'ordres et frais de courtage reels."),
    ("Alertes Golden Cross & Death Cross", "Detectez automatiquement les retournements de tendance MM50/MM200 sur les actions tunisiennes et arabes."),
    ("Screener & Diagnostic Quantitatif", "Comparez PER, rendement dividende, momentum et liquidite sur BVMT, CSE, TADAWUL, EGX, DFM et BRVM."),
    ("Application Mobile & Web Temps Reel", "Suivez vos positions, votre tresorerie et vos ordres synchronises instantanement entre le web et le mobile."),
    ("Carnet d'Ordres & Profondeur de Marche", "Visualisez les meilleures offres et demandes en direct sur la BVMT pour ajuster vos ordres limites avec precision."),
    ("Gestionnaire de Portefeuille Reel", "Pilotez vos lignes, votre PRU, vos plus-values latentes et votre tresorerie multi-comptes en un coup d'oeil."),
    ("Palmares & Flux de Capitaux en Direct", "Reperez instantanement les plus fortes hausses, baisses, volumes et capitaux echanges de la seance."),
    ("Comparateur OPCVM & Sicav Tunisie", "Analysez les performances et profils de risque des fonds tunisiens pour diversifier votre epargne."),
    ("Backtesting de Strategies Quantitatives", "Validez vos regles d'entree et de sortie sur l'historique reel des marches avant d'engager votre capital."),
    ("Analyse Multi-Devises MEA & Afrique", "Suivez la valorisation de vos actifs en TND, MAD, SAR, AED, EGP, XOF et ZAR avec conversion automatique."),
    ("Formules d'Acces & Pass Etudiant / Pro", "Decouvrez les espaces Decouverte, Etudiant, Pro et Institutionnel adaptes a chaque profil d'investisseur.")
]

PALETTES = [
    {"bg": (6, 32, 27), "card": (11, 46, 39), "accent": (16, 185, 129), "title": (255, 255, 255), "txt": (226, 232, 240), "btn": (7, 19, 30)},
    {"bg": (7, 19, 30), "card": (15, 31, 48), "accent": (212, 175, 55), "title": (255, 255, 255), "txt": (226, 232, 240), "btn": (7, 19, 30)},
    {"bg": (248, 250, 252), "card": (255, 255, 255), "accent": (180, 138, 30), "title": (7, 19, 30), "txt": (51, 65, 85), "btn": (255, 255, 255)},
    {"bg": (9, 13, 22), "card": (17, 24, 39), "accent": (6, 182, 212), "title": (255, 255, 255), "txt": (207, 250, 254), "btn": (9, 13, 22)},
]

def _f(sz, bold=False):
    win = f"C:/Windows/Fonts/{'arialbd.ttf' if bold else 'arial.ttf'}"
    lin = f"/usr/share/fonts/truetype/dejavu/{'DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'}"
    return ImageFont.truetype(win if os.path.exists(win) else lin, sz)

def main(only_tg_fb=False):
    st_p = pathlib.Path("exports/feature_state.json")
    st_p.parent.mkdir(exist_ok=True)
    idx = json.loads(st_p.read_text()).get("idx", 0) if st_p.exists() else 0
    title, pitch = FEATURES[idx % len(FEATURES)]
    pal = PALETTES[idx % len(PALETTES)]
    st_p.write_text(json.dumps({"idx": (idx + 1) % len(FEATURES)}))

    dot = chr(46)
    prompt = f"Redige un post financier captivant et pedagogique (100 mots max, francais) mettant en avant '{title}' sur BTAQ.AI ({pitch}). Termine par un appel a l'action pour s'abonner et visiter btaq{dot}ai. Sans markdown."
    try:
        r = requests.post(f"https://openrouter{dot}ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {os.getenv('OPENROUTER_API_KEY')}"},
            json={"model": "openrouter/free", "messages": [{"role": "user", "content": prompt}]}, timeout=25)
        text = r.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        text = f"{title} sur BTAQ.AI : {pitch}\n\nAbonnez-vous et activez la cloche pour nos analyses quotidiennes ! Plateforme : https://btaq{dot}ai"

    img_path = "exports/feature_card.png"
    img = Image.new("RGB", (1080, 1080), pal["bg"])
    d = ImageDraw.Draw(img)
    d.rectangle([38, 38, 1042, 1042], outline=pal["accent"], width=4)
    d.rounded_rectangle([76, 76, 680, 130], radius=12, fill=pal["accent"])
    d.text((98, 90), "BTAQ.AI  |  FOCUS PLATEFORME", fill=pal["btn"], font=_f(24, True))

    for i, tline in enumerate(textwrap.wrap(title.upper(), width=25)[:2]):
        d.text((80, 168 + i * 60), tline, fill=pal["title"], font=_f(44, True))

    d.rounded_rectangle([76, 315, 1004, 785], radius=20, fill=pal["card"], outline=pal["accent"], width=2)
    for i, line in enumerate(textwrap.wrap(text, width=44)[:7]):
        d.text((110, 350 + i * 54), line, fill=pal["txt"], font=_f(32, False))

    d.rounded_rectangle([76, 810, 1004, 882], radius=16, fill=pal["accent"])
    bx, by = 605, 846
    d.pieslice([bx-14, by-16, bx+14, by+12], 180, 360, fill=pal["btn"])
    d.rectangle([bx-14, by-2, bx+14, by+10], fill=pal["btn"])
    d.rectangle([bx-18, by+10, bx+18, by+14], fill=pal["btn"])
    d.ellipse([bx-5, by+14, bx+5, by+21], fill=pal["btn"])
    d.text((110, 742), "#BTAQAI   •   #FinanceMEA   •   #Investissement", fill=pal["accent"], font=_f(21, True))
    d.text((110, 830), "BTAQ.AI  |  btaq.ai", fill=pal["btn"], font=_f(26, True))
    d.text((640, 830), "S'ABONNER + CLOCHE", fill=pal["btn"], font=_f(24, True))
    img.save(img_path)

    cta_footer = "\n\nAbonnez-vous et activez la cloche pour suivre BTAQ.AI !\nPlateforme : https://btaq.ai #FinanceMEA #Bourse #EducationFinanciere"
    full_text = text + cta_footer
    posts = {"long": full_text, "short": text[:220]}

    tok, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if tok and chat:
        kb = json.dumps({"inline_keyboard": [[{"text": "🔔 S'abonner & Suivre BTAQ.AI", "url": "https://btaq.ai"}]]})
        with open(img_path, "rb") as f:
            tr = requests.post(f"https://api{dot}telegram{dot}org/bot{tok}/sendPhoto", data={"chat_id": chat, "caption": full_text[:950], "reply_markup": kb}, files={"photo": f}, timeout=20)
        print("[FEATURE] Telegram :", tr.status_code)

    post_to_meta(posts, img_path, "", "FEATURE", None)
    if not only_tg_fb:
        post_to_linkedin(full_text, img_path, "FEATURE")
        vid_path = asyncio.run(create_short_video(text, img_path, "feature", "fr"))
        post_to_youtube({"short": f"{title} | S'abonner + Cloche", "long": full_text}, vid_path, "BTAQ", "fr")
        post_to_tiktok(vid_path, f"{title} | btaq.ai #BTAQAI #FinanceMEA #Bourse", "FEATURE")
    print(f"Spotlight publie : {title}")

if __name__ == "__main__":
    import sys
    main(only_tg_fb="--test-tg-fb" in sys.argv)
