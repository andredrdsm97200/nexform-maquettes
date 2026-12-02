# Renault Mégane R.S. Trophy « Easy Drift » au 1:20 – vision 3D v1

**État : vision 3D à valider par André.** Les fichiers d'impression, la notice de montage et la place dans la
marina Nexform viennent après sa validation (consigne du projet : on regarde et on corrige dans la vision 3D
d'abord, on fabrique ensuite).

La voiture fait environ 22 × 10,5 × 7,5 cm (rétros et antenne compris). Le covering orange / noir / blanc est
reproduit à partir de 5 photos du client ; les pièces trop compliquées sont simplifiées.

`./construire.sh` refait toute la chaîne (quelques minutes) et écrit `sorties/vision3d/` : la page, le modèle et
les deux textures. Ce dossier est publié comme artefact « Mégane R.S. Trophy · Easy Drift – vision 3D »
(https://claude.ai/artifact/Lc7WbaTNqKmtT2yqBwk1FA) avec la capacité `db` (carnet de demandes et validation).
Pour republier une nouvelle version : mêmes fichiers, même artefact, `declare_capabilities {"db": {}}` conservé.

## Ce qui n'est pas dans le dépôt

- **Les 5 photos du client** (`livree/photos/` : `p1_dessus.jpg`, `p2_face.jpg`, `p3_arriere_droit.jpg`,
  `p4_arriere.jpg`, `p5_gauche.jpg`) : à redemander à André ou à reprendre dans la discussion du projet.
- **Le covering** (la texture calculée, `livree/` et `sorties/`) : c'est le décor du client, il se recalcule à
  partir des photos. Pas de logo de marque dans les fichiers : le losange du constructeur est retiré.

## Comment c'est construit

| Fichier | Rôle |
|---|---|
| `carrosserie.py` | La coque pleine, par stations (cotes constructeur : 4,372 m de long, 1,874 m de large, 1,435 m de haut ; le reste relevé sur les photos), les passages de roue, et le **patron** : le dépliage de la carrosserie en image (atlas 2048 × 2560) |
| `parties.py` | Les autres pièces : roues (pneu, jante, inserts orange, disque, étrier), rétroviseurs, plancher avec lame avant, diffuseur, échappement, antenne, socle |
| `donnees/cameras.json` | Les 5 caméras des photos (modèle sténopé, `[rvx, rvy, rvz, tx, ty, tz, f]`, repère voiture) |
| `outils/calage_pnp.py` | Le calage des caméras de face, arrière et dessus sur des repères du modèle (donne `cameras.json`) |
| `outils/zbuf.py`, `rayons.py` | Caméra, tampon de profondeur, surimpression modèle / photo, rayon d'un pixel |
| `outils/uvraster.py` | Les faces avant et arrière de la coque (« bouchons ») posées à plat dans le bandeau bas de l'atlas |
| `outils/bake_grille.py` | Étape 1 : pour chaque point de l'atlas, la couleur vue par chaque photo et un poids (visibilité, angle de vue, distance à la silhouette) |
| `outils/matieres.py` | Étape 2 : les matières (verre, phares, feux arrière, grille) à partir de contours tracés sur les photos ; ces contours sont des données du modèle |
| `outils/classer.py` | Étape 3 : classement orange / noir / blanc, fusion pondérée des photos, zones non vues comblées (règles de voisinage, aile avant, dessous noir) ; écrit `livree_2048.png` et `matieres_2048.png` |
| `vision3d.py`, `vision3d.html` | L'artefact : vues, vue éclatée, socle, fiche d'une pièce au toucher, **3 teintes du covering modifiables en direct**, repère posé sur la carrosserie, carnet de demandes, bouton de validation |
| `outils/controle_formes.py`, `controle_uv.py`, `apercu.py` | Contrôles à regarder : contour du modèle sur chaque photo, densité de texture, aperçu de l'atlas |
| `outils/masques.py` | Masque de la voiture par photo (silhouette du modèle affinée par GrabCut) ; outil de contrôle, non utilisé par la chaîne |

## Le covering, en bref

1. Le patron déplie la carrosserie : colonne = distance au nez, ligne = tour de la section ; nez et poupe à plat dans le bandeau bas.
2. Chaque photo « voit » une partie de la carrosserie (tampon de profondeur) ; sa couleur est ramenée à orange, noir ou blanc, avec un poids.
3. Les photos sont fusionnées ; ce qu'aucune photo ne voit est comblé par le voisinage et quelques règles.
4. La page repeint le tout en direct avec les 3 teintes choisies, sans refaire la texture.

## Simplifications faites

Roues à branches doubles, disques et étriers simples ; rétroviseurs en galet ; pas de balais d'essuie-glace, de poignées
ni de plaque ; calandre lisse ; petits textes et logos du covering simplifiés ; feux arrière en grandes zones rouges.

## À confirmer avec André

- Le dessus du toit à l'arrière : aucune photo ne le montre (blanc à gauche, orange à droite, comme on le devine des côtés).
- L'aile avant droite : faite orange comme la gauche, qu'on voit bien sur le profil.
- Le nez et les ailes avant sont calés avec moins de précision (les caméras de profil dérivent vers le nez).
- Impression du covering (après validation) : planches de décalcomanies sur une carrosserie blanche, ou carrosserie
  multicolore imprimée avec le changeur de couleurs.

## Les demandes de modification

André les écrit dans la page (en visant un endroit de la voiture s'il veut) : elles arrivent dans le carnet de
l'artefact (collection `demandes`, avec la pièce, la vue, le point visé, les teintes essayées). Claude les lit,
modifie `carrosserie.py`, `parties.py` ou `outils/classer.py`, relance `./construire.sh`, republie la page et
marque la demande « faite ». Quand André valide, la version est notée dans `validations/<version>` et on passe aux
fichiers d'impression (kit, notice, contrôles de `../commun/`) puis à la marina Nexform.
