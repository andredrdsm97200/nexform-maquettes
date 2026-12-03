"""La carrosserie habillee : toutes les pieces rapportees, decoupees dans la coque d'apres le plan, puis les lignes
de portes, de capot et de hayon gravees."""
import numpy as np
from manifold3d import Manifold, JoinType, OpType
from shapely.geometry import Polygon, LineString, box
from shapely.ops import unary_union

import coque as K
import inserts as I
from inserts import forme, formes, encastrer, enfant, graver, creuser, relief, prisme_vue, MM

PLAN = K.PLAN
X = K.X


def anneau(nom, i=0):
    r = PLAN['formes'][nom]['anneaux'][i]
    return LineString(r + r[:1])


def anneaux(nom):
    return [anneau(nom, i) for i in range(len(PLAN['formes'][nom]['anneaux']))]


def maille(nom, retrait=0.0036):
    """cellules de la maille du plan, retrecies pour laisser des cloisons imprimables (~0,55 mm). Les grands anneaux
    sont les cadres de l'ensemble (un par cote) : ils sont ecartes."""
    ps = formes(nom)
    cellule = np.median([p.area for p in ps])
    return unary_union([p.buffer(-retrait, join_style='mitre') for p in ps if p.area < 4 * cellule])


def rive(marge, d0, d1):
    """(vue de dessus) bande |y| <= rive du toit - marge entre d0 et d1."""
    ds = np.linspace(d0, d1, 80)
    y = np.array([K.YC(d) - marge for d in ds])
    return Polygon(np.r_[np.column_stack([X(ds), y]), np.column_stack([X(ds[::-1]), -y[::-1]])])


class Habillage:
    def __init__(self, verbeux=True):
        self.verbeux = verbeux
        self.corps = K.caisse()
        self.origine = I.Surface(self.corps)                 # forme nue : tous les contours sont releves dessus
        self.pieces = []                                     # dans l'ordre de pose

    def piece(self, contours, nom, couleur, label, prof_mm, **kw):
        self.corps, p, logement = encastrer(self.corps, contours, nom, couleur, label, prof_mm * MM,
                                            surface=self.origine, verbeux=self.verbeux, **kw)
        self.pieces.append(p)
        return p, logement

    def paire(self, contours, nom, couleur, label, prof_mm, finir=None, f=False, **kw):
        """piece gauche d'apres le plan, piece droite par symetrie ; finir(piece) -> liste d'enfants ; f : nom
        feminin."""
        p, logement = self.piece(contours, nom + '_g', couleur, label + ' gauche', prof_mm, **kw)
        petits = finir(p) if finir else []
        self.pieces += petits
        self.corps = self.corps - logement.mirror([0, 1, 0])
        q = p.miroir(nom + '_d', label + (' droite' if f else ' droit'))
        self.pieces.append(q)
        for e in petits:
            g = e.miroir(e.nom[:-2] + '_d', e.label.replace('gauche', 'droit'))
            g.parent = q.nom
            self.pieces.append(g)
        return p, q


