"""Carrosserie de la Megane RS d'apres le plan : loft de sections dont les lignes (ceinture, haut de vitre, rive de
toit, epaule, largeurs) sont relevees sur le plan, puis passages de roue, ailes elargies et becquet.

Cotes en metres reels, repere de ../carrosserie.py : x vers l'avant, y vers la gauche, z vers le haut, sol z = 0,
origine au milieu de l'empattement. d = distance au nez. Le dessous est PLAT a z = 0,25 : la caisse s'imprime posee
dessus, sans support (les bas de caisse et le plancher noir sont des pieces a part).
"""
import json
import os
import sys

import numpy as np
import trimesh
from manifold3d import Manifold, Mesh
from scipy.interpolate import PchipInterpolator
from shapely.geometry import LineString, Polygon

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.dirname(ICI))                      # apres ce dossier : vision3d.py existe aux deux endroits
import carrosserie as C0                                   # noqa: E402  (raccords arrondis, cylindre)

PLAN = json.load(open(os.path.join(ICI, 'donnees', 'plan.json'), encoding='utf-8'))
EMPATTEMENT, XA, X_NEZ = C0.EMPATTEMENT, C0.XA, C0.X_NEZ
R_ROUE = 0.327
R_ARCHE = 0.375                                            # rayon de la decoupe de passage de roue
Y_FOND_ARCHE = 0.60
Z_DESSOUS = 0.25                                           # dessous plat de la caisse
L_CAISSE = 4.367
D_MIN, D_MAX = -0.04, 4.40                                 # etendue du loft avant taille par enveloppe()


def X(d): return X_NEZ - np.asarray(d, float)
def D(x): return X_NEZ - np.asarray(x, float)


def T(*pts):
    a = np.array(pts, float)
    return PchipInterpolator(a[:, 0], a[:, 1], extrapolate=True)


def poly_plan(nom):
    """anneaux d'une forme du plan -> liste de shapely Polygon (repere de la vue)."""
    return [Polygon(r).buffer(0) for r in PLAN['formes'][nom]['anneaux']]


_SIL = poly_plan('silhouette_profil')[0]


def _dessus_silhouette(d):
    I = _SIL.intersection(LineString([(X(d), -1), (X(d), 3)]))
    return I.bounds[3] if not I.is_empty else np.nan


# ---- lignes de la caisse, en fonction de d -----------------------------------------------------------------------
def _table_dessus():
    ds = np.r_[0.02, 0.03, 0.045, 0.06, 0.08, np.arange(0.1, 3.70, 0.02), np.arange(3.93, 4.28, 0.012), 4.285]
    zs = np.array([_dessus_silhouette(d) for d in ds])
    # sous le becquet : le dessus de la caisse suit la lunette (le becquet est rapporte ensuite)
    ds = np.r_[ds, 3.70, 3.74, 3.79, 3.825, 3.858, 3.89]
    zs = np.r_[zs, _dessus_silhouette(3.70) - 0.004, 1.343, 1.307, 1.281, 1.252, 1.232]
    o = np.argsort(ds)
    ok = ~np.isnan(zs[o])
    return PchipInterpolator(ds[o][ok], zs[o][ok], extrapolate=True)


D0, D1 = 0.02, 4.285                                       # au-dela, la section reste la meme : le nez et la poupe
_ZT = _table_dessus()                                      # sont tailles par enveloppe()


def ZT(d): return _ZT(np.clip(d, D0, D1))                 # dessus, sur l'axe


W = T((0, .80), (.05, .82), (.1, .84), (.2, .868), (.3, .886), (.4, .897), (.5, .906), (.62, .914), (.80, .917),
      (1.0, .918), (1.2, .915), (1.4, .906), (1.5, .908), (1.8, .913), (2.2, .916), (2.6, .912), (3.0, .904),
      (3.2, .909), (3.4, .915), (3.585, .917), (3.8, .916), (3.9, .913), (4.0, .903), (4.1, .884), (4.2, .858),
      (4.285, .835), (4.4, .82))                           # demi-largeur maxi (hors elargisseurs d'ailes)
ZW = T((0, .53), (.1, .56), (.3, .62), (.62, .65), (1.3, .66), (2.0, .66), (3.0, .68), (3.585, .70), (4.0, .69),
       (4.2, .66), (4.4, .64))                             # hauteur de la largeur maxi
YS = T((0, .76), (.1, .78), (.2, .81), (.3, .835), (.45, .862), (.62, .884), (.9, .886), (1.31, .872),
       (1.7, .868), (2.0, .872), (2.5, .870), (3.0, .857), (3.3, .852), (3.585, .852), (3.8, .846), (4.0, .825),
       (4.1, .795), (4.2, .755), (4.285, .72), (4.4, .70))              # epaule : demi-largeur
