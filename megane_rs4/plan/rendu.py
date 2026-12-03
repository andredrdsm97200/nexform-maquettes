"""Rendu de controle (sans carte graphique) : ombrage lisse, aretes franches, anticrenelage.

    from rendu import vues ; vues(pieces, 'sortie.png')
pieces : {nom: (V en metres, F, (r, v, b))}. Repere voiture de coque.py (x avant, y gauche, z haut).
"""
import os
import sys

import cv2
import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(ICI), 'outils'))
from zbuf import Cam, Scene                                 # noqa: E402

VUES = {                                                    # nom : (position, cible, ouverture px a 1000 de large)
    '3/4 avant': ((6.4, 4.7, 2.5), (0.05, 0, 0.62), 1800),
    '3/4 arriere': ((-6.4, -4.7, 2.6), (-0.05, 0, 0.62), 1800),
    'profil gauche': ((0.0, 60.0, 0.72), (0.0, 0, 0.72), 12500),
    'dessus': ((0.0, 0.0, 60.0), (0.0, 0, 0.0), 12500, (0, 1, 0)),
    'face': ((60.0, 0.0, 0.75), (0, 0, 0.75), 24000),
    'arriere': ((-60.0, 0.0, 0.75), (0, 0, 0.75), 24000),
}


def regard(C, T, up=(0, 0, 1)):
    C = np.asarray(C, float); T = np.asarray(T, float)
    z = (T - C) / np.linalg.norm(T - C)
    x = np.cross(z, np.asarray(up, float)); x /= np.linalg.norm(x)
    y = np.cross(z, x)
    R = np.vstack([x, y, z])
    return np.r_[cv2.Rodrigues(R)[0].ravel(), -R @ C]


def normales_lisses(sc, angle=42):
    V, F = sc.V, sc.F
    _, inv = np.unique(np.round(V / 1e-5).astype(np.int64), axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    aire = np.linalg.norm(n, axis=1)
    nf = n / np.maximum(aire[:, None], 1e-15)
    vid = inv[F].reshape(-1)
    tid = np.repeat(np.arange(len(F)), 3)
    ordre = np.argsort(vid, kind='stable')
    vs, ts = vid[ordre], tid[ordre]
    debut = np.searchsorted(vs, np.arange(vs.max() + 2))
    seuil = np.cos(np.radians(angle))
    ns = np.zeros_like(nf)
    for k in range(3):
        v = inv[F[:, k]]
        cnt = debut[v + 1] - debut[v]
        rf = np.repeat(np.arange(len(F)), cnt)
        off = np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt)
        g = ts[np.repeat(debut[v], cnt) + off]
        ok = (nf[g] * nf[rf]).sum(1) > seuil
        np.add.at(ns, rf, (aire[g] * ok)[:, None] * nf[g])
    ns /= np.maximum(np.linalg.norm(ns, axis=1, keepdims=True), 1e-15)
    return ns


def image(pieces, centre, cible, f, w=1000, h=640, ss=2, fond=(236, 236, 234), up=(0, 0, 1)):
    noms = list(pieces)
    sc = Scene({n: (pieces[n][0], pieces[n][1]) for n in noms})
    cam = Cam.from_x(np.r_[regard(centre, cible, up), f * ss * w / 1000], w * ss, h * ss)
    depth, tid = sc.depth(cam)
    ns = normales_lisses(sc)
    m = tid >= 0
    n = ns[tid[m]]
    avant = -cam.R.T @ np.array([0.0, 0.0, 1.0])           # vers l'appareil
    droite = cam.R.T @ np.array([1.0, 0.0, 0.0])
    haut = np.array([0.0, 0.0, 1.0])
    L1 = avant * 0.55 + haut * 0.75 + droite * -0.40; L1 /= np.linalg.norm(L1)
    L2 = avant * 0.35 + haut * 0.10 + droite * 0.85; L2 /= np.linalg.norm(L2)
    diff = 0.30 + 0.52 * np.clip(n @ L1, 0, 1) + 0.20 * np.clip(n @ L2, 0, 1) + 0.10 * np.clip(n[:, 2], -1, 1)
    hv = L1 + avant; hv /= np.linalg.norm(hv)
    spec = np.clip(n @ hv, 0, 1) ** 60
    col = np.array([pieces[nm][2] for nm in noms], float)[sc.mid[tid[m]]]
    brillance = np.where(col.sum(1) < 160, 0.22, 0.30)[:, None]
    img = np.empty((h * ss, w * ss, 3), np.float32); img[:] = fond
    img[m] = np.clip(col * diff[:, None] + 255 * brillance * spec[:, None], 0, 255)
    # trait fin sur les discontinuites de profondeur (lisibilite des pieces)
    d = np.where(np.isfinite(depth), depth, 1e6).astype(np.float32)
    lap = np.abs(cv2.Laplacian(d, cv2.CV_32F, ksize=3))
    bord = (lap > 0.06) & m
    img[bord] *= 0.55
    img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
    return img.astype(np.uint8)[..., ::-1]                  # BGR


def vues(pieces, sortie, noms=None, w=1000, h=600, colonnes=2, titres=True):
    noms = noms or list(VUES)[:4]
    imgs = []
    for k in noms:
        c, t, f, *up = VUES[k]
        im = np.ascontiguousarray(image(pieces, c, t, f, w, h, up=up[0] if up else (0, 0, 1)))
        if titres:
            cv2.putText(im, k, (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (40, 40, 40), 2, cv2.LINE_AA)
        imgs.append(im)
    while len(imgs) % colonnes:
        imgs.append(np.full_like(imgs[0], 236))
    rangs = [np.hstack(imgs[i:i + colonnes]) for i in range(0, len(imgs), colonnes)]
    cv2.imwrite(sortie, np.vstack(rangs))
    return sortie
