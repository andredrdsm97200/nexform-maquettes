"""Controle des formes : contour du modele superpose a chaque photo (cameras de donnees/cameras.json).
Usage : python3 outils/controle_formes.py [sortie]   -> sortie/forme_p1..p5.png (contour cyan, aretes jaunes)"""
import sys, os, json, numpy as np, cv2
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, 'outils'))
from zbuf import Cam, surimpression
from bake_grille import scene_complete, PHOTOS

def main(sortie, alpha=0.0):
    os.makedirs(sortie, exist_ok=True)
    scene = scene_complete()
    cams = json.load(open(os.path.join(RACINE, 'donnees', 'cameras.json')))
    for k, f in PHOTOS.items():
        im = cv2.imread(os.path.join(RACINE, 'livree', 'photos', f))
        h, w = im.shape[:2]
        cam = Cam.from_x(np.array(cams[k]), w, h)
        out, _, _ = surimpression(im, scene, cam, alpha=alpha)
        cv2.imwrite(os.path.join(sortie, f'forme_{k}.png'), out)
        print(k, out.shape)

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(RACINE, 'livree', 'controle', 'formes'))
