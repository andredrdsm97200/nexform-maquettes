# Renault Mégane R.S. 2020 au 1:20 – maquette tracée d'après le plan

**État : version 1 à valider par André dans la visionneuse.** Le kit d'impression, la notice de montage et la place
dans la marina Nexform viennent après sa validation.

La voiture fait 21,7 cm de long, 10,3 cm de large rétros compris et 7,2 cm de haut hors antenne : 71 pièces, socle
(23,5 × 11,4 cm) compris, montage sans colle. Cette maquette est distincte de la Mégane « Easy Drift » du dossier
parent (forme tirée de photos, covering d'un client), qui reste inchangée.

## Construire

    ./construire.sh        (environ 40 s)

Il construit la maquette, la contrôle, puis écrit dans `sorties/` :

- `vision3d/` : la page à publier dans l'artefact « Mégane R.S. 2020 · vision 3D »
  (https://claude.ai/artifact/5itKvMttr5AWgM3WNDP6HD), avec la capacité `db` ;
- `Megane RS 2020 maquette assemblee.3mf` : le modèle assemblé en couleurs (une pièce nommée par objet). C'est un
  fichier à regarder, **pas** le kit d'impression ;
- `controle/silhouette_*.png` : la forme superposée au plan.

Rien n'est écrit si un contrôle échoue. À lire dans la sortie :

| Ligne | Ce qui est vérifié |
|---|---|
| `ERREURS : aucune` | pièces d'un seul tenant, aucun chevauchement dans la maquette assemblée, chaque pièce se pose en ligne droite dans l'ordre de montage (ligne de conduite, règle 1) |
| `silhouettes hors tolerance : 0` | profil et dessus à 99 % de recouvrement avec le plan (3 mm et 1,5 mm au pire), face 97 % et arrière 97,5 % (3,5 mm), de profil, de face et de l'arrière au-dessus du bas de caisse |
| `pieces hors plateau : 0` | chaque pièce, dans son sens d'impression, tient sur 256 mm avec 8 mm de marge |
| `pieces qui demanderaient un support (hors carrosserie) : 0` | couche par couche : pas de pont de plus de 8 mm, pas de porte-à-faux de plus de 1 mm |

## Le plan

La forme et les détails viennent du plan vectoriel CCVision `Rena_929` (Mégane R.S. 2020, 1:30) fourni par André.
**L'EPS, sous licence, n'est pas dans le dépôt** : seules les cotes relevées le sont (`donnees/plan.json`), sans logo
ni écusson. Pour refaire le relevé (Ghostscript et PyMuPDF) :

    python3 -I outils/extraire_plan.py CHEMIN/plan.eps donnees/plan.json

## Comment c'est construit

| Fichier | Rôle |
|---|---|
| `coque.py` | La carrosserie : loft de sections relevées sur le plan, passages de roue, ailes élargies, becquet ; dessous plat à 25 cm réels |
| `inserts.py` | Les pièces rapportées : un contour du plan projeté sur la carrosserie devient une pièce à dos plat de sa couleur, avec son logement (jeu 0,1 mm par côté) ; gravures et creux |
| `habillage.py` | Vitres, toit noir, optiques, calandre, lames, prises d'air, feux, diffuseur, échappement, lignes de portes et de capot |
| `pieces.py` | Roues (pneu, jante, disque, étrier), essieux, plancher, bas de caisse, lame arrière, passages de roue, rétroviseurs, antenne, socle |
| `maquette.py` | L'assemblage : logements percés, ordre et sens de pose de chaque pièce, couleurs |
| `controle.py`, `controle_silhouettes.py`, `controle_impression.py` | Les contrôles ci-dessus (`controle.py` utilise `../../commun/montage.py`) |
| `vision3d.py`, `vision3d.html` | La visionneuse à valider : vues, vue éclatée, fiche d'une pièce au toucher, teinte de carrosserie, repère posé sur la voiture, demandes de modification, validation |
| `export_3mf.py` | Le modèle assemblé en 3MF, relu après écriture |
| `rendu.py` | Rendu d'aperçu (tampon de profondeur), pour regarder les pièces pendant la mise au point |
| `construire.py` | La chaîne complète, avec une seule construction |

## Sens d'impression prévus

- Carrosserie debout sur son fond plat, **avec supports** dans les passages de roue et les logements.
- Pièces rapportées à plat sur leur dos, face visible dessus ; pneus, jantes, disques, étriers et passages de roue sur
  leur dos ; essieux couchés sur leur face avant ; antenne couchée sur le côté.
- Rétroviseurs debout ; plancher, bas de caisse et lame arrière fond plat, pions en haut ; socle à plat.
- Six filaments : carrosserie (jaune Sirius par défaut), noir (vitres comprises, pas d'habitacle), gris foncé, gris
  argent, blanc, rouge.

## Les demandes de modification

André les écrit dans la visionneuse : elles arrivent dans la base de l'artefact (collection `demandes`). Claude les
lit, modifie le programme, relance `./construire.sh`, republie la page sur le même artefact et marque la demande
faite. La validation est notée dans `validations/v1` : alors seulement on fabrique le kit.

## Simplifications

Aucun logo Renault ni R.S. ; plaques lisses (un texte peut y être gravé) ; portes, capot, hayon et poignées en lignes
gravées ; grilles en mailles creuses ; pas d'habitacle. L'antenne est le fouet du plan (la Trophy restylée est
décrite avec une antenne aileron : à confirmer).

## Pour le kit (après validation)

- Côtes d'écrasement des petites pièces (`../../commun/emboitements.py`, règle 2) et contrôle de maintien.
- Ordre de montage et notice illustrée, STL par couleur, plateaux 3MF (5 mm entre pièces, 8 mm au bord), fiche
  d'impression, LISEZMOI, éprouvette de réglage P00 en premier.
- Vérifier les pièces fines (traits des feux, languettes des vitres près des rétroviseurs) sur une impression d'essai.
- Place dans la marina Nexform.
- La forme et la marque appartiennent à Renault : vendre des maquettes de Mégane peut demander son autorisation.
