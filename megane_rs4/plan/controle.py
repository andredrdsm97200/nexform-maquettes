"""Controles de la maquette assemblee : pieces etanches d'un seul tenant, aucun chevauchement, chaque piece se pose en
ligne droite dans l'ordre de montage (ligne de conduite, regle 1).

    python3 controle.py            (construit tout puis controle)
Unites des controles : mm imprimes (repere voiture divise par MM).
"""
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(ICI)), 'commun'))
import montage                                             # noqa: E402
from inserts import MM                                     # noqa: E402

SEUIL = 0.02                                               # mm3


def en_mm(m):
    return m.scale([1 / MM] * 3)


def controle(pieces, ordre, base, verbeux=True):
    """pieces : {nom: Manifold en metres} ; ordre : [(noms, direction)] ; base : noms en place au depart."""
    err = []
    P = {n: en_mm(m) for n, m in pieces.items()}
    for n, m in P.items():
        k = len(m.decompose())
        if k != 1:
            err.append(f'{n} : {k} morceaux')
    bbs = {n: np.array(m.bounding_box()) for n, m in P.items()}
    noms = list(P)
    inter = []
    for i, a in enumerate(noms):
        for b in noms[i + 1:]:
            if np.any(bbs[a][3:] < bbs[b][:3]) or np.any(bbs[b][3:] < bbs[a][:3]):
                continue
            v = (P[a] ^ P[b]).volume()
            if v > SEUIL:
                inter.append((a, b, round(v, 2)))
    print(f'interferences > 0,02 mm3 : {len(inter)}', inter[:20] if inter else '')
    poses = [montage.Pose(n, a, cone=True) for n, a in ordre]
    defauts, hors, oubli = montage.controle_pose(P, poses, base=base, verbeux=False)
    for noms_, a, info in defauts:
        print(f"  BLOQUE {noms_} dir {a} : recule {info['recul']} / {info['haut']} mm, {info['vol']} mm3 {info['qui'][:4]}")
    print(f'chemins de pose bloques : {len(defauts)}')
    if oubli:
        err.append('pieces oubliees dans l\'ordre de pose : ' + ', '.join(oubli))
    err += [f'chevauchement {a} / {b} : {v} mm3' for a, b, v in inter]
    err += [f'pose bloquee : {n}' for n, _, _ in defauts]
    print('ERREURS :', 'aucune' if not err else '')
    for e in err:
        print('  -', e)
    return err
