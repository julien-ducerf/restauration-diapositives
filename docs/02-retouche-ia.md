# 2. Retouche par IA

## Pourquoi on ne confie pas le recadrage à l'IA
Un modèle d'édition d'images **régénère** l'image. Il peut déformer, redessiner ou inventer. On recadre donc avant, par programme, et on lui interdit de modifier le cadrage.

## Modèle et réglages utilisés
- API d'édition d'images d'OpenAI, endpoint `/v1/images/edits`, modèle `gpt-image-2.6-sunburst` (précision d'édition ; la variante `flare` est plus rapide). Les noms exacts changent : liste ceux de ton compte avec `client.models.list()`.
- Qualité `high`, sortie 2048 px sur le grand côté, même ratio que le recadrage (largeur et hauteur multiples de 16).
- Les JPEG recadrés sont réduits à cette taille avant l'envoi (moins de tokens en entrée).

## La consigne
Elle est dans `skill/retouche-diapos-fidele/SKILL.md` et dans les scripts. Idées clés :
- demander une **édition**, jamais une création ;
- énumérer ce qui doit rester identique (cadrage, ratio, identité, expression, regard, pose, chaque élément) ;
- n'autoriser que : dominante colorée, exposition/contraste, poussières/rayures/fibres/reflets ;
- **interdire explicitement de reconstruire** les zones sombres ou floues ;
- **ne pas demander la netteté**.

## Ce que les tests ont montré

| Test | Réglages | Constat |
|---|---|---|
| 1 | 1024 px, consigne avec amélioration de la netteté | Couleurs et poussières très bien corrigées, mais un animal photographié dans l'ombre a été modifié : œil, oreille et motif du coussin inventés. Peau et cheveux d'un portrait trop accentués. |
| 2 | 2048 px, consigne prudente sans netteté, version A (défaut) et B (`complexity: low`) | Nettement meilleur. Visages fidèles. Un défaut résiduel : une oreille dans l'ombre encore reconstruite. A paraît plus flatteuse sur la plupart des photos, B est plus fidèle sur un ciel nuageux. |

Conclusion : le modèle **invente quand l'information manque** (zones sombres, flou), surtout si on lui demande d'augmenter la netteté. Les corrections de couleur, de lumière et de défauts du support sont fiables.

## Points à connaître
- Les modèles d'édition reproduisent parfois la **fenêtre de la diapo** (coins noirs arrondis) : on rogne 1,5 % sur chaque bord à la récupération.
- Deux générations de même réglage ne sont pas identiques : une part de hasard explique pourquoi aucune version n'est meilleure partout.
- Hypothèse non vérifiée : `complexity: low` réduirait les libertés du modèle (les deux versions ont consommé les mêmes tokens).
- Le coût dépend de la taille et de la qualité ; mesure-le sur un test avant un lot.

## Netteté
À faire en dehors du modèle : masque flou léger ou déconvolution (OpenCV / scikit-image), appliqué à l'image retouchée. Il ne peut pas inventer de détails.

Tests en script classique : voir `scripts/nettete.py` et la section « Netteté » de `04-conseils-et-pieges.md`.
