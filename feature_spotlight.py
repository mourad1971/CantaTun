import json, os, pathlib, textwrap, requests
from PIL import Image, ImageDraw, ImageFont
from social_broadcaster import post_to_meta, post_to_linkedin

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

st_p = pathlib.Path("exports/feature_state.json")
st_p.parent.mkdir(exist_ok=True)
idx = json.loads(st_p.read_text()).get("idx", 0) if st_p.exists() else 0
title, pitch = FEATURES[idx % len(FEATURES)]
st_p.write_text(json.dumps({"idx": (idx + 1) % len(FEATURES)}))

dot = chr(46)
prompt = f"Redige un post financier captivant et pedagogique (110 mots max, francais) mettant en avant '{title}' sur BTAQ.AI ({pitch}). Termine par un appel a l'action vers btaq-ai{dot}streamlit{dot}app. Sans markdown."
try:
    r = requests.post(f"https://openrouter{dot}ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {os.getenv('OPENROUTER_API_KEY')}"},
        json={"model": "google/gemini-2.0-flash-001", "messages": [{"role": "user", "content": prompt}]}, timeout=25)
    text = r.json()["choices"][0]["message"]["content"].strip()
except Exception:
    text = f"{title} sur BTAQ.AI : {pitch}\n\nDecouvrez la plateforme sur https://btaq-ai{dot}streamlit{dot}app/"

img_path = "exports/feature_card.png"
PALETTES = [
    {"bg": (6, 32, 27), "card": (11, 46, 39), "accent": (16, 185, 129), "title": (255, 255, 255), "txt": (226, 232, 240), "btn": (7, 19, 30)},
    {"bg": (7, 19, 30), "card": (15, 31, 48), "accent": (212, 175, 55), "title": (255, 255, 255), "txt": (226, 232, 240), "btn": (7, 19, 30)},
    {"bg": (248, 250, 252), "card": (255, 255, 255), "accent": (180, 138, 30), "title": (7, 19, 30), "txt": (51, 65, 85), "btn": (255, 255, 255)},
    {"bg": (9, 13, 22), "card": (17, 24, 39), "accent": (6, 182, 212), "title": (255, 255, 255), "txt": (207, 250, 254), "btn": (9, 13, 22)},
]
pal = PALETTES[idx % len(PALETTES)]
img = Image.new("RGB", (1080, 1080), pal["bg"])
d = ImageDraw.Draw(img)
try:
    f_tag = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if not os.path.exists("C:/Windows/Fonts/arialbd.ttf") else "arialbd.ttf", 28)
    f_tit = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if not os.path.exists("C:/Windows/Fonts/arialbd.ttf") else "arialbd.ttf", 48)
    f_txt = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf" if not os.path.exists("C:/Windows/Fonts/arial.ttf") else "arial.ttf", 32)
except Exception:
    f_tag = f_tit = f_txt = ImageFont.load_default()

d.rectangle([40, 40, 1040, 1040], outline=pal["accent"], width=4)
d.text((80, 90), "BTAQ.AI  |  FOCUS PLATEFORME", fill=pal["accent"], font=f_tag)
for i, tline in enumerate(textwrap.wrap(title.upper(), width=26)):
    d.text((80, 180 + i*60), tline, fill=pal["title"], font=f_tit)
for i, line in enumerate(textwrap.wrap(text, width=48)[:10]):
    d.text((80, 350 + i*50), line, fill=pal["txt"], font=f_txt)
d.text((80, 950), f"btaq-ai{dot}streamlit{dot}app  •  Intelligence Financiere MEA", fill=pal["accent"], font=f_tag)
img.save(img_path)

posts = {"long": text, "short": text[:260]}
tok, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
if tok and chat:
    with open(img_path, "rb") as f:
        tr = requests.post(f"https://api{dot}telegram{dot}org/bot{tok}/sendPhoto", data={"chat_id": chat, "caption": text[:1000]}, files={"photo": f}, timeout=20)
    print("[FEATURE] Telegram :", tr.status_code)
post_to_meta(posts, img_path, "", "FEATURE", None)
post_to_linkedin(text, img_path, "FEATURE")

import asyncio
from social_broadcaster import create_short_video, post_to_youtube

vid_path = asyncio.run(create_short_video(text, img_path, "feature", "fr"))
post_to_youtube({"short": title, "long": text}, vid_path, "BTAQ", "fr")

print(f"Spotlight publie : {title}")
