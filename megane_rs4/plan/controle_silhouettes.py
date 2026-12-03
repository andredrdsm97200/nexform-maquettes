"""La forme colle-t-elle au plan ? Silhouette de la maquette (sans socle, retroviseurs ni antenne) comparee aux quatre
vues du plan ; de profil, de face et de l'arriere seulement au-dessus du bas de caisse (dessous simplifie). Ecrit
sorties/controle/silhouette_*.png : gris = commun, orange = maquette seule, bleu = plan seul.

    python3 controle_silhouettes.py        (sortie 1 si une vue sort des tolerances)
"""
import os
import sys

import cv2
import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import coque as K                                          # noqa: E402
from inserts import MM                                     # noqa: E402

SORTIE = os.path.join(ICI, 'sorties', 'controle')
HORS = ('socle', 'retroviseur', 'antenne')
PAS = 0.002                                                # m reels par pixel : 0,1 mm imprime
Z_BAS = 0.262                                              # m reels
# vue, axes gardes (x, y, z), forme du plan, ecart maxi (mm imprimes), recouvrement mini
VUES = (('profil', (0, 2), 'silhouette_profil', 3.0, 0.99), ('dessus', (0, 1), 'silhouette_dessus', 1.5, 0.99),
        ('face', (1, 2), 'silhouette_face', 3.5, 0.97), ('arriere', (1, 2), 'silhouette_dos', 3.5, 0.975))


def comparer(T, axes, forme, nom):
    """T : triangles (n, 3, 3) en metres. Renvoie (ecart maxi en mm imprimes, recouvrement) et ecrit l'image."""
    q = T[..., list(axes)]
    anneaux = [np.array(r) for r in K.PLAN['formes'][forme]['anneaux']]
    tout = np.vstack([q.reshape(-1, 2)] + anneaux)
    mn, mx = tout.min(0) - 0.05, tout.max(0) + 0.05
    larg, haut = ((mx - mn) / PAS).astype(int) + 1

    def px(p):
        return np.round((p - mn) / PAS * 16).astype(np.int32)

    maq = np.zeros((haut, larg), np.uint8)
    for t in px(q):
        cv2.fillConvexPoly(maq, t, 255, 8, 4)
    plan = np.zeros((haut, larg), np.uint8)
    cv2.fillPoly(plan, [px(g) for g in anneaux], 255, 8, 4)
    coupe = int((Z_BAS - mn[1]) / PAS) if axes[1] == 2 else 0
    maq[:coupe] = 0
    plan[:coupe] = 0

    def bord(a):
        c, _ = cv2.findContours(a, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        return max(c, key=cv2.contourArea)[:, 0]

    def distance(b):
        trait = cv2.polylines(np.zeros_like(maq), [b], True, 255, 1)
        return cv2.distanceTransform(255 - trait, cv2.DIST_L2, 5)

    bm, bp = bord(maq), bord(plan)
    dm, dp = distance(bm), distance(bp)
    if coupe:                                              # la ligne de coupe elle-meme ne compte pas
        bm, bp = bm[bm[:, 1] > coupe + 3], bp[bp[:, 1] > coupe + 3]
    ecart = max(dm[bp[:, 1], bp[:, 0]].max(), dp[bm[:, 1], bm[:, 0]].max()) * PAS / MM
    recouvre = np.logical_and(maq, plan).sum() / np.logical_or(maq, plan).sum()
    image = np.full((haut, larg, 3), 255, np.uint8)
    image[np.logical_and(maq > 0, plan > 0)] = (210, 210, 210)
    image[np.logical_and(maq > 0, plan == 0)] = (60, 160, 255)
    image[np.logical_and(maq == 0, plan > 0)] = (255, 120, 60)
    cv2.polylines(image, [bp], False, (0, 0, 0), 2)
    image = image[::-1].copy()
    cv2.putText(image, nom, (20, 50), 0, 1.4, (0, 0, 0), 3)
    cv2.imwrite(os.path.join(SORTIE, f'silhouette_{nom}.png'), image)
    return ecart, recouvre


def controle(L):
    """L : pieces de maquette.construire(). Renvoie la liste des erreurs."""
    os.makedirs(SORTIE, exist_ok=True)
    tri = []
    for p in L:
        if p.nom.startswith(HORS):
            continue
        g = p.m.to_mesh()
        tri.append(np.asarray(g.vert_properties, float)[:, :3][np.asarray(g.tri_verts)])
    T = np.concatenate(tri)
    err = []
    for nom, axes, forme, maxi, mini in VUES:
        ecart, recouvre = comparer(T, axes, forme, nom)
        ok = ecart <= maxi and recouvre >= mini
        print(f'  {nom:8s} recouvrement {recouvre * 100:5.2f} % (mini {mini * 100:g}), '
              f'ecart maxi {ecart:4.2f} mm (maxi {maxi:g})' + ('' if ok else '   <-- HORS TOLERANCE'))
        if not ok:
            err.append(f'silhouette {nom} : ecart {ecart:.2f} mm, recouvrement {recouvre * 100:.2f} %')
    print(f'silhouettes hors tolerance : {len(err)}')
    return err


if __name__ == '__main__':
    import maquette as M
    sys.exit(1 if controle(M.construire()) else 0)
