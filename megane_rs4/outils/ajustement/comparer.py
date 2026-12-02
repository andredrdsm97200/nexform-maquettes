"""Modele ombre (55 %) sur chaque photo, avec les cameras ajustees : python3 outils/ajustement/comparer.py [NOM] -> livree/ajustement/cmp_NOM_pK.jpg
A regarder : les passages de roue, la ligne de ceinture, le nez et la poupe doivent tomber sur ceux de la photo."""
import os, sys
import numpy as np, cv2
import ajustement as A
import rendu3d, surimp
from chemins import PHOTOS, SORTIE, FICH
from zbuf import Cam

def comparer(nom=None, alpha=0.55):
    cams = surimp.charger(nom)
    sc = rendu3d.scene()
    for k in A.VUES:
        w, h = A.TAILLE[k]
        im = cv2.imread(os.path.join(PHOTOS, FICH[k]))
        cam = Cam.from_x(cams[k], w, h)
        depth, tid = sc.depth(cam)
        sh = rendu3d.ombrer(sc, cam, tid)
        m = (tid >= 0)[..., None]
        mix = np.where(m, (alpha * sh + (1 - alpha) * im).astype(np.uint8), im)
        cv2.imwrite(os.path.join(SORTIE, f'cmp_{nom or "actuel"}_{k}.jpg'), mix, [cv2.IMWRITE_JPEG_QUALITY, 90])

if __name__ == '__main__':
    comparer(sys.argv[1] if len(sys.argv) > 1 else None)