def construire(verbeux=True):
    H = Habillage(verbeux)

    # ---- toit et vitrages ----------------------------------------------------------------------------------------
    H.piece([('dessus', forme('toit_noir'))], 'toit', 'noir', 'Toit noir', 1.4, d=(0, 0, 1))

    pb, _ = H.piece([('dessus', forme('parebrise_cadre').intersection(rive(0.008, 0.9, 2.2)))], 'pare_brise',
                    'vitre', 'Pare-brise', 1.6, sym=True)
    graver(pb, [('dessus', anneau('parebrise_verre'))], 0.5, 0.4)
    relief(pb, 'face', unary_union(formes('essuie_av')), 0.5)

    zl = box(-0.575, 0.9, 0.575, 1.232)
    lu, _ = H.piece([('dos', forme('lunette_cadre_dos').intersection(zl))], 'lunette', 'vitre', 'Lunette arrière',
                    1.6, sym=True)
    verre = forme('lunette_verre_dos').intersection(zl.buffer(-0.01))
    graver(lu, [('dos', LineString(verre.exterior.coords))], 0.5, 0.4)
    relief(lu, 'dos', unary_union(formes('essuie_ar')), 0.5)

    H.piece([('dos', forme('feu_stop_haut'))], 'feu_stop', 'rouge', 'Troisième feu stop', 0.9, d=(-1, 0, 0))

    vitrage = forme('vitres_cote_cadre', 'ceinture_av', 'ceinture_ar', 'vitre_av', 'montant_b', 'vitre_porte_ar',
                    'sep_custode', 'custode', joint=0.004)

    def fin_vitres(p):
        graver(p, [('gauche', anneau('vitre_av')), ('gauche', anneau('vitre_porte_ar')),
                   ('gauche', anneau('custode'))], 0.5, 0.4)
        return []
    H.paire([('gauche', vitrage)], 'vitres', 'vitre', 'Vitrage latéral', 1.6, finir=fin_vitres)

    # ---- face avant ----------------------------------------------------------------------------------------------
    def fin_phare(p):
        graver(p, [('face', a) for a in anneaux('optiques_g')], 0.45, 0.4)
        drl = enfant(p, [('face', forme('drl_g', joint=0.003).buffer(0.0052, join_style='mitre', mitre_limit=1.4))], 'drl_g', 'blanc',
                     'Feu de jour gauche', 1.0 * MM, verbeux=verbeux)
        return [drl]
    H.paire([('face', forme('phare_g')), ('gauche', forme('phare_cote'))], 'phare', 'fume', 'Phare', 2.2,
            finir=fin_phare)

    cal, _ = H.piece([('face', forme('calandre', joint=0.022))], 'calandre', 'noir', 'Calandre', 2.0, sym=True)
    creuser(cal, 'face', maille('maille_calandre'), 0.5)
    H.piece([('face', forme('calandre_bandeau').buffer(0.004, join_style='mitre', mitre_limit=1.4))], 'bandeau', 'noir',
            'Bandeau de calandre', 1.5, sym=True, mini=0.6)

    # lame F1 en trois parties : le milieu droit devant, les deux coins rentres chacun selon son orientation
    lame = forme('lame_f1')
    H.piece([('face', lame.intersection(box(-0.449, 0, 0.449, 1)))], 'lame_f1', 'gris', 'Lame F1', 2.0, d=(1, 0, 0))
    H.paire([('face', lame.intersection(box(0.451, 0, 1, 1)))], 'lame_coin', 'gris', 'Coin de lame F1', 1.8,
            horizontal=True)
    gb, _ = H.piece([('face', forme('grille_basse'))], 'grille_basse', 'noir', 'Grille basse', 2.2, d=(1, 0, 0))
    graver(gb, [('face', LineString([(s * 0.276, z), (s * 0.55, z)])) for z in (0.327, 0.349, 0.371) for s in (-1, 1)],
           0.45, 0.4)
    plaque = box(-0.262, 0.25, 0.262, 0.45).intersection(forme('grille_basse'))
    H.pieces.append(enfant(gb, [('face', plaque)], 'plaque_av', 'blanc', 'Plaque avant', 1.0 * MM, verbeux=verbeux))

    pc, _ = H.piece([('face', forme('prise_centre'))], 'prise_centre', 'noir', 'Prise d\'air centrale', 2.0,
                    d=(1, 0, 0))
    creuser(pc, 'face', maille('maille_centre'), 0.5)

    def fin_prise(p):
        creuser(p, 'face', maille('maille_g').difference(forme('damier_g').buffer(0.009)), 0.5)
        dm = enfant(p, [('face', forme('damier_g'))], 'damier_g', 'blanc', 'Damier lumineux gauche', 1.1 * MM,
                    verbeux=verbeux)
        return [dm]
    H.paire([('face', forme('prise_g'))], 'prise', 'noir', 'Prise d\'air', 2.0, finir=fin_prise,
            horizontal=True, f=True)

    # ---- flancs --------------------------------------------------------------------------------------------------
    H.paire([('gauche', forme('ouie_lame'))], 'lame_aile', 'gris', 'Insert d\'aile', 1.2)
    H.paire([('gauche', forme('ouie', joint=0.004))], 'ouie', 'noir', 'Ouïe d\'aile', 1.5, f=True)

    # ---- poupe ---------------------------------------------------------------------------------------------------
    # le feu arriere se coupe comme sur la voiture : partie sur le hayon, partie sur l'aile (chacune rentre selon sa
    # propre orientation) ; les reglettes grises sont creusees
    def fin_reglette(i):
        def finir(p):
            creuser(p, 'dos', formes('feu_gris_g')[i], 0.4)
            return []
        return finir
    H.paire([('dos', forme('feu_hayon_g', joint=0.003))], 'feu_hayon', 'rouge', 'Feu de hayon', 2.0,
            finir=fin_reglette(0))
    H.paire([('dos', forme('feu_aile_g', joint=0.003).difference(forme('feu_hayon_g', joint=0.003))),
             ('gauche', forme('feu_cote', joint=0.01))], 'feu_aile', 'rouge', 'Feu d\'aile', 2.0, finir=fin_reglette(1))
    H.paire([('dos', forme('ouie_ar_g'))], 'ouie_ar', 'noir', 'Ouïe de pare-chocs', 1.6, f=True)
    H.paire([('dos', forme('catadioptre_g'))], 'catadioptre', 'rouge', 'Catadioptre', 1.4)
    H.piece([('dos', forme('plaque_ar'))], 'plaque_ar', 'blanc', 'Plaque arrière', 1.2, d=(-1, 0, 0))
    diffuseur(H)
    lignes_de_caisse(H)
    H.corps = I.garder(H.corps, 'caisse', verbeux=verbeux)
    # ordre de pose (celui de la notice) : la piece qui passerait sinon sous sa voisine arrive avant elle
    avancer(H.pieces, 'calandre', 'phare_g')
    for nom, avant in (('lame_coin_g', 'lame_f1'), ('lame_coin_d', 'lame_f1'), ('feu_aile_g', 'feu_hayon_g'),
                       ('feu_aile_d', 'feu_hayon_g')):
        avancer(H.pieces, nom, avant)
    return H


