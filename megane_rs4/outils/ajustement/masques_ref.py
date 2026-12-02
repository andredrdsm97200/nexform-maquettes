"""Masque de la voiture sur chaque photo : contour suivi sur les bords de l'image (chemin le moins cher) entre les ancres relevees
a la main (ancres.py). Ecrit livree/ajustement/masques/pK.png (+ le chemin et une surimpression a regarder)."""
import os, sys
import cv2, numpy as np
from skimage.graph import route_through_array
from chemins import PHOTOS, SORTIE, FICH
from ancres import ANCRES


def cout(im):
    g = cv2.GaussianBlur(im, (0, 0), 1.3).astype(np.float32)
    gx = np.stack([cv2.Sobel(g[..., c], cv2.CV_32F, 1, 0) for c in range(3)], -1)
    gy = np.stack([cv2.Sobel(g[..., c], cv2.CV_32F, 0, 1) for c in range(3)], -1)
    m = np.sqrt((gx ** 2 + gy ** 2).sum(-1))
    m /= np.percentile(m, 99)
    return np.exp(-4.0 * np.clip(m, 0, 1.5)) + 0.01


def tracer(im, anc, marge=22, lam=0.6):
    C = cout(im)
    h, w = C.shape
    chemin = []
    n = len(anc)
    for i in range(n):
        a = np.array(anc[i], float); b = np.array(anc[(i + 1) % n], float)
        x0 = int(max(min(a[0], b[0]) - marge, 0)); x1 = int(min(max(a[0], b[0]) + marge, w - 1))
        y0 = int(max(min(a[1], b[1]) - marge, 0)); y1 = int(min(max(a[1], b[1]) + marge, h - 1))
        sub = C[y0:y1 + 1, x0:x1 + 1].copy()
        yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1]
        ab = b - a; L2 = max(ab @ ab, 1e-9)
        t = np.clip(((xx - a[0]) * ab[0] + (yy - a[1]) * ab[1]) / L2, 0, 1)
        d = np.hypot(xx - (a[0] + t * ab[0]), yy - (a[1] + t * ab[1]))
        sub = sub + lam * (d / marge) ** 2          # rappel vers le segment entre deux ancres
        p, _ = route_through_array(sub, (int(round(a[1])) - y0, int(round(a[0])) - x0),
                                   (int(round(b[1])) - y0, int(round(b[0])) - x0), fully_connected=True, geometric=True)
        chemin += [(x0 + c, y0 + r) for r, c in p[:-1]]
    return np.array(chemin, np.int32)


def masque(chemin, shape):
    m = np.zeros(shape[:2], np.uint8)
    cv2.fillPoly(m, [chemin.reshape(-1, 1, 2)], 255)
    return m


def fabriquer(cles=None, force=False):
    """Ecrit les masques manquants (ou tous si force) ; renvoie le dossier."""
    dossier = os.path.join(SORTIE, 'masques')
    for k in (cles or list(FICH)):
        fm = os.path.join(dossier, f'{k}.png')
        if os.path.exists(fm) and not force:
            continue
        im = cv2.imread(os.path.join(PHOTOS, FICH[k]))
        if im is None:
            raise SystemExit(f'photo manquante : {os.path.join(PHOTOS, FICH[k])}')
        ch = tracer(im, ANCRES[k])
        m = masque(ch, im.shape)
        cv2.imwrite(fm, m)
        np.save(os.path.join(dossier, f'{k}_chemin.npy'), ch)
        ov = im.copy()
        cv2.polylines(ov, [ch.reshape(-1, 1, 2)], True, (255, 255, 0), 1, cv2.LINE_AA)
        for a in ANCRES[k]:
            cv2.circle(ov, tuple(map(int, a)), 3, (0, 0, 255), -1)
        cv2.imwrite(os.path.join(dossier, f'{k}_ov.png'), ov)
        print(k, 'masque : aire', int((m > 0).sum()), 'chemin', len(ch))
    return dossier


if __name__ == '__main__':
    fabriquer(sys.argv[1:] or None, force=True)
