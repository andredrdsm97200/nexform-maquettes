"""Pieces ajoutees autour de la carrosserie habillee : retroviseurs, antenne, essieux, plancher, bas de caisse, passages
de roue, roues (pneu, disque, etrier, jante) et socle de presentation.

Repere voiture de coque.py (metres reels, 1 mm imprime = 0,02 m). Toutes les pieces tiennent sans colle : tenons et
logements au jeu C = 0,1 mm par cote ; les cotes d'ecrasement (ligne de conduite, regle 2) seront ajoutees sur les
fichiers d'impression, apres validation du modele 3D.
"""
import numpy as np
import shapely
from manifold3d import Manifold, CrossSection, FillRule, OpType
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath
from shapely.geometry import Polygon, MultiPolygon, Point, box
from shapely.ops import unary_union

import coque as K
import inserts as I
from inserts import MM, C

PLAN = K.PLAN
XA, ZR = K.XA, K.R_ROUE                                    # essieux a x = +-XA, moyeux a la hauteur ZR
Y_ROUE = {1: 0.8075, -1: 0.798}                            # demi-voie avant / arriere
LARG = 0.245                                               # largeur de pneu
Z_SOL_CAISSE = K.Z_DESSOUS                                 # dessous plat de la caisse
Z_PLANCHER = 0.19


def cs(g):
    """polygone(s) shapely -> section manifold."""
    rings = []
    for p in I.polys(g):
        p = shapely.geometry.polygon.orient(p, 1.0)
        rings.append(np.array(p.exterior.coords)[:-1].tolist())
        rings += [np.array(i.coords)[:-1].tolist() for i in p.interiors]
    return CrossSection(rings, FillRule.EvenOdd)


def prisme_z(g, z0, z1):
    """contour (x, y) extrude de z0 a z1."""
    return Manifold.extrude(cs(g), float(z1 - z0)).translate([0, 0, float(z0)])


def prisme_y(g, y0, y1):
    """contour (x, z) extrude de y0 a y1."""
    m = Manifold.extrude(cs(g), float(y1 - y0))
    return m.transform(np.array([[1, 0, 0, 0], [0, 0, 1, float(y0)], [0, 1, 0, 0]], float))


def cyl(p0, p1, r, n=40):
    """cylindre de p0 a p1."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    d = p1 - p0
    L = np.linalg.norm(d)
    R = I.repere(d / L)                                    # lignes e1, e2, d
    T = np.column_stack([R[0], R[1], R[2], p0])
    return Manifold.cylinder(float(L), float(r), float(r), n).transform(T)


def losange(p0, p1, demi, u, v):
    """tenon a section carree posee sur la pointe (diagonales selon u et v), de p0 a p1."""
    p0, p1, u, v = (np.asarray(a, float) for a in (p0, p1, u, v))
    pts = [p + s * demi * a for p in (p0, p1) for a in (u, v) for s in (1, -1)]
    return Manifold.hull_points(np.array(pts).tolist())


def secteur(centre, r0, r1, a0, a1, n=72):
    """secteur d'anneau (x, z) entre les angles a0 et a1 en degres (0 = vers l'avant, 90 = vers le haut)."""
    a = np.radians(np.linspace(a0, a1, n))
    c = np.asarray(centre, float)
    ext = c + r1 * np.column_stack([np.cos(a), np.sin(a)])
    if r0 <= 0:
        return Polygon(np.vstack([ext, c]))
    intr = c + r0 * np.column_stack([np.cos(a[::-1]), np.sin(a[::-1])])
    return Polygon(np.vstack([ext, intr]))


# ---- essieux ------------------------------------------------------------------------------------------------------
def section_essieu(cx, cz=ZR, demi=0.045, avant=None):
    """carre de 4,5 mm a coin arriere-haut abattu (detrompeur : la roue et l'essieu n'entrent que dans un sens)."""
    f = demi if avant is None else avant
    ch = 0.030
    return Polygon([(cx - demi, cz - demi), (cx + f, cz - demi), (cx + f, cz + demi),
                    (cx - demi + ch, cz + demi), (cx - demi, cz + demi - ch)])


def y_dos(sx):
    return Y_ROUE[sx] - LARG / 2                           # face interieure du pneu


PROF_MOYEU = 0.100                                         # carre d'essieu engage de 5 mm dans la roue


def essieu(sx):
    cx = sx * XA
    L = y_dos(sx) + PROF_MOYEU - C
    barre = prisme_y(section_essieu(cx), -L, L)
    # collerette centrale : empeche l'essieu de glisser ; elle ne depasse pas la face avant (face d'impression)
    col = prisme_y(section_essieu(cx, demi=0.055, avant=0.045), -0.05, 0.05)
    return barre + col


def logement_essieu(sx):
    """gorge ouverte par dessous dans la carrosserie : l'essieu s'y pose, le plancher l'enferme."""
    cx = sx * XA
    s = section_essieu(cx).buffer(C, join_style='mitre')
    g = s.union(box(cx - 0.045 - C, Z_SOL_CAISSE - 0.01, cx + 0.045 + C, ZR))
    col = section_essieu(cx, demi=0.055, avant=0.045).buffer(C, join_style='mitre')
    gc = col.union(box(cx - 0.055 - C, Z_SOL_CAISSE - 0.01, cx + 0.045 + C, ZR))
    return prisme_y(g, -K.Y_FOND_ARCHE - 0.02, K.Y_FOND_ARCHE + 0.02) + prisme_y(gc, -0.05 - C, 0.05 + C)


