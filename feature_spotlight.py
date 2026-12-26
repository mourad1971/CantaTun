import json, os, pathlib, textwrap, asyncio, requests
from PIL import Image, ImageDraw, ImageFont
from social_broadcaster import post_to_meta, post_to_linkedin, create_short_video, post_to_youtube, post_to_tiktok, post_to_tiktok

for l in pathlib.Path(".env").read_text(encoding="utf-8-sig").splitlines():
    if "=" in l and not l.strip().startswith("#"):
        k, v = l.split("=", 1); os.environ.setdefault(k.strip(), v.strip())

FEATURES = [
    ("Jour 1 • GPS Antibrouillard", "Filtre de Kalman 2D", "Acheter sur un bruit de seance isole par peur de rater le train (FOMO).", "Le filtre de Kalman 2D gomme le bruit et isole la vraie tendance avec cone 15j/30j.", "Acheter sur une rumeur ou suivre la vraie tendance ? Sur BTAQ.AI, le filtre de Kalman 2D elimine le bruit de seance et trace la trajectoire probable a 30 jours. Investissez avec methode sur btaq.ai."),
    ("Jour 2 • Elastique Boursier", "Bandes Ornstein-Uhlenbeck", "Courir apres une action deja surchauffee apres +15% en trois seances.", "Les bandes Ornstein-Uhlenbeck (+/-2 sigma) detectent l'exces et le retour a l'equilibre.", "En bourse, un cours trop eloigne de sa moyenne agit comme un elastique. Les bandes Ornstein-Uhlenbeck de BTAQ.AI reperent les zones de surchauffe avant le repli. Testez le terminal sur btaq.ai."),
    ("Jour 3 • Airbag Portefeuille", "Kill-Switch & VaR 95%", "Garder une position perdante en esperant qu'elle remonte toute seule.", "Le Kill-Switch et la VaR 95% alertent des qu'un seuil de risque est franchi.", "L'espoir n'est pas une strategie de gestion du risque. Le Kill-Switch et le calcul VaR 95% de BTAQ.AI protegent votre capital des les premiers signes de retournement. Decouvrez-le sur btaq.ai."),
    ("Jour 4 • Bouclier Fiscal BVMT", "Simulateur CEA Tunisie", "Investir sur un compte classique sans optimiser sa fiscalite annuelle.", "Le Simulateur CEA calcule instantanement votre economie d'impot legale sur la BVMT.", "Savez-vous combien d'impots vous pouvez economiser legalement grace au Compte Epargne en Actions ? Simulez votre gain fiscal en quelques secondes sur BTAQ.AI."),
    ("Jour 5 • Passeport Infalsifiable", "Audit Quant Certifie SHA-256", "Se fier aux avis des forums sans verifier les niveaux S20/R20 ni la liquidite.", "Chaque Audit BTAQ.AI est horodate, signe en SHA-256 et calibre sur 11 bourses MEA.", "Fini les avis approximatifs : generez un rapport d'audit quantitatif complet avec niveaux S20, R20 et signature SHA-256 pour chaque valeur cotee sur btaq.ai."),
    ("Jour 6 • Profondeur Reelle", "Carnet d'Ordres Direct BVMT", "Passer un ordre au marche a l'aveugle et subir un decalage de prix defavorable.", "Visualisez les meilleures offres et demandes en direct pour caler vos ordres limites.", "Un ordre mal calibre coute cher des l'execution. Observez la profondeur reelle du carnet d'ordres sur BTAQ.AI pour placer vos limites au meilleur prix."),
    ("Jour 7 • Terrain d'Entrainement", "Portefeuille Virtuel 11 Bourses", "Risquer son epargne reelle pour tester une nouvelle strategie de trading.", "Entrainez-vous sans risque sur 11 places boursieres MEA avec frais reels et IA.", "Entrainez-vous avant d'engager votre capital : le portefeuille virtuel BTAQ.AI vous ouvre 11 bourses arabes et africaines avec carnet d'ordres et frais reels."),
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
    jour, title, emo, algo, pitch = FEATURES[idx % len(FEATURES)]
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
    for g in range(0, 1080, 60):
        d.line([(g, 0), (g, 1080)], fill=(18, 32, 52), width=1)
        d.line([(0, g), (1080, g)], fill=(18, 32, 52), width=1)
    d.rectangle([36, 36, 1044, 1044], outline=pal["accent"], width=4)
    d.rounded_rectangle([76, 66, 845, 118], radius=12, fill=pal["accent"])
    d.text((98, 79), f"BTAQ.AI  |  {jour.upper()} • 19H30", fill=pal["btn"], font=_f(19, True))
    if os.path.exists("assets/btaq_logo.png"):
        lg = Image.open("assets/btaq_logo.png").convert("RGBA").resize((124, 124))
        d.rounded_rectangle([870, 62, 1006, 198], radius=24, fill=pal["card"], outline=pal["accent"], width=2)
        img.paste(lg, (876, 68), lg)
    for i, tline in enumerate(textwrap.wrap(title.upper(), width=23)[:2]):
        d.text((80, 144 + i * 54), tline, fill=pal["title"], font=_f(39, True))
    d.rounded_rectangle([76, 285, 522, 780], radius=20, fill=(38, 18, 28), outline=(239, 68, 68), width=3)
    d.text((104, 312), "PIEGE EMOTIONNEL", fill=(248, 113, 113), font=_f(23, True))
    for i, ln in enumerate(textwrap.wrap(emo, width=22)[:7]):
        d.text((104, 368 + i * 48), ln, fill=(254, 226, 226), font=_f(27, False))
    d.rounded_rectangle([558, 285, 1004, 780], radius=20, fill=pal["card"], outline=(16, 185, 129), width=3)
    d.text((586, 312), "REFLEXE BTAQ.AI", fill=(52, 211, 153), font=_f(23, True))
    for i, ln in enumerate(textwrap.wrap(algo, width=22)[:7]):
        d.text((586, 368 + i * 48), ln, fill=pal["title"], font=_f(27, True))
    d.rounded_rectangle([76, 815, 1004, 888], radius=16, fill=pal["accent"])
    d.text((110, 837), "BTAQ.AI  |  btaq.ai", fill=pal["btn"], font=_f(26, True))
    d.text((620, 837), "S'ABONNER + CLOCHE", fill=pal["btn"], font=_f(24, True))
    d.text((80, 965), "#BTAQAI   •   #EmotionVsAlgorithme   •   #BVMT   •   #FinanceMEA", fill=pal["accent"], font=_f(21, True))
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
