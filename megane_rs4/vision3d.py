"""Artefact de vision 3D de la Renault Megane R.S. Trophy (covering Easy Drift) au 1:20 : a faire valider par Andre AVANT
les fichiers d'impression, la notice et la marina (consigne du projet).

  - page : vision3d.html (visionneuse Nexform : vues, vue eclatee, socle, fiche d'une piece au toucher, teintes du covering
    modifiables en direct, repere pose sur la carrosserie, carnet de demandes de modification et bouton de validation dans
    la base de l'artefact) ;
  - modele : sorties/vision3d/m/megane_rs4.json (repere de la visionneuse : mm, y vers le haut, x vers l'avant, z a droite) ;
    sommets quantifies sur 16 bits, UV de la carrosserie quantifiees sur 16 bits ;
  - textures : sorties/vision3d/t/livree.png (poids des teintes orange / noir / blanc) et t/matieres.png (verre, phares,
    feux, grille), calculees par outils/ a partir des photos du client (livree/, hors depot).
Usage : python3 outils/bake_grille.py && python3 outils/matieres.py && python3 outils/classer.py puis python3 vision3d.py ;
publier ensuite le dossier sorties/vision3d dans l'artefact, avec la capacite db.
"""
import os, sys, json, base64, datetime, shutil
import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import carrosserie as C
import parties as PA

OUT = ROOT + '/sorties/vision3d'
VERSION, VERSION_ID = 'v2', 'v2'
ECHELLE = 20.0
MM = 1000.0 / ECHELLE                       # metres reels -> mm de la maquette
W_TEX = 2048

# cle de couleur, nom affiche (les pieces de meme nom se selectionnent ensemble)
NOMS = {
    'carrosserie': ('livree', 'Carrosserie (covering)'),
    'pneu': ('noir', 'Pneu'), 'jante': ('anthracite', 'Jante'), 'inserts': ('orange', 'Insert orange de jante'),
    'disque': ('acier', 'Disque de frein'), 'etrier': ('rouge', 'Étrier de frein'),
    'retro': ('retro', 'Rétroviseur'), 'plancher': ('noir', 'Plancher et lame avant'), 'diffuseur': ('noir', 'Diffuseur arrière'),
    'echappement': ('acier', "Sortie d'échappement"), 'antenne': ('orange', 'Antenne de toit'), 'socle': ('socle', 'Socle'),
}
COULEURS = {
    'livree': {'nom': 'Covering (3 teintes ci-dessous)', 'hex': '#FF6A00', 'rendu': '#FF6A00', 'rugosite': 0.5},
    'noir': {'nom': 'Noir mat', 'hex': '#1C1D20', 'rendu': '#1C1D20', 'rugosite': 0.75},
    'anthracite': {'nom': 'Anthracite', 'hex': '#3A3D42', 'rendu': '#3A3D42', 'rugosite': 0.38, 'metal': 0.55},
    'orange': {'nom': 'Orange', 'hex': '#FF6A00', 'rendu': '#FF6A00', 'rugosite': 0.5},
    'acier': {'nom': 'Acier', 'hex': '#A9AEB5', 'rendu': '#A9AEB5', 'rugosite': 0.3, 'metal': 0.9},
    'blanc': {'nom': 'Blanc', 'hex': '#EDEEEF', 'rendu': '#EDEEEF', 'rugosite': 0.5},
    'socle': {'nom': 'Socle noir', 'hex': '#26272B', 'rendu': '#26272B', 'rugosite': 0.55},
    'rouge': {'nom': 'Rouge', 'hex': '#C4161C', 'rendu': '#C4161C', 'rugosite': 0.4},
    'retro': {'nom': 'Noir (rétroviseurs)', 'hex': '#1E1F22', 'rendu': '#1E1F22', 'rugosite': 0.5},
}
# pieces qui suivent une teinte de la palette : cle de couleur -> teinte (inserts et antenne orange, retros noirs)
LIENS = {'orange': 'orange', 'retro': 'noir'}
# teintes du covering (les 3 classes de la texture) : rendu en direct, modifiables dans la page
PALETTE = {'orange': {'nom': 'Orange', 'hex': '#FF6A00'}, 'noir': {'nom': 'Noir', 'hex': '#1E1F22'}, 'blanc': {'nom': 'Blanc', 'hex': '#EEEFF0'}}
VUES = [['3/4 avant', [1, 0.38, -0.95]], ['Profil gauche', [0, 0.05, -1]], ['Profil droit', [0, 0.05, 1]], ['Face', [1, 0.12, 0]],
        ['Dessus', [-0.02, 1, 0]], ['3/4 arrière', [-1, 0.42, 0.95]], ['Arrière', [-1, 0.14, 0]],
        ['Roue avant', [0.55, 0.12, -1.0], ['pneu_av_g', 'jante_av_g', 'inserts_av_g', 'disque_av_g', 'etrier_av_g']]]