# ---- plancher et bas de caisse --------------------------------------------------------------------------------------
Y_BAS = 0.728                                              # bord du plancher ; au-dela : bas de caisse
X_BAS = 0.953                                              # bas de caisse entre les passages de roue


def contour_dessous(caisse):
    """contour (x, y) du bas de la carrosserie nue."""
    out = []
    for r in caisse.slice(0.262).to_polygons():
        p = Polygon(r)
        if p.area > 1e-4:
            out.append(p.buffer(0))
    return unary_union(out)


def plancher(dessous):
    P = dessous.union(dessous.intersection(box(1.85, -2, 3, 2)).buffer(0.012))     # levre de lame avant
    P = P.intersection(box(-1.80 + C, -1.2, 3.0, 1.2))
    for sx in (1, -1):
        for sy in (1, -1):                                                           # passages de roue
            P = P.difference(box(sx * XA - 0.395, min(sy * 0.60, sy * 2), sx * XA + 0.395, max(sy * 0.60, sy * 2)))
    for sy in (1, -1):                                                               # place des bas de caisse
        P = P.difference(box(-X_BAS - C, min(sy * (Y_BAS), sy * 2), X_BAS + C, max(sy * (Y_BAS), sy * 2)))
    P = max(I.polys(P.buffer(-0.004).buffer(0.004)), key=lambda p: p.area)
    m = prisme_z(P, Z_PLANCHER, Z_SOL_CAISSE)
    for sx in (1, -1):                                                               # cales sous les essieux
        for sy in (1, -1):
            cale = box(sx * XA - 0.043, min(sy * 0.12, sy * 0.55), sx * XA + 0.043, max(sy * 0.12, sy * 0.55))
            m = m + prisme_z(cale, Z_SOL_CAISSE - 0.001, ZR - 0.045 - 0.0005)
    for x, y in PIONS_PLANCHER:
        for sy in (1, -1):
            m = m + pion(x, sy * y, R_PION)
    return m


PIONS_PLANCHER = ((1.84, 0.30), (0.72, 0.45), (-0.72, 0.45), (-1.74, 0.30))
R_PION, R_PION_BAS = 0.040, 0.030
PIONS_BAS = (0.60, -0.60)
Y_PION_BAS = 0.785


def pion(x, y, r):
    return cyl((x, y, Z_SOL_CAISSE - 0.001), (x, y, Z_SOL_CAISSE + 0.060), r)


def trou(x, y, r):
    return cyl((x, y, Z_SOL_CAISSE - 0.01), (x, y, Z_SOL_CAISSE + 0.063), r + C)


def bas_de_caisse(dessous, sy):
    P = dessous.buffer(0.004).intersection(box(-X_BAS, Y_BAS + C, X_BAS, 2.0))
    P = max(I.polys(P), key=lambda p: p.area)
    m = prisme_z(P, Z_PLANCHER, Z_SOL_CAISSE)
    for x in PIONS_BAS:
        m = m + pion(x, Y_PION_BAS, R_PION_BAS)
    return m if sy > 0 else m.mirror([0, 1, 0])


Z_LAME_AR = 0.2245                                         # dessous (plat) de la lame sous le diffuseur
PIONS_LAME_AR, R_PION_LAME = ((0.40,), (-0.40,)), 0.026


