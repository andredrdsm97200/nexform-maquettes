"""Pieces rapportees : chaque element du plan (vitrages, phares, calandre, lames, feux, diffuseur...) devient une
piece de sa couleur, encastree sans colle dans son logement.

Principe : le contour releve sur une vue du plan est projete sur la carrosserie ; la piece est la tranche de
carrosserie comprise dans ce contour, extrudee selon la normale moyenne d de la surface, avec un dos plat (elle
s'imprime a plat, face visible dessus, sans support) ; le logement est le meme prisme elargi du jeu C = 0,1 mm
(0,002 m a l'echelle reelle, 1:20). Elle se pose donc en ligne droite selon d.
"""
import json
import os
import sys

import numpy as np
import shapely
from manifold3d import Manifold, CrossSection, FillRule, OpType, JoinType
from numba import njit
from shapely.geometry import Polygon, MultiPolygon, LineString, Point, box
from shapely.ops import unary_union

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import coque as K                                            # noqa: E402

PLAN = K.PLAN
C = 0.002                                                    # jeu : 0,1 mm par cote a 1:20
MM = 0.02                                                    # 1 mm imprime = 0,02 m reel

AXES = {'face': (1, 0, 0), 'dos': (-1, 0, 0), 'gauche': (0, 1, 0), 'droite': (0, -1, 0), 'dessus': (0, 0, 1)}


def en3d(vue, p, k=0.0):
    """points 2D d'une vue -> 3D a l'abscisse k le long de l'axe de la vue."""
    p = np.asarray(p, float)
    o = np.full(len(p), k)
    if vue in ('face', 'dos'):
        return np.column_stack([o, p[:, 0], p[:, 1]])
    if vue in ('gauche', 'droite'):
        return np.column_stack([p[:, 0], o, p[:, 1]])
    return np.column_stack([p[:, 0], p[:, 1], o])


def formes(nom):
    """liste des polygones du plan (repere de la vue)."""
    out = []
    for r in PLAN['formes'][nom]['anneaux']:
        p = Polygon(r).buffer(0)
        if not p.is_empty:
            out.append(p)
    return out


def forme(*noms, joint=0.0015):
    """union remplie de formes du plan (les coutures sont refermees)."""
    u = unary_union([p for n in noms for p in formes(n)])
    u = u.buffer(joint, join_style='mitre').buffer(-joint, join_style='mitre')
    return remplir(u)


def remplir(g):
    ps = [g] if g.geom_type == 'Polygon' else list(g.geoms)
    return unary_union([Polygon(p.exterior) for p in ps])


def polys(g):
    if g.is_empty:
        return []
    if g.geom_type == 'Polygon':
        return [g]
    return [q for p in getattr(g, 'geoms', []) for q in polys(p)]


# ---- lancer de rayons ---------------------------------------------------------------------------------------------
@njit(cache=True)
def _lancer(T, uv, bbox, O, D):
    m = O.shape[0]
    t_out = np.full(m, np.inf)
    id_out = np.full(m, -1)
    for r in range(m):
        ox, oy, oz = O[r, 0], O[r, 1], O[r, 2]
        pu, pv = uv[r, 0], uv[r, 1]
        for k in range(T.shape[0]):
            if pu < bbox[k, 0] or pu > bbox[k, 2] or pv < bbox[k, 1] or pv > bbox[k, 3]:
                continue
            ax, ay, az = T[k, 0, 0], T[k, 0, 1], T[k, 0, 2]
            e1x, e1y, e1z = T[k, 1, 0] - ax, T[k, 1, 1] - ay, T[k, 1, 2] - az
            e2x, e2y, e2z = T[k, 2, 0] - ax, T[k, 2, 1] - ay, T[k, 2, 2] - az
            px, py, pz = D[1] * e2z - D[2] * e2y, D[2] * e2x - D[0] * e2z, D[0] * e2y - D[1] * e2x
            det = e1x * px + e1y * py + e1z * pz
            if abs(det) < 1e-14:
                continue
            inv = 1.0 / det
            sx, sy, sz = ox - ax, oy - ay, oz - az
            u = (sx * px + sy * py + sz * pz) * inv
            if u < -1e-9 or u > 1 + 1e-9:
                continue
            qx, qy, qz = sy * e1z - sz * e1y, sz * e1x - sx * e1z, sx * e1y - sy * e1x
            v = (D[0] * qx + D[1] * qy + D[2] * qz) * inv
            if v < -1e-9 or u + v > 1 + 1e-9:
                continue
            t = (e2x * qx + e2y * qy + e2z * qz) * inv
            if 1e-9 < t < t_out[r]:
                t_out[r] = t
                id_out[r] = k
    return t_out, id_out