def avancer(pieces, nom, avant):
    """deplace la piece 'nom' (et ses enfants) juste avant la piece 'avant'."""
    bloc = [p for p in pieces if p.nom == nom or p.parent == nom]
    for p in bloc:
        pieces.remove(p)
    i = next(k for k, p in enumerate(pieces) if p.nom == avant)
    pieces[i:i] = bloc


def diffuseur(H):
    """diffuseur gris fonce : encastre dans le pare-chocs et prolonge sous la caisse ; lames, sortie d'echappement."""
    g = forme('diffuseur', 'diffuseur_bas', joint=0.004)
    haut = g.intersection(box(-1, 0.2505, 1, 1))
    avant = H.corps
    R, Q, h = I.region(H.origine, [('dos', haut)], d=(-1, 0, 0))
    x_dos = -(h.max() - 0.0)                                 # point le plus recule (x negatif)
    h0 = np.percentile(h, 0.5) - 2.6 * MM
    h1 = h.max() + 0.03
    corps_dif = avant ^ I.prisme(R, Q, h0, h1)
    H.corps = avant - I.prisme(R, Q.buffer(I.C), h0 - I.C, h1 + 0.06)
    # jupe sous la caisse : contour vu de dos sous z = 0,25, profil bas de la vue de cote
    bas = g.intersection(box(-1, 0.0, 1, 0.2515))
    sil = Polygon(PLAN['formes']['silhouette_profil']['anneaux'][0]).buffer(0)
    cote = sil.intersection(box(-2.3, 0.1, -1.80, 0.40)).union(box(-2.092, 0.2, -1.80, 0.2515))
    jupe = prisme_vue('dos', bas.buffer(0.0005), 1.80, 2.095) ^ prisme_vue('gauche', cote, -1.0, 1.0)
    jupe = jupe - Manifold.cube([0.6, 2.2, 0.05]).translate([-h0 - 0.0005, -1.1, 0.2500 - I.C])
    jupe = jupe ^ Manifold.cube([3, 3, 0.2498 - 0.1]).translate([-3, -1.5, 0.1])
    # la jupe ne deborde pas du contour du bas de caisse (coins arrondis du pare-chocs), a 0,15 mm pres
    contour = avant.slice(0.262).offset(0.003, JoinType.Round)
    jupe = jupe ^ Manifold.extrude(contour, 0.30).translate([0, 0, 0.05])
    # ce qui depasse en avant du dos du diffuseur devient une lame a part (pieces.lame_arriere) : le diffuseur
    # s'imprime ainsi a plat sur son dos, sans support
    avant_dos = Manifold.cube([3, 3, 1]).translate([-h0 + I.C, -1.5, 0])
    H.jupe_avant = jupe ^ avant_dos
    H.dif_dos = -h0
    jupe = jupe - Manifold.cube([3, 3, 1]).translate([-h0, -1.5, 0])
    # pont de soudure entre la jupe et la partie encastree (a l'interieur des deux)
    pont = Manifold.cube([-h0 - 0.003 + 2.06, 1.0, 0.0050]).translate([-2.06, -0.5, 0.2488])
    m = I.garder(corps_dif + jupe + pont, 'diffuseur', verbeux=H.verbeux)
    R = I.repere((-1, 0, 0))
    Qt = I.region(I.Surface(m), [('dos', g)], d=(-1, 0, 0))[1]
    dif = I.Piece('diffuseur', m, 'anthracite', 'Diffuseur', R[2], R, Qt, h0 - 0.05, h1)
    H.pieces.append(dif)
    H.dif_x0 = x_dos
    # lames grises
    for cote_, nom in (('g', 'lame_diffuseur_g'), ('d', 'lame_diffuseur_d')):
        p = enfant(dif, [('dos', forme('diffuseur_lame_' + cote_).intersection(box(-1, 0.236, 1, 1)))], nom, 'gris',
                   'Lame de diffuseur ' + ('gauche' if cote_ == 'g' else 'droite'), 1.1 * MM, verbeux=H.verbeux)
        H.pieces.append(p)
    relief(dif, 'dos', unary_union(formes('diffuseur_ailettes')), 0.8)
    ec = enfant(dif, [('dos', forme('echappement_cadre'))], 'echappement', 'gris', 'Sortie d\'échappement',
                2.0 * MM, verbeux=H.verbeux)
    ef = enfant(ec, [('dos', forme('echappement_fond'))], 'echappement_fond', 'noir', 'Fond d\'échappement',
                1.3 * MM, verbeux=H.verbeux)
    creuser(ef, 'dos', unary_union(formes('echappement_sorties')), 0.7)
    H.pieces += [ec, ef]


LIGNES = ('portes', 'porte_av', 'montant_porte', 'montant_porte_haut', 'bas_portes', 'poignee_av', 'poignee_ar',
          'capot_haut', 'capot_bas', 'hayon_profil', 'hayon_bas', 'pare_chocs_av', 'pare_chocs_ar', 'bas_ar')


def lignes_de_caisse(H):
    """portes, capot, hayon, pare-chocs et poignees graves dans la carrosserie (des deux cotes)."""
    blocs = []
    for nom in LIGNES:
        for t in PLAN['lignes'][nom]['traits']:
            blocs += I.sillon(H.origine, 'gauche', t, y_mini=0.45)
    gauche = Manifold.batch_boolean(blocs, OpType.Add)
    outil = gauche + gauche.mirror([0, 1, 0])
    for r in PLAN['formes']['poignee_hayon']['anneaux']:
        outil = outil + Manifold.batch_boolean(I.sillon(H.origine, 'dos', r + r[:1], 0.5), OpType.Add)
    H.corps = H.corps - outil