def lame_arriere(jupe_avant):
    """lame fine sous la caisse, entre le plancher et le diffuseur : plate, pions dessus, posee par dessous. Renvoie
    (piece, [x des pions, y des pions])."""
    empreinte = max(I.polys(unary_union([Polygon(r).buffer(0) for r in jupe_avant.project().to_polygons()])),
                    key=lambda g: g.area)
    x0, y0, x1, y1 = empreinte.bounds
    empreinte = empreinte.intersection(box(x0, y0, -1.80, y1))
    m = prisme_z(empreinte, Z_LAME_AR, Z_SOL_CAISSE - 0.0002)
    x = (x0 + min(x1, -1.80)) / 2
    pions = [(x, y[0]) for y in PIONS_LAME_AR]
    for px, py in pions:
        m = m + pion(px, py, R_PION_LAME)
    return I.garder(m, 'lame_arriere'), pions


# ---- passages de roue ----------------------------------------------------------------------------------------------
def passage(sx, sy):
    """demi-coquille noire (0,8 mm) avec son fond, enfilee par le cote sur l'essieu."""
    c = (sx * XA, ZR)
    arc = secteur(c, 0.357, K.R_ARCHE - C, -10, 190)
    fond = secteur(c, 0.0, K.R_ARCHE - C, -10, 190)
    fond = fond.union(box(c[0] - 0.36, ZR - 0.065, c[0] + 0.36, ZR))
    fond = fond.intersection(Point(c).buffer(K.R_ARCHE - C, quad_segs=48))
    fond = fond.difference(section_essieu(c[0]).buffer(2 * C, join_style='mitre'))
    m = prisme_y(arc, K.Y_FOND_ARCHE + C, 0.88) + prisme_y(fond, K.Y_FOND_ARCHE + C, K.Y_FOND_ARCHE + C + 0.016)
    return m if sy > 0 else m.mirror([0, 1, 0])


# ---- roues ------------------------------------------------------------------------------------------------------------
R_PNEU, R_JANTE, R_CAVE = ZR, 0.268, 0.222


def _tour(profil):
    """profil (rayon, cote axiale) tourne autour de l'axe de roue (porte par y)."""
    m = Manifold.revolve(cs(profil), 96)
    return m.transform(np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0]], float))


def _plan_roue():
    """face de jante relevee sur le plan : repere (x vers l'avant, z)."""
    rings = [Polygon([(-u, v) for u, v in r]).buffer(0) for r in PLAN['roue']['face']]
    etoile = rings[0]
    for r in rings[1:]:
        etoile = etoile.symmetric_difference(r)
    o = Point(0, 0)
    S = etoile.union(o.buffer(R_JANTE, quad_segs=48).difference(o.buffer(0.250, quad_segs=48)))
    S = S.union(o.buffer(0.076, quad_segs=24)).intersection(o.buffer(R_JANTE, quad_segs=48))
    return S.buffer(0.002).buffer(-0.002).simplify(0.0006)