def repere(d):
    d = np.asarray(d, float) / np.linalg.norm(d)
    up = np.array([0.0, 0, 1]) if abs(d[2]) < 0.9 else np.array([1.0, 0, 0])
    e1 = np.cross(up, d); e1 /= np.linalg.norm(e1)
    return np.array([e1, np.cross(d, e1), d])


class Surface:
    """maillage d'une piece pour les rayons (premiere surface rencontree en venant du cote d)."""
    def __init__(self, m):
        mm = m.to_mesh()
        V = np.asarray(mm.vert_properties[:, :3], float)
        F = np.asarray(mm.tri_verts)
        self.T = V[F]
        n = np.cross(self.T[:, 1] - self.T[:, 0], self.T[:, 2] - self.T[:, 0])
        self.N = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-15)

    def toucher(self, P, d, recul=8.0):
        """rayons venant de l'exterieur (cote d) vers les points P ; renvoie (points touches, normales, ok)."""
        R = repere(d)
        uvT = self.T @ R[:2].T
        bbox = np.column_stack([uvT.min(1), uvT.max(1)])
        d = R[2]
        P = np.asarray(P, float)
        O = P + d * recul
        t, i = _lancer(self.T, P @ R[:2].T, bbox, O, -d)
        ok = i >= 0
        H = O - d * np.where(ok, t, 0)[:, None]
        return H, self.N[np.maximum(i, 0)], ok


def densifier(g, pas=0.008):
    ps = []
    for p in polys(g):
        ps.append((np.array(p.exterior.segmentize(pas).coords)[:-1],
                   [np.array(i.segmentize(pas).coords)[:-1] for i in p.interiors]))
    return ps


def interieur(g, pas=0.012):
    x0, y0, x1, y1 = g.bounds
    xs, ys = np.meshgrid(np.arange(x0 + pas / 2, x1, pas), np.arange(y0 + pas / 2, y1, pas))
    P = np.column_stack([xs.ravel(), ys.ravel()])
    P = P[shapely.contains_xy(g.buffer(-0.002), P[:, 0], P[:, 1])]
    if len(P) == 0:
        P = np.array(g.representative_point().coords)
    return P


def projeter_contour(S, vue, g, anneau):
    """points d'un anneau (vue) -> points 3D sur la surface ; les rayons qui manquent sont rentres vers l'interieur."""
    axe = np.array(AXES[vue], float)
    P = np.array(anneau, float)
    c = np.array(g.representative_point().coords)[0]
    H, _, ok = S.toucher(en3d(vue, P), axe)
    for _ in range(12):
        if ok.all():
            break
        P[~ok] += (c - P[~ok]) * 0.12
        H2, _, ok2 = S.toucher(en3d(vue, P[~ok]), axe)
        H[~ok] = H2
        ok[~ok] = ok2
    return H[ok]


