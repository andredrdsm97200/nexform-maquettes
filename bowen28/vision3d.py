"""Artefact de vision 3D du Bowen 28 : a faire valider par Andre AVANT le kit d'impression, la notice et la marina
(consigne du projet du 25 novembre 2026).

  - page : vision3d.html (la visionneuse de l'Elliott 52 : vues, vue eclatee, socle, fiche d'une piece au toucher,
    carnet de demandes de modification et bouton de validation dans la base de l'artefact ; sans option de voiles) ;
  - modele : sorties/vision3d/m/bowen28.json, tire de la maquette assemblee (v25/v25b.pkl, repere de la
    visionneuse : mm, y vers le haut, z vers tribord) ; sommets quantifies sur 16 bits, indices sur 16 ou 32 bits, en
    base64, a pleine resolution (allegee, la coque arriere se creusait a la jonction des 2 coques et laissait voir le
    boudin) ; ecarts de la vue eclatee repris de la notice.
Usage : apres ./construire.sh, python3 bowen28/vision3d.py, puis publier le dossier sorties/vision3d (index.html et
m/bowen28.json) dans l'artefact, avec la capacite db.
Il ecrit aussi sorties/partage : la meme maquette a partager, sans notes de validation, carnet de demandes ni
validation (CFG.partage), artefact « Bowen 28 · KANPAÏ 2.O » : https://claude.ai/artifact/FvrEq7ESAUvuK7MZdUaMtU.
"""
import os
import sys
import json
import base64
import pickle
import shutil
import datetime
import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT); sys.path.insert(0, ROOT + '/v25')
from noms25 import nice

OUT = ROOT + '/sorties/vision3d'
PARTAGE = ROOT + '/sorties/partage'           # la page a partager (sans validation ni demandes)
VERSION, VERSION_ID = 'v25.5', 'v25_5'
ALLEGER = {}             # part des faces retirees par piece : aucune (la vue doit montrer la maquette telle qu'imprimee)
COULEURS = {
    'blanc': {'nom': 'Blanc cassé', 'hex': '#F2EFE6', 'rendu': '#EDEAE2', 'rugosite': 0.65},
    'alu': {'nom': 'Gris alu', 'hex': '#B8BEC4', 'rendu': '#AEB5BC', 'rugosite': 0.4},
    'noir': {'nom': 'Noir', 'hex': '#26272B', 'rendu': '#26272B', 'rugosite': 0.5},
    'teck': {'nom': 'Teck', 'hex': '#C29A6A', 'rendu': '#B88F5F', 'rugosite': 0.7},
    'taupe': {'nom': 'Beige (SUNLU)', 'hex': '#C9B29B', 'rendu': '#C2AA91', 'rugosite': 0.8},   # cle historique des coussins
}
OFFS = json.load(open(ROOT + '/donnees/eclate.json'))
LETTRES = '#6A6E76'      # teinte d'affichage des lettres du socle : imprimees, elles sont noires comme lui (relief de 0,8 mm)
VUES = [['3/4 avant', [1, 0.42, 0.95]], ['Profil', [0, 0.05, 1]], ['Dessus', [-0.02, 1, 0]], ['Arrière', [-1, 0.5, -0.85]],
        ['Nom', [0.0, 0.22, 1.0], ['socle']],   # le flanc tribord du socle, de face : le nom et le logo de pres
        # v25.5 : chaque coussin de plat-bord vu depuis l'avant du cockpit, cote oppose (la vue a valider ; plus haut,
        # le toit du T-top cache tout)
        ['Coussin bâbord', [0.4, 0.45, 1.0], ['coussin_plat_bord_babord']],
        ['Coussin tribord', [0.4, 0.45, -1.0], ['coussin_plat_bord_tribord']]]


