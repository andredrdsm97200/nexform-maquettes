"""Releve les cotes du plan CCVision de la Megane RS (2020) : EPS -> donnees/plan.json.

Le plan (licence CCVision) n'est PAS versionne : seules les cotes relevees le sont. Pas de logo ni d'ecusson du
constructeur dans le releve (volontairement ignores).

Usage : python3 -I extraire_plan.py CHEMIN/plan.eps SORTIE/plan.json      (ghostscript requis)

Repere de sortie (metres reels, celui de carrosserie.py) : x vers l'avant, y vers la gauche, z vers le haut, sol z = 0,
origine au milieu de l'empattement. Vues : profil (x, z) vu de gauche ; dessus (x, y) ; face (y, z) ; dos (y, z).
"""
import json
import os
import struct
import subprocess
import sys
import tempfile

import numpy as np
import pymupdf
from shapely.geometry import Polygon

S = 94.4882                                  # points PDF par metre reel (le plan est au 1:30)
X_NEZ = 2.669 / 2 + 0.916                    # x du nez (carrosserie.py)

# origine de chaque vue sur la page (points) : calee sur les axes de roues (profil) et l'axe de symetrie (les autres)
VUES = {
    'profil': lambda P: np.column_stack([X_NEZ - (P[:, 0] - 38.26) / S, (397.34 - P[:, 1]) / S]),
    'dessus': lambda P: np.column_stack([X_NEZ - (450.28 - P[:, 0]) / S, (693.508 - P[:, 1]) / S]),
    'face': lambda P: np.column_stack([(P[:, 0] - 134.92) / S, (222.64 - P[:, 1]) / S]),
    'dos': lambda P: np.column_stack([(354.19 - P[:, 0]) / S, (222.64 - P[:, 1]) / S]),
}

