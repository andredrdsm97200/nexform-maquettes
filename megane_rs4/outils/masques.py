"""Masque de la voiture dans chaque photo : silhouette du modele (calage approximatif) affinee par GrabCut.
Sortie : livree/masques/<photo>.png (255 = voiture)."""
import os, sys, json
import numpy as np, cv2
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, 'outils'))
from zbuf import Cam
import bake_grille as B


def masque_photo(img, sil, marge=34, it=6):
    k = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    sur = cv2.dilate(sil, k(marge)); sous = cv2.erode(sil, k(marge))
    m = np.full(sil.shape, cv2.GC_BGD, np.uint8)
    m[sur > 0] = cv2.GC_PR_BGD
    m[sil > 0] = cv2.GC_PR_FGD
    m[sous > 0] = cv2.GC_FGD
    bgd = np.zeros((1, 65), np.float64); fgd = np.zeros((1, 65), np.float64)
    cv2.grabCut(img, m, None, bgd, fgd, it, cv2.GC_INIT_WITH_MASK)
    res = ((m == cv2.GC_FGD) | (m == cv2.GC_PR_FGD)).astype(np.uint8)
    # on garde la plus grande composante et on bouche les trous
    n, lab, st, _ = cv2.connectedComponentsWithStats(res)
    if n > 1:
        res = (lab == 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])).astype(np.uint8)
    res = cv2.morphologyEx(res, cv2.MORPH_CLOSE, k(5))
    return res * 255


def main():
    scene = B.scene_complete()
    cams = json.load(open(os.path.join(RACINE, 'donnees', 'cameras.json')))
    os.makedirs(os.path.join(RACINE, 'livree', 'masques'), exist_ok=True)
    for k, fic in B.PHOTOS.items():
        img = cv2.imread(os.path.join(RACINE, 'livree', 'photos', fic))
        h, w = img.shape[:2]
        cam = Cam.from_x(cams[k], w, h)
        _, tid = scene.depth(cam)
        sil = (tid >= 0).astype(np.uint8)
        m = masque_photo(img, sil)
        cv2.imwrite(os.path.join(RACINE, 'livree', 'masques', k + '.png'), m)
        # apercu : contour du masque en jaune, silhouette du modele en cyan
        ap = img.copy()
        c1, _ = cv2.findContours(sil, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        c2, _ = cv2.findContours((m > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(ap, c1, -1, (255, 255, 0), 1); cv2.drawContours(ap, c2, -1, (0, 255, 255), 2)
        cv2.imwrite(os.path.join(RACINE, 'livree', 'masques', k + '_apercu.jpg'), ap, [cv2.IMWRITE_JPEG_QUALITY, 85])
        print(k, 'surface masque / silhouette = %.2f' % (m.astype(bool).sum() / max(sil.sum(), 1)))


if __name__ == '__main__':
    main()
