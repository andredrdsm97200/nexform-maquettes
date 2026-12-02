"""Pieces de la Megane RS Trophy autres que la coque : roues (pneu, jante, inserts, disque, etrier), retroviseurs,
plancher avec lame avant, diffuseur, echappement, antenne, socle. Repere de carrosserie.py (metres reels)."""
import numpy as np
import trimesh
from manifold3d import Manifold, Mesh, CrossSection
from shapely.geometry import Polygon, Point, box as sbox
from shapely.ops import unary_union
from shapely import affinity
import carrosserie as C

VOIE_AV, VOIE_AR = 1.615 / 2, 1.596 / 2          # demi-voies (m)
R_PNEU, L_PNEU = 0.327, 0.245
R_JANTE = 0.2455


def tm(m):
    mm = m.to_mesh()
    return np.asarray(mm.vert_properties[:, :3], float), np.asarray(mm.tri_verts, int)


def vers_manifold(V, F):
    V = np.asarray(V, float); F = np.asarray(F)
    t = trimesh.Trimesh(V, F, process=False)
    if t.volume < 0: F = F[:, ::-1]
    m = Manifold(Mesh(vert_properties=V.astype(np.float32), tri_verts=F.astype(np.uint32)))
    return m


def poly_cs(p):
    """shapely Polygon / MultiPolygon -> CrossSection."""
    geoms = list(p.geoms) if hasattr(p, 'geoms') else [p]
    contours = []
    for g in geoms:
        if g.is_empty: continue
        contours.append(np.array(g.exterior.coords)[:-1][::1] if g.exterior.is_ccw else np.array(g.exterior.coords)[:-1][::-1])
        for h in g.interiors:
            c = np.array(h.coords)[:-1]
            contours.append(c[::-1] if h.is_ccw else c)       # trous : sens horaire
    return CrossSection(contours)


def extrude_y(poly_xz, y0, y1):
    """prisme d'un profil (x,z) entre y0 et y1."""
    m = Manifold.extrude(poly_cs(poly_xz), y1 - y0).rotate([90, 0, 0])
    return m.translate([0, y1, 0])


def revolve_y(poly_ra, segs=96):
    """solide de revolution autour de l'axe y (poly : x = rayon, y = abscisse axiale)."""
    return Manifold.revolve(poly_cs(poly_ra), segs).rotate([-90, 0, 0])


