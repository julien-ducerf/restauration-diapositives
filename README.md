# Restauration de diapositives : recadrage automatique et retouche IA fidèle

Chaîne de traitement pour des **diapositives argentiques photographiées** (ou scannées) : on les recadre automatiquement sur la fenêtre de l'image, puis on corrige couleurs, lumière, poussières et reflets avec un modèle d'édition d'images, **sans rien inventer**.

> Retour d'expérience d'un projet réel (≈ 230 diapos de famille photographiées sur table lumineuse, fichiers HEIC). Les scripts sont ceux utilisés ; les seuils et réglages ont été calibrés sur un petit nombre d'images : voir les limites plus bas.

> **Date des informations** : modèles, paramètres d'API et tarifs ont été relevés en **décembre 2026**. Ils évoluent vite : vérifie-les avant de t'en servir.

## Le principe en une phrase

**Le recadrage se fait par programme, la retouche par IA, la netteté par un traitement classique** : chaque outil fait ce qu'il fait de plus fiable.

```
photos de diapos ──► recadrer_diapos.py ──► recadrage/ ──► retouche_batch.py ──► retouche/
   (HEIC, JPG…)      (OpenCV, gratuit)     (JPEG propres)   (API OpenAI, Batch)   (PNG 2K)
```

## Contenu du dépôt

| Chemin | Rôle |
|---|---|
| `scripts/recadrer_diapos.py` | Détecte la fenêtre de chaque diapo, redresse, rogne le support (carton, plastique, liseré noir, texte imprimé). Gratuit, ≈ 1 s par photo. |
| `scripts/retouche_test.py` | Test sur quelques images : versions A et B, coût mesuré, planche avant/après. |
| `scripts/nettete.py` | Netteté classique facultative (masque flou sur la luminance), sans IA donc sans invention. |
| `scripts/retouche_batch.py` | Retouche par lots en mode Batch (moitié prix), contrôle automatique de fidélité, version B pour les cas douteux. |
| `skill/retouche-diapos-fidele/SKILL.md` | Instructions réutilisables pour un assistant IA (règles de retouche fidèle). |
| `docs/` | Guides détaillés : [recadrage](docs/01-recadrage.md), [retouche IA](docs/02-retouche-ia.md), [Batch](docs/03-batch.md), [conseils et pièges](docs/04-conseils-et-pieges.md). |

## Démarrage rapide

```bash
pip install -r requirements.txt

# 1. Recadrer (dossier de photos -> dossier de recadrages)
python3 scripts/recadrer_diapos.py source/ recadrage/ --debug

# 2. Tester la retouche sur 3 à 5 images variées (clé dans une variable d'environnement)
export OPENAI_API_KEY="..."          # à mettre dans ~/.zshrc, jamais dans un fichier du dépôt
python3 scripts/retouche_test.py recadrage/une_image_recadre.jpg recadrage/une_autre_recadre.jpg

# 3. Lancer par lots (le dossier de travail contient recadrage/)
python3 scripts/retouche_batch.py essai 1        # construit le lot sans rien envoyer
python3 scripts/retouche_batch.py soumettre 1
python3 scripts/retouche_batch.py etat
python3 scripts/retouche_batch.py recuperer
python3 scripts/retouche_batch.py soumettre-b    # version B des photos signalées
```

Détails dans les guides de `docs/`.

## Ce qu'il faut savoir avant de commencer

- **Le modèle génératif peut inventer.** Dans les zones sombres ou floues, il a reconstruit un œil et une oreille qui n'existaient pas sur l'original. C'est pourquoi la consigne interdit de reconstruire, pourquoi on ne lui demande pas d'affiner la netteté, et pourquoi un contrôle automatique compare chaque résultat à l'original.
- **Le recadrage automatique réussit environ 9 fois sur 10** sur nos photos. Le reste (supports colorés peu contrastés, supports noirs, supports plastiques) demande un cadre posé à la main : le script accepte un fichier de cadres manuels (`--manuel`).
- **Coût mesuré** (décembre 2026, GPT-Image-2.6, qualité `high`, sortie 2048 px) : environ 0,07 $ par photo 3:2, soit environ 0,035 $ en Batch. Vérifie les tarifs actuels avant de lancer un gros lot.
- **Vie privée** : tes photos sont envoyées à l'API du fournisseur pour être retouchées. Lis ses conditions de conservation des données avant d'envoyer des images de personnes.

## Limites connues

- Les seuils du contrôle de fidélité ont été posés sur 5 images de test : **à recalibrer** sur un premier lot.
- L'effet réel du paramètre `complexity: low` (version B) n'est pas démontré : les deux versions ont coûté exactement le même nombre de tokens. Aucune des deux n'est meilleure partout.
- Le recadrage a été mis au point sur des diapos de type Kodachrome (et quelques autres supports) photographiées sur table lumineuse ; d'autres montures peuvent demander des ajustements.
- La netteté (affinage classique) est prévue mais n'est pas encore dans ce dépôt.
- Les noms de modèles et les paramètres de l'API évoluent : vérifie-les avec `client.models.list()` et la documentation du fournisseur.

## Ce qui n'est pas dans le dépôt

Aucune photo, aucune clé API, aucun fichier de suivi (voir `.gitignore`). **Ne publie jamais** de photos de personnes sans leur accord.

## Licence

MIT (voir `LICENSE`).
