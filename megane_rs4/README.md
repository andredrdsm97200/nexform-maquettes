# Renault Mégane R.S. Trophy « Easy Drift » au 1:20 – vision 3D v2

> Une autre maquette de Mégane R.S. (2020, sans covering), tracée d'après un plan vectoriel, est dans [`plan/`](plan/)
> avec sa propre chaîne et sa propre visionneuse.

**État : vision 3D v2 à valider par André, la forme d'abord.** Les fichiers d'impression, la notice de montage et la
place dans la marina Nexform viennent après sa validation (consigne du projet : on regarde et on corrige dans la
vision 3D d'abord, on fabrique ensuite).

La voiture fait environ 22 × 10,3 × 7,6 cm (rétros et antenne compris). Le covering orange / noir / blanc est
reproduit à partir de 5 photos du client ; les pièces trop compliquées sont simplifiées.

`./construire.sh` refait toute la chaîne (environ 25 s) et écrit `sorties/vision3d/` : la page, le modèle et
les deux textures. Ce dossier est publié comme artefact « Mégane R.S. Trophy · Easy Drift – vision 3D »
(https://claude.ai/artifact/Lc7WbaTNqKmtT2yqBwk1FA) avec la capacité `db` (carnet de demandes et validation).
Pour republier une nouvelle version : mêmes fichiers, même artefact, `declare_capabilities {"db": {}}` conservé.

## Ce qui change en v2

La v1 ne ressemblait pas à une Mégane : la forme avait été dessinée à la main à partir des cotes officielles. En v2 la
carrosserie est **ajustée sur les contours des 5 photos du client** :

- les 6 tables de la coque (`ZT`, `ZB`, `WS`, `WT`, `ZW` et le nouveau `WSH`, demi-largeur à l'épaule) viennent de
  `donnees/forme.json` ; les 5 caméras de `donnees/cameras.json` sont recalées avec elles (focale commune 1035 px) ;
- la silhouette colle aux photos à 6 cm près au pire sur chaque vue (3 mm sur la maquette), aux cotes officielles
  4,372 × 1,874 × 1,435 m ; `outils/controle_silhouettes.py` le vérifie à chaque construction (limite 7 cm) ;
- vitres retracées sur la nouvelle forme (`outils/matieres.py`), verre un peu voilé dans la page (plus de grand reflet
  blanc de la pièce de studio) ;
- rétroviseurs dont le pied rejoint la caisse (largeur rétros compris 2,06 m, officiel 2,07 m), antenne posée sur le
  toit mesuré, plancher sous la caisse.

## Ce qui n'est pas dans le dépôt

- **Les 5 photos du client** (`livree/photos/` : `p1_dessus.jpg`, `p2_face.jpg`, `p3_arriere_droit.jpg`,
  `p4_arriere.jpg`, `p5_gauche.jpg`) : à redemander à André ou à reprendre dans la discussion du projet.
- **Le covering** (la texture calculée, `livree/` et `sorties/`) : c'est le décor du client, il se recalcule à
  partir des photos. Pas de logo de marque dans les fichiers : le losange du constructeur est retiré.
- **Les masques de silhouette** tirés des photos (`livree/ajustement/`) : ils se refont avec `masques_ref.py`.

## Comment c'est construit

| Fichier | Rôle |
|---|---|
| `carrosserie.py` | La coque pleine, par stations (cotes constructeur ; les tables ajustées de `donnees/forme.json` remplacent celles d'origine, gardées dans `TABLES_ORIGINE`), les passages de roue, et le **patron** : le dépliage de la carrosserie en image (atlas 2048 × 2560) |
| `parties.py` | Les autres pièces : roues (pneu, jante, inserts orange, disque, étrier), rétroviseurs, plancher avec lame avant, diffuseur, échappement, antenne, socle |
| `donnees/forme.json` | Les tables de la coque ajustées sur les photos (lues par `carrosserie.py`) |
| `donnees/forme_reference.json` | Le modèle de référence : l'a priori de l'ajustement (cotes officielles et corrections) |
| `donnees/cameras.json` | Les 5 caméras des photos (modèle sténopé, `[rvx, rvy, rvz, tx, ty, tz, f]`, repère voiture), recalées avec la forme |
| `outils/ajustement/` | L'ajustement de la forme sur les silhouettes (voir ci-dessous) |
| `outils/controle_silhouettes.py` | Contrôle de `construire.sh` : écart forme / photos, 7 cm au plus par vue, sinon on s'arrête |
| `outils/calage_pnp.py` | Le premier calage des caméras de face, arrière et dessus sur des repères du modèle (point de départ de l'ajustement) |
| `outils/zbuf.py`, `rayons.py` | Caméra, tampon de profondeur, surimpression modèle / photo, rayon d'un pixel |
| `outils/uvraster.py` | Les faces avant et arrière de la coque (« bouchons ») posées à plat dans le bandeau bas de l'atlas |
| `outils/bake_grille.py` | Étape 1 : pour chaque point de l'atlas, la couleur vue par chaque photo et un poids (visibilité, angle de vue, distance à la silhouette) |
| `outils/matieres.py` | Étape 2 : les matières (verre, phares, feux arrière, grille) ; contours tracés sur les photos (phares, feux) ou sur l'atlas (vitres, pare-brise, grille). Les vitres sont à retracer si la forme change |
| `outils/classer.py` | Étape 3 : classement orange / noir / blanc, fusion pondérée des photos, zones non vues comblées (règles de voisinage, aile avant, dessous noir) ; écrit `livree_2048.png` et `matieres_2048.png` |
| `vision3d.py`, `vision3d.html` | L'artefact : vues, vue éclatée, socle, fiche d'une pièce au toucher, **3 teintes du covering modifiables en direct**, repère posé sur la carrosserie, carnet de demandes, bouton de validation |
| `outils/controle_formes.py`, `controle_uv.py`, `apercu.py` | Contrôles à regarder : contour du modèle sur chaque photo, densité de texture, aperçu de l'atlas |
| `outils/masques.py` | Masque de la voiture par photo (silhouette du modèle affinée par GrabCut) ; outil de contrôle, non utilisé par la chaîne |

## La forme, mesurée sur les photos

1. `outils/ajustement/ancres.py` : des points du contour de la voiture relevés à la main sur chaque photo (pixels).
   `masques_ref.py` suit le contour entre ces points et écrit un masque par photo.
2. L'ajustement (`lancer.py`) cherche les tables de la coque et les caméras qui rendent la silhouette du modèle égale à celle
   des masques, dans les deux sens (photo → modèle et modèle → photo). Il part du modèle de référence
   (`forme_reference.json`) : là où les photos ne voient rien (nez derrière les ailes, largeur au milieu, dessous), la forme
   reste proche de la référence au lieu de dériver ; des bornes physiques gardent les pneus sous les ailes et les cotes
   officielles.
3. Pour refaire l'ajustement : `python3 outils/ajustement/lancer.py NOM [--depart actuel] --adopter` (écrit
   `donnees/forme.json` et `donnees/cameras.json` ; sans `--adopter`, seulement `livree/ajustement/forme_NOM.json`).
4. À regarder avant d'adopter : `surimp.py` (contour du modèle sur la photo), `comparer.py` (modèle ombré sur chaque photo),
   `rendu3d.py` (rendu gris en 6 vues). Puis `./construire.sh`, qui refait aussi le covering sur la nouvelle forme.
5. Si la forme change, retracer les vitres dans `outils/matieres.py` (contours dans l'atlas) et regarder
   `livree/apercu_matieres_2048.png`.

## Le covering, en bref

1. Le patron déplie la carrosserie : colonne = distance au nez, ligne = tour de la section ; nez et poupe à plat dans le bandeau bas.
2. Chaque photo « voit » une partie de la carrosserie (tampon de profondeur) ; sa couleur est ramenée à orange, noir ou blanc, avec un poids.
3. Les photos sont fusionnées ; ce qu'aucune photo ne voit est comblé par le voisinage et quelques règles.
4. La page repeint le tout en direct avec les 3 teintes choisies, sans refaire la texture.

## Simplifications faites

Roues à branches doubles, disques et étriers simples ; rétroviseurs en galet ; pas de balais d'essuie-glace, de poignées
ni de plaque ; calandre lisse ; petits textes et logos du covering simplifiés ; feux arrière en grandes zones rouges ;
phares, bouclier avant et prises d'air en volumes simples (leur dessin vient de la texture).

## À confirmer avec André

- La forme (v2) : la silhouette de profil, de face et de dessus, avant d'affiner les détails.
- Le nez, le dessous et la largeur au milieu de la caisse : déduits de la forme d'une Mégane et des cotes officielles,
  aucune photo ne les montre.
- Le dessus du toit à l'arrière : aucune photo ne le montre (blanc à gauche, orange à droite, comme on le devine des côtés).
- L'aile avant droite : faite orange comme la gauche, qu'on voit bien sur le profil.
- Impression du covering (après validation) : planches de décalcomanies sur une carrosserie blanche, ou carrosserie
  multicolore imprimée avec le changeur de couleurs.

## Pour le kit d'impression (après validation)

À reprendre quand on fabriquera : les ailettes du diffuseur plongent de 2 à 3 cm dans le dessous de la caisse (caché dans
la vision 3D, mais ce sont des chevauchements pour le kit) ; les fines pièces (pied de rétroviseur 2,5 mm, antenne, lame
avant) sont à vérifier avec les contrôles de `../commun/`.

## Les demandes de modification

André les écrit dans la page (en visant un endroit de la voiture s'il veut) : elles arrivent dans le carnet de
l'artefact (collection `demandes`, avec la pièce, la vue, le point visé, les teintes essayées). Claude les lit,
modifie `carrosserie.py`, `parties.py` ou `outils/classer.py`, relance `./construire.sh`, republie la page et
marque la demande « faite ». Quand André valide, la version est notée dans `validations/<version>` et on passe aux
fichiers d'impression (kit, notice, contrôles de `../commun/`) puis à la marina Nexform.
