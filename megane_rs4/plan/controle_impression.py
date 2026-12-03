"""Chaque piece, posee comme elle s'imprimera (Bambu Lab A1, PLA, couches de 0,2 mm) :
- tient sur le plateau de 256 mm avec 8 mm de marge ;
- hors carrosserie (imprimee debout, supports dans les passages de roue et les logements), s'imprime sans support :
  couche par couche, aucun pont de plus de 8 mm et aucune matiere a plus de 1 mm de tout appui en porte-a-faux.

    python3 controle_impression.py         (sortie 1 si une piece ne passe pas)
"""
import os
import sys

import numpy as np
import shapely
from shapely.geometry import MultiPoint, Polygon

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from inserts import MM                                     # noqa: E402

PLATEAU, MARGE = 256.0, 8.0                                # mm
COUCHE = 0.2
PONT_MAXI = 8.0
PORTE_MAXI = 1.0
AVEC_SUPPORTS = ('caisse',)


def dessus(p):
    """direction (repere voiture) tournee vers le haut a l'impression."""
    if p.R is not None:                                    # pieces rapportees : a plat sur leur dos
        return p.R[2]
    if p.nom == 'antenne':                                 # couchee sur le cote
        return (0, 1, 0)
    if p.nom.startswith('essieu'):                         # couche sur sa face avant
        return (-1, 0, 0)
    if p.nom.startswith(('caisse', 'retroviseur', 'plancher', 'lame_arriere', 'bas_', 'socle')):
        return (0, 0, 1)                                   # debout sur leur fond plat
    return p.a                                             # pieces en miroir, passages et roues : sur leur dos


def posee(p):
    """la piece en mm imprimes, dans son orientation d'impression, posee sur le plateau (z = 0)."""
    u = np.asarray(dessus(p), float)
    u = u / np.linalg.norm(u)
    e1 = np.cross([0, 0, 1], u) if abs(u[2]) < 0.99 else np.array([1.0, 0, 0])
    e1 = e1 / np.linalg.norm(e1)
    R = np.array([e1, np.cross(u, e1), u])
    m = p.m.transform(np.column_stack([R, np.zeros(3)])).scale([1 / MM] * 3)
    return m.translate([0, 0, -m.bounding_box()[2]])


def emprise(m):
    """longueur, largeur (plus petit rectangle au sol) et hauteur en mm."""
    V = np.asarray(m.to_mesh().vert_properties)[:, :3]
    c = np.array(MultiPoint(V[:, :2]).minimum_rotated_rectangle.exterior.coords)
    a, b = np.linalg.norm(c[1] - c[0]), np.linalg.norm(c[2] - c[1])
    return max(a, b), min(a, b), np.ptp(V[:, 2])


def polygone(coupe):
    """contours emboites d'une tranche -> shapely (du plus grand au plus petit : les iles dans les trous restent)."""
    g = Polygon()
    anneaux = [Polygon(r) for r in coupe.to_polygons() if len(r) >= 3]
    for p in sorted(anneaux, key=lambda p: -p.area):
        g = g.union(p.buffer(0)) if shapely.is_ccw(p.exterior) else g.difference(p.buffer(0))
    return g


def appuis(m):
    """(plus long pont en mm, surface en porte-a-faux a plus de PORTE_MAXI de tout appui en mm2)."""
    zs = np.arange(COUCHE / 2, m.bounding_box()[5], COUCHE)
    avant = polygone(m.slice(zs[0]))
    pont, porte = 0.0, 0.0
    for z in zs[1:]:
        s = polygone(m.slice(z))
        zone = avant.buffer(COUCHE + 0.01, quad_segs=6)    # ce que la couche d'avant porte (45 degres)
        libre, tenu = s.difference(zone), s.intersection(zone)
        avant = s
        for u in getattr(libre, 'geoms', [libre]):
            if u.is_empty or u.area < 0.3:
                continue
            if u.boundary.intersection(tenu.buffer(0.03)).length > 0.85 * u.boundary.length:
                for r in (8.0, 6.0, 5.0, 4.0, 3.0, 2.0, 1.5, 1.0, 0.5):     # pont : tenu sur son pourtour
                    if not u.buffer(-r).is_empty:
                        pont = max(pont, 2 * r)
                        break
            else:
                loin = u.difference(tenu.buffer(PORTE_MAXI, quad_segs=6)).area
                if loin > 0.05:
                    porte = max(porte, loin)
    return pont, porte


def controle(L, verbeux=False):
    """L : pieces de maquette.construire(). Renvoie la liste des erreurs."""
    hors, supports, grand, pont_max = [], [], (0.0, ''), (0.0, '')
    for p in L:
        m = posee(p)
        a, b, h = emprise(m)
        grand = max(grand, (a, f'{p.nom} {a:.1f} x {b:.1f} x {h:.1f} mm'))
        if a > PLATEAU - 2 * MARGE or h > PLATEAU:
            hors.append(f'{p.nom} : {a:.1f} x {b:.1f} x {h:.1f} mm, trop grand pour le plateau')
        if p.nom in AVEC_SUPPORTS:
            continue
        pont, porte = appuis(m)
        pont_max = max(pont_max, (pont, p.nom))
        if verbeux:
            print(f'  {p.nom:18s} {a:6.1f} x {b:5.1f} x {h:5.1f}  pont {pont:g} mm  porte-a-faux {porte:.1f} mm2')
        if pont > PONT_MAXI or porte > 0:
            supports.append(f'{p.nom} : pont {pont:g} mm, porte-a-faux {porte:.1f} mm2')
    print(f'  plus grande piece : {grand[1]} ; plus long pont : {pont_max[0]:g} mm ({pont_max[1]})')
    print(f'pieces hors plateau : {len(hors)}')
    print(f'pieces qui demanderaient un support (hors carrosserie) : {len(supports)}')
    for e in hors + supports:
        print('  -', e)
    return hors + supports


if __name__ == '__main__':
    import maquette as M
    sys.exit(1 if controle(M.construire(), verbeux=True) else 0)
