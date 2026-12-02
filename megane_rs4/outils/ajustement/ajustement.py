"""Ajustement de la carrosserie (tables de carrosserie.py) et des 5 cameras sur les silhouettes releves sur les photos du client.

Principe : le modele (loft de sections + 4 pneus) est projete dans chaque photo avec la camera de cette photo ; l'ecart entre sa
silhouette et le contour releve (masques_ref.py) est minimise, a la fois sur les tables de forme et sur les cameras. Une silhouette ne
dit rien de ce qui se cache derriere elle (nez derriere les ailes, largeur au milieu de la caisse) : l'ajustement part donc d'un
modele de reference (donnees/forme_reference.json : cotes officielles + proportions d'une voiture) dont il ne s'ecarte que
si les photos l'exigent (ecarts-types SIG), avec des corrections lisses (courbure penalisee) et deux contraintes physiques :
les ailes sont au moins aussi larges que les roues, le dessous de caisse reste a 10 cm du sol au moins.

Vues : p1 dessus/face, p2 face, p3 arriere droit, p4 arriere, p5 arriere gauche. Camera : [rvx, rvy, rvz, tx, ty, tz, f] (OpenCV,
repere voiture -> camera) ; focale commune 1035 px (28 mm equiv., retrouvee en la laissant libre).
"""
import json, os
import numpy as np, cv2
from scipy.interpolate import PchipInterpolator
from scipy.optimize import least_squares
from scipy.ndimage import map_coordinates
from chemins import REPO, SORTIE, DONNEES
import carrosserie as C
from zbuf import Cam

VUES = ['p1', 'p2', 'p3', 'p4', 'p5']
TAILLE = {'p1': (960, 1280), 'p2': (1280, 960), 'p3': (1280, 960), 'p4': (1280, 960), 'p5': (1280, 960)}
F_COMMUN = 1035.0
KT = [0, 0.03, 0.12, 0.4, 0.8, 1.2, 1.45, 1.6, 1.8, 2.05, 2.3, 2.5, 2.8, 3.2, 3.6, 3.9, 4.05, 4.15, 4.25, 4.33, 4.372]
KNOTS = {'ZT': KT, 'WS': KT, 'WT': KT,
         'ZB': [0, 0.05, 0.15, 0.5, 1.0, 1.6, 2.4, 3.0, 3.6, 3.9, 4.05, 4.2, 4.372],
         'ZW': [0, 0.3, 0.9, 1.8, 2.8, 3.585, 4.1, 4.372],
         'WSH': [0, 0.4, 1.2, 1.8, 2.3, 2.8, 3.3, 3.8, 4.1, 4.3, 4.372]}
ORDRE = list(C.TABLES_AJUSTEES)                   # ZT, WS, WT, ZB, ZW, WSH
assert sorted(ORDRE) == sorted(KNOTS)
DS_FIT = np.unique(np.r_[np.linspace(0, 0.3, 7), np.linspace(0.3, 1.4, 12), np.linspace(1.4, 2.6, 25),
                         np.linspace(2.6, 3.9, 14), np.linspace(3.9, 4.372, 20)])
ROUES = [(+C.XA, +1, 0.8075), (+C.XA, -1, 0.8075), (-C.XA, +1, 0.798), (-C.XA, -1, 0.798)]
MIROIRS = [(0.507, +1.03, 1.06), (0.507, -1.03, 1.06)]
HMAX, LMAX = 1.440, 0.940                          # bornes : hauteur 1,435 et largeur 1,874 officielles (+ 5 mm)
H_OFF, L_OFF = 1.435, 0.937


# ---------------------------------------------------------------------------------------------------- tables
def valeurs_origine():
    """tables d'origine (v1) aux noeuds de l'ajustement."""
    return {n: np.array([float(C.TABLES_ORIGINE[n](k)) for k in KNOTS[n]]) for n in ORDRE}

def lire_tables(chemin):
    """tables d'un fichier forme.json ou forme_reference.json -> valeurs aux noeuds."""
    t = json.load(open(chemin, encoding='utf-8'))['tables']
    out = {}
    for n in ORDRE:
        if n in t:
            p = PchipInterpolator(t[n]['d'], t[n]['v'], extrapolate=True)
            out[n] = np.array([float(p(k)) for k in KNOTS[n]])
        else:
            out[n] = valeurs_origine()[n]
    return out

