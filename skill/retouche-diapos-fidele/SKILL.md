---
name: retouche-diapos-fidele
description: Restaurer fidèlement des diapositives argentiques scannées ou photographiées et déjà recadrées (couleurs, lumière, poussière, reflets, rayures) via l'API d'édition d'images, sans rien inventer ni recadrer.
---

# Retouche fidèle de diapositives

Objectif : rendre à chaque diapo l'aspect d'un bon tirage, en gardant le style et l'époque.
Priorité absolue : **ne rien inventer**.

## Entrée / sortie
- Entrée : images déjà recadrées. Ne jamais recadrer, redresser ni changer le ratio.
- Sortie : un fichier par image dans un dossier séparé, même nom + `_retouche`. Ne jamais écraser l'original ni le recadrage.
- Chaque tentative repart de l'image recadrée, jamais d'une version déjà retouchée.
- Réglages par défaut : qualité `high`, sortie 2K au même ratio que l'entrée.

## Corrections autorisées
1. Couleur : neutraliser la dominante due au vieillissement du film, équilibrer les blancs sans effacer la chaleur d'époque.
2. Lumière : exposition, hautes lumières, ombres ; contraste doux, pas d'effet HDR.
3. Saturation : couleurs crédibles, sans sursaturation ; peaux naturelles.
4. Défauts du support : poussières, points, rayures fines, fibres, traces de doigts, reflets/halos de la table lumineuse ou du scan. Reconstruire localement uniquement la zone touchée.
5. Grain argentique : le garder, ne pas lisser les textures.

## Netteté : pas par le modèle
Ne **pas** demander d'améliorer la netteté au modèle génératif : dans les zones sombres ou floues, il comble le manque d'information en inventant (traits de visage, détails d'étoffe, œil ou oreille d'un animal dans l'ombre).
Si l'image est molle, l'affiner ensuite par un traitement classique (`scripts/nettete.py`, masque flou sur la luminance), qui ne peut rien inventer. Réglage **léger** (force 0,6) conseillé ; le moyen (1,1) accentue le grain et peut créer des halos. Un flou de mise au point ne se rattrape pas. Garder les versions avec et sans netteté dans deux dossiers, et ne pas forcer le choix.

## Interdit
- Modifier visages, expressions, regards, mains, vêtements, textes, plaques, panneaux, motifs.
- Ajouter, retirer, déplacer ou redessiner personnes, animaux, objets, bâtiments.
- Remplacer ou assombrir le ciel, changer l'heure, la météo, la lumière.
- Embellir ou « nettoyer » la scène : seuls les défauts du support sont retirés.
- Appliquer un filtre ou un effet créatif.
- Retirer un élément qui pourrait faire partie de l'image (en cas de doute : le laisser).

## Consigne à transmettre à l'API (édition, jamais génération libre)
> Éditer cette photo de diapositive argentique sans la recréer. Conserver strictement le cadrage, la composition, la géométrie, le ratio, l'identité, l'expression, le regard et la pose des personnes et des animaux, et chaque élément de la scène. Ne pas ajouter ni redessiner de détails : les zones sombres, floues ou peu définies doivent rester telles quelles, sans être reconstruites. Corriger uniquement la dominante colorée due au vieillissement du film, l'exposition et le contraste avec mesure, et retirer les poussières, rayures, fibres, taches et reflets du scan en reconstruisant seulement la zone touchée. Ne pas modifier la netteté. Garder le grain argentique et l'ambiance d'époque. Rendu naturel.

## Contrôle qualité obligatoire
- Comparer avant/après à 100 % : visages, regards, mains, textes, motifs fins, nombre d'éléments, ratio. Rogner 1 à 2 % sur les bords si la fenêtre de la diapo (coins arrondis noirs) a été reproduite.
- Contrôle automatique (indicateur seulement) : corrélation de structure entre l'original et le résultat, bloc par bloc (voir `scripts/retouche_batch.py`). Il donne beaucoup de fausses alertes sur la neige, l'eau, le ciel et le feuillage, où le modèle refait la texture fine sans que ça se voie. La **relecture visuelle** (planches avant/après, puis 100 % sur visages et animaux) fait foi.
- Surveiller les photos où le modèle prend la lumière pour un défaut : contre-jour, soleil couchant, halos (effacés, la scène change d'ambiance), et les dominantes très fortes (correction radicale à comparer au souvenir de la scène).
- Une photo refusée par le filtre de sécurité (erreur 400, par exemple pour du gibier) n'est pas à contourner : la traiter sans IA (correction classique, retouche manuelle) et la lister à part.
- Un seul nouvel essai depuis l'original, avec une consigne plus étroite, si un élément a changé.
- Si la fidélité n'est pas garantie : garder l'image recadrée d'origine et le noter dans le rapport.
- Tester sur une dizaine de photos variées (supports colorés, ciel et neige, visages, scènes sombres, images floues, poussière) et mesurer le coût réel avant tout lot.
- Aucune clé API dans les fichiers, les conversations ou les journaux : variable d'environnement uniquement.