ZS = T((0, .585), (.02, .600), (.06, .655), (.1, .668), (.3, .765), (.62, .840), (.9, .866), (1.1, .872), (1.31, .862),
       (1.7, .855), (2.0, .865), (2.5, .887), (3.0, .902), (3.3, .920), (3.585, .932), (3.8, .936), (4.0, .915),
       (4.1, .880), (4.2, .835), (4.285, .795), (4.4, .785))            # epaule : hauteur
YA = T((0, .64), (.06, .65), (.1, .668), (.2, .705), (.3, .748), (.45, .79), (.62, .815), (.9, .830),
       (1.1, .828), (1.31, .813), (1.7, .802), (2.0, .800), (2.5, .793), (3.0, .772), (3.3, .743), (3.5, .716),
       (3.7, .706), (3.9, .700), (4.0, .690), (4.1, .668), (4.2, .635), (4.285, .600), (4.4, .59))
                                                           # ceinture (bas des vitres) / crete d'aile : demi-largeur
ZA = T((0, .620), (.02, .635), (.06, .706), (.1, .722), (.15, .752), (.2, .779), (.3, .826), (.45, .871), (.62, .902),
       (.9, .945), (1.1, .955), (1.31, .934), (1.5, .921), (1.7, .933), (2.0, .953), (2.47, .983), (2.8, 1.004),
       (3.0, 1.014), (3.2, 1.045), (3.4, 1.087), (3.5, 1.106), (3.7, 1.100), (3.85, 1.082), (4.0, 1.048),
       (4.1, 1.000), (4.2, .935), (4.285, .868), (4.4, .86))             # ceinture : hauteur
YB = T((0, .58), (.06, .59), (.1, .608), (.2, .660), (.3, .712), (.45, .757), (.62, .780), (.9, .796),
       (1.1, .793), (1.31, .790), (1.5, .752), (1.7, .719), (2.0, .663), (2.47, .628), (2.8, .625), (3.0, .626),
       (3.2, .634), (3.35, .655), (3.46, .688), (3.6, .652), (3.8, .645), (4.0, .622), (4.1, .585), (4.2, .550),
       (4.285, .515), (4.4, .50))                          # haut des vitres : demi-largeur
ZB2 = T((0, .630), (.02, .645), (.06, .716), (.1, .730), (.2, .787), (.3, .834), (.45, .879), (.62, .910), (.9, .953),
        (1.1, .963), (1.31, .955), (1.5, 1.068), (1.7, 1.166), (2.0, 1.292), (2.2, 1.336), (2.47, 1.356),
        (2.8, 1.362), (3.0, 1.350), (3.2, 1.320), (3.35, 1.252), (3.46, 1.162), (3.6, 1.228), (3.8, 1.188),
        (3.9, 1.162), (4.0, 1.108), (4.1, 1.035), (4.2, .960), (4.285, .892), (4.4, .885))   # haut des vitres : z
YC = T((0, .48), (.06, .49), (.1, .515), (.2, .590), (.3, .648), (.45, .697), (.62, .722), (.9, .737),
       (1.1, .738), (1.31, .724), (1.5, .700), (1.7, .657), (1.9, .612), (2.0, .601), (2.2, .589), (2.6, .585),
       (3.0, .582), (3.4, .578), (3.6, .576), (3.8, .586), (3.9, .590), (4.0, .565), (4.1, .505), (4.2, .465),
       (4.285, .43), (4.4, .42))                          # rive de toit / montant avant / bord de capot : y
ZC = T((0, .636), (.02, .650), (.06, .721), (.1, .737), (.2, .793), (.3, .842), (.45, .887), (.62, .917), (.9, .961),
       (1.1, .976), (1.31, 1.040), (1.5, 1.128), (1.7, 1.232), (1.9, 1.322), (2.0, 1.350), (2.2, 1.385),
       (2.6, 1.406), (3.0, 1.400), (3.4, 1.377), (3.6, 1.350), (3.8, 1.268), (3.9, 1.196), (4.0, 1.126),
       (4.1, 1.050), (4.2, .975), (4.285, .910), (4.4, .905))            # rive : hauteur
EXP = T((0, 2.0), (1.1, 2.0), (1.5, 2.2), (3.6, 2.2), (4.0, 2.0), (4.4, 2.0))  # forme du bombe du dessus