def lire_ajustement(nom):
    """un ajustement enregistre dans livree/ajustement/forme_<nom>.json -> (fichier, valeurs)."""
    F = json.load(open(os.path.join(SORTIE, f'forme_{nom}.json')))
    return F, {n: np.array(F['vals'][n]) for n in ORDRE}

def lire_cameras(chemin=None):
    return {k: np.array(v, float) for k, v in json.load(open(chemin or os.path.join(DONNEES, 'cameras.json'))).items()}

def poser(vals):
    for n in ORDRE:
        setattr(C, n, PchipInterpolator(KNOTS[n], vals[n], extrapolate=True))

def vals_courantes():
    return {n: np.array([float(getattr(C, n)(k)) for k in KNOTS[n]]) for n in ORDRE}


# ---------------------------------------------------------------------------------------------------- silhouette du modele
def loft(ds=DS_FIT):
    P = []
    for d in ds:
        yz = C.section(d)
        P.append(np.column_stack([np.full(len(yz), C.X(d)), yz[:, 0], yz[:, 1]]))
    return np.array(P)

def roue_pts(xc, sy, voie, n=28):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    out = []
    for dy in (-0.1225, 0.1225):
        out.append(np.column_stack([xc + 0.327 * np.cos(a), np.full(n, sy * (voie + dy)), 0.327 + 0.327 * np.sin(a)]))
    return np.vstack(out)
ROUES_P = [roue_pts(*r) for r in ROUES]

def hull_fill(m, uv, sh=3):
    h = cv2.convexHull(uv.astype(np.float32))
    cv2.fillConvexPoly(m, np.rint(h * (1 << sh)).astype(np.int32), 255, cv2.LINE_8, sh)

def rendre(P, cam, S, wh):
    """silhouette du modele (union des enveloppes convexes de deux sections voisines + 4 pneus), image echelle S."""
    w, h = wh
    S_, N, _ = P.shape
    uv, z = cam.project(P.reshape(-1, 3))
    uv = (uv * S).reshape(S_, N, 2)
    m = np.zeros((h, w), np.uint8)
    for s in range(S_ - 1):
        hull_fill(m, np.vstack([uv[s], uv[s + 1]]))
    for W in ROUES_P:
        u2, _ = cam.project(W)
        hull_fill(m, u2 * S)
    return m

def sdf(m):
    dout = cv2.distanceTransform(255 - m, cv2.DIST_L2, 3)
    din = cv2.distanceTransform(m, cv2.DIST_L2, 3)
    return (dout - din).astype(np.float32)

def echant(F, pts):
    return map_coordinates(F, [pts[:, 1], pts[:, 0]], order=1, mode='nearest')

def reechantillonner(c, n):
    c = c.reshape(-1, 2).astype(np.float64)
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([c, c[:1]]), axis=0), axis=1))]
    t = np.linspace(0, seg[-1], n, endpoint=False)
    cc = np.vstack([c, c[:1]])
    return np.column_stack([np.interp(t, seg, cc[:, 0]), np.interp(t, seg, cc[:, 1])])


class Donnees:
    """masques (echelle S), champs de distance et points du contour de chaque photo."""
    def __init__(self, S=0.5, T=40.0, n_pts=260, cams=None):
        self.S, self.T = S, T
        self.cam0 = cams or lire_cameras()
        self.v = {}
        for k in VUES:
            w, h = TAILLE[k]
            m = cv2.imread(os.path.join(SORTIE, 'masques', f'{k}.png'), 0)
            if m is None:
                raise SystemExit('masques manquants : lancer outils/ajustement/masques_ref.py')
            m = cv2.resize(m, (int(w * S), int(h * S)), interpolation=cv2.INTER_AREA)
            m = ((m > 127) * 255).astype(np.uint8)
            cont = max(cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=len)
            Q = reechantillonner(cont, n_pts)
            self.v[k] = dict(w=int(w * S), h=int(h * S), mask=m, sdf=sdf(m), Q=Q, pw=np.ones(len(Q)), W=np.ones(m.shape, np.float32))
        self.ignorer()

    def ignorer(self):
        """poids nul autour des retroviseurs et de l'antenne (pas dans la coque)."""
        for k in VUES:
            v = self.v[k]; cam = Cam.from_x(self.cam0[k], *TAILLE[k])
            W = np.ones((v['h'], v['w']), np.float32)
            for (x, y, z), r in [(MIROIRS[0], 0.20), (MIROIRS[1], 0.20), ((-1.70, 0, 1.43), 0.09)]:
                uv, zz = cam.project(np.array([[x, y, z]]))
                rr = cam.f * r / zz[0] * self.S
                cv2.circle(W, (int(uv[0, 0] * self.S), int(uv[0, 1] * self.S)), int(rr), 0.0, -1)
            v['W'] = W
            v['pw'] = map_coordinates(W, [v['Q'][:, 1], v['Q'][:, 0]], order=1, mode='nearest')