def region(S, contours, d=None, sym=False, horizontal=False):
    """contours [(vue, polygone)] -> (repere R, polygone Q dans le plan normal a d, hauteurs de surface selon d).

    Les hauteurs viennent des points vus sur la surface visee : un rayon relance selon d pourrait rencontrer une autre
    partie de la voiture (le hayon sous le becquet, par exemple)."""
    normales, vus = [], []
    for vue, g in contours:
        I = interieur(g, 0.008)
        H, N, ok = S.toucher(en3d(vue, I), AXES[vue])
        vus.append(H[ok])
        normales.append(N[ok & (N @ np.array(AXES[vue], float) > 0.15)])
    if d is None:
        n = np.vstack(normales).mean(0)
        if sym:
            n[1] = 0
        if horizontal:
            n[2] = 0
        d = n / np.linalg.norm(n)
    R = repere(d)
    morceaux = []
    for vue, g in contours:
        for ext, trous in densifier(g):
            gg = Polygon(ext, trous)
            He = projeter_contour(S, vue, gg, ext)
            vus.append(He)
            pe = Polygon(He @ R[:2].T).buffer(0)
            for t in trous:
                Ht = projeter_contour(S, vue, gg, t)
                if len(Ht) > 2:
                    pe = pe.difference(Polygon(Ht @ R[:2].T).buffer(0))
            morceaux.append(pe)
    Q = unary_union(morceaux)
    Q = Q.buffer(-0.004).buffer(0.004)                     # ni languette ni fente de moins de 0,4 mm
    Q = Q.buffer(0.003).buffer(-0.003).simplify(0.0008)
    gros = sorted(polys(Q), key=lambda p: -p.area)
    Q = unary_union([p for p in gros if p.area > 0.12 * gros[0].area])
    return R, Q, np.vstack(vus) @ R[2]


def prisme(R, Q, h0, h1):
    rings = []
    for p in polys(Q):
        p = shapely.geometry.polygon.orient(p, 1.0)
        rings.append(np.array(p.exterior.coords)[:-1].tolist())
        rings += [np.array(i.coords)[:-1].tolist() for i in p.interiors]
    cs = CrossSection(rings, FillRule.EvenOdd)
    T = np.column_stack([R[0], R[1], R[2], R[2] * h0])
    return Manifold.extrude(cs, float(h1 - h0)).transform(T)


def prisme_vue(vue, g, k0, k1):
    """prisme droit d'un contour de vue, entre les abscisses k0 et k1 le long de l'axe de la vue (signees)."""
    a = np.array(AXES[vue], float)
    base = {'face': [(0, 1, 0), (0, 0, 1)], 'dos': [(0, -1, 0), (0, 0, 1)], 'gauche': [(-1, 0, 0), (0, 0, 1)],
            'droite': [(1, 0, 0), (0, 0, 1)], 'dessus': [(1, 0, 0), (0, 1, 0)]}[vue]
    sx = {'face': 1, 'dos': -1, 'gauche': -1, 'droite': 1, 'dessus': 1}[vue]
    g2 = shapely.affinity.scale(g, xfact=sx, yfact=1, origin=(0, 0))
    R = np.array([base[0], base[1], a], float)
    return prisme(R, g2, k0, k1)


def garder(m, nom, seuil=2e-6, verbeux=True):
    """garde le plus gros morceau ; signale les miettes (volume en m3 reels : 2e-6 = 0,25 mm3 imprime)."""
    parts = m.decompose()
    if len(parts) <= 1:
        return m
    parts = sorted(parts, key=lambda p: -p.volume())
    perdus = [p.volume() for p in parts[1:]]
    if verbeux and max(perdus) > seuil:
        print(f'  {nom} : {len(perdus)} miette(s) retiree(s), la plus grosse {max(perdus) / MM**3:.2f} mm3')
    return parts[0]


def au_dessus(piece, zone, prof):
    """outil de gravure : tout ce qui, dans la zone, depasse la face de la piece enfoncee de 'prof'. L'outil sort
    largement au-dessus de la face : aucune face confondue, donc pas de pellicule ni de gravure a trous."""
    fond = piece.m.translate((-piece.R[2] * prof).tolist())
    return prisme(piece.R, zone, piece.h0, piece.h1 + 0.1) - fond


