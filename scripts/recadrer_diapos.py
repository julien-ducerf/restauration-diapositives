#!/usr/bin/env python3
"""Recadrage automatique de photos de diapositives prises dans leur cache.

Usage : python3 recadrer_diapos.py DOSSIER_SOURCE DOSSIER_EXPORT [--marge 0.012] [--debug]

Principe : on repère la couleur dominante du cache (carton/plastique), on isole la
fenêtre qui n'a pas cette couleur et qui ne touche pas les bords de la photo, on
redresse le rectangle et on rogne une petite marge pour supprimer le liseré noir
du film. Les originaux ne sont jamais modifiés.
"""
import argparse
import csv
import sys
from pathlib import Path

import cv2
import numpy as np

EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".heic"}


def lire_image(p):
    """Lit JPEG/PNG/TIFF/HEIC en BGR, orientation EXIF appliquée."""
    try:
        from PIL import Image, ImageOps
        try:
            import pillow_heif
            pillow_heif.register_heif_opener()
        except ImportError:
            pass
        im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
        return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)
    except Exception:
        return cv2.imread(str(p), cv2.IMREAD_COLOR)


def couleur_cache(lab_small):
    """Couleur dominante (le cache) : mode d'un histogramme LAB grossier."""
    q = (lab_small // 12).reshape(-1, 3)
    vals, counts = np.unique(q, axis=0, return_counts=True)
    dom = vals[counts.argmax()]
    m = np.all(q == dom, axis=1)
    return lab_small.reshape(-1, 3)[m].mean(axis=0)


def corriger_format(rect, contour, non_cache, ratio_cible=1.5, tol=0.12):
    """Si le cadre n'a pas les proportions d'une diapo 24x36 (~3:2), c'est que du texte
    imprimé sur le cache s'y est collé : on coupe là où la fenêtre s'arrête net."""
    x, y, w, h = cv2.boundingRect(contour)
    long_, court = max(w, h), min(w, h)
    if long_ / court >= ratio_cible - tol:
        return rect
    zone = non_cache[y:y + h, x:x + w] > 0
    paysage_attendu = w >= h
    # l'axe qui dépasse : en paysage la hauteur est trop grande, en portrait la largeur
    axe = 1 if paysage_attendu else 0          # 1 = on coupe des lignes, 0 = des colonnes
    profil = zone.mean(axis=axe)
    n = len(profil)
    garde = int(round((w if paysage_attendu else h) / ratio_cible))
    excedent = n - garde
    if excedent <= 0:
        return rect
    debut, fin = profil[:excedent].mean(), profil[-excedent:].mean()
    interieur = np.median(profil[excedent:n - excedent]) if n > 2 * excedent else profil.max()
    if fin < debut:  # on coupe à la fin : premier décrochage net en partant du centre
        k = n - excedent
        lo = max(n // 2, k - excedent)
        for i in range(lo, n):
            if profil[i] < 0.75 * interieur:
                k = i
                break
        a, b = 0, k
    else:
        k = excedent
        hi = min(n // 2, k + excedent)
        for i in range(hi, -1, -1):
            if profil[i] < 0.75 * interieur:
                k = i + 1
                break
        a, b = k, n
    sous = np.zeros_like(non_cache)
    if axe == 1:
        sous[y + a:y + b, x:x + w] = non_cache[y + a:y + b, x:x + w]
    else:
        sous[y:y + h, x + a:x + b] = non_cache[y:y + h, x + a:x + b]
    cs, _ = cv2.findContours(sous, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    return cv2.minAreaRect(max(cs, key=cv2.contourArea)) if cs else rect


def detecter_fenetre(img):
    h, w = img.shape[:2]
    scale = 1000 / max(h, w)
    small = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (5, 5), 0)
    lab = cv2.cvtColor(small, cv2.COLOR_BGR2LAB).astype(np.float32)
    ref = couleur_cache(lab)
    dist = np.linalg.norm(lab - ref, axis=2)
    cache = (dist < 18).astype(np.uint8) * 255
    cache = cv2.morphologyEx(cache, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    non_cache = cv2.bitwise_not(cache)
    non_cache = cv2.morphologyEx(non_cache, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))

    sh, sw = non_cache.shape
    contours, _ = cv2.findContours(non_cache, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best, best_score = None, 0
    for c in contours:
        x, y, cw, ch = cv2.boundingRect(c)
        area = cv2.contourArea(c)
        if area < 0.05 * sh * sw:
            continue
        touche = x <= 2 or y <= 2 or x + cw >= sw - 3 or y + ch >= sh - 3
        rect = cv2.minAreaRect(c)
        rw, rh = rect[1]
        remplissage = area / max(rw * rh, 1)
        ratio = max(rw, rh) / max(min(rw, rh), 1)
        score = area * remplissage * (0.3 if touche else 1.0)
        if 1.0 < ratio < 2.2 and remplissage > 0.7 and score > best_score:
            best, best_score = rect, score
            best_c = c
    if best is None:
        return None, ref
    best = corriger_format(best, best_c, non_cache)
    (cx, cy), (rw, rh), ang = best
    rect_full = ((cx / scale, cy / scale), (rw / scale, rh / scale), ang)
    return rect_full, ref


def recadrer(img, rect, marge):
    (cx, cy), (rw, rh), ang = rect
    if rw < rh:  # normalise : angle petit, largeur = côté horizontal à l'écran
        rw, rh, ang = rh, rw, ang - 90 if ang > 45 else ang + 90
    if ang > 45:
        ang -= 90
    elif ang < -45:
        ang += 90
    # le rectangle peut être en portrait : on garde l'orientation réelle
    box = cv2.boxPoints(rect)
    xs, ys = box[:, 0], box[:, 1]
    portrait = (ys.max() - ys.min()) > (xs.max() - xs.min())
    M = cv2.getRotationMatrix2D((cx, cy), ang, 1.0)
    rot = cv2.warpAffine(img, M, (img.shape[1], img.shape[0]), flags=cv2.INTER_LANCZOS4,
                         borderMode=cv2.BORDER_REPLICATE)
    W, H = (rh, rw) if portrait else (rw, rh)
    mx, my = W * marge, H * marge
    x0, x1 = int(round(cx - W / 2 + mx)), int(round(cx + W / 2 - mx))
    y0, y1 = int(round(cy - H / 2 + my)), int(round(cy + H / 2 - my))
    x0, y0 = max(x0, 0), max(y0, 0)
    return rot[y0:y1, x0:x1], ang


def resserrer(crop, ref_lab=None, noir=12, sortie=45, max_frac=0.06, transition=0.012,
              securite=0.006, part_cache=0.5):
    """Supprime sur chaque bord le liseré du film (noir) et les filets de cache restants.

    Depuis le bord, on mange la bande continue de lignes « noir pur » ou « couleur du
    cache », puis une courte zone de transition vers l'image. Une zone sombre de la
    photo (plante, ombre) qui ne touche pas le bord n'est pas concernée.
    """
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    if ref_lab is not None:
        lab = cv2.cvtColor(crop, cv2.COLOR_BGR2LAB).astype(np.float32)
        cache = np.linalg.norm(lab - ref_lab, axis=2) < 20
    else:
        cache = np.zeros_like(gray, dtype=bool)
    mh, mw = slice(int(h * .1), int(h * .9)), slice(int(w * .1), int(w * .9))

    def coupe(ligne, n):
        lim = int(n * max_frac)
        med = [np.median(gray[ligne(k)]) for k in range(lim)]
        cac = [cache[ligne(k)].mean() for k in range(lim)]
        # 1) filet de cache collé au bord
        k = 0
        while k < lim and cac[k] > part_cache:
            k += 1
        # 2) liseré noir du film, juste après (même s'il y a un petit dégradé entre les deux)
        debut = next((i for i in range(k, min(lim, k + int(n * 0.03))) if med[i] < noir), None)
        if debut is None:
            return k + int(n * securite) if k else int(n * securite)
        k = debut
        while k + 1 < lim and med[k + 1] < noir * 1.5:
            k += 1
        # 3) courte transition vers l'image
        stop = min(lim - 1, k + int(n * transition))
        while k < stop and med[k] < sortie:
            k += 1
        return k + int(n * securite)

    haut = coupe(lambda k: (k, mw), h)
    bas = coupe(lambda k: (h - 1 - k, mw), h)
    gauche = coupe(lambda k: (mh, k), w)
    droite = coupe(lambda k: (mh, w - 1 - k), w)
    return crop[haut:h - bas, gauche:w - droite]



# --------------------------------------------------------------------------------------
# Affinage : on mesure la netteté du contour sur chacun des 4 côtés et on déplace
# les côtés faibles vers le vrai bord de la fenêtre (liseré du film ou marche cache/image).
# --------------------------------------------------------------------------------------
def cadre_etendu(img, rect, facteur=1.25):
    """Cadre redressé, élargi de `facteur` autour du rectangle détecté (ou image entière)."""
    H, W = img.shape[:2]
    if rect is None:
        return img, 1.0
    (cx, cy), (rw, rh), ang = rect
    if rw < rh:
        rw, rh, ang = rh, rw, ang - 90 if ang > 45 else ang + 90
    if ang > 45:
        ang -= 90
    elif ang < -45:
        ang += 90
    box = cv2.boxPoints(rect)
    portrait = (box[:, 1].max() - box[:, 1].min()) > (box[:, 0].max() - box[:, 0].min())
    fw, fh = (rh, rw) if portrait else (rw, rh)
    fw, fh = int(fw * facteur), int(fh * facteur)
    M = cv2.getRotationMatrix2D((cx, cy), ang, 1.0)
    M[0, 2] += fw / 2 - cx
    M[1, 2] += fh / 2 - cy
    fr = cv2.warpAffine(img, M, (fw, fh), flags=cv2.INTER_LANCZOS4,
                        borderMode=cv2.BORDER_REPLICATE)
    return fr, facteur


def _reponse(lab, d, col_part=0.8):
    """R[k] : contraste médian le long du côté « haut » à k pixels du bord."""
    h, w, _ = lab.shape
    cs = np.zeros((h + 1, w, 3), np.float32)
    np.cumsum(lab, axis=0, out=cs[1:])
    c0, c1 = int(w * (1 - col_part) / 2), int(w * (1 + col_part) / 2)
    R = np.zeros(h // 2, np.float32)
    for y in range(d, min(h // 2, h - d)):
        ext = (cs[y, c0:c1] - cs[y - d, c0:c1]) / d
        inn = (cs[y + d, c0:c1] - cs[y, c0:c1]) / d
        R[y] = np.median(np.linalg.norm(inn - ext, axis=1))
    return R


def _choisir(R, e, dim, d, absmin, portee):
    """Position du bord (en px depuis le côté) ; None si aucun bord net."""
    n = len(R)
    pres = int(0.02 * dim)
    a, b = max(e - pres, d), min(e + pres + 1, n)
    if b > a and R[a:b].max() >= absmin:
        return a + int(R[a:b].argmax()), True
    lo, hi = max(e - int(0.03 * dim), d), min(e + int(portee * dim), n - 1)
    if hi <= lo:
        return None, False
    seg = R[lo:hi + 1]
    pics = [i for i in range(len(seg))
            if seg[i] >= absmin and seg[i] == seg[max(0, i - 4):i + 5].max()]
    if not pics:
        return None, False
    pm = max(seg[i] for i in pics)
    k = min(i for i in pics if seg[i] >= 0.7 * pm)
    return lo + k, False



def _lignes_cache(v, ref_lab=None, flat_tol=22):
    """Ligne (vue orientée, côté en haut) de cache/support : uniforme et peu colorée
    (carton, plastique, noir du support, blanc de la table lumineuse)."""
    h, w, _ = v.shape
    c0, c1 = int(w * 0.05), int(w * 0.95)
    n = h // 2
    zone = v[:n, c0:c1, :]
    med = np.median(zone, axis=1)
    plat = (np.abs(zone[:, :, 0] - med[:, None, 0]) < flat_tol).mean(axis=1) >= 0.5
    chroma = np.hypot(med[:, 1] - 128, med[:, 2] - 128)
    return plat & (chroma < 32)


def _pic_bande(R, cl, e, dim, d, seuil, portee=0.45, part=0.8):
    """Pic le plus éloigné dont la bande [e, p) est faite de cache/support."""
    n = len(R)
    lo, hi = e + max(d, int(0.02 * dim)), min(e + int(portee * dim), n - 1)
    cum = np.concatenate([[0], np.cumsum(cl[:n])])
    best = None
    for p in range(lo, hi + 1):
        if R[p] >= seuil and R[p] == R[max(0, p - 4):p + 5].max():
            if (cum[p] - cum[e]) / max(p - e, 1) >= part:
                best = p
    return best

def _ecart_format(ww, hh):
    return abs(np.log(max(ww, hh) / max(min(ww, hh), 1) / 1.5))


def affiner_cadre(img, rect, ref_lab=None, absmin=25, seuil_bande=30):
    """Renvoie (recadrage, statut). statut : 'ok', 'ajuste', 'sans_cadre', 'ratio_aberrant'."""
    fr, fac = cadre_etendu(img, rect)
    H, W = fr.shape[:2]
    sc = 900 / max(H, W)
    sm = cv2.resize(fr, (int(W * sc), int(H * sc)), interpolation=cv2.INTER_AREA)
    sm = cv2.GaussianBlur(sm, (3, 3), 0)
    lab = cv2.cvtColor(sm, cv2.COLOR_BGR2LAB).astype(np.float32)
    h, w = lab.shape[:2]
    d = max(3, int(0.008 * max(h, w)))
    if rect is None:
        attendu = {"h": 0, "b": 0, "g": 0, "d": 0}
        portee = 0.45
    else:
        mh, mw = int(round(h * (1 - 1 / fac) / 2)), int(round(w * (1 - 1 / fac) / 2))
        attendu = {"h": mh, "b": mh, "g": mw, "d": mw}
        portee = 0.35
    vues = {"h": lab, "b": lab[::-1], "g": lab.transpose(1, 0, 2), "d": lab.transpose(1, 0, 2)[::-1]}
    dims = {"h": h, "b": h, "g": w, "d": w}
    cache = {}
    for c, v in vues.items():
        v = np.ascontiguousarray(v)
        R = _reponse(v, d)
        cache[c] = (R, _lignes_cache(v), _pic_bande(R, _lignes_cache(v), attendu[c], dims[c], d, seuil_bande))

    def positions(avec_bande):
        pos, nets, ajuste = {}, 0, False
        for c in vues:
            R, cl, pb = cache[c]
            if avec_bande and pb is not None:
                k, present = pb, False
            else:
                k, present = _choisir(R, attendu[c], dims[c], d, absmin, portee)
            if k is None:
                k = attendu[c]
            else:
                nets += 1
                ajuste = ajuste or not present
            pos[c] = k
        return pos, nets, ajuste

    def boite(pos):
        return pos["g"], w - pos["d"], pos["h"], h - pos["b"]

    pos_a, nets_a, aj_a = positions(True)
    pos_b, nets_b, aj_b = positions(False)
    xa0, xa1, ya0, ya1 = boite(pos_a)
    xb0, xb1, yb0, yb1 = boite(pos_b)
    ok_a = (xa1 - xa0) > 0.1 * w and (ya1 - ya0) > 0.1 * h
    ok_b = (xb1 - xb0) > 0.1 * w and (yb1 - yb0) > 0.1 * h
    ea = _ecart_format(xa1 - xa0, ya1 - ya0) if ok_a else 9
    eb = _ecart_format(xb1 - xb0, yb1 - yb0) if ok_b else 9
    # on préfère la correction de bande seulement si elle rapproche du format 3:2 d'une diapo
    if ok_a and (ea < eb - 0.03 or (ea <= 0.14 and pos_a != pos_b and ea <= eb + 0.02)):
        pos, nets, ajuste, ecart = pos_a, nets_a, aj_a, ea
    elif ok_b:
        pos, nets, ajuste, ecart = pos_b, nets_b, aj_b, eb
    else:
        return None, "sans_cadre"
    x0, x1, y0, y1 = boite(pos)
    if rect is None and nets < 4:
        return None, "sans_cadre"
    ww, hh = x1 - x0, y1 - y0
    ratio = max(ww, hh) / max(min(ww, hh), 1)
    if not (0.95 <= ratio <= 1.9):
        return None, "ratio_aberrant"
    f = 1 / sc
    crop = fr[int(y0 * f):int(y1 * f), int(x0 * f):int(x1 * f)]
    return crop, ("ajuste" if ajuste or rect is None else "ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("export")
    ap.add_argument("--marge", type=float, default=0.0,
                    help="part rognée sur chaque bord pour enlever le liseré (défaut 1,2 %%)")
    ap.add_argument("--debug", action="store_true", help="écrit aussi une vue du cadre détecté")
    ap.add_argument("--lot", default=None, metavar="DEBUT:FIN",
                    help="ne traite que les fichiers DEBUT à FIN-1 (tri alphabétique) ; "
                         "le rapport est complété à chaque lot")
    ap.add_argument("--manuel", default=None, metavar="CSV",
                    help="CSV 'fichier;x0;y0;x1;y1' (fractions 0-1 de l'image) : cadres imposés à la main")
    a = ap.parse_args()
    manuels = {}
    if a.manuel and Path(a.manuel).exists():
        for lg in open(a.manuel, encoding="utf-8"):
            c = lg.strip().split(";")
            if len(c) == 5 and not c[0].startswith("#"):
                manuels[Path(c[0]).stem] = [float(v) for v in c[1:]]
    src, dst = Path(a.source), Path(a.export)
    dst.mkdir(parents=True, exist_ok=True)
    fichiers = sorted(p for p in src.iterdir() if p.suffix.lower() in EXTS)
    if not fichiers:
        sys.exit(f"Aucune image dans {src}")
    debut = 0
    if a.lot:
        d, f = a.lot.split(":")
        debut = int(d or 0)
        fichiers = fichiers[debut:int(f) if f else None]
    rapport = []
    for p in fichiers:
        img = lire_image(p)
        if img is None:
            rapport.append([p.name, "illisible (HEIC ? convertir en JPEG)", "", ""])
            continue
        if p.stem in manuels:
            H0, W0 = img.shape[:2]
            fx0, fy0, fx1, fy1 = manuels[p.stem]
            crop = img[int(fy0 * H0):int(fy1 * H0), int(fx0 * W0):int(fx1 * W0)]
            cv2.imwrite(str(dst / (p.stem + "_recadre.jpg")), crop, [cv2.IMWRITE_JPEG_QUALITY, 95])
            rapport.append([p.name, "ok (cadre manuel)", f"{crop.shape[1]}x{crop.shape[0]}", "0.00"])
            print(f"{p.name} -> cadre manuel", flush=True)
            continue
        rect, ref = detecter_fenetre(img)
        crop, etat = affiner_cadre(img, rect, ref)
        ang = rect[2] if rect is not None else 0.0
        if crop is None and rect is not None:       # l'affinage a échoué : on garde la détection de base
            crop, ang = recadrer(img, rect, a.marge)
            etat = "base"
        if crop is None:                            # pas de cache détecté : image déjà recadrée ?
            out = dst / (p.stem + "_recadre.jpg")
            cv2.imwrite(str(out), img, [cv2.IMWRITE_JPEG_QUALITY, 95])
            rapport.append([p.name, "A VERIFIER : aucun cadre détecté (déjà recadrée ?), copie telle quelle",
                            f"{img.shape[1]}x{img.shape[0]}", ""])
            print(f"{p.name} -> copie sans recadrage", flush=True)
            continue
        crop = resserrer(crop, ref)
        out = dst / (p.stem + "_recadre.jpg")
        cv2.imwrite(str(out), crop, [cv2.IMWRITE_JPEG_QUALITY, 95])
        if a.debug and rect is not None:
            dbg = img.copy()
            cv2.drawContours(dbg, [np.int32(cv2.boxPoints(rect))], 0, (0, 0, 255), 8)
            (dst / "controle").mkdir(exist_ok=True)
            cv2.imwrite(str(dst / "controle" / (p.stem + "_controle.jpg")),
                        cv2.resize(dbg, None, fx=0.4, fy=0.4))
        rapport.append([p.name, "ok" if etat in ("ok", "ajuste") else "A VERIFIER : " + etat,
                        f"{crop.shape[1]}x{crop.shape[0]}", f"{ang:.2f}"])
        print(f"{p.name} -> {out.name} ({crop.shape[1]}x{crop.shape[0]}, rotation {ang:.2f}°)", flush=True)
    chemin = dst / "rapport_recadrage.csv"
    ajout = bool(a.lot) and debut > 0 and chemin.exists()
    with open(chemin, "a" if ajout else "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f, delimiter=";")
        if not ajout:
            wr.writerow(["fichier", "statut", "taille", "rotation_deg"])
        wr.writerows(rapport)


if __name__ == "__main__":
    main()