def roue_locale():
    """roue centree a l'origine, axe y (exterieur = +y). Retourne dict nom -> Manifold."""
    out = {}
    # pneu : rectangle arrondi (r, y)
    pn = sbox(0.2375, -L_PNEU / 2, R_PNEU, L_PNEU / 2).buffer(-0.022).buffer(0.022, resolution=8)
    out['pneu'] = revolve_y(pn, 120)
    # jante : levre + barillet visible
    levre = sbox(0.226, 0.040, R_JANTE, 0.105)
    rayons = []
    for k in range(5):
        a = np.radians(90 + 72 * k)
        u = np.array([np.cos(a), np.sin(a)]); v = np.array([-u[1], u[0]])
        # tige du rayon en Y : du moyeu a r = 0.115, puis deux bras qui s'ecartent vers la levre
        tige = Polygon([0.030 * u + 0.019 * v, 0.030 * u - 0.019 * v, 0.125 * u - 0.016 * v, 0.125 * u + 0.016 * v])
        for s in (+1, -1):
            a2 = a + s * np.radians(16)
            u2 = np.array([np.cos(a2), np.sin(a2)]); v2 = np.array([-u2[1], u2[0]])
            bras = Polygon([0.110 * u + s * 0.010 * v, 0.110 * u - s * 0.010 * v + (-s) * 0.0 * v,
                            0.232 * u2 - 0.012 * v2, 0.232 * u2 + 0.012 * v2])
            # bras = quadrilatere entre le bout de la tige et la levre
            p0 = 0.115 * u; p1 = 0.232 * u2
            d = p1 - p0; n = np.array([-d[1], d[0]]); n /= np.linalg.norm(n)
            bras = Polygon([p0 + 0.014 * n, p0 - 0.014 * n, p1 - 0.0105 * n, p1 + 0.0105 * n])
            rayons.append(bras)
        rayons.append(tige)
    spokes = unary_union(rayons + [Point(0, 0).buffer(0.036)])
    ring = Point(0, 0).buffer(0.2315).difference(Point(0, 0).buffer(0.222))
    plaque = unary_union([spokes.intersection(Point(0, 0).buffer(0.232)), ring])
    out['jante'] = extrude_y(plaque, 0.045, 0.062) + revolve_y(Polygon([(0.2265, 0.040), (R_JANTE, 0.040), (R_JANTE, 0.105), (0.2265, 0.105)]), 120) \
        + revolve_y(Polygon([(0, 0.045), (0.034, 0.045), (0.034, 0.074), (0, 0.074)]), 48)
    # inserts orange : barrettes courbes entre les rayons
    barres = []
    for k in range(5):
        a = np.radians(90 + 72 * k + 36)
        pts = []
        for t in np.linspace(0, 1, 9):
            r = 0.108 + 0.092 * t; ang = a + 0.10 * np.sin(np.pi * t) * (1 if k % 2 == 0 else 1)
            pts.append((r * np.cos(ang), r * np.sin(ang)))
        barres.append(Polygon(LineStringBuffer(pts, 0.0042)))
    out['inserts'] = extrude_y(unary_union(barres), 0.060, 0.068)
    # disque de frein et etrier
    disque = revolve_y(Polygon([(0.05, -0.020), (0.172, -0.020), (0.172, 0.0), (0.05, 0.0)]), 96)
    out['disque'] = disque
    a0, a1 = np.radians(165), np.radians(207)
    arc = []
    for t in np.linspace(a0, a1, 14): arc.append((0.190 * np.cos(t), 0.190 * np.sin(t)))
    for t in np.linspace(a1, a0, 14): arc.append((0.112 * np.cos(t), 0.112 * np.sin(t)))
    out['etrier'] = extrude_y(Polygon(arc), -0.026, 0.052)
    return out


def LineStringBuffer(pts, w):
    from shapely.geometry import LineString
    return list(LineString(pts).buffer(w, cap_style=2).exterior.coords)[:-1]


def placer(m, xc, ycote, voie):
    """roue locale -> position (ycote = +1 gauche, -1 droite)."""
    m = m.translate([0, 0, 0])
    if ycote < 0:
        m = m.mirror([0, 1, 0])
    return m.translate([xc, ycote * voie, C.R_ROUE])


def roues():
    loc = roue_locale()
    parts = {}
    for nom_pos, xc, yc, voie in (('av_g', +C.XA, +1, VOIE_AV), ('av_d', +C.XA, -1, VOIE_AV),
                                  ('ar_g', -C.XA, +1, VOIE_AR), ('ar_d', -C.XA, -1, VOIE_AR)):
        for nom, m in loc.items():
            if nom == 'etrier' and xc > 0:      # etriers avant du cote avant de la roue
                m = m.rotate([0, 0, 0])
            parts[f'{nom}_{nom_pos}'] = tm(placer(m, xc, yc, voie))
    return parts


def retros():
    parts = {}
    for yc, nom in ((+1, 'g'), (-1, 'd')):
        coque = Manifold.sphere(1.0, 36).scale([0.098, 0.052, 0.062])
        coque = coque.translate([0, 0, 0])
        plat = Manifold.cube([0.3, 0.3, 0.3], True).translate([0, -0.15 - 0.040, 0])   # coupe : face interieure plate
        pod = (coque - plat)
        # le pied rejoint la porte : il plonge de 3 cm dans la carrosserie (racine a y 0,78 m, la caisse est a 0,81-0,85 m ici)
        tige = Manifold.cube([0.070, 0.160, 0.050], True).translate([0.0, -0.120, -0.040])      # 2,5 mm d'epaisseur sur la maquette : imprimable
        pod = (pod + tige)
        pod = pod.translate([0.507, 0.98, 1.06])        # largeur rétros compris 2,06 m (officiel : 2,07 m)
        if yc < 0: pod = pod.mirror([0, 1, 0])
        parts[f'retro_{nom}'] = tm(pod)
    return parts


