"""Etape 3 : cartes de matieres de l'atlas (verre, phares, feux arriere, grille) a partir de contours traces sur les photos
(phares : photo de face ; feux : photo arriere) et sur l'atlas (vitres, grille). Les contours sont des donnees du modele,
pas des photos : ils peuvent etre commits.
Sortie : livree/matieres_<W>.npy (H, W) uint8 : 0 covering, 1 verre, 2 phare, 3 feu arriere, 4 plastique noir (grille),
5 a combler (logo de marque retire : le covering voisin le remplace)
Usage : python3 outils/matieres.py [W]"""
import os, sys, json
import numpy as np, cv2
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, 'outils'))
import carrosserie as C
import bake_grille as B

VERRE, PHARE, FEU, GRILLE, COMBLER = 1, 2, 3, 4, 5

# contours en pixels de la photo (camera, matiere, sommets)
CONTOURS_PHOTO = [
    ('p2', PHARE, [(288, 472), (312, 460), (338, 470), (366, 494), (398, 515), (404, 535), (392, 549), (360, 556), (328, 552), (298, 543), (284, 520)]),
    ('p2', PHARE, [(838, 518), (852, 505), (880, 490), (905, 470), (920, 458), (935, 462), (942, 490), (942, 520), (930, 538), (905, 548), (880, 553), (855, 547), (840, 535)]),
    ('p4', FEU, [(352, 400), (400, 399), (450, 400), (500, 405), (550, 410), (595, 412), (618, 414), (595, 420), (560, 424), (520, 432), (480, 447), (445, 460), (410, 466), (375, 462), (355, 452), (346, 430), (348, 410)]),
    ('p4', VERRE, [(455, 262), (560, 255), (640, 252), (740, 253), (830, 258), (850, 285), (872, 318), (868, 345), (855, 361), (700, 363),
                   (560, 362), (500, 360), (455, 350), (437, 335), (432, 315), (440, 290)]),               # lunette arriere (photo arriere)
    ('p2', GRILLE, [(620, 512), (665, 564), (622, 620), (575, 565)]),                                       # losange de calandre (retire)
    ('p2', GRILLE, [(600, 626), (645, 626), (645, 644), (600, 644)]),                                       # monogramme R.S.
    ('p2', GRILLE, [(280, 650), (300, 640), (330, 632), (350, 640), (350, 662), (332, 672), (320, 684), (300, 692), (285, 682), (280, 665)]),   # antibrouillard G
    ('p2', GRILLE, [(884, 645), (905, 634), (935, 636), (948, 646), (948, 664), (935, 670), (920, 678), (900, 686), (885, 678), (884, 660)]),   # antibrouillard D
    ('p4', COMBLER, [(672, 388), (687, 428), (663, 457), (642, 428)]),                                      # losange du hayon (retire)
    ('p4', FEU, [(722, 404), (780, 410), (830, 408), (880, 400), (915, 395), (935, 398), (950, 410), (955, 425), (945, 438), (925, 445), (900, 450), (870, 448), (840, 440), (815, 430), (790, 420), (760, 414), (730, 414), (722, 408)]),
]
# contours dans l'atlas (coordonnees d'un atlas de 1024 de large ; zone principale = lignes 0..1023 ; le bandeau du bas (bouchons) se trace sur les photos)
# vitre gauche : retracee sur l'atlas de la forme ajustee sur les photos (forme.json)
VITRE_G = [(396, 314), (545, 310), (730, 316), (795, 320), (827, 334), (820, 350), (802, 367), (780, 382), (760, 389), (690, 392), (590, 390),
           (505, 386), (445, 383), (410, 372), (396, 345)]
VITRE_D = [(x, 1023 - y) for x, y in VITRE_G]
CONTOURS_ATLAS = [
    (VERRE, VITRE_G), (VERRE, VITRE_D),
    (VERRE, [(334, 408), (468, 408), (468, 612), (334, 612), (322, 592), (322, 428)]),               # pare-brise (hors bandeau pare-soleil ; bord avant sur le bas du verre, pas sur le capot)
    (VERRE, [(936, 346), (1004, 340), (1010, 400), (1012, 560), (1004, 640), (936, 636), (928, 560), (926, 420)]),   # lunette arriere
]


def construire(W=2048):
    patron = C.Patron(W)
    P, Nn, Z = B.points_atlas(patron)
    H = patron.H
    lab = np.zeros((H, W), np.uint8)
    # 1) contours de l'atlas
    s = W / 1024.0
    for m, pts in CONTOURS_ATLAS:
        cv2.fillPoly(lab, [np.round(np.array(pts) * s).astype(np.int32)], int(m))
    # 2) contours de photos : echantillonnage inverse, comme le plaquage
    scene = B.scene_complete()
    cams = json.load(open(os.path.join(RACINE, 'donnees', 'cameras.json')))
    for k in sorted({c[0] for c in CONTOURS_PHOTO}):
        r = B.visibilite(k, scene, cams, P, Nn)
        h, w = r['img'].shape[:2]
        for cam_k, m, pts in CONTOURS_PHOTO:
            if cam_k != k: continue
            masque = np.zeros((h, w), np.uint8)
            cv2.fillPoly(masque, [np.array(pts, np.int32)], 1)
            ech = cv2.remap(masque, r['mx'], r['my'], cv2.INTER_NEAREST, borderValue=0) > 0
            ok = ech & r['visible'] & (r['cos'] > 0.18)
            lab[ok] = m
    return lab, patron


def main(W=2048):
    lab, patron = construire(W)
    np.save(os.path.join(RACINE, 'livree', 'matieres_%d.npy' % W), lab)
    # apercu sur l'atlas brut
    fic = os.path.join(RACINE, 'livree', 'atlas_brut_%d.png' % W)
    if os.path.exists(fic):
        im = cv2.imread(fic)
        cols = {VERRE: (255, 200, 0), PHARE: (0, 255, 255), FEU: (0, 0, 255), GRILLE: (255, 0, 255), COMBLER: (0, 200, 0)}
        ov = im.copy()
        for m, c in cols.items():
            ov[lab == m] = c
        cv2.imwrite(os.path.join(RACINE, 'livree', 'apercu_matieres_%d.png' % W), cv2.addWeighted(im, 0.45, ov, 0.55, 0))
    for m, n in ((1, 'verre'), (2, 'phare'), (3, 'feu'), (4, 'grille'), (5, 'a combler')):
        print(n, int((lab == m).sum()), 'texels')


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2048)