# nom -> (vue, [numeros des traces dans le PDF]) ; contours remplis (anneaux)
FORMES = {
    'silhouette_profil': ('profil', [751]), 'silhouette_dessus': ('dessus', [0]),
    'silhouette_face': ('face', [1612]), 'silhouette_dos': ('dos', [1328]),
    # vitrage et toit
    'vitres_cote_cadre': ('profil', [803]), 'ceinture_av': ('profil', [785]), 'ceinture_ar': ('profil', [786]),
    'vitre_av': ('profil', [823]), 'vitre_porte_ar': ('profil', [821]), 'custode': ('profil', [822]),
    'montant_b': ('profil', [801]), 'sep_custode': ('profil', [802, 804]),
    'parebrise_cadre': ('dessus', [101]), 'parebrise_verre': ('dessus', [102]),
    'lunette_cadre': ('dessus', [103]), 'lunette_verre': ('dessus', [104]),
    'lunette_cadre_dos': ('dos', [1347]), 'lunette_verre_dos': ('dos', [1348]),
    'toit_noir': ('dessus', [40]), 'feu_stop_haut': ('dos', [1363]),
    'essuie_av': ('face', [1729, 1730]), 'essuie_ar': ('dos', [1358]),
    # retroviseur gauche (les trois vues)
    'retro_face': ('face', [1875, 1876, 1881]), 'retro_bande': ('face', [1881]),
    'retro_profil': ('profil', [824, 825, 826, 827]), 'retro_pied': ('profil', [828]),
    'retro_dessus': ('dessus', [143]),
    # flancs
    'ouie': ('profil', [845, 846]), 'ouie_lame': ('profil', [847]),
    'phare_cote': ('profil', [1311]), 'feu_cote': ('profil', [769, 770]),
    # avant (vue de face) : y > 0 = cote gauche de la voiture
    'phare_g': ('face', [1703]), 'phare_d': ('face', [1715]),
    'drl_g': ('face', [1706, 1707]), 'drl_d': ('face', [1718, 1719]),
    'sourcil_g': ('face', [1705]), 'sourcil_d': ('face', [1717]),
    'barrette_g': ('face', [1704]), 'barrette_d': ('face', [1716]),
    'optiques_g': ('face', [1709, 1710, 1711]), 'optiques_d': ('face', [1721, 1722, 1723]),
    'calandre_bandeau': ('face', [1697]), 'calandre': ('face', [1689, 1696, 1698, 1727, 1728]),
    'maille_calandre': ('face', [1690, 1692]),
    'prise_centre': ('face', [1662]), 'maille_centre': ('face', [1664]),
    'prise_g': ('face', [1666]), 'prise_d': ('face', [1672]),
    'maille_g': ('face', [1668]), 'maille_d': ('face', [1674]),
    'damier_g': ('face', [1675]), 'damier_d': ('face', [1677]),
    'lame_f1': ('face', [1669]), 'grille_basse': ('face', [1679]),
    'plaque_av': ('face', [1682]), 'sous_pare_chocs': ('face', [1641, 1650]),
    # arriere (vue de dos) : y > 0 = cote gauche de la voiture
    'feu_hayon_g': ('dos', [1450]), 'feu_hayon_d': ('dos', [1436]),
    'feu_aile_g': ('dos', [1451]), 'feu_aile_d': ('dos', [1437]),
    'feu_gris_g': ('dos', [1454, 1457]), 'feu_gris_d': ('dos', [1440, 1443]),
    'ouie_ar_g': ('dos', [1401]), 'ouie_ar_d': ('dos', [1391]),
    'catadioptre_g': ('dos', [1386]), 'catadioptre_d': ('dos', [1383]),
    'plaque_ar': ('dos', [1349]), 'poignee_hayon': ('dos', [1353]),
    'diffuseur': ('dos', [1346]), 'diffuseur_bas': ('dos', [1427]),
    'diffuseur_lame_g': ('dos', [1421]), 'diffuseur_lame_d': ('dos', [1418]),
    'diffuseur_ailettes': ('dos', [1423, 1424, 1425, 1426]),
    'echappement_cadre': ('dos', [1411]), 'echappement_fond': ('dos', [1413]),
    'echappement_sorties': ('dos', [1414, 1416]),
}
# traits (lignes de caisse a graver) : nom -> (vue, numero)
LIGNES = {
    'capot_haut': ('profil', 820), 'capot_bas': ('profil', 807), 'porte_av': ('profil', 842),
    'portes': ('profil', 788), 'montant_porte': ('profil', 806), 'montant_porte_haut': ('profil', 805),
    'bas_portes': ('profil', 789), 'ouie_trait': ('profil', 844), 'toit': ('profil', 858),
    'hayon_profil': ('profil', 859), 'hayon_bas': ('profil', 868), 'pare_chocs_av': ('profil', 764),
    'pare_chocs_ar': ('profil', 814), 'bas_ar': ('profil', 850),
    'poignee_av': ('profil', 793), 'poignee_ar': ('profil', 797),
    'arche_av': ('profil', 755), 'arche_ar': ('profil', 756), 'epaule': ('profil', 752), 'epaule_ar': ('profil', 765),
    'antenne': ('profil', 819),
}
ROUE = {'centre': (0.916, 0.3275), 'face': 1267, 'cercle': 1259, 'moyeu': 1255, 'disque': 1254}


def sous_traces(d, n=24):
    """decoupe un trace PDF en sous-traces (listes de points page)."""
    out, cur, dernier = [], [], None
    for it in d['items']:
        pts = []
        if it[0] == 'l':
            pts = [(it[1].x, it[1].y), (it[2].x, it[2].y)]
        elif it[0] == 'c':
            a, b, c, e = it[1:5]
            for t in np.linspace(0, 1, n):
                s = 1 - t
                pts.append((s ** 3 * a.x + 3 * s * s * t * b.x + 3 * s * t * t * c.x + t ** 3 * e.x,
                            s ** 3 * a.y + 3 * s * s * t * b.y + 3 * s * t * t * c.y + t ** 3 * e.y))
        elif it[0] == 're':
            r = it[1]
            pts = [(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1), (r.x0, r.y0)]
        elif it[0] == 'qu':
            q = it[1]
            pts = [(q.ul.x, q.ul.y), (q.ur.x, q.ur.y), (q.lr.x, q.lr.y), (q.ll.x, q.ll.y), (q.ul.x, q.ul.y)]
        if not pts:
            continue
        if dernier is not None and np.hypot(pts[0][0] - dernier[0], pts[0][1] - dernier[1]) > 0.02:
            out.append(np.array(cur))
            cur = []
        cur += pts
        dernier = pts[-1]
    if cur:
        out.append(np.array(cur))
    return out


