#!/usr/bin/env python3
"""Netteté classique (sans IA) : masque flou sur la luminance seule, avec seuil pour ne pas amplifier le grain.

Usage : python3 nettete.py ENTREE SORTIE [--force 0.6] [--rayon 1.6] [--seuil 4]
  --force 0.6   léger (conseillé)      --force 1.1   moyen : halos possibles autour des contours contrastés
Rien n'est inventé : on ne renforce que le contraste de ce qui existe déjà. Un flou de mise au point ne se rattrape pas."""
import argparse, cv2, numpy as np

def affiner(img_bgr, force=0.6, rayon=1.6, seuil=4):
    lab = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[..., 0]
    diff = L - cv2.GaussianBlur(L, (0, 0), rayon)
    masque = np.clip((np.abs(diff) - seuil * 0.25) / max(seuil, 1e-6), 0, 1)   # ignore les micro-variations (grain)
    lab[..., 0] = np.clip(L + force * diff * masque, 0, 255)
    return cv2.cvtColor(lab.astype(np.uint8), cv2.COLOR_LAB2BGR)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("entree"); ap.add_argument("sortie")
    ap.add_argument("--force", type=float, default=0.6); ap.add_argument("--rayon", type=float, default=1.6)
    ap.add_argument("--seuil", type=float, default=4)
    a = ap.parse_args()
    cv2.imwrite(a.sortie, affiner(cv2.imread(a.entree, cv2.IMREAD_COLOR), a.force, a.rayon, a.seuil))