def ecart(n, V):
    """Ecart de la vue eclatee (mm, repere visionneuse), comme dans la notice ; le socle descend."""
    col, name, k = n.split('__')
    z = 1.0 if np.asarray(V)[:, 2].mean() > 0 else -1.0
    if name == 'socle': return [0.0, -40.0, 0.0]
    if name in ('bloc_moteur', 'embase_moteur', 'helice', 'cheville_capot'):
        base = np.array(OFFS.get(f'alu__embase_moteur__{k}', [-70.0, 0.0, 0.0]), float)
        return list(base + {'bloc_moteur': (0, 0, 0), 'embase_moteur': (0, -14, 0), 'helice': (-18, -14, 0), 'cheville_capot': (0, 14, 0)}[name])
    if name == 'pare_battage': return [0.0, 4.0, 12.0 * z]
    if name == 'crochet_pare_battage': return [0.0, 2.0, -7.0 * z]
    if name.startswith('coussin_plat_bord_'): return [0.0, 0.0, -10.0 * z]   # v25.5 : un seul coussin par cote, tire vers le cockpit
    if n in OFFS: return OFFS[n]
    for seg in ('arriere', 'avant', 'tableau'):
        for j, sd in enumerate(('babord', 'tribord')):
            if name == f'filet_noir_{seg}_{sd}': return OFFS.get(f'noir__filet_noir_{seg}__{j}', [0, 0, 0])
    if name.startswith('cle_jonction'): return [0, 26, 0]
    if name == 'toit_taud': return OFFS.get('toile__tissu_taud__0', [0, 70, 0])
    return [0.0, 0.0, 0.0]


def alleger(V, F, part):
    import fast_simplification
    v, f = fast_simplification.simplify(np.asarray(V, np.float32), np.asarray(F, np.int64), target_reduction=part)
    return v, f


def lettres_du_socle(V, F):
    """Faces des lettres en relief du socle (dessus et bords des lettres, sur les 2 flancs de la poutre) : masque."""
    import model as M
    import socle25 as SO
    c = V[F].mean(1)                                            # centres des faces, repere visionneuse (mm)
    P = np.c_[c[:, 0], -c[:, 2], c[:, 1]] / M.MM                # -> repere bateau (m)
    larg = SO.lettrage()[1]
    m = np.zeros(len(F), bool)
    for s in (-1, 1):
        T, ls = SO.flanc(s)
        T = np.asarray(T)
        t = (P - T[:, 3]) @ (T[:, :3] * M.MM) * M.MM            # (le long, en montant, vers l'exterieur) en mm
        m |= (np.abs(t[:, 0]) < larg / 2 + 1) & (np.abs(t[:, 1]) < ls / 2) & (t[:, 2] > 0.05) & (t[:, 2] < SO.RELIEF + 0.05)
    return m


def compacter(V, F):
    u, inv = np.unique(F.ravel(), return_inverse=True)
    return V[u], inv.reshape(F.shape)


def modele(D):
    """Le modele au format de la visionneuse : {o, s, g: [{id, nm, k, e, p, i, b (, r, sub)}]}."""
    allV = np.concatenate([np.asarray(V, float) for V, F in D.values()])
    o = allV.min(0); s = float((allV.max(0) - o).max()) / 65535.0
    g, nf = [], 0

    def groupe(gid, nm, col, e, V, F, **extra):
        q = np.clip(np.round((V - o) / s), 0, 65535).astype('<u2')
        b = len(V) > 65535
        g.append(dict(id=gid, nm=nm, k=col, e=e, p=base64.b64encode(q.tobytes()).decode(),
                      i=base64.b64encode(F.astype('<u4' if b else '<u2').tobytes()).decode(), b=b, **extra))

    for n, (V, F) in D.items():
        col, name, k = n.split('__')
        V, F = np.asarray(V, float), np.asarray(F)
        if name in ALLEGER: V, F = alleger(V, F, ALLEGER[name])
        e = [round(float(x), 2) for x in ecart(n, V)]
        if name == 'socle':
            # les lettres a part, eclaircies a l'ecran pour etre lisibles (le socle reste une seule piece)
            lt = lettres_du_socle(V, F)
            assert 1000 < lt.sum() < len(F) - 100, f'lettres du socle introuvables ({lt.sum()} faces sur {len(F)})'
            groupe(f'{name}_{k}', nice(name), col, e, *compacter(V, F[~lt]))
            groupe(f'{name}_{k}_lettres', nice(name), col, e, *compacter(V, F[lt]), r=LETTRES, sub=True)
        else:
            groupe(f'{name}_{k}', nice(name), col, e, V, F)
        nf += len(F)
    return dict(o=[round(float(x), 4) for x in o], s=s, g=g), nf, allV