def anneaux(D, vue, numeros, tol=0.0025):
    res = []
    for k in numeros:
        for a in sous_traces(D[k]):
            if len(a) < 3:
                continue
            p = Polygon(VUES[vue](a))
            if p.area < 2e-5:
                continue
            q = p.simplify(tol, preserve_topology=True)
            res.append([[round(float(x), 4), round(float(y), 4)] for x, y in q.exterior.coords[:-1]])
    return res


def ligne(D, vue, k, tol=0.002):
    res = []
    for a in sous_traces(D[k]):
        if len(a) < 2:
            continue
        Q = VUES[vue](a)
        garde = [Q[0]]
        for p in Q[1:]:
            if np.linalg.norm(p - garde[-1]) > tol * 3:
                garde.append(p)
        if np.linalg.norm(Q[-1] - garde[-1]) > 1e-6:
            garde.append(Q[-1])
        res.append([[round(float(x), 4), round(float(y), 4)] for x, y in garde])
    return res


def pdf_depuis_eps(eps, dossier):
    data = open(eps, 'rb').read()
    if data[:4] == b'\xc5\xd0\xd3\xc6':                      # EPS « DOS » : on ne garde que la partie PostScript
        debut, longueur = struct.unpack('<II', data[4:12])
        data = data[debut:debut + longueur]
    ps = os.path.join(dossier, 'plan.ps')
    open(ps, 'wb').write(data)
    pdf = os.path.join(dossier, 'plan.pdf')
    subprocess.run(['gs', '-q', '-dSAFER', '-dBATCH', '-dNOPAUSE', '-dEPSCrop', '-sDEVICE=pdfwrite',
                    '-sOutputFile=' + pdf, ps], check=True)
    return pdf


def main(eps, sortie):
    with tempfile.TemporaryDirectory() as tmp:
        doc = pymupdf.open(pdf_depuis_eps(eps, tmp))
        page = doc[0]
        D = page.get_drawings()
        if len(D) != 1889 or abs(page.rect.width - 451.27) > 0.5:
            sys.exit(f'Plan inattendu ({len(D)} traces, page {page.rect}) : les numeros de traces ne correspondent plus.')
        out = {'origine': 'Plan CCVision Rena_929, Renault Megane RS (2020), 1:30 : cotes relevees, plan non versionne',
               'formes': {}, 'lignes': {}}
        for nom, (vue, nums) in FORMES.items():
            tol = 0.0015 if nom.startswith('silhouette') else 0.0025
            out['formes'][nom] = {'vue': vue, 'anneaux': anneaux(D, vue, nums, tol)}
        for nom, (vue, k) in LIGNES.items():
            out['lignes'][nom] = {'vue': vue, 'traits': ligne(D, vue, k)}
        c = np.array(ROUE['centre'])
        roue = {}
        for nom in ('face', 'cercle', 'moyeu', 'disque'):
            an = []
            for a in sous_traces(D[ROUE[nom]], 32):
                if len(a) < 3:
                    continue
                d = VUES['profil'](a)                         # (x, z)
                u = -(d[:, 0] - (X_NEZ - c[0]))               # u : vers l'arriere de la voiture (droite de l'image)
                v = d[:, 1] - c[1]
                p = Polygon(np.column_stack([u, v])).simplify(0.0012)
                an.append([[round(float(x), 4), round(float(y), 4)] for x, y in p.exterior.coords[:-1]])
            roue[nom] = an
        out['roue'] = roue
    json.dump(out, open(sortie, 'w'), separators=(',', ':'))
    print(f"{len(out['formes'])} formes, {len(out['lignes'])} lignes -> {sortie} ({os.path.getsize(sortie) // 1024} ko)")


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]))
