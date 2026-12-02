"""Contour du modele (magenta) sur la photo, contour releve (jaune) : python3 outils/ajustement/surimp.py [NOM] -> livree/ajustement/ov_NOM_pK.png
Sans NOM : la forme et les cameras de donnees/."""
import os, sys
import cv2, numpy as np
import ajustement as A
from chemins import PHOTOS, SORTIE, FICH
from zbuf import Cam

def charger(nom=None):
    if nom:
        F, vals = A.lire_ajustement(nom); A.poser(vals)
        return {k: np.array(v) for k, v in F['cams'].items()}
    return A.lire_cameras()

def surimp(nom=None):
    cams = charger(nom)
    P = A.loft(np.linspace(0, 4.372, 220))
    for k in A.VUES:
        w, h = A.TAILLE[k]
        im = cv2.imread(os.path.join(PHOTOS, FICH[k]))
        m = A.rendre(P, Cam.from_x(cams[k], w, h), 1.0, (w, h))
        cont = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
        mp = cv2.imread(os.path.join(SORTIE, 'masques', f'{k}.png'), 0)
        contp = cv2.findContours(mp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
        cv2.drawContours(im, contp, -1, (0, 255, 255), 1)
        cv2.drawContours(im, cont, -1, (255, 0, 255), 2)
        cv2.imwrite(os.path.join(SORTIE, f'ov_{nom or "actuel"}_{k}.png'), im)

if __name__ == '__main__':
    surimp(sys.argv[1] if len(sys.argv) > 1 else None)