def residus_vue(dn, k, P, camx, n_mod=260):
    """ecarts (px a l'echelle S) : photo -> modele puis modele -> photo, limites a +-T."""
    v = dn.v[k]
    cam = Cam.from_x(camx, *TAILLE[k])
    m = rendre(P, cam, dn.S, (v['w'], v['h']))
    Sm = sdf(m)
    T = dn.T
    r1 = np.clip(echant(Sm, v['Q']), -T, T) * v['pw']
    conts = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
    if len(conts) == 0:
        return np.r_[r1, np.full(n_mod, T)], m
    c = max(conts, key=len)
    M = reechantillonner(c, n_mod)
    wm = map_coordinates(v['W'], [M[:, 1], M[:, 0]], order=1, mode='nearest')
    r2 = np.clip(echant(v['sdf'], M), -T, T) * wm
    return np.r_[r1, r2], m


# ---------------------------------------------------------------------------------------------------- a priori
def _arr(n, f):
    return np.array([f(d) for d in KNOTS[n]], float)

def sig_zt(d):
    if d <= 0.45: return 0.05
    if d <= 1.0: return 0.06
    if d <= 1.65: return 0.05
    if d <= 3.95: return 0.035
    return 0.08
def sig_ws(d): return 0.04 if (d < 0.2 or d > 4.0) else 0.022
def sig_wt(d):
    if d <= 0.45: return 0.04
    if d <= 1.9: return 0.05
    if d <= 4.0: return 0.04
    return 0.05
# ecart-type admis sur chaque noeud (m) : ce que les photos peuvent changer au modele de reference
SIG = {'ZT': _arr('ZT', sig_zt), 'WS': _arr('WS', sig_ws), 'WT': _arr('WT', sig_wt),
       'ZB': np.full(len(KNOTS['ZB']), 0.03), 'ZW': np.full(len(KNOTS['ZW']), 0.04), 'WSH': np.full(len(KNOTS['WSH']), 0.04)}
LISS = {'ZT': 1.0, 'WS': 2.0, 'WT': 2.0, 'ZB': 2.0, 'ZW': 2.0, 'WSH': 1.5}
ECH_LISS = {'ZT': 0.02, 'WS': 0.012, 'WT': 0.015, 'ZB': 0.015, 'ZW': 0.02, 'WSH': 0.02}   # courbure (m^-1 x 0,25) jugee « 1 »
ARCHES = (0.8, 1.2, 3.6, 3.9)                      # noeuds de WS sous lesquels passe une roue
WS_MIN_ARCHE = 0.926                               # face externe des pneus a 0,93
ZB_MIN = 0.10

def courbure(d, v):
    d = np.asarray(d, float); v = np.asarray(v, float)
    s = np.diff(v) / np.diff(d)
    return 2 * np.diff(s) / (d[2:] - d[:-2])

def regul(vals, ref):
    r = []
    for n in ORDRE:
        dv = vals[n] - ref[n]
        r.append(dv / SIG[n])
        if len(dv) > 2:
            r.append(courbure(KNOTS[n], dv) * 0.25 / ECH_LISS[n] * LISS[n])          # corrections lisses
    r.append(np.array([(vals['WS'].max() - L_OFF) / 0.004 * 3.0, (vals['ZT'].max() - H_OFF) / 0.004 * 3.0]))   # cotes officielles
    return np.concatenate(r)


# ---------------------------------------------------------------------------------------------------- optimisation
PAS = {'forme': 0.01, 'rot': 0.002, 'trans': 0.02, 'f': 8.0}   # valeur d'une unite de variable

