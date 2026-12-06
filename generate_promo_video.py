import os, glob, numpy as np, imageio.v2 as imageio
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1280, 720, 24
SLIDES = [
    ("BETAQ.AI - PLATEFORME QUANTITATIVE BVMT", "Analyse du risque, 108 OPCVM & Intelligence Artificielle Financiere", "https://streamlit.app"),
    ("1. CALCUL DE RISQUE CALIBRE POUR LA BVMT", "Covariance lissee (lambda = 0.4) | Filtre liquidite >= 5 000 TND/j", "Exclusion des valeurs figees & contrainte <= 20% volume moyen 20j"),
    ("2. REFERENTIEL COMPLET DES 108 OPCVM", "VL actualisees, Classification CMF & Filtre Reglementaire CEA (>= 80%)", "Export Excel instantane : CEA / Mixte / Libre + Souscription CTO/CEA"),
    ("3. ALERTES INTELLIGENTES & RAPPORTS PRO", "Suivi PRU & +/- Value en TND ou % sur lignes reelles et virtuelles", "Notes de Synthese PDF & Classeurs Excel auto-dimensionnes"),
    ("4. OFFRE MULTI-POSTES & ESPACES PUBLICITAIRES", "Pack Equipe 5 postes : 149 TND HT/mois (jusqu'a -25% de remise)", "Sponsoring & Bannieres B2B : des 550 TND HT/mois | Essai 7 jours"),
]

def _render_slide(title, sub, foot, idx):
    img = Image.new("RGB", (W, H), (15, 41, 66))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 14], fill=(0, 180, 216))
    d.rectangle([60, 110, W - 60, H - 110], fill=(22, 54, 86), outline=(0, 180, 216), width=3)
    d.text((100, 175), title, fill=(255, 255, 255), font=ImageFont.load_default(size=36))
    d.line([(100, 235), (540, 235)], fill=(0, 180, 216), width=4)
    d.text((100, 280), sub, fill=(215, 235, 250), font=ImageFont.load_default(size=23))
    d.text((100, 345), foot, fill=(144, 224, 239), font=ImageFont.load_default(size=19))
    d.text((100, H - 80), f"BETAQ.AI  |  Sequence {idx+1}/{len(SLIDES)}  |  betaq-ai.streamlit.app", fill=(180, 200, 220), font=ImageFont.load_default(size=19))
    return np.array(img)

def build_video(out="Demo_B2B_BTAQ_AI_2026.mp4"):
    frames = [_render_slide(t, s, f, i) for i, (t, s, f) in enumerate(SLIDES)]
    for p in sorted(glob.glob("promo_screens/*.png")):
        frames.append(np.array(Image.open(p).convert("RGB").resize((W, H))))
    w = imageio.get_writer(out, fps=FPS, codec="libx264", quality=8)
    hold, trans = FPS * 4, FPS // 2
    for i, cur in enumerate(frames):
        for _ in range(hold): w.append_data(cur)
        if i + 1 < len(frames):
            nxt = frames[i + 1]
            for k in range(1, trans + 1):
                a = k / trans
                w.append_data(((1 - a) * cur + a * nxt).astype(np.uint8))
    w.close()
    print("VIDEO MP4 GENEREE AVEC SUCCES :", out)

if __name__ == "__main__":
    build_video()