def plancher():
    """plaque de plancher + lame avant, noire."""
    d_av, d_ar = 0.0, 4.372
    corps = sbox(C.X(4.30), -0.64, C.X(0.10), 0.64)
    # lame avant : s'evase vers l'avant et depasse le nez de 2,5 cm
    lame = Polygon([(C.X(0.40), -0.64), (C.X(0.15), -0.78), (C.X(-0.025), -0.70), (C.X(-0.025), 0.70), (C.X(0.15), 0.78), (C.X(0.40), 0.64)])
    plan = unary_union([corps, lame.buffer(0.0)]).buffer(0.012).buffer(-0.012)
    m = Manifold.extrude(poly_cs(plan), 0.040).translate([0, 0, 0.065])      # dessus a 0,105 m : sous la caisse (dessous a 0,107 m au plus bas)
    return {'plancher': tm(m)}


def diffuseur():
    """diffuseur arriere a 5 ailettes + cadre d'echappement trapezoidal."""
    x0, x1 = C.X(4.372) - 0.012, C.X(4.04)
    base = Manifold.cube([x1 - x0, 1.20, 0.012]).translate([x0, -0.60, 0.150])
    fins = []
    for yy in (-0.50, -0.34, -0.17, 0.17, 0.34, 0.50):
        fins.append(Manifold.cube([x1 - x0 - 0.02, 0.010, 0.17]).translate([x0 + 0.01, yy - 0.005, 0.150]))
    diff = base
    for f in fins: diff = diff + f
    # cadre d'echappement : trapeze plein, clair
    tr = Polygon([(-0.105, 0.0), (0.105, 0.0), (0.085, -0.075), (-0.085, -0.075)])
    cad = Manifold.extrude(poly_cs(tr.buffer(0.004)), 0.060).rotate([90, 0, 90])   # trapeze dans (y,z), profondeur selon x
    cad = cad.translate([C.X(4.372) - 0.040, 0, 0.345])
    return {'diffuseur': tm(diffuseur_union(diff)), 'echappement': tm(cad)}


def diffuseur_union(m): return m


def antenne():
    """antenne de toit : posee sur le toit AJUSTE (elle suit la forme mesuree, elle ne flotte pas au-dessus)."""
    d_ant = 3.55                                       # vers l'arriere du toit
    z0 = float(C.ZT(d_ant)) - 0.025                    # plonge de 2,5 cm dans le toit
    c = Manifold.cylinder(0.075 + 0.025, 0.020, 0.0055, 32)
    return {'antenne': tm(c.translate([C.X(d_ant), 0.0, z0]))}


def socle(marge=0.35, ep=0.055):
    x0, x1 = C.X(4.372) - marge, C.X(0) + marge
    pl = sbox(x0, -1.0 - marge / 2, x1, 1.0 + marge / 2).buffer(0.10).buffer(-0.10)
    m = Manifold.extrude(poly_cs(pl), ep).translate([0, 0, -ep])
    return {'socle': tm(m)}


def toutes():
    P = {}
    for fn in (roues, retros, plancher, diffuseur, antenne, socle):
        P.update(fn())
    return P


if __name__ == '__main__':
    P = toutes()
    for n, (V, F) in P.items():
        t = trimesh.Trimesh(V, F, process=False)
        print(f'{n:14s} {len(F):6d} faces  etanche={t.is_watertight}  bbox={np.round(t.bounds, 3).tolist()}')