def vers_viseur(V):
    """repere voiture (m : x avant, y gauche, z haut) -> repere de la visionneuse (mm : X avant, Y haut, Z droite)."""
    V = np.asarray(V, float)
    return np.column_stack([V[:, 0] * MM, V[:, 2] * MM, -V[:, 1] * MM])


def ecart(nom, V):
    """Ecart de la vue eclatee (mm, repere visionneuse)."""
    z = 1.0 if np.asarray(V)[:, 2].mean() > 0 else -1.0      # cote droit (+Z) ou gauche
    base = nom.split('_')[0]
    if base in ('pneu', 'jante', 'inserts'): return [0.0, 0.0, 46.0 * z]
    if base in ('disque', 'etrier'): return [0.0, 0.0, 22.0 * z]
    if base == 'retro': return [0.0, 6.0, 30.0 * z]
    if base == 'plancher': return [0.0, -26.0, 0.0]
    if base == 'diffuseur': return [-30.0, -16.0, 0.0]
    if base == 'echappement': return [-52.0, -16.0, 0.0]
    if base == 'antenne': return [0.0, 38.0, 0.0]
    if base == 'socle': return [0.0, -42.0, 0.0]
    return [0.0, 0.0, 0.0]


def groupe(g, o, s, gid, nm, col, e, V, F, uv=None, **extra):
    q = np.clip(np.round((V - o) / s), 0, 65535).astype('<u2')
    b = len(V) > 65535
    d = dict(id=gid, nm=nm, k=col, e=e, p=base64.b64encode(q.tobytes()).decode(),
             i=base64.b64encode(np.asarray(F).astype('<u4' if b else '<u2').tobytes()).decode(), b=b, **extra)
    if uv is not None:
        d['uv'] = base64.b64encode(np.clip(np.round(np.asarray(uv) * 65535), 0, 65535).astype('<u2').tobytes()).decode()
    g.append(d)


def construire_pieces():
    """liste (id, nom affiche, cle couleur, V (mm viseur), F, UV ou None)."""
    pieces = []
    tm = C.coque_avec_arches()
    patron = C.Patron(W_TEX)
    V2, F2, UV2 = patron.uv_atlas(np.asarray(tm.vertices), np.asarray(tm.faces))
    pieces.append(('carrosserie', NOMS['carrosserie'][1], 'livree', vers_viseur(V2), F2, UV2))
    for n, (V, F) in PA.toutes().items():
        base = n.split('_')[0]
        col, nm = NOMS[base]
        pieces.append((n, nm, col, vers_viseur(V), np.asarray(F), None))
    return pieces, tm


def modele(pieces):
    allV = np.concatenate([p[3] for p in pieces])
    o = allV.min(0); s = float((allV.max(0) - o).max()) / 65535.0
    g, nf = [], 0
    for gid, nm, col, V, F, UV in pieces:
        groupe(g, o, s, gid, nm, col, [round(float(x), 2) for x in ecart(gid, V)], V, F, UV)
        nf += len(F)
    return dict(o=[round(float(x), 4) for x in o], s=s, g=g), nf


