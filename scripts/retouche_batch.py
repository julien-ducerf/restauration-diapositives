#!/usr/bin/env python3
"""Retouche fidèle de diapositives en mode Batch OpenAI (moitié prix).

La clé API est lue dans la variable d'environnement OPENAI_API_KEY (jamais affichée, jamais écrite).

Dossier de travail (--dossier, sinon dossier courant) :
    recadrage/   <nom>_recadre.jpg   (entrée : images déjà recadrées)
    retouche/    sortie
    exclusions.txt   (facultatif) un nom d'image par ligne, sans _recadre.jpg, à ne pas traiter

Commandes :
  essai N        construit le lot N en local, n'envoie rien
  soumettre N    envoie le lot N en version A
  etat           état d'avancement des lots
  recuperer      télécharge ce qui est prêt, contrôle la fidélité, rogne les bords
  soumettre-b    renvoie en version B (complexity=low) les photos signalées

Options : --dossier CHEMIN   --lots 50,100  (tailles des lots 1 et 2 ; le lot 3 prend le reste)
"""
import os, sys, io, json, base64, csv, shutil
from pathlib import Path
import cv2, numpy as np
from PIL import Image

args = sys.argv[1:]
def option(nom, defaut):
    if nom in args:
        i = args.index(nom); v = args[i + 1]; del args[i:i + 2]; return v
    return defaut
D = Path(option("--dossier", ".")).resolve()
TAILLES = [int(x) for x in option("--lots", "50,100").split(",")]
ENTREE, SORTIE = D / "recadrage", D / "retouche"
PLAN, ETAT, SCORES = D / "batch_plan.json", D / "batch_etat.json", D / "batch_scores.json"
EXCLUSIONS = D / "exclusions.txt"
MODELE = "gpt-image-2.6-sunburst"      # vérifier le nom exact avec client.models.list()
COTE_LONG, MAX_PAR_BATCH, ROGNAGE = 2048, 60, 0.015
SEUIL_PIRE, SEUIL_P10 = 0.35, 0.60     # seuils posés sur très peu d'exemples : à recalibrer
PROMPT = ("Éditer cette photo de diapositive argentique sans la recréer. Conserver strictement le cadrage, la "
          "composition, la géométrie, le ratio, l'identité, l'expression, le regard et la pose des personnes et "
          "des animaux, et chaque élément de la scène. Ne pas ajouter ni redessiner de détails : les zones sombres, "
          "floues ou peu définies doivent rester telles quelles, sans être reconstruites. Corriger uniquement la "
          "dominante colorée due au vieillissement du film, l'exposition et le contraste avec mesure, et retirer "
          "les poussières, rayures, fibres, taches et reflets du scan en reconstruisant seulement la zone touchée. "
          "Ne pas modifier la netteté. Garder le grain argentique et l'ambiance d'époque. Rendu naturel.")

def charger(p, d=None):
    return json.loads(p.read_text()) if p.exists() else (d if d is not None else {})
def sauver(p, o): p.write_text(json.dumps(o, indent=1, ensure_ascii=False))

def client():
    if not os.environ.get("OPENAI_API_KEY"):
        sys.exit("OPENAI_API_KEY absente de l'environnement (ouvre un nouveau terminal).")
    from openai import OpenAI
    return OpenAI()

# ---------- contrôle de fidélité ----------
def _prep(img, w=512, marge=0.02):
    h0, w0 = img.shape[:2]; dx, dy = int(w0 * marge), int(h0 * marge)
    c = img[dy:h0 - dy, dx:w0 - dx]; s = w / c.shape[1]
    c = cv2.resize(c, (w, int(c.shape[0] * s)), interpolation=cv2.INTER_AREA)
    g = cv2.cvtColor(c, cv2.COLOR_BGR2GRAY).astype(np.float32)
    return cv2.GaussianBlur(g, (0, 0), 1.2) - cv2.GaussianBlur(g, (0, 0), 6)   # structure seule

