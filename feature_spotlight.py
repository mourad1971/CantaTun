import os, json, textwrap, asyncio, pathlib, requests
from PIL import Image, ImageDraw, ImageFont
from social_broadcaster import post_to_meta, post_to_linkedin, post_to_youtube, post_to_tiktok, create_short_video

if os.path.exists(".env"):
    for l in pathlib.Path(".env").read_text(encoding="utf-8-sig").splitlines():
        if "=" in l and not l.strip().startswith("#"):
            k, v = l.split("=", 1); os.environ.setdefault(k.strip(), v.strip())

FEATURES = [
    ("Jour 1  \u2022  GPS Antibrouillard", "Filtre de Kalman 2D", "Acheter sur un bruit de s\u00e9ance isol\u00e9 par panique.", "Filtrage du bruit intraday en temps r\u00e9el pour isoler la tendance pure."),
    ("Jour 2  \u2022  \u00c9lastique Boursier", "Bandes Ornstein-Uhlenbeck", "Courir apr\u00e8s une action d\u00e9j\u00e0 surchauff\u00e9e.", "D\u00e9tection math\u00e9matique du retour \u00e0 la moyenne avant inversion."),
    ("Jour 3  \u2022  Airbag Portefeuille", "Kill-Switch & VaR 95%", "Garder une position perdante en esp\u00e9rant un rebond.", "Calcul d'exposition maximale et seuil d'alerte automatique."),
    ("Jour 4  \u2022  Bouclier Fiscal BVMT", "Simulateur CEA Tunisie", "Investir sur un compte classique sans avantage fiscal.", "Optimisation de l'\u00e9conomie d'imp\u00f4t sur le Compte \u00c9pargne Actions."),
    ("Jour 5  \u2022  Passeport Infalsifiable", "Audit Quant Certifi\u00e9 SHA-256", "Se fier aux rumeurs non v\u00e9rifi\u00e9es des forums.", "Horodatage cryptographique de chaque analyse et ordre courtier."),
    ("Jour 6  \u2022  Profondeur R\u00e9elle", "Carnet d'Ordres Direct", "Passer un ordre au march\u00e9 sans voir la liquidit\u00e9.", "Analyse du carnet 5 limites et d\u00e9s\u00e9quilibre acheteur/vendeur (OBI)."),
    ("Jour 7  \u2022  Terrain d'Entra\u00eenement", "Portefeuille Virtuel 11 Bourses", "Risquer son \u00e9pargne r\u00e9elle sans tester sa strat\u00e9gie.", "Simulation en conditions r\u00e9elles sur 11 places financi\u00e8res MEA."),
]

def _f(sz, bold=False, serif=False):
    cands = [r"C:\Windows\Fonts\georgiab.ttf" if bold else r"C:\Windows\Fonts\georgia.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"] if serif else [r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    for c in cands:
        if os.path.exists(c): return ImageFont.truetype(c, sz)
    return ImageFont.load_default()

def main(only_tg_fb=False):
    st_p = pathlib.Path("exports/feature_state.json")
    st_p.parent.mkdir(exist_ok=True)
    idx = json.loads(st_p.read_text()).get("idx", 0) if st_p.exists() else 0
    jour, title, emo, algo = FEATURES[idx % len(FEATURES)]
    st_p.write_text(json.dumps({"idx": (idx + 1) % len(FEATURES)}))
    text = f"{title} ({jour}) sur bTAQ.AI : {algo}\n\nAbonnez-vous et activez la cloche pour suivre nos analyses quantitatives en direct."
    img_path = "exports/feature_card.png"
    img = Image.new("RGB", (1080, 1080), (6, 16, 31))
    d = ImageDraw.Draw(img)
    for g in range(60, 1080, 90):
        d.line([(g, 0), (g, 1080)], fill=(15, 31, 56), width=1)
        d.line([(0, g), (1080, g)], fill=(15, 31, 56), width=1)
    d.rectangle([36, 36, 1044, 1044], outline=(212, 175, 55), width=3)
    d.rounded_rectangle([72, 68, 790, 128], radius=12, fill=(212, 175, 55))
    d.text((96, 98), f"bTAQ.AI   |   {jour.upper()}", fill=(6, 16, 31), font=_f(24, True), anchor="lm")
    if os.path.exists("assets/btaq_logo.png"):
        lg = Image.open("assets/btaq_logo.png").convert("RGBA")
        lg.thumbnail((155, 155), Image.Resampling.LANCZOS)
        img.paste(lg, (855, 58), lg)
    d.text((76, 195), title, fill=(253, 230, 138), font=_f(52, True, True), anchor="lm")
    d.line([(76, 245), (1004, 245)], fill=(212, 175, 55), width=2)
    d.rounded_rectangle([72, 280, 1008, 505], radius=18, fill=(36, 18, 28), outline=(239, 68, 68), width=3)
    d.text((104, 322), "PI\u00c8GE \u00c9MOTIONNEL", fill=(252, 165, 165), font=_f(26, True), anchor="lm")
    for i, ln in enumerate(textwrap.wrap(emo, width=44)[:2]):
        d.text((104, 382 + i * 48), ln, fill=(254, 226, 226), font=_f(34, False), anchor="lm")
    d.rounded_rectangle([72, 540, 1008, 785], radius=18, fill=(13, 35, 58), outline=(16, 185, 129), width=3)
    d.text((104, 582), "R\u00c9FLEXE QUANTITATIF bTAQ.AI", fill=(110, 231, 183), font=_f(26, True), anchor="lm")
    for i, ln in enumerate(textwrap.wrap(algo, width=44)[:3]):
        d.text((104, 642 + i * 48), ln, fill=(255, 255, 255), font=_f(34, True), anchor="lm")
    d.rounded_rectangle([72, 825, 1008, 910], radius=16, fill=(212, 175, 55))
    d.text((104, 868), "bTAQ.AI   |   Terminal Institutionnel", fill=(6, 16, 31), font=_f(28, True), anchor="lm")
    d.text((976, 868), "S'ABONNER + CLOCHE", fill=(6, 16, 31), font=_f(25, True), anchor="rm")
    d.text((540, 968), "#bTAQAI    \u2022    #QuantFinance    \u2022    #BVMT    \u2022    #FinanceMEA", fill=(212, 175, 55), font=_f(24, True), anchor="mm")
    img.save(img_path)
    full_text = text + "\nPlateforme : https://btaq.ai"
    posts = {"long": full_text, "short": text[:220]}
    tok, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if tok and chat:
        kb = json.dumps({"inline_keyboard": [[{"text": "S'abonner & Suivre bTAQ.AI", "url": "https://btaq.ai"}]]})
        with open(img_path, "rb") as f:
            requests.post(f"https://api.telegram.org/bot{tok}/sendPhoto", data={"chat_id": chat, "caption": full_text[:1020], "reply_markup": kb}, files={"photo": f}, timeout=20)
    post_to_meta(posts, img_path, "", "FEATURE", None)
    if not only_tg_fb:
        post_to_linkedin(full_text, img_path, "FEATURE")
        vid_path = asyncio.run(create_short_video(text, img_path, "feature", "fr"))
        post_to_youtube({"short": f"{title} | S'abonner + Cloche", "long": full_text}, vid_path, "BTAQ")
        post_to_tiktok(vid_path, f"{title} | btaq.ai #bTAQAI #FinanceMEA #Bourse", "FEATURE")
    print(f"Spotlight publie : {title}")

if __name__ == "__main__":
    main("--tg-fb-only" in __import__("sys").argv)
