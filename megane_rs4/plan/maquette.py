"""La maquette complete : carrosserie habillee (habillage.py) et pieces ajoutees (pieces.py), logements perces et ordre
de montage. Repere voiture en metres reels (1 mm imprime = 0,02 m).

    python3 maquette.py          construit et controle la maquette assemblee
"""
import os
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

import coque as K                                          # noqa: E402
import controle                                            # noqa: E402
import habillage as HB                                     # noqa: E402
import inserts as I                                        # noqa: E402
import pieces as PC                                        # noqa: E402

LISSAGE = 0.00012                                          # m reels (0,006 mm imprime)
COULEURS = {'carrosserie': (238, 200, 24), 'noir': (28, 28, 30), 'vitre': (24, 30, 40), 'rouge': (176, 20, 26),
            'blanc': (236, 236, 232), 'gris': (170, 174, 178), 'fume': (74, 76, 82), 'anthracite': (58, 60, 64),
            'argent': (196, 199, 204)}


def construire(verbeux=False):
    """renvoie (liste de Piece dans l'ordre de montage, dont la carrosserie en premier)."""
    H = HB.construire(verbeux)
    nue = K.caisse()
    dessous = PC.contour_dessous(nue)
    corps = H.corps
    P = []

    def ajoute(nom, m, couleur, label, a, parent=None):
        P.append(I.Piece(nom, m, couleur, label, a, parent=parent))

    # retroviseurs et antenne
    retro, log, n = PC.retroviseur(nue)
    logs = log + log.mirror([0, 1, 0])
    corps = corps - logs
    for q in H.pieces:                                     # le tenon traverse aussi le vitrage
        if q.nom.startswith('vitres_'):
            q.m = I.garder(q.m - logs, q.nom, verbeux=verbeux)
    ajoute('retroviseur_g', retro, 'noir', 'Rétroviseur gauche', n)
    ajoute('retroviseur_d', retro.mirror([0, 1, 0]), 'noir', 'Rétroviseur droit', n * [1, -1, 1])
    ant, log = PC.antenne(nue)
    corps = corps - log
    ajoute('antenne', ant, 'noir', 'Antenne', (0, 0, 1))
    # essieux, plancher, bas de caisse (voiture retournee)
    for sx, n, lab in ((1, 'essieu_av', 'Essieu avant'), (-1, 'essieu_ar', 'Essieu arrière')):
        corps = corps - PC.logement_essieu(sx)
        ajoute(n, PC.essieu(sx), 'noir', lab, (0, 0, -1))
    for x, y in PC.PIONS_PLANCHER:
        for sy in (1, -1):
            corps = corps - PC.trou(x, sy * y, PC.R_PION)
    ajoute('plancher', PC.plancher(dessous), 'noir', 'Plancher et lame avant', (0, 0, -1))
    lame, pions = PC.lame_arriere(H.jupe_avant)
    for x, y in pions:
        corps = corps - PC.trou(x, y, PC.R_PION_LAME)
    ajoute('lame_arriere', lame, 'anthracite', 'Lame sous diffuseur', (0, 0, -1))
    for sy, c, lab in ((1, 'g', 'gauche'), (-1, 'd', 'droit')):
        for x in PC.PIONS_BAS:
            corps = corps - PC.trou(x, sy * PC.Y_PION_BAS, PC.R_PION_BAS)
        ajoute('bas_' + c, PC.bas_de_caisse(dessous, sy), 'carrosserie', 'Bas de caisse ' + lab, (0, 0, -1))
    # passages de roue puis roues
    ROUES = (('avg', 1, 1, 'avant gauche'), ('avd', 1, -1, 'avant droite'), ('arg', -1, 1, 'arrière gauche'),
             ('ard', -1, -1, 'arrière droite'))
    for c, sx, sy, lab in ROUES:
        lab_p = lab.replace('droite', 'droit')
        ajoute('passage_' + c, PC.passage(sx, sy), 'noir', 'Passage de roue ' + lab_p, (0, sy, 0))
    for c, sx, sy, lab in ROUES:
        r = PC.roue(sx, sy)
        ajoute('pneu_' + c, r['pneu'], 'noir', 'Pneu ' + lab.replace('droite', 'droit'), (0, sy, 0))
        ajoute('disque_' + c, r['disque'], 'gris', 'Disque de frein ' + lab.replace('droite', 'droit'), (0, sy, 0),
               'pneu_' + c)
        ajoute('etrier_' + c, r['etrier'], 'rouge', 'Étrier ' + lab.replace('droite', 'droit'), (0, sy, 0),
               'pneu_' + c)
        ajoute('jante_' + c, r['jante'], 'argent', 'Jante ' + lab, (0, sy, 0), 'pneu_' + c)
    ajoute('socle', PC.socle(), 'noir', 'Socle', (0, 0, -1))
    corps = I.garder(corps, 'caisse', verbeux=True)
    caisse = I.Piece('caisse', corps, 'carrosserie', 'Carrosserie', (0, 0, 1))
    L = [caisse] + H.pieces + P
    for p in L:                                            # eclats de calcul : facettes fusionnees a 0,006 mm pres
        p.m = I.garder(p.m.simplify(LISSAGE), p.nom, verbeux=False)
    return L


if __name__ == '__main__':
    t = time.time()
    L = construire()
    print('construit en %.0f s : %d pieces' % (time.time() - t, len(L)))
    P = {p.nom: p.m for p in L}
    ordre = [(p.nom, p.a) for p in L[1:]]
    err = controle.controle(P, ordre, ['caisse'])
    sys.exit(1 if err else 0)
