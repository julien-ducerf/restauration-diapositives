#!/usr/bin/env python3
"""Test de retouche sur quelques images avant de lancer un lot (coût mesuré, avant/après).

Usage : python3 retouche_test.py image1_recadre.jpg image2_recadre.jpg ... [--taille 2048] [--sortie dossier]
Pour chaque image : version A (réglages par défaut) et version B (complexity=low).
Clé lue dans OPENAI_API_KEY. Écrit <sortie>/<nom>_A.png, _B.png, couts.csv et comparatif.jpg."""
import os, sys, io, base64, csv
from pathlib import Path
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).parent))

args = sys.argv[1:]
def option(nom, defaut):
    if nom in args:
        i = args.index(nom); v = args[i + 1]; del args[i:i + 2]; return v
    return defaut
TAILLE = int(option("--taille", "2048")); SORTIE = Path(option("--sortie", "retouche_test"))
MODELE = "gpt-image-2.6-sunburst"
PROMPT = ("Éditer cette photo de diapositive argentique sans la recréer. Conserver strictement le cadrage, la "
          "composition, la géométrie, le ratio, l'identité, l'expression, le regard et la pose des personnes et "
          "des animaux, et chaque élément de la scène. Ne pas ajouter ni redessiner de détails : les zones sombres, "
          "floues ou peu définies doivent rester telles quelles, sans être reconstruites. Corriger uniquement la "
          "dominante colorée due au vieillissement du film, l'exposition et le contraste avec mesure, et retirer "
          "les poussières, rayures, fibres, taches et reflets du scan en reconstruisant seulement la zone touchée. "
          "Ne pas modifier la netteté. Garder le grain argentique et l'ambiance d'époque. Rendu naturel.")
if not args: sys.exit(__doc__)
if not os.environ.get("OPENAI_API_KEY"): sys.exit("OPENAI_API_KEY absente de l'environnement.")
from openai import OpenAI
client = OpenAI(); SORTIE.mkdir(parents=True, exist_ok=True); lignes, planches = [], []
for chemin in args:
    nom = Path(chemin).name.replace("_recadre.jpg", "").rsplit(".", 1)[0]
    im = Image.open(chemin).convert("RGB"); s = TAILLE / max(im.size)
    f = lambda v: max(16, int(round(v * s / 16)) * 16); w, h = f(im.width), f(im.height)
    envoi = im.resize((w, h), Image.LANCZOS); res = {}
    for v, extra in (("A", {}), ("B", {"complexity": "low"})):
        buf = io.BytesIO(); envoi.save(buf, "PNG"); buf.seek(0); buf.name = f"{nom}.png"
        try:
            r = client.images.edit(model=MODELE, image=buf, prompt=PROMPT, size=f"{w}x{h}", quality="high", extra_body=extra)
        except Exception as e:
            print(nom, v, "ERREUR :", str(e)); continue
        (SORTIE / f"{nom}_{v}.png").write_bytes(base64.b64decode(r.data[0].b64_json)); res[v] = SORTIE / f"{nom}_{v}.png"
        u = r.usage; d = getattr(u, "input_tokens_details", None)
        c = ((u.output_tokens or 0) * 30 + (getattr(d, "image_tokens", 0) or 0) * 8 + (getattr(d, "text_tokens", 0) or 0) * 5) / 1e6
        print(f"{nom} {v}: {w}x{h}, ~${c:.3f}"); lignes.append([nom, v, f"{w}x{h}", u.output_tokens, round(c, 4)])
    if len(res) == 2:
        T = 600; p = Image.new("RGB", (3 * T, int(T * h / w) + 20), "white"); dr = ImageDraw.Draw(p)
        for i, (x, t) in enumerate(((envoi, "avant"), (Image.open(res["A"]).convert("RGB"), "A"), (Image.open(res["B"]).convert("RGB"), "B"))):
            x = x.copy(); x.thumbnail((T, T)); p.paste(x, (i * T, 20)); dr.text((i * T + 4, 4), f"{nom} {t}", fill="black")
        planches.append(p)
with open(SORTIE / "couts.csv", "w", newline="") as fh:
    csv.writer(fh, delimiter=";").writerows([["image", "version", "taille", "tokens_sortie", "cout_usd"]] + lignes)
if planches:
    S = Image.new("RGB", (planches[0].width, sum(p.height for p in planches)), "white"); y = 0
    for p in planches: S.paste(p, (0, y)); y += p.height
    S.save(SORTIE / "comparatif.jpg", quality=88)
print(f"Coût total ≈ ${sum(l[4] for l in lignes):.2f}. Résultats dans {SORTIE}")
