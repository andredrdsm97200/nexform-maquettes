"""Calage des cameras des photos de face / arriere / dessus a partir de reperes (3D modele -> pixel).
Les profils (p5, p3) sont repris tels quels de donnees/cameras.json ; p4, p2 et p1 sont recalcules.
Usage : python3 outils/calage_pnp.py [sortie.json]   (par defaut livree/cameras_calage.json ; a recopier dans donnees/ si le calage convient)"""
import os, sys, json, numpy as np, cv2
from scipy.optimize import least_squares
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, 'outils'))
from zbuf import Cam
from rayons import sur_plan

def K(f, w, h): return np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1.0]])

def proj(P, rv, tv, f, w, h):
    q, _ = cv2.projectPoints(np.asarray(P, float).reshape(-1, 1, 3), rv, tv, K(f, w, h), None)
    return q.reshape(-1, 2)

def regard(C, T, up=(0, 0, 1)):
    C = np.asarray(C, float); T = np.asarray(T, float)
    z = (T - C); z /= np.linalg.norm(z)
    x = np.cross(z, np.asarray(up, float)); x /= np.linalg.norm(x)
    y = np.cross(z, x)
    R = np.vstack([x, y, z])
    rv = cv2.Rodrigues(R)[0].ravel()
    return np.r_[rv, -R @ C]

def calage(P, Q, wts, f, w, h, x0=None):
    P = np.asarray(P, float); Q = np.asarray(Q, float); wts = np.asarray(wts, float)
    if x0 is None:
        ok, rv, tv = cv2.solvePnP(P, Q, K(f, w, h), None, flags=cv2.SOLVEPNP_EPNP)
        x0 = np.r_[rv.ravel(), tv.ravel()]
    def res(x): return ((proj(P, x[:3], x[3:6], f, w, h) - Q) * wts[:, None]).ravel()
    s = least_squares(res, x0, method='lm')
    e = np.linalg.norm(proj(P, s.x[:3], s.x[3:6], f, w, h) - Q, axis=1)
    return np.r_[s.x, f], e

if __name__ == '__main__':
    F = 960
    cams = json.load(open(os.path.join(RACINE, 'donnees', 'cameras.json')))
    out = {'p5': cams['p5'], 'p3': cams['p3']}
    # ---------------- p4 : arriere
    L4 = [  # (nom, 3D, pixel, poids)
        ('feu AR gauche ext', (-2.06, +0.88, 0.93), (355.6, 421.7), 1.0),
        ('feu AR droit ext', (-2.06, -0.88, 0.93), (955.6, 419.0), 1.0),
        ('becquet gauche', (-1.70, +0.66, 1.43), (469, 247), 0.7),
        ('becquet droit', (-1.70, -0.66, 1.43), (833, 252), 0.7),
        ('echappement', (-2.15, 0.0, 0.30), (669, 644), 0.7),
        ('losange AR', (-2.08, 0.0, 0.93), (664, 421.7), 0.7)]
    P = [l[1] for l in L4]; Q = [l[2] for l in L4]; W = [l[3] for l in L4]
    x4, e4 = calage(P, Q, W, F, 1280, 960)
    print('p4 rms %.1f' % np.sqrt((e4 ** 2).mean()), 'erreurs', e4.round(0), 'camera', Cam.from_x(x4).centre.round(2))
    out['p4'] = list(map(float, x4))
    cam4 = Cam.from_x(x4)
    ant_tip = sur_plan(cam4, (643, 203), 1, 0.0); ant_base = sur_plan(cam4, (644, 227), 1, 0.0)
    print('antenne pointe', ant_tip.round(3), 'pied', ant_base.round(3))
    # ---------------- p2 : face
    L2 = [
        ('retro droit (image gauche)', (0.507, -1.03, 1.06), (310.6, 330.3), 1.0),
        ('retro gauche (image droite)', (0.507, +1.03, 1.06), (896.7, 330.3), 1.0),
        ('anti-brouillard D', (2.20, -0.71, 0.30), (315, 654), 1.0),
        ('anti-brouillard G', (2.20, +0.71, 0.30), (906, 651.5), 1.0),
        ('emblème AV', (2.235, 0.0, 0.585), (621, 563.6), 1.0)]
    P = [l[1] for l in L2]; Q = [l[2] for l in L2]; W = [l[3] for l in L2]
    x2, e2 = calage(P, Q, W, F, 1280, 960, x0=regard((4.0, 0.0, 1.2), (0.8, 0, 0.8)))
    print('p2 rms %.1f' % np.sqrt((e2 ** 2).mean()), 'erreurs', e2.round(0), 'camera', Cam.from_x(x2).centre.round(2))
    out['p2'] = list(map(float, x2))
    # ---------------- p1 : dessus (portrait 960 x 1280)
    L1 = [
        ('retro droit (image gauche)', (0.507, -1.03, 1.06), (183.8, 376.2), 1.0),
        ('retro gauche (image droite)', (0.507, +1.03, 1.06), (782.0, 434.0), 1.0),
        ('anti-brouillard D', (2.20, -0.71, 0.30), (213, 838), 1.0),
        ('anti-brouillard G', (2.20, +0.71, 0.30), (747.7, 880), 1.0),
        ('emblème AV', (2.235, 0.0, 0.585), (501.5, 814.6), 1.0),
        ('antenne', tuple(ant_tip), (482, 157), 1.0)]
    P = [l[1] for l in L1]; Q = [l[2] for l in L1]; W = [l[3] for l in L1]
    x1, e1 = calage(P, Q, W, F, 960, 1280, x0=regard((3.9, 0.0, 3.0), (0.8, 0, 0.9)))
    print('p1 rms %.1f' % np.sqrt((e1 ** 2).mean()), 'erreurs', e1.round(0), 'camera', Cam.from_x(x1, 960, 1280).centre.round(2))
    out['p1'] = list(map(float, x1))
    sortie = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RACINE, 'livree', 'cameras_calage.json')
    os.makedirs(os.path.dirname(os.path.abspath(sortie)), exist_ok=True)
    json.dump(out, open(sortie, 'w'))
    print('ecrit', sortie)
