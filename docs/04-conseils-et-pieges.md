# 4. Conseils, étapes et pièges

## Plan de travail conseillé
1. **Photographier ou scanner** : lumière uniforme, appareil parallèle à la diapo, mise au point sur le film. Un cadrage large (avec la monture) est parfait : le recadrage s'en charge.
2. **Recadrer** par lots et **regarder toutes les planches-contact**.
3. **Corriger à la main** les ratés avec `--manuel`.
4. **Tester la retouche sur 5 à 10 images difficiles** : visage, scène sombre, ciel ou neige, image floue, poussière, monture colorée. Mesurer le coût.
5. **Regarder à 100 %** : visages, regards, textes, motifs fins. Les vignettes cachent les inventions.
6. **Lancer par lots** (50 puis 100 puis le reste) en vérifiant chaque lot avant d'envoyer le suivant.
7. **Trier les photos signalées** à l'œil (A ou B ou original).
8. **Traiter à part les photos refusées** par le filtre de sécurité (voir `03-batch.md`).
9. **Affiner la netteté** en dehors du modèle, seulement si tu le souhaites (voir plus bas).

## Conseils
- Garde toujours les **originaux intacts** et un dossier par étape.
- Ne demande jamais au modèle de recadrer, de redresser ou d'améliorer la netteté.
- Un test coûte quelques centimes ; un mauvais lot, plusieurs euros. Teste d'abord.
- Utilise une clé API **dédiée au projet**, avec une limite de dépense, et stocke-la dans une variable d'environnement.
- Compte environ 0,07 $ par photo en direct et 0,035 $ en Batch (2048 px, qualité `high`, décembre 2026) ; vérifie les tarifs.
- Si une photo représente quelqu'un de proche, regarde le visage à 100 % avant de valider.

## Netteté : ce qui marche et ce qui ne marche pas
- Ne la demande **pas** au modèle d'image : il invente (un œil, une oreille, un motif) dans les zones sombres ou floues.
- En script classique (`scripts/nettete.py`, masque flou sur la luminance) : le réglage **léger** (force 0,6) donne un gain discret et sans risque ; le réglage **moyen** (force 1,1) accentue le grain et crée parfois un liseré clair autour des contours contrastés.
- Un flou de mise au point ne se corrige pas par ce moyen.
- Le gain est modéré : il faut regarder à 100 % et à côté de la version non affinée avant d'en faire un lot. Garde les deux versions dans deux dossiers, tu pourras choisir photo par photo.

## Ce que le modèle corrige un peu trop bien
- **Lumière d'ambiance** : un contre-jour, un soleil couchant ou un halo peuvent être pris pour des défauts du film et effacés (la scène reste reconnaissable, mais la lumière change). Regarde en priorité ces photos.
- **Dominantes très fortes** (film viré au jaune, au violet ou au vert) : la correction peut être radicale. Elle est en général juste, mais compare avec le souvenir de la scène.
- **Reflets du scan** (arcs, traits courbes dans la vitre de la diapo, reflets de la table) : bien retirés dans les essais.
- **Photos floues** : elles restent floues, le modèle ne les « rend pas nettes » avec la consigne prudente.

## Pièges rencontrés
| Piège | Cause | Parade |
|---|---|---|
| Texte de la monture dans le recadrage | texte imprimé collé à la fenêtre → ratio faux | imposer le ratio 3:2 |
| Cadre trop large avec du support | couleur de référence fausse (blanc de la table, noir du support) | règle de bande « uniforme et peu colorée » + arbitrage par le ratio |
| Cadre qui mange le ciel ou la neige | zones sans bord net | comparer deux jeux de positions, garder celui au ratio le plus plausible |
| Montures beige/brun au contraste faible | le bord se distingue à peine du support | cadre posé à la main (`--manuel`) |
| Image inventée sur zone sombre | le modèle comble les trous | consigne « ne pas reconstruire », pas de netteté, contrôle de structure |
| Photo refusée (erreur 400, filtre de sécurité) | contenu jugé violent (gibier, etc.) | traiter à part, sans IA ; ne pas contourner |
| Beaucoup de fausses alertes du contrôle automatique | le modèle refait la texture fine (neige, eau, feuillage) | relecture visuelle plutôt que seuils |
| Message d'erreur coupé dans le terminal | affichage tronqué dans les premières versions | corrigé : message complet affiché et inscrit au rapport |
| Coins noirs arrondis dans le résultat | la fenêtre de la diapo est reproduite | rogner 1,5 % par bord |
| Bug d'accès aux fichiers uploadés en Batch (401) | `file_id` dans les requêtes d'édition | image en base64 dans la requête |
| Commande interrompue après ≈ 3 minutes | durée maximale par appel dans certains outils | traiter par lots (`--lot`) |
| Dossier synchronisé en retard | l'ancienne version d'un script est exécutée | vérifier la version (par exemple avec `grep`) avant de lancer |
| HEIC illisible | pillow-heif manquant | `pip install pillow-heif` |

## Confidentialité
- Les images partent chez le fournisseur de l'API : vérifie sa politique de conservation.
- Ne publie jamais de photos de personnes sans leur accord, ni de clés API (le `.gitignore` bloque les images et les fichiers de suivi).