def config(pieces):
    ext = np.concatenate([p[3] for p in pieces if p[0] != 'socle']);
    ext = ext.max(0) - ext.min(0)
    date = datetime.date.today().strftime('%d/%m/%Y')
    f1 = lambda x: f"{x / 10:.1f}".replace('.', ',')
    return {
        "titre": "Mégane R.S. Trophy · Easy Drift", "sous_titre": "Renault Mégane R.S. Trophy en covering orange · maquette au 1:20",
        "statut": f"À valider · {VERSION}", "version": f"Version 2 ({date})", "version_id": VERSION_ID,
        "modele": "m/megane_rs4.json", "socle": ["socle"], "eclate": 1.0, "vues": VUES,
        "exemple": "Par exemple : élargir la bande noire, changer l'orange, reprendre la forme du rétroviseur…",
        "couleurs": COULEURS, "palette": PALETTE, "liens": LIENS, "textures": {"livree": "t/livree.png", "matieres": "t/matieres.png"},
        "chiffres": [["1:20", "échelle de la maquette"], [f"{f1(ext[0])} cm", "de long"], [f"{f1(ext[2])} cm", "de large, rétros compris"],
                     [f"{f1(ext[1])} cm", "de haut"]],
        "points": [
            {"t": "À valider d'abord : la forme", "d": "La carrosserie est maintenant calée sur le contour de tes 5 photos (caméras recalées, silhouette ajustée) : elle colle à 6 cm près au pire sur chaque vue (3 mm sur la maquette), aux cotes officielles 4,37 × 1,87 × 1,43 m. Dis-moi si la silhouette te convient avant qu'on affine les détails."},
            {"t": "Nez, dessous, milieu de caisse : déduits", "d": "Ce que tes photos ne montrent pas (nez derrière les ailes, largeur au milieu, dessous) est déduit de la forme d'une Mégane et des cotes officielles. Si une zone te paraît fausse, touche-la : le repère retient l'endroit."},
            {"t": "Le covering vient de tes 5 photos", "d": "Les couleurs sont reprises des photos et posées sur la carrosserie, ramenées à 3 teintes (orange, noir, blanc). Le grand EASYDRIFT, le « e » du capot, le damier et les bandes y sont. Les petits textes et logos sont simplifiés (illisibles à cette échelle)."},
            {"t": "Le dessus du toit à l'arrière : à confirmer", "d": "Aucune photo ne le montre. Je l'ai fait blanc à gauche et orange à droite, comme on le devine des côtés. Si tu as une photo du toit vu de dessus, je le reprends."},
            {"t": "Pièces simplifiées", "d": "Roues à branches doubles avec inserts orange, disques et étriers ; rétroviseurs en galet ; pas de balais d'essuie-glace, de poignées ni de plaque. La calandre est lisse (nid d'abeille retiré) et le losange du constructeur est retiré : pas de logo de marque dans les fichiers."},
            {"t": "Détails encore simples", "d": "Phares, bouclier avant, prises d'air et lunette arrière sont des volumes simples : leur dessin vient de la texture. On les affine une fois la forme validée."},
            {"t": "Matières", "d": "Vitres, phares et feux arrière sont brillants (verre, feux rouges) ; le covering est satiné. Dis-moi si tu préfères tout mat."},
            {"t": "Tu peux tester d'autres teintes", "d": "Sous la scène, les 3 pastilles Orange / Noir / Blanc changent le covering en direct. Si tu envoies une demande après avoir changé une teinte, elle est jointe à ta demande."},
            {"t": "Tu peux viser un endroit", "d": "Touche la voiture : un repère vert se pose à l'endroit touché, et « Demander une modification » l'enregistre avec la vue. Je retrouve ainsi l'endroit exact sur le covering."},
            {"t": "Ailes avant : à confirmer", "d": "Aucune de tes photos ne montre de près le flanc de l'aile avant droite, ni le nez vu de côté. Je les ai faits orange comme l'aile gauche, qu'on voit bien sur ton profil. Dis-moi si ce n'est pas le cas."},
            {"t": "Impression du covering : à décider plus tard", "d": "Le motif (damier, lettres) est fin. Deux voies pour l'impression : des planches de décalcomanies à poser sur la carrosserie blanche, ou une carrosserie multicolore imprimée avec le changeur de couleurs. On en parle après la validation de la vision 3D : ce n'est pas bloquant pour valider les formes et les couleurs."},
        ],
        "pied": ["Programme : dépôt nexform-maquettes, dossier megane_rs4. Les photos et la texture du covering restent hors du dépôt (livrée du client).",
                 "Les fichiers d'impression, la notice de montage et la place dans la marina Nexform viennent après la validation de cette version.",
                 "Nexform 3D Marine."],
    }


if __name__ == '__main__':
    pieces, tm = construire_pieces()
    m, nf = modele(pieces)
    os.makedirs(OUT + '/m', exist_ok=True); os.makedirs(OUT + '/t', exist_ok=True)
    json.dump(m, open(OUT + '/m/megane_rs4.json', 'w'), separators=(',', ':'))
    for src, dst in (('livree_%d.png' % W_TEX, 'livree.png'), ('matieres_%d.png' % W_TEX, 'matieres.png')):
        shutil.copy(ROOT + '/livree/' + src, OUT + '/t/' + dst)
    cfg = config(pieces)
    page = open(ROOT + '/vision3d.html', encoding='utf-8').read()
    page = page.replace('__CFG__', json.dumps(cfg, ensure_ascii=False).replace('<', '\\u003c')).replace('__TITRE__', cfg['titre']).replace('__EXEMPLE__', cfg['exemple'])
    open(OUT + '/index.html', 'w', encoding='utf-8').write(page)
    tot = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(OUT) for f in fs)
    print(f"vision 3D : {len(pieces)} pieces, {nf} faces, {tot / 1e6:.1f} Mo -> {OUT}")
