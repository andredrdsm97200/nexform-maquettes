"""Rendu gris de la carrosserie (sans covering) en 4 ou 6 vues : python3 outils/ajustement/rendu3d.py [NOM] [6] -> livree/ajustement/rendu_NOM.png
Sans NOM : la forme de donnees/. Ombrage lisse, aretes franches."""
import os, sys
import numpy as np, cv2
import ajustement as A
import carrosserie as C
import parties as PA
from chemins import SORTIE
from zbuf import Cam, Scene
from calage_pnp import regard

def scene(avec_roues=True):
    tm = C.coque_avec_arches()
    parts = {'coque': (np.asarray(tm.vertices), np.asarray(tm.faces))}
    if avec_roues:
        for n, (V, Fc) in PA.roues().items():
            if n.startswith('pneu'):
                parts[n] = (V, Fc)
    return Scene(parts)

def normales_lisses(sc):
    """normale de chaque triangle = moyenne des normales des triangles voisins (par sommet) a moins de 35 degres : pas de facettes,
    les aretes franches (passages de roue) restent franches."""
    if hasattr(sc, 'N_s'):
        return sc.N_s
    V, F = sc.V, sc.F
    key = np.round(V / 1e-6).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    A_, B_, C_ = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    n = np.cross(B_ - A_, C_ - A_)
    nf = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    aire = np.linalg.norm(n, axis=1)
    vert_ids = inv[F].reshape(-1)
    tri_ids = np.repeat(np.arange(len(F)), 3)
    ordre = np.argsort(vert_ids, kind='stable')
    vs, ts = vert_ids[ordre], tri_ids[ordre]
    debut = np.searchsorted(vs, np.arange(vs.max() + 2))
    seuil = np.cos(np.radians(35))
    ns = np.zeros_like(nf)
    for k in range(3):
        v = inv[F[:, k]]
        cnt = debut[v + 1] - debut[v]
        rep_f = np.repeat(np.arange(len(F)), cnt)
        offs = np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt)
        g = ts[np.repeat(debut[v], cnt) + offs]
        ok = (nf[g] * nf[rep_f]).sum(axis=1) > seuil
        np.add.at(ns, rep_f, (aire[g] * ok)[:, None] * nf[g])
    ns /= np.maximum(np.linalg.norm(ns, axis=1, keepdims=True), 1e-12)
    sc.N_s = ns
    return ns

def ombrer(sc, cam, tid, base=(190, 190, 190)):
    h, w = tid.shape
    img = np.zeros((h, w, 3), np.float32)
    m = tid >= 0
    n = normales_lisses(sc)[tid[m]]
    L1 = np.array([0.5, 0.6, 0.65]); L1 /= np.linalg.norm(L1)
    L2 = np.array([-0.4, -0.7, 0.35]); L2 /= np.linalg.norm(L2)
    Lc = -cam.R.T @ np.array([0.0, 0.0, 1.0]) * 0.6 + np.array([0, 0, 0.5]); Lc /= np.linalg.norm(Lc)
    s = 0.22 + 0.45 * np.clip(n @ L1, 0, 1) + 0.25 * np.clip(n @ L2, 0, 1) + 0.25 * np.clip(n @ Lc, 0, 1)
    cols = np.array([(55, 55, 55) if nm.startswith('pneu') else base for nm in sc.names], float)[sc.mid[tid[m]]]
    img[m] = np.clip(cols * s[:, None], 0, 255)
    img[~m] = (238, 238, 238)
    return img.astype(np.uint8)

def vue(sc, centre, cible, f=1500, w=1000, h=640):
    cam = Cam.from_x(np.r_[regard(centre, cible), f], w, h)
    depth, tid = sc.depth(cam)
    return ombrer(sc, cam, tid), cam

VUES = {
    '3/4 avant': ((6.2, 4.6, 2.4), (0, 0, 0.75), 1500),
    'profil': ((0.0, 10.0, 1.0), (0, 0, 0.75), 1900),
    '3/4 arriere': ((-6.2, -4.6, 2.4), (0, 0, 0.75), 1500),
    'face': ((9.0, 0.0, 1.0), (0, 0, 0.75), 1900),
    'dessus': ((0.001, 0.0, 12.0), (0, 0, 0.0), 1500),
    'arriere': ((-9.0, 0.0, 1.0), (0, 0, 0.75), 1900),
}

if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != '6']
    nom = args[0] if args else None
    if nom:
        A.poser(A.lire_ajustement(nom)[1])
    sc = scene()
    noms = list(VUES)[:6 if '6' in sys.argv[1:] else 4]
    imgs = []
    for k in noms:
        c, t, f = VUES[k]
        im, _ = vue(sc, c, t, f)
        cv2.putText(im, k, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 200), 2)
        imgs.append(im)
    rows = [np.hstack(imgs[i:i + 2]) for i in range(0, len(imgs), 2)]
    sortie = os.path.join(SORTIE, f'rendu_{nom or "actuel"}.png')
    cv2.imwrite(sortie, np.vstack(rows))
    print(sortie)