def roue(sx, sy):
    """les quatre pieces d'une roue, en place : pneu, disque, etrier, jante. sx : +1 avant ; sy : +1 gauche."""
    f = LARG / 2                                           # face exterieure
    yc = Y_ROUE[sx]
    f_jante, f_cave = f - 0.020, f - 0.072
    ch = 0.025
    pneu = _tour(Polygon([(0, -f), (R_PNEU - ch, -f), (R_PNEU, -f + ch), (R_PNEU, f - ch), (R_PNEU - ch, f), (0, f)]))
    for a in (-0.052, 0.0, 0.052):                         # sculptures
        pneu = pneu - _tour(box(R_PNEU - 0.012, a - 0.006, R_PNEU + 0.05, a + 0.006))
    pneu = pneu - _tour(box(0.292, f - 0.006, 0.298, f + 0.05))                      # filet de flanc
    pneu = pneu - cyl((0, f_jante, 0), (0, f + 0.05, 0), R_JANTE + C, 96)
    pneu = pneu - cyl((0, f_cave, 0), (0, f_jante + 0.001, 0), R_CAVE, 96)
    pneu = pneu + cyl((0, f_cave - 0.001, 0), (0, f_jante, 0), 0.050) + cyl((0, f_jante - 0.001, 0), (0, f - 0.002, 0), 0.030)
    t = 140.0 if sx > 0 else 40.0                          # etrier : arriere-haut a l'avant, avant-haut a l'arriere
    u = np.array([np.cos(np.radians(t)), 0, np.sin(np.radians(t))])
    axe_p = u * 0.1425
    pion_e = cyl(axe_p + [0, f_cave - 0.001, 0], axe_p + [0, f_cave + 0.027, 0], 0.020, 28)
    pneu = pneu + pion_e
    emb = section_essieu(0.0, 0.0).buffer(C, join_style='mitre')
    pneu = pneu - prisme_y(emb, -f - 0.01, -f + PROF_MOYEU)
    etrier = prisme_y(secteur((0, 0), 0.112, 0.175, t - 26, t + 26), f_cave, f_cave + 0.045)
    etrier = etrier - cyl(axe_p + [0, f_cave - 0.01, 0], axe_p + [0, f_cave + 0.030, 0], 0.020 + C, 28)
    o = Point(0, 0)
    D = o.buffer(0.155, quad_segs=40).difference(o.buffer(0.050 + C, quad_segs=24))
    D = D.difference(secteur((0, 0), 0.108, 0.2, t - 27.5, t + 27.5))
    disque = prisme_y(D, f_cave, f_cave + 0.020)
    for k in range(12):                                    # rainures du disque
        a = np.radians(k * 30 + 15)
        if abs((k * 30 + 15 - t + 180) % 360 - 180) < 36:
            continue
        v = np.array([np.cos(a), np.sin(a)])
        w = np.array([-v[1], v[0]])
        r = Polygon([v * 0.075 - w * 0.004, v * 0.135 - w * 0.004, v * 0.135 + w * 0.004, v * 0.075 + w * 0.004])
        disque = disque - prisme_y(r, f_cave + 0.014, f_cave + 0.03)
    S = _plan_roue()
    jante = prisme_y(S, f_jante, f + 0.004)
    jante = jante + prisme_y(o.buffer(R_JANTE, quad_segs=48).difference(o.buffer(0.252, quad_segs=48)), f + 0.003, f + 0.008)
    jante = jante + cyl((0, f + 0.003, 0), (0, f + 0.012, 0), 0.052)
    for k in range(5):                                     # ecrous
        a = np.radians(90 + 72 * k)
        c = np.array([0.064 * np.cos(a), 0, 0.064 * np.sin(a)])
        jante = jante - cyl(c + [0, f - 0.002, 0], c + [0, f + 0.03, 0], 0.008, 16)
    jante = jante - cyl((0, f_jante - 0.01, 0), (0, f_jante + 0.020, 0), 0.030 + C)
    out = {'pneu': pneu, 'disque': disque, 'etrier': etrier, 'jante': jante}
    for k, m in out.items():
        m = I.garder(m, k, verbeux=False)
        m = m.translate([sx * XA, yc, ZR])
        out[k] = m if sy > 0 else m.mirror([0, 1, 0])
    return out


# ---- retroviseurs et antenne ----------------------------------------------------------------------------------------
Z_RETRO_BAS = 0.957                                        # fond plat du retroviseur (face d'impression)
X_TENON_RETRO, Z_TENON_RETRO = 0.670, 0.9685               # tenon : a l'angle avant de la vitre


def retroviseur(caisse):
    """retroviseur gauche d'apres les trois vues du plan : la coque est le volume commun aux contours de face, de profil
    et de dessus ; le pied rejoint l'angle avant de la vitre, avec un tenon qui traverse le vitrage jusque dans la
    caisse. Fond plat : il s'imprime debout, sans support, le tenon pose sur le plateau. Renvoie (piece, logement, sens
    de retrait) pour le cote gauche ; le logement est a percer dans la caisse ET dans le vitrage."""
    fenetre = box(0.838, 0.9, 1.2, 1.2)
    face = I.forme('retro_face', joint=0.012).intersection(fenetre)
    jour = face.difference(I.forme('retro_face', joint=0.002)).intersection(box(0.87, 0.97, 1.03, 1.0))
    profil = I.forme('retro_profil', joint=0.004)
    dessus = I.forme('retro_dessus', joint=0.002)
    coque = prisme_y_x(face, 0.50, 0.80) ^ prisme_y(profil, 0.80, 1.06) ^ prisme_z(dessus, 0.90, 1.16)
    coque = coque ^ Manifold.cube([0.3, 0.4, 0.3]).translate([0.568, 0.75, Z_RETRO_BAS])       # dos et fond plats
    # miroir en creux (0,6 mm) et bande du repetiteur gravee (0,4 mm) sur le devant
    coque -= prisme_y_x(face.buffer(-0.014).intersection(box(0.85, 0.968, 1.2, 1.2)), 0.55, 0.580)
    coque -= prisme_y_x(I.forme('retro_bande').union(jour.buffer(0.001)), 0.55, 0.85) - coque.translate([-0.008, 0, 0])
    # pied : de la coque a la vitre, dessous arriere en pente
    pts = [(x, y, z) for x, y, z0, z1 in ((0.585, 0.852, Z_RETRO_BAS, 0.986), (0.705, 0.852, Z_RETRO_BAS, 0.986),
                                          (0.640, 0.765, Z_RETRO_BAS, 0.982), (0.766, 0.765, Z_RETRO_BAS, 0.976))
           for z in (z0, z1)]
    m = (coque + Manifold.hull_points(pts)) - caisse
    # tenon en losange, droit selon y, traversant le vitrage
    S = I.Surface(caisse)
    H, _, _ = S.toucher(np.array([(X_TENON_RETRO, 0, Z_TENON_RETRO)]), (0, 1, 0))
    A = H[0]
    n = np.array([0.0, 1.0, 0.0])
    demi = 0.0145
    ten = losange(A + n * 0.012, A - n * 0.062, demi, (1, 0, 0), (0, 0, 1))
    log = losange(A + n * 0.014, A - n * 0.066, demi + C * 1.42, (1, 0, 0), (0, 0, 1))
    ten = ten ^ Manifold.cube([0.2, 0.3, 0.1]).translate([0.57, 0.65, Z_RETRO_BAS])
    log = log ^ Manifold.cube([0.2, 0.3, 0.1]).translate([0.57, 0.65, Z_RETRO_BAS - C])
    return I.garder(m + ten, 'retroviseur'), log, n