class Piece:
    def __init__(self, nom, m, couleur, label, a, R=None, Q=None, h0=0.0, h1=0.0, parent=None):
        self.nom, self.m, self.couleur, self.label = nom, m, couleur, label
        self.a = np.asarray(a, float) / np.linalg.norm(a)
        self.R, self.Q, self.h0, self.h1, self.parent = R, Q, h0, h1, parent

    def miroir(self, nom, label):
        m = self.m.mirror([0, 1, 0])
        return Piece(nom, m, self.couleur, label, self.a * [1, -1, 1], parent=self.parent)


def sans_biseaux(m, R, Q, h0, h1, mini):
    """retire de la piece les languettes de moins de 'mini' mm d'epaisseur (selon d), laissees quand elle croise de
    biais un logement voisin : elles casseraient a la pose."""
    epais = m ^ m.translate((-R[2] * mini * MM).tolist())  # les colonnes assez epaisses
    ombre = epais.transform(np.column_stack([R, np.zeros(3)])).project()
    pleins, trous = [], []
    for r in ombre.to_polygons():
        a = Polygon(r)
        (pleins if shapely.is_ccw(a.exterior) else trous).append(a.buffer(0))
    ok = unary_union(pleins).difference(unary_union(trous)) if trous else unary_union(pleins)
    ok = ok.buffer(mini / 2 * MM).intersection(Q).simplify(0.0005)
    return m ^ prisme(R, ok, h0, h1)


def encastrer(corps, contours, nom, couleur, label, profondeur, d=None, sym=False, epaisseur_max=None,
              horizontal=False, surface=None, mini=None, verbeux=True):
    """decoupe la piece dans 'corps' ; renvoie (corps perce, Piece, logement). 'surface' : la forme d'origine, sur
    laquelle le contour est releve (les logements deja creuses a cote ne doivent pas le deformer). 'mini' : les
    languettes plus minces (mm) sont retirees de la piece (le logement les garde : un petit joint creux)."""
    S = surface or Surface(corps)
    R, Q, h = region(S, contours, d, sym, horizontal)
    h0 = np.percentile(h, 0.5) - profondeur
    if epaisseur_max:
        h0 = max(h0, np.percentile(h, 99) - epaisseur_max)
    h1 = h.max() + 0.03
    m = corps ^ prisme(R, Q, h0, h1)
    if mini:
        m = sans_biseaux(m, R, Q, h0, h1, mini)
    m = garder(m, nom, verbeux=verbeux)
    logement = prisme(R, Q.buffer(C, join_style='round', quad_segs=4), h0 - C, h1 + 0.06)
    corps = corps - logement
    ep = (np.percentile(h, 99.5) - h0) / MM
    if verbeux:
        bb = m.bounding_box()
        print(f'  {nom:12s} d=({R[2][0]:+.2f},{R[2][1]:+.2f},{R[2][2]:+.2f}) epaisseur {profondeur / MM:.1f} a {ep:.1f} mm, '
              f'{(Q.bounds[2] - Q.bounds[0]) / MM:.1f} x {(Q.bounds[3] - Q.bounds[1]) / MM:.1f} mm')
    return corps, Piece(nom, m, couleur, label, R[2], R, Q, h0, h1), logement


def enfant(piece, contours, nom, couleur, label, profondeur, verbeux=True):
    """piece incrustee dans une autre (meme sens de pose)."""
    m, p, _ = encastrer(piece.m, contours, nom, couleur, label, profondeur, d=piece.R[2], verbeux=verbeux)
    piece.m = garder(m, piece.nom, verbeux=verbeux)
    p.parent = piece.nom
    return p


