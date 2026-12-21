# 1. Recadrage automatique

`scripts/recadrer_diapos.py` recadre chaque photo de diapositive sur la fenêtre de l'image. Il n'utilise **aucune IA** : OpenCV, NumPy, Pillow (+ pillow-heif pour le HEIC). C'est gratuit, reproductible et exact au pixel, contrairement à un modèle génératif qui régénérerait l'image.

## Utilisation

```
python3 recadrer_diapos.py SOURCE EXPORT [--marge 0.0] [--debug] [--lot DEBUT:FIN] [--manuel CSV]
```

| Option | Effet |
|---|---|
| `--debug` | écrit dans `EXPORT/controle/` une image avec le cadre détecté en rouge |
| `--lot DEBUT:FIN` | ne traite que les fichiers DEBUT à FIN-1 (tri alphabétique) ; le rapport est complété à chaque lot |
| `--manuel CSV` | impose des cadres : lignes `fichier;x0;y0;x1;y1` (fractions de l'image entre 0 et 1) |
| `--marge` | part rognée en plus sur chaque bord |

Formats lus : jpg, jpeg, png, tif, tiff, heic (orientation EXIF appliquée).
Sorties : `<nom>_recadre.jpg` (qualité 95) et `rapport_recadrage.csv` (`fichier;statut;taille;rotation_deg`).

## Comment ça marche

1. **Couleur du support** : mode d'un histogramme LAB grossier sur une réduction à 1000 px.
2. **Détection de la fenêtre** : zone qui n'est pas du support → contours → meilleur contour (aire × remplissage, pénalité s'il touche le bord ; ratio entre 1,0 et 2,2).
3. **Correction de format** : le texte imprimé sur la monture (par ex. « Kodachrome », « traité en France ») peut coller à la fenêtre et fausser le ratio ; on impose le ratio 3:2 pour le couper.
4. **Cadre étendu et rotation** : fenêtre agrandie (×1,25) et redressée de son inclinaison.
5. **Affinage par contraste de bord** : pour chaque côté, on mesure le contraste de part et d'autre de chaque position possible et on retient le bord le plus plausible. Une règle de « bande de support » (lignes uniformes et peu colorées) permet de franchir le carton ou le plastique. Deux jeux de positions sont comparés et on garde celui dont le ratio est le plus proche de 3:2 : cela évite de rogner un ciel ou de la neige.
6. **Resserrage** : retire le liseré noir du film et les derniers filets de support, avec une marge de sécurité proportionnelle.
7. **Cas limites** : si l'affinage échoue mais qu'un cadre existe → cadre de base, statut « A VERIFIER : base » ; si aucun cadre → copie de l'image **telle quelle**, statut « A VERIFIER : aucun cadre détecté (déjà recadrée ?) ».

## Procédure conseillée

1. Lancer par lots de 60 à 90 photos si un outil impose une durée maximale par commande (≈ 1 s par photo).
2. Générer des **planches-contact** (vignettes 7×4) des recadrages et les regarder toutes : c'est le vrai contrôle.
3. Lister les ratés, lire leurs coordonnées sur des vignettes quadrillées tous les 5 %, les écrire dans un CSV et relancer avec `--manuel`.
4. Relire les images corrigées.

## Résultats observés

Sur ≈ 230 photos : environ 90 % bien recadrées automatiquement ; une vingtaine corrigées à la main. Les échecs venaient de montures en carton beige/brun au contraste faible avec l'image, de supports noirs avec de grandes marges, et de montures en plastique rose.