def config(n_pieces, n_couleurs, allV):
    ext = allV.max(0) - allV.min(0)
    date = datetime.date.today().strftime('%d/%m/%Y')
    return {
        "titre": "Bowen 28 · KANPAÏ 2.O", "sous_titre": "Center console de 8,50 m · maquette au 1:19",
        "statut": f"À valider · {VERSION}", "version": f"Version 25.5 ({date})", "version_id": VERSION_ID,
        "modele": "m/bowen28.json", "socle": ["socle"], "eclate": 1.0, "vues": VUES,
        "exemple": "Par exemple : la taille d'une fenêtre, une couleur, un coussin à reprendre…",
        "onglet": "Bowen 28 · KANPAÏ 2.O · vision 3D",
        "recherche": ("Page de validation de la maquette 3D du Bowen 28 KANPAÏ 2.O, un bateau à moteur center console au 1:19 "
                      "imprimé en 3D par Nexform 3D Marine. On fait tourner la maquette, on l'éclate en pièces, on note des "
                      "demandes de modification et on valide la version avant le kit d'impression."),
        "couleurs": COULEURS,
        "chiffres": [["1:19", "échelle de la maquette"], [f"{ext[0] / 10:.0f} cm".replace('.', ','), "de long, moteurs compris"],
                     [f"{ext[1] / 10:.0f} cm".replace('.', ','), "de haut, sur son socle"], [str(n_pieces), f"pièces, en {n_couleurs} couleurs"]],
        "points": [
            {"t": "Un seul coussin de plat-bord par côté", "d": "D'un seul tenant sur 18 cm : la courbe est continue, on ne voit plus de joints entre morceaux."},
            {"t": "Il descend jusqu'à la paroi", "d": "Le bas du coussin s'arrête là où les bandes blanches touchent la paroi (tes traits violets), des 2 côtés : le bout des nervures ne dépasse plus sous le coussin, et il n'y a plus de jour entre le coussin et la coque."},
            {"t": "Le même arrondi que le blanc", "d": "Le devant du coussin est relevé sur les nervures déjà imprimées : il reprend leur courbe du haut jusqu'à l'arrondi du bas, et les bandes blanches affleurent sur toute la hauteur. Les petits défauts des nervures sont gommés et les angles adoucis, pour une courbe douce."},
            {"t": "Il se clipse", "d": "Chaque bande blanche entre dans sa fente, ajustée à 0,1 mm, avec une petite côte d'écrasement de chaque côté (12 par coussin) : il se clipse sur les nervures et tient sans colle. Son dos suit la paroi à 0,1 mm."},
            {"t": "Impression à l'envers", "d": "Il s'imprime posé sur son dessus, rendu plat (0,25 mm d'écart au plus avec l'ancien dessus, invisible) : sans support, et le dessus sort lisse du plateau."},
            {"t": "Pare-battages", "d": "Ils s'accrochent toujours : le crochet passe sous le coussin au-dessus des 2 anneaux, et une rainure au dos laisse passer la ficelle jusqu'au plat-bord."},
            {"t": "Un défaut de la coque", "d": "À tribord, au coude de la 2e paire de bandes, la nervure imprimée a une petite bosse (moins de 1 mm) : le coussin la contourne. Un coup de cutter l'enlève si tu la vois."},
            {"t": "Coussins et SeaDek en beige", "d": "La couleur de ta bobine SUNLU (beige) pour tous les coussins, les fauteuils, les boudins, le dos du dossier et les 11 SeaDek. Le volant reste en teck."},
            {"t": "Déjà imprimé", "d": "La coque, le socle et les autres pièces ne changent pas : seules les pièces beiges (coussins et SeaDek) sont à imprimer."},
        ],
        "changements": {"titre": "Ce qui change en v25.5", "items": [
            {"t": "Coussins de plat-bord", "d": "Un seul coussin par côté au lieu de 3 ; il descend jusqu'au bas des bandes blanches avec leur arrondi ; il se clipse sur les nervures ; impression à l'envers sur son dessus ; rainure au dos pour la ficelle des pare-battages."},
            {"t": "Couleur des coussins", "d": "Beige SUNLU au lieu du taupe, pour les coussins, les fauteuils, les boudins, le dos du dossier et les SeaDek."},
            {"t": "Rappel v25.4", "d": "Socle noir d'un seul morceau avec KANPAÏ 2.O et Nexform 3D Marine ; coussins de plat-bord ajustés à la paroi courbe."},
        ]},
        "pied": ["Programme : dépôt nexform-maquettes, dossier bowen28 (coussins de plat-bord : v25/combler25.py).",
                 "Les fichiers d'impression, la notice de montage et la place dans la marina Nexform viennent après la validation de cette version.",
                 "Nexform 3D Marine."],
    }