class Probleme:
    def __init__(self, dn, ref, cams0, libres_formes=ORDRE, libres_cams=VUES, cam_prior=True, f_libre=False):
        self.dn, self.ref = dn, ref
        self.cams0 = {k: np.array(v, float) for k, v in cams0.items()}
        self.lf = list(libres_formes); self.lc = list(libres_cams)
        self.cam_prior = cam_prior
        self.nf = sum(len(KNOTS[n]) for n in self.lf)
        self.f_libre = f_libre
        self.n = self.nf + 6 * len(self.lc) + (1 if f_libre else 0)

    def u_depuis(self, vals, cams=None):
        """variables correspondant a des tables (et des cameras) donnees."""
        u = np.concatenate([(vals[n] - self.ref[n]) / PAS['forme'] for n in self.lf])
        for k in self.lc:
            d = np.zeros(6) if cams is None else (np.array(cams[k])[:6] - self.cams0[k][:6]) / np.array([PAS['rot']] * 3 + [PAS['trans']] * 3)
            u = np.r_[u, d]
        return np.r_[u, 0.0] if self.f_libre else u

    def decode(self, u):
        vals = {n: self.ref[n].copy() for n in ORDRE}
        i = 0
        for n in self.lf:
            m = len(KNOTS[n]); vals[n] = self.ref[n] + u[i:i + m] * PAS['forme']; i += m
        cams = {k: v.copy() for k, v in self.cams0.items()}
        f_val = self.cams0[VUES[0]][6] + (u[-1] * PAS['f'] if self.f_libre else 0.0)
        for k in VUES:
            cams[k][6] = f_val
        for k in self.lc:
            d = u[i:i + 6] * np.array([PAS['rot']] * 3 + [PAS['trans']] * 3); i += 6
            cams[k][:6] = cams[k][:6] + d
        return vals, cams

    def fun(self, u, detail=False):
        vals, cams = self.decode(u)
        poser(vals)
        P = loft()
        rs, det = [], {}
        for k in VUES:
            r, _ = residus_vue(self.dn, k, P, cams[k])
            rs.append(r); det[k] = r
        rs.append(regul(vals, self.ref))
        if self.cam_prior and self.lc:
            rs.append(u[self.nf:self.nf + 6 * len(self.lc)] * 0.6)          # ancrage faible sur les cameras de depart
        out = np.concatenate(rs)
        return (out, det) if detail else out

    def jac(self, u, f0=None):
        f0 = self.fun(u) if f0 is None else f0
        J = np.empty((len(f0), len(u)))
        h = 0.6
        for i in range(len(u)):
            du = np.zeros_like(u); du[i] = h
            J[:, i] = (self.fun(u + du) - f0) / h
        return J

    def bornes(self):
        lo, hi = [], []
        b = {'ZT': (0.3, HMAX), 'WS': (0.35, LMAX), 'WT': (0.25, 0.9), 'ZB': (ZB_MIN, 0.45), 'ZW': (0.3, 0.9), 'WSH': (0.3, 0.94)}
        for n in self.lf:
            l = (b[n][0] - self.ref[n]) / PAS['forme']
            if n == 'WS':
                for j, d in enumerate(KNOTS[n]):
                    if d in ARCHES:
                        l[j] = max(l[j], (WS_MIN_ARCHE - self.ref[n][j]) / PAS['forme'])
            lo += list(l); hi += list((b[n][1] - self.ref[n]) / PAS['forme'])
        for k in self.lc:
            lo += [-30] * 3 + [-40] * 3; hi += [30] * 3 + [40] * 3
        if self.f_libre:
            lo += [-12]; hi += [30]
        return np.array(lo), np.array(hi)

    def resoudre(self, u0=None, **kw):
        u0 = np.zeros(self.n) if u0 is None else u0
        lo, hi = self.bornes()
        return least_squares(self.fun, np.clip(u0, lo, hi), jac=self.jac, bounds=(lo, hi), loss='soft_l1', f_scale=3.0, x_scale=3.0,
                             method='trf', **kw)


def bilan(pb, u):
    """ecart quadratique moyen (px a l'echelle S) par vue : (photo -> modele, modele -> photo)."""
    f, det = pb.fun(u, detail=True)
    out = {}
    for k in VUES:
        r = det[k]; n = len(r) // 2
        out[k] = (float(np.sqrt((r[:n] ** 2).mean())), float(np.sqrt((r[n:] ** 2).mean())))
    return out

def cm_par_px(cams, S=0.5):
    """centimetres reels par pixel (echelle S) au niveau de la voiture, pour chaque vue."""
    return {k: 100.0 * np.linalg.norm(np.array(cams[k])[3:6]) / np.array(cams[k])[6] / S for k in cams}