def prisme_y_x(g, x0, x1):
    """contour (y, z) extrude de x0 a x1."""
    m = Manifold.extrude(cs(g), float(x1 - x0))
    return m.transform(np.array([[0, 0, 1, float(x0)], [1, 0, 0, 0], [0, 1, 0, 0]], float))


def antenne(caisse):
    """antenne de toit : profil plat de 1,8 mm (imprimee couchee), pied et tenon en losange."""
    prof = unary_union([Polygon([(-1.135, 1.370), (-1.252, 1.370), (-1.262, 1.428), (-1.205, 1.432)]),
                        Polygon([(-1.205, 1.405), (-1.250, 1.405), (-1.384, 1.672), (-1.362, 1.682)])])
    m = prisme_y(prof, -0.018, 0.018) - caisse
    S = I.Surface(caisse)
    H, _, _ = S.toucher(np.array([(-1.19, 0, 0)]), (0, 0, 1))
    zs = H[0][2]
    ten = losange((-1.19, 0, zs + 0.012), (-1.19, 0, zs - 0.045), 0.0165, (1, 0, 0), (0, 1, 0))
    log = losange((-1.19, 0, zs + 0.012), (-1.19, 0, zs - 0.049), 0.0165 + C * 1.42, (1, 0, 0), (0, 1, 0))
    return I.garder(m + ten, 'antenne'), log


# ---- socle ------------------------------------------------------------------------------------------------------------
def texte(s, hauteur, centre, gras=True):
    """contour shapely d'un texte (hauteur des capitales = hauteur), centre sur 'centre'."""
    fp = FontProperties(family='DejaVu Sans', weight='bold' if gras else 'normal')
    tp = TextPath((0, 0), s, size=1.0, prop=fp)
    g = None
    for r in tp.to_polygons():
        if len(r) < 3:
            continue
        p = Polygon(r).buffer(0)
        g = p if g is None else g.symmetric_difference(p)
    x0, y0, x1, y1 = g.bounds
    k = hauteur / 0.729                                    # hauteur de capitale de DejaVu
    g = shapely.affinity.scale(g, k, k, origin=(0, 0))
    x0, y0, x1, y1 = g.bounds
    return shapely.affinity.translate(g, centre[0] - (x0 + x1) / 2, centre[1] - (y0 + y1) / 2)


Z_SOCLE = (-0.064, 0.016)


def socle():
    """socle noir de 4 mm : les pneus s'asseyent dans quatre creux de 0,8 mm ; marquage Nexform sur le devant."""
    P = box(-2.285, -1.040, 2.415, 1.230).buffer(-0.12).buffer(0.12, quad_segs=12)
    m = prisme_z(P, *Z_SOCLE)
    for sx in (1, -1):
        for sy in (1, -1):
            y = sy * Y_ROUE[sx]
            creux = cyl((sx * XA, y - LARG / 2 - C, ZR), (sx * XA, y + LARG / 2 + C, ZR), R_PNEU + C, 96)
            m = m - creux
    t = texte('NEXFORM 3D  ·  1:20', 0.095, (0.065, 1.095))
    # lisible depuis le cote gauche de la voiture : texte retourne vers +y
    t = shapely.affinity.rotate(t, 180, origin=(0.065, 1.095))
    m = m - prisme_z(t, Z_SOCLE[1] - 0.008, Z_SOCLE[1] + 0.05)
    return m