if __name__ == '__main__':
    D = pickle.load(open(ROOT + '/v25/v25b.pkl', 'rb'))
    m, nf, allV = modele(D)
    os.makedirs(OUT + '/m', exist_ok=True)
    json.dump(m, open(OUT + '/m/bowen28.json', 'w'), separators=(',', ':'))
    cfg = config(len(D), len({n.split('__')[0] for n in D}), allV)
    gabarit = open(ROOT + '/vision3d.html', encoding='utf-8').read()

    def remplir(c):
        return gabarit.replace('__CFG__', json.dumps(c, ensure_ascii=False).replace('<', '\\u003c')).replace('__ONGLET__', c['onglet']).replace('__TITRE__', c['titre']).replace('__EXEMPLE__', c['exemple']).replace('__RECHERCHE__', c['recherche'])

    open(OUT + '/index.html', 'w', encoding='utf-8').write(remplir(cfg))
    # la page a partager : la meme maquette, sans les notes de validation, le carnet de demandes ni la validation
    part = dict(cfg, partage=True, statut="Imprimée en 3D", points=[], changements=None, exemple='',
                vues=[v for v in VUES if not v[0].startswith('Coussin')],
                pied=["Maquette imprimée en 3D pièce par pièce et montée sans colle, par Nexform 3D Marine."],
                onglet="Bowen 28 · KANPAÏ 2.O",
                recherche=("Visionneuse 3D d'une maquette de bateau à moteur center console, le Bowen 28 KANPAÏ 2.O au 1:19, "
                           "sur son socle noir à son nom. On fait tourner la maquette, on zoome, on l'éclate en pièces et on "
                           "touche une pièce pour voir son nom. Coque blanche, sellerie beige, taud noir et deux hors-bord, "
                           "comme une fiche de modèle réduit imprimé en 3D par Nexform 3D Marine."))
    os.makedirs(PARTAGE + '/m', exist_ok=True)
    shutil.copy(OUT + '/m/bowen28.json', PARTAGE + '/m/bowen28.json')
    open(PARTAGE + '/index.html', 'w', encoding='utf-8').write(remplir(part))
    print(f"vision 3D : {len(D)} pieces, {nf} faces, modele {os.path.getsize(OUT + '/m/bowen28.json') / 1e6:.1f} Mo -> {OUT}")
