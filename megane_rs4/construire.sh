#!/usr/bin/env bash
# Vision 3D de la Mégane R.S. Trophy (covering Easy Drift) : de la texture du covering à la page à publier.
# Il faut les 5 photos du client dans megane_rs4/livree/photos/ (hors dépôt : voir README.md).
set -euo pipefail
cd "$(dirname "$0")"

for p in p1_dessus p2_face p3_arriere_droit p4_arriere p5_gauche; do
  [ -f "livree/photos/$p.jpg" ] || { echo "Photo manquante : livree/photos/$p.jpg (les photos du client ne sont pas dans le dépôt)"; exit 1; }
done

python3 outils/controle_silhouettes.py   # la forme colle aux contours des 5 photos (7 cm au plus par vue) : sinon on s'arrete
python3 outils/bake_grille.py 2048   # pour chaque point de la carrosserie, la couleur vue par chaque photo
python3 outils/matieres.py 2048      # verre, phares, feux arrière, grille
python3 outils/classer.py 2048       # orange / noir / blanc, fusion des photos, zones non vues comblées
python3 outils/controle_formes.py    # contour du modèle sur chaque photo : à regarder (livree/controle/formes/)
python3 outils/controle_uv.py        # densité de texture de la carrosserie : à regarder (livree/controle/uv/)
python3 vision3d.py                  # sorties/vision3d/ : la page à publier dans l'artefact