def graver(piece, traits, largeur=0.5, prof=0.4):
    """traits [(vue, LineString ou anneau)] graves sur la face visible de la piece (largeur et profondeur en mm)."""
    S = Surface(piece.m)
    lignes = []
    for vue, l in traits:
        pts = np.array(l.segmentize(0.006).coords)
        H, _, ok = S.toucher(en3d(vue, pts), AXES[vue])
        if ok.sum() < 2:
            continue
        q = H @ piece.R[:2].T
        bons = np.nonzero(ok)[0]
        morceaux = np.split(bons, np.nonzero(np.diff(bons) > 1)[0] + 1)
        lignes += [LineString(q[s]) for s in morceaux if len(s) > 1]
    zone = unary_union([l.buffer(largeur * MM / 2, quad_segs=3) for l in lignes])
    zone = zone.intersection(piece.Q.buffer(-0.3 * MM)).simplify(0.0005)
    piece.m = garder(piece.m - au_dessus(piece, zone, prof * MM), piece.nom)


def creuser(piece, vue, g, prof=0.4, mini=0.4):
    """creuse sur la face visible les surfaces g (maille de calandre...)."""
    S = Surface(piece.m)
    zones = []
    for ext, _ in densifier(g, 0.005):
        gg = Polygon(ext)
        H = projeter_contour(S, vue, gg, ext)
        if len(H) > 2:
            zones.append(Polygon(H @ piece.R[:2].T).buffer(0))
    zone = unary_union(zones).intersection(piece.Q.buffer(-0.5 * MM))
    zone = zone.buffer(-mini / 2 * MM).buffer(mini / 2 * MM)       # ni creux ni cellule de moins de 'mini' mm
    if zone.is_empty:
        return
    piece.m = garder(piece.m - au_dessus(piece, zone, prof * MM), piece.nom)


def relief(piece, vue, g, haut=0.5):
    """surepaisseur de 'haut' mm sur la face visible, suivant la surface (essuie-glaces, barrettes)."""
    S = Surface(piece.m)
    zones = []
    for ext, _ in densifier(g, 0.005):
        H = projeter_contour(S, vue, Polygon(ext), ext)
        if len(H) > 2:
            zones.append(Polygon(H @ piece.R[:2].T).buffer(0))
    zone = unary_union(zones).buffer(0.1 * MM).intersection(piece.Q.buffer(-0.3 * MM))
    if zone.is_empty:
        return
    plus = piece.m.translate((piece.R[2] * haut * MM).tolist()) ^ prisme(piece.R, zone, piece.h0, piece.h1 + 0.2)
    piece.m = garder(piece.m + plus, piece.nom)


def sillon(S, vue, trait, largeur=0.55, prof=0.4, pas=0.012, y_mini=0.0):
    """solide d'une ligne de carrosserie gravee : le trait d'une vue est projete sur la surface S, puis suivi par une
    gorge de largeur et profondeur constantes (mm), quelle que soit l'inclinaison de la surface."""
    pts = np.array(LineString(trait).segmentize(pas).coords)
    H, N, ok = S.toucher(en3d(vue, pts), AXES[vue])
    axe = np.array(AXES[vue], float)
    r, p = largeur * MM / 2, prof * MM
    nuages = []
    for h, n, o in zip(H, N, ok):
        if not o or abs(h[1]) < y_mini:                    # un trait de flanc ne derape pas sur le toit ou le capot
            nuages.append(None)
            continue
        n = n if n @ axe > 0.1 else axe
        e = repere(n)
        a = np.linspace(0, 2 * np.pi, 8, endpoint=False)
        cercle = np.cos(a)[:, None] * e[0] + np.sin(a)[:, None] * e[1]
        nuages.append((h, np.vstack([h - n * p + r * 0.8 * cercle, h + n * 0.012 + r * cercle])))
    blocs = [Manifold.hull_points(np.vstack([u[1], v[1]]).tolist()) for u, v in zip(nuages, nuages[1:])
             if u is not None and v is not None and np.linalg.norm(u[0] - v[0]) < 4 * pas]
    return blocs
