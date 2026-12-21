# 3. Traitement par lots (mode Batch)

Le mode **Batch** de l'API OpenAI traite des requêtes en différé pour **la moitié du prix**, avec un résultat sous 24 h (souvent bien avant). Il prend en charge `/v1/images/edits` (d'après la documentation consultée en décembre 2026).

## Avantages et inconvénients
- Moitié prix ; on peut éteindre l'ordinateur après l'envoi.
- Attente incertaine ; aucun résultat au fil de l'eau ; les cas douteux demandent une deuxième passe (version B).

## Utilisation de `scripts/retouche_batch.py`

Dossier de travail (`--dossier`, sinon dossier courant) :

```
recadrage/        <nom>_recadre.jpg        entrée
retouche/         sortie (créé automatiquement)
exclusions.txt    facultatif : un nom par ligne (sans _recadre.jpg) à ne pas traiter
```

```
python3 scripts/retouche_batch.py essai 1        # fabrique le lot en local, n'envoie rien
python3 scripts/retouche_batch.py soumettre 1    # envoie le lot 1 (version A)
python3 scripts/retouche_batch.py etat           # validating / in_progress / completed
python3 scripts/retouche_batch.py recuperer      # télécharge, contrôle, rogne
python3 scripts/retouche_batch.py soumettre-b    # renvoie en B les photos signalées
python3 scripts/retouche_batch.py recuperer      # choisit la version la plus fidèle
```

Options : `--dossier CHEMIN`, `--lots 50,100` (tailles des lots 1 et 2 ; le lot 3 prend le reste).
Le plan des lots est figé dans `batch_plan.json` à la première commande : supprimer des images ensuite ne décale pas les lots.

## Choix techniques
- **Image envoyée en base64 dans la requête** (`images: [{"image_url": "data:image/jpeg;base64,…"}]`) et non par `file_id` : un bug d'accès aux fichiers uploadés (erreur 401) a été signalé en août 2026.
- Batchs de 60 requêtes maximum (limite de 200 Mo par fichier d'entrée ; ≈ 1 Mo par image).
- `completion_window` : `24h`, seule valeur acceptée. Un lot non terminé à 24 h expire ; les photos déjà faites restent récupérables.
- Les résultats restent disponibles 30 jours par défaut : les récupérer rapidement.
- Les résultats arrivent dans un ordre quelconque : le script les rattache par `custom_id` (`<nom>|A` ou `<nom>|B`).

## Contrôle automatique de fidélité
Pour chaque résultat, on compare **la structure** de l'original et du résultat :
1. niveaux de gris à 512 px, bords rognés de 2 % ;
2. filtre passe-bande (flou 1,2 px − flou 6 px) : la couleur et l'exposition ne comptent plus ;
3. grille 8×8, corrélation par bloc (blocs plats ignorés) ;
4. trois mesures : **pire bloc**, **10ᵉ percentile**, **moyenne**.

Photo **signalée** si pire bloc < 0,35 ou 10ᵉ percentile < 0,60. Elle est alors refaite en version B ; le script garde la plus fidèle (somme pire + p10) et **conserve A et B** pour que tu tranches à l'œil.

**Retour d'expérience sur 190 photos :** ce contrôle ne sert presque à rien tel quel. Sur trois lots, toutes les photos signalées étaient des scènes de neige, d'eau, de ciel, de montagne ou de feuillage, où le modèle refait la texture fine sans que ça se voie. Aucune invention réelle n'est apparue par ce biais. Garde-le comme indicateur et fais confiance à la **relecture visuelle** (planches avant/après, puis 100 % sur les visages et les animaux). Ne lance la version B que pour une photo où tu vois une vraie différence.

Calibration initiale (5 images seulement) : visages, groupes et paysages de ville ont un pire bloc entre 0,60 et 0,80 ; l'animal à l'oreille reconstruite 0,03 à 0,15 ; un ciel nuageux dont la texture a été refaite 0,19 à 0,33. Les seuils sont des points de départ.

## Refus du filtre de sécurité
Certaines photos sont refusées avec une **erreur 400 « rejected by the safety system »** (par exemple `safety_violations=[violence]` pour une scène de chasse avec du gibier). Le refus dépend du **contenu de l'image**, pas de ta consigne.
- Dans un lot, les autres photos sont traitées normalement ; les refusées n'ont pas de résultat.
- `recuperer` affiche chaque refus avec son message complet et l'écrit dans le rapport (`ERREUR …`).
- Ne cherche pas à contourner le filtre. Traite ces photos autrement (correction classique, retouche manuelle), ou écris au support du fournisseur avec l'identifiant de requête.
- Sur un fonds de 200 photos de famille anciennes (chasse, pêche, baignade, scènes de cave), compte environ **5 à 8 %** de refus.

## Coûts mesurés
Environ **0,035 $ par photo** en Batch (2048 px, qualité `high`) : 6,67 $ pour 191 photos. Les photos carrées coûtent plus.

## Rapport
`retouche/rapport_retouche.csv` : image, version, scores, statut (`ok` / `A VERIFIER`), coût estimé au tarif Batch.