def score(orig, res, grille=8):
    """(pire bloc, 10e percentile, moyenne) de la corrélation de structure, bloc par bloc."""
    a, b = _prep(orig), _prep(res)
    b = cv2.resize(b, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_AREA)
    H, W = a.shape; v = []
    for i in range(grille):
        for j in range(grille):
            x = a[i*H//grille:(i+1)*H//grille, j*W//grille:(j+1)*W//grille].ravel()
            y = b[i*H//grille:(i+1)*H//grille, j*W//grille:(j+1)*W//grille].ravel()
            if x.std() < 1.5 and y.std() < 1.5: continue          # bloc plat (ciel, neige)
            v.append(np.corrcoef(x, y)[0, 1] if x.std() > 0 and y.std() > 0 else 0.0)
    v = np.array(v) if v else np.array([1.0])
    return float(v.min()), float(np.percentile(v, 10)), float(v.mean())

# ---------- plan des lots ----------
def plan():
    if PLAN.exists(): return charger(PLAN)
    excl = set(EXCLUSIONS.read_text().split()) if EXCLUSIONS.exists() else set()
    tous = sorted(p.name[:-len("_recadre.jpg")] for p in ENTREE.glob("*_recadre.jpg"))
    todo = [n for n in tous if n not in excl]
    bornes = [0]; [bornes.append(bornes[-1] + t) for t in TAILLES]
    pl = {"1": todo[bornes[0]:bornes[1]], "2": todo[bornes[1]:bornes[2]], "3": todo[bornes[2]:]}
    sauver(PLAN, pl); print("Plan figé :", {k: len(v) for k, v in pl.items()}, "photos"); return pl

def ligne(stem, variante):
    im = Image.open(ENTREE / f"{stem}_recadre.jpg").convert("RGB"); w0, h0 = im.size; s = COTE_LONG / max(w0, h0)
    f = lambda v: max(16, int(round(v * s / 16)) * 16); w, h = f(w0), f(h0)
    buf = io.BytesIO(); im.resize((w, h), Image.LANCZOS).save(buf, "JPEG", quality=93)
    # image envoyée en base64 dans la requête (et non par file_id : bug d'accès signalé en 2026)
    corps = {"model": MODELE, "prompt": PROMPT, "size": f"{w}x{h}", "quality": "high",
             "images": [{"image_url": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()}]}
    if variante == "B": corps["complexity"] = "low"
    return json.dumps({"custom_id": f"{stem}|{variante}", "method": "POST", "url": "/v1/images/edits", "body": corps})

def fichiers_batch(noms, variante, tag):
    out = []
    for k in range(0, len(noms), MAX_PAR_BATCH):
        p = D / f"batch_{tag}_{k // MAX_PAR_BATCH + 1}.jsonl"
        with open(p, "w") as f:
            for n in noms[k:k + MAX_PAR_BATCH]: f.write(ligne(n, variante) + "\n")
        out.append((p, noms[k:k + MAX_PAR_BATCH]))
    return out

def envoyer(noms, variante, tag, essai=False):
    etat = charger(ETAT, {"batches": []})
    for p, ns in fichiers_batch(noms, variante, tag):
        print(f"{p.name}: {len(ns)} photos, {p.stat().st_size / 1e6:.0f} Mo")
        if essai: continue
        c = client(); fid = c.files.create(file=open(p, "rb"), purpose="batch").id
        b = c.batches.create(input_file_id=fid, endpoint="/v1/images/edits", completion_window="24h",
                             metadata={"tag": tag})
        etat["batches"].append({"id": b.id, "tag": tag, "variante": variante, "photos": ns, "recupere": False})
        sauver(ETAT, etat); print("  envoyé :", b.id); p.unlink()
    if essai: print("Essai terminé : rien n'a été envoyé (fichiers .jsonl laissés pour contrôle).")

def cmd_etat():
    etat = charger(ETAT, {"batches": []})
    if not etat["batches"]: print("Aucun lot envoyé."); return
    c = client()
    for e in etat["batches"]:
        b = c.batches.retrieve(e["id"]); rc = b.request_counts
        print(f"{e['tag']:>8} {e['id']}  {b.status:<12} {rc.completed}/{rc.total} ok, {rc.failed} échecs"
              + ("  (déjà récupéré)" if e["recupere"] else ""))

def cout(u):    # tarif Batch = moitié du tarif standard (sortie 15, image 4, texte 2,5 $ / 1 M tokens)
    d = u.get("input_tokens_details") or {}
    return (u.get("output_tokens", 0) * 15 + d.get("image_tokens", 0) * 4 + d.get("text_tokens", 0) * 2.5) / 1e6

def message_erreur(o):
    """Texte complet de l'erreur d'une ligne de résultat Batch (refus du filtre de sécurité, entrée invalide...)."""
    r = o.get("response") or {}
    err = ((r.get("body") or {}).get("error")) or o.get("error") or {}
    return f"{r.get('status_code', '?')} {err.get('message') or json.dumps(err or r)}"

def cmd_recuperer():
    c = client(); etat = charger(ETAT, {"batches": []}); sc = charger(SCORES); SORTIE.mkdir(exist_ok=True)
    rapp = SORTIE / "rapport_retouche.csv"; neuf = not rapp.exists()
    f = open(rapp, "a", newline="", encoding="utf-8"); wr = csv.writer(f, delimiter=";")
    if neuf: wr.writerow(["image", "version", "pire_bloc", "p10", "moyenne", "statut", "cout_usd"])
    for e in etat["batches"]:
        if e["recupere"]: continue
        b = c.batches.retrieve(e["id"])
        if b.status not in ("completed", "expired", "failed", "cancelled"):
            print(e["id"], ":", b.status, "- pas prêt"); continue
        if b.error_file_id:
            for l in c.files.content(b.error_file_id).text.splitlines():
                o = json.loads(l); print("  erreur :", o.get("custom_id"), "-", message_erreur(o))
        if b.output_file_id:
            for l in c.files.content(b.output_file_id).text.splitlines():
                o = json.loads(l); stem, v = o["custom_id"].split("|"); r = o.get("response")
                if not r or r["status_code"] != 200:
                    msg = message_erreur(o); print("  refusée :", stem, "-", msg)
                    wr.writerow([stem, v, "", "", "", "ERREUR " + msg, ""]); continue
                body = r["body"]
                img = cv2.imdecode(np.frombuffer(base64.b64decode(body["data"][0]["b64_json"]), np.uint8), cv2.IMREAD_COLOR)
                orig = cv2.imread(str(ENTREE / f"{stem}_recadre.jpg")); pire, p10, moy = score(orig, img)
                h, w = img.shape[:2]; dy, dx = int(h * ROGNAGE), int(w * ROGNAGE); img = img[dy:h - dy, dx:w - dx]
                sc.setdefault(stem, {})[v] = {"pire": pire, "p10": p10, "moy": moy}
                signal = pire < SEUIL_PIRE or p10 < SEUIL_P10
                if v == "A":
                    cv2.imwrite(str(SORTIE / (f"{stem}_A.png" if signal else f"{stem}_retouche.png")), img)
                    sc[stem]["signale"] = signal
                else:
                    cv2.imwrite(str(SORTIE / f"{stem}_B.png"), img)
                    a, bb = sc[stem]["A"], sc[stem]["B"]
                    choix = "A" if (a["pire"] + a["p10"]) >= (bb["pire"] + bb["p10"]) else "B"
                    shutil.copy(SORTIE / f"{stem}_{choix}.png", SORTIE / f"{stem}_retouche.png"); sc[stem]["choix"] = choix
                wr.writerow([stem, v, f"{pire:.2f}", f"{p10:.2f}", f"{moy:.2f}", "A VERIFIER" if signal else "ok",
                             f"{cout(body.get('usage', {})):.4f}"])
        e["recupere"] = True; sauver(ETAT, etat); sauver(SCORES, sc); f.flush(); print(e["id"], ": récupéré")
    f.close()
    sig = [s for s, d in sc.items() if d.get("signale") and "B" not in d]
    print(f"\n{len(sig)} photo(s) signalée(s) sans version B -> lance : python3 retouche_batch.py soumettre-b"
          if sig else "\nRien à signaler pour l'instant.")

def cmd_soumettre_b():
    sc = charger(SCORES); noms = sorted(s for s, d in sc.items() if d.get("signale") and "B" not in d)
    deja = {n for e in charger(ETAT, {"batches": []})["batches"] if e["variante"] == "B" for n in e["photos"]}
    noms = [n for n in noms if n not in deja]
    if not noms: print("Aucune photo à renvoyer en B."); return
    print(len(noms), "photos signalées :", ", ".join(noms)); envoyer(noms, "B", "B")

if __name__ == "__main__":
    a = args or ["aide"]
    if a[0] in ("essai", "soumettre") and len(a) == 2 and a[1] in ("1", "2", "3"):
        pl = plan(); print(f"Lot {a[1]} : {len(pl[a[1]])} photos"); envoyer(pl[a[1]], "A", f"lot{a[1]}", essai=a[0] == "essai")
    elif a[0] == "etat": cmd_etat()
    elif a[0] == "recuperer": cmd_recuperer()
    elif a[0] == "soumettre-b": cmd_soumettre_b()
    else: print(__doc__)