# nombre de points par troncon de section
_NSEG = (10, 4, 14, 10, 9, 14, 9)
_NHAUT = 26
RAYONS = (0, .030, .030, .35, .090, .012, .018, .050, .0)


def _reechant(P, n):
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    if s[-1] < 1e-9:
        return np.repeat(P[:1], n, axis=0)
    t = np.linspace(0, s[-1], n, endpoint=False)
    return np.column_stack([np.interp(t, s, P[:, 0]), np.interp(t, s, P[:, 1])])


def demi_section(d):
    """demi-contour (y >= 0, z) de la section a la distance d du nez : de l'axe en bas a l'axe en haut."""
    d = float(np.clip(d, 0.0, 4.4))
    zb, zt, w = Z_DESSOUS, float(ZT(d)), float(W(d))
    zm, ys, zs, ya, za, yb, zb2, yc, zc = (float(f(d)) for f in (ZW, YS, ZS, YA, ZA, YB, ZB2, YC, ZC))
    zt = max(zt, zb + 0.03)
    y_bas = w - 0.036
    # garde-fous : hauteurs croissantes, largeurs decroissantes au-dessus du maximum
    h = [zb, min(zb + 0.052, zb + 0.4 * (zt - zb)), zm, zs, za, zb2, zc]
    for i in range(2, len(h)):
        h[i] = max(h[i], h[i - 1] + 0.004)
    for i in range(len(h) - 1, 0, -1):
        h[i] = min(h[i], zt - 0.003 * (len(h) - i))
        h[i - 1] = min(h[i - 1], h[i] - 0.001)
    h[0] = zb
    ys = min(ys, w - 0.004); ya = min(ya, ys - 0.004); yb = min(yb, ya - 0.004); yc = min(yc, yb - 0.004)
    P = np.array([[0.0, h[0]], [max(y_bas - 0.05, 0.03), h[0]], [y_bas, h[1]], [w, h[2]], [ys, h[3]],
                  [ya, h[4]], [yb, h[5]], [yc, h[6]], [0.80 * yc, zt - (zt - h[6]) * 0.80 ** float(EXP(d))]])
    q = C0._raccords(P, RAYONS)                            # 1 + 7 coins x N_ECH + 1 points
    n = C0.N_ECH
    cuts = [0] + [1 + k * n + n // 2 for k in range(7)] + [len(q) - 1]
    segs = []
    for k in range(7):
        segs.append(_reechant(q[cuts[k]:cuts[k + 1] + 1], _NSEG[k]))
    # dernier troncon : fin du raccord de la rive puis bombe analytique jusqu'a l'axe
    fin = q[cuts[7]:]
    y0 = fin[-1, 0]
    yy = np.linspace(y0, 0.0, _NHAUT)[1:]
    zz = zt - (zt - h[6]) * (yy / yc) ** float(EXP(d))
    haut = np.vstack([fin, np.column_stack([yy, zz])])
    segs.append(_reechant(haut, _NHAUT))
    segs.append(np.array([[0.0, zt]]))
    return np.vstack(segs)


# ---- elargisseurs d'ailes (R.S.) --------------------------------------------------------------------------------
def aile(x, z):
    """surepaisseur d'aile (m) autour des passages de roue."""
    out = np.zeros_like(z)
    for xc in (XA, -XA):
        r = np.hypot(x - xc, z - R_ROUE)
        b = np.exp(-((np.clip(r - 0.398, 0, None)) / 0.050) ** 2)
        out = np.maximum(out, b)
    fz = np.clip((0.90 - z) / 0.12, 0, 1) * np.clip((z - 0.27) / 0.08, 0, 1)
    return 0.019 * out * fz


def section(d):
    """contour complet (y, z) : bas-axe -> cote gauche -> haut-axe -> cote droit."""
    half = demi_section(d)
    lat = (half[:, 0] > 0.55).astype(float)
    half = half.copy()
    half[:, 0] += aile(np.full(len(half), X(d)), half[:, 1]) * lat
    droite = half[::-1][1:-1].copy()
    droite[:, 0] *= -1
    return np.vstack([half, droite])


def stations():
    return np.unique(np.concatenate([
        np.linspace(D_MIN, 0.0, 3), np.linspace(0.0, 0.25, 26), np.linspace(0.25, 1.10, 56),
        np.linspace(1.10, 1.45, 30), np.linspace(1.45, 3.25, 100), np.linspace(3.25, 3.55, 26),
        np.linspace(3.55, 4.285, 76), np.linspace(4.285, D_MAX, 3)]))


def vers_manifold(V, F):
    t = trimesh.Trimesh(V, F, process=False)
    if t.volume < 0:
        F = F[:, ::-1]
    m = Manifold(Mesh(vert_properties=np.asarray(V, np.float32), tri_verts=np.asarray(F, np.uint32)))
    assert m.status().name == 'NoError', m.status()
    return m


def trimesh_de(m):
    mm = m.to_mesh()
    return trimesh.Trimesh(np.asarray(mm.vert_properties[:, :3], float), np.asarray(mm.tri_verts), process=False)


def loft(profils, xs):
    """loft ferme de profils (liste de (N,2) en (y,z)) aux abscisses xs, bouchons plans."""
    S, N = len(profils), len(profils[0])
    V = np.concatenate([np.column_stack([np.full(N, x), p[:, 0], p[:, 1]]) for p, x in zip(profils, xs)])
    F = []
    for i in range(S - 1):
        for j in range(N):
            a, b = i * N + j, i * N + (j + 1) % N
            c, e = (i + 1) * N + (j + 1) % N, (i + 1) * N + j
            F += [[a, b, c], [a, c, e]]
    for i0, base, sens in ((len(V), 0, 1), (len(V) + 1, (S - 1) * N, -1)):
        for j in range(N):
            tri = [i0, base + (j + 1) % N, base + j]
            F.append(tri if sens > 0 else [tri[0], tri[2], tri[1]])
    V = np.vstack([V, V[:N].mean(0), V[(S - 1) * N:S * N].mean(0)])
    return vers_manifold(V, np.array(F))


def coque_brute():
    ds = stations()
    return loft([section(d) for d in ds], X(ds))


# ---- nez et poupe : enveloppe = profil du plan (vue de cote) + bombe du plan (vue de dessus) --------------------
DF = T((0, 0), (.2, .0015), (.36, .005), (.444, .010), (.474, .030), (.52, .060), (.581, .10), (.66, .15),
       (.725, .20), (.823, .30), (.876, .40), (.91, .50), (.929, .62), (.94, .80), (1.0, 1.25), (1.06, 1.7))
DR = T((0, 0), (.2, .002), (.30, .006), (.38, .015), (.45, .033), (.55, .058), (.65, .098), (.75, .167),
       (.85, .278), (.90, .377), (.925, .50), (.94, .70), (1.0, 1.15), (1.06, 1.6))


# profil lisse du nez et de la poupe (d en fonction de z), cale sur la silhouette de cote ; les petites saillies
# (levre, lame, ressaut) sont des pieces rapportees
NEZ = T((.25, .048), (.30, .036), (.36, .027), (.45, .015), (.52, .010), (.58, .015), (.65, .028), (.70, .046),
        (.75, .081))
POUPE = T((.25, 4.300), (.30, 4.322), (.36, 4.342), (.45, 4.355), (.55, 4.358), (.64, 4.360), (.69, 4.338),
          (.75, 4.306), (.82, 4.300), (.90, 4.294))


def enveloppe():
    zs = np.r_[0.20, np.arange(0.26, 0.901, 0.008), 1.0, 1.25, 1.60]
    av = NEZ(np.clip(zs, 0.25, 0.75))
    ar = POUPE(np.clip(zs, 0.25, 0.90))
    u = np.linspace(-1, 1, 241)
    ys = 1.06 * np.sign(u) * (1 - (1 - np.abs(u)) ** 1.35)
    n = len(ys)
    t = np.clip((0.76 - np.abs(ys)) / 0.34, 0, 1)
    g = t * t * (3 - 2 * t)                                # le profil de cote ne vaut qu'au centre ; aux coins,
    V = []                                                 # seul le bombe vu de dessus limite la caisse
    for z, dn, dp in zip(zs, av, ar):
        xf = X(0.012 + (dn - 0.012) * g + DF(np.abs(ys)))
        xr = X(4.360 - (4.360 - dp) * g - DR(np.abs(ys)))
        rentre = 1.0 - 0.040 * np.clip((0.56 - z) / 0.30, 0, 1) ** 2 - 0.015 * np.clip((z - 0.66) / 0.24, 0, 1)
        yz = ys * rentre                                   # les coins rentrent un peu en bas et en haut
        V.append(np.column_stack([np.r_[xf, xr[::-1]], np.r_[yz, yz[::-1]], np.full(2 * n, z)]))
    N = 2 * n
    V = np.concatenate(V)
    F = []
    for i in range(len(zs) - 1):
        for j in range(N):
            a, b = i * N + j, i * N + (j + 1) % N
            c, e = (i + 1) * N + (j + 1) % N, (i + 1) * N + j
            F += [[a, b, c], [a, c, e]]
    for base, sens in ((0, 1), ((len(zs) - 1) * N, -1)):
        for j in range(n - 1):
            f0, f1, r0, r1 = base + j, base + j + 1, base + 2 * n - 1 - j, base + 2 * n - 2 - j
            for tri in ([f0, r0, r1], [f0, r1, f1]):
                F.append(tri if sens > 0 else [tri[0], tri[2], tri[1]])
    return vers_manifold(V, np.array(F))


# ---- becquet ------------------------------------------------------------------------------------------------------
_PROFIL_BECQUET = [(3.50, 1.392), (3.60, 1.3815), (3.70, 1.3665), (3.80, 1.3475), (3.885, 1.3285), (3.904, 1.3215),
                   (3.912, 1.3110), (3.906, 1.3005), (3.890, 1.2875), (3.862, 1.2645), (3.845, 1.2330),
                   (3.78, 1.2350), (3.70, 1.2750), (3.50, 1.3000)]
Y_BECQUET = 0.558


def dessus_caisse(d, y):
    """hauteur du dessus de la caisse (avant becquet) a la distance d et a la largeur |y|."""
    haut = demi_section(d)[-_NHAUT - 1:]
    return float(np.interp(abs(y), haut[::-1, 0], haut[::-1, 1]))


def becquet():
    """becquet de toit : profil releve sur le plan (dessous a 45 degres : s'imprime sans support), borde arrondi."""
    ys = Y_BECQUET * np.sin(np.linspace(-np.pi / 2, np.pi / 2, 81))
    P = np.array(_PROFIL_BECQUET)
    prof = []
    for y in ys:
        s = abs(y) / Y_BECQUET
        recul = 0.055 * s ** 6                              # les coins rentrent un peu
        mince = 1.0 - 0.16 * s ** 6
        c0 = dessus_caisse(3.50, 0) - dessus_caisse(3.50, y)
        c1 = dessus_caisse(3.852, 0) - dessus_caisse(3.852, y)
        q = P.copy()
        q[:, 0] = np.minimum(q[:, 0], 3.912 - recul)
        zdessus = np.interp(q[:, 0], P[:7, 0], P[:7, 1])    # l'amincissement se fait par-dessous
        t = np.clip((q[:, 0] - 3.50) / 0.30, 0, 1)
        q[:, 1] = zdessus - (zdessus - q[:, 1]) * mince - (c0 + (c1 - c0) * t)    # suit le bombe du toit
        prof.append(np.column_stack([X(q[:, 0]), q[:, 1]]))
    N = len(P)
    V = np.concatenate([np.column_stack([p[:, 0], np.full(N, y), p[:, 1]]) for p, y in zip(prof, ys)])
    F = []
    for i in range(len(ys) - 1):
        for j in range(N):
            a, b = i * N + j, i * N + (j + 1) % N
            c, e = (i + 1) * N + (j + 1) % N, (i + 1) * N + j
            F += [[a, c, b], [a, e, c]]
    S = len(ys)
    for i0, base, sens in ((len(V), 0, 1), (len(V) + 1, (S - 1) * N, -1)):
        for j in range(N):
            tri = [i0, base + j, base + (j + 1) % N]
            F.append(tri if sens > 0 else [tri[0], tri[2], tri[1]])
    V = np.vstack([V, V[:N].mean(0), V[(S - 1) * N:S * N].mean(0)])
    return vers_manifold(V, np.array(F))


def cylindre_y(xc, zc, r, y0, y1, n=120):
    return (Manifold.cylinder(abs(y1 - y0), r, r, n, True).rotate([90, 0, 0]).translate([xc, (y0 + y1) / 2, zc]))


def passages_de_roue():
    cut = None
    for sx in (1, -1):
        for sy in (1, -1):
            c = cylindre_y(sx * XA, R_ROUE, R_ARCHE, sy * Y_FOND_ARCHE, sy * 1.4)
            cut = c if cut is None else cut + c
    return cut


def caisse():
    """carrosserie pleine : loft taille par l'enveloppe, becquet, passages de roue (avant les logements)."""
    m = (coque_brute() ^ enveloppe()) + becquet()
    return m - passages_de_roue()


if __name__ == '__main__':
    m = caisse()
    t = trimesh_de(m)
    print('sommets', len(t.vertices), 'triangles', len(t.faces), 'etanche', t.is_watertight,
          'morceaux', len(m.decompose()), 'volume %.3f m3' % t.volume)
    print('bbox', t.bounds.round(3).tolist())
