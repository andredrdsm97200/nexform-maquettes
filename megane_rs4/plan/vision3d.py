"""Artefact de vision 3D de la Renault Megane R.S. (2020) au 1:20, tracee d'apres le plan vectoriel : a faire valider
par Andre AVANT les fichiers d'impression, la notice et la marina (consigne du projet).

    python3 vision3d.py       construit la maquette (maquette.py) puis ecrit sorties/vision3d : index.html et
                              m/megane.json ; publier ensuite le dossier dans l'artefact, avec la capacite db.

La page (vision3d.html) reprend la visionneuse Nexform : vues, vue eclatee (chaque piece recule le long de sa direction
de pose), socle, fiche d'une piece au toucher, teinte de la carrosserie modifiable en direct, repere pose sur la
voiture, carnet de demandes de modification et bouton de validation dans la base de l'artefact.
"""
import base64
import datetime
import json
import os
import sys
import zoneinfo

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import maquette as M                                       # noqa: E402
import pieces as PC                                        # noqa: E402

OUT = os.path.join(ICI, 'sorties', 'vision3d')
VERSION, VERSION_ID = 'v1', 'v1'
MM = 1000.0 / 20.0                                         # metres reels -> mm de la maquette
LISSAGE_VUE = 0.0002                                       # m reels : 0,01 mm, pour alleger la page seulement

# teinte de la piece (maquette.py) -> filament montre dans la page
FILAMENT = {'carrosserie': 'carrosserie', 'noir': 'noir', 'vitre': 'vitre', 'gris': 'gris', 'argent': 'gris',
            'anthracite': 'anthracite', 'fume': 'anthracite', 'blanc': 'blanc', 'rouge': 'rouge'}
COULEURS = {
    'carrosserie': {'nom': 'Carrosserie (teinte au choix)', 'hex': '#EEC818', 'rendu': '#EEC818', 'rugosite': 0.36,
                    'vernis': 0.7, 'eclat': 0},
    'vitre': {'nom': 'Vitres (noir brillant)', 'hex': '#1A212D', 'rendu': '#121822', 'rugosite': 0.1, 'metal': 0.25,
              'vernis': 1.0, 'eclat': 0.22},
    'noir': {'nom': 'Noir', 'hex': '#1D1D1F', 'rendu': '#1B1B1D', 'rugosite': 0.58},
    'anthracite': {'nom': 'Gris foncé', 'hex': '#45474C', 'rendu': '#45474C', 'rugosite': 0.42, 'metal': 0.2},
    'gris': {'nom': 'Gris argent', 'hex': '#B4B8BD', 'rendu': '#B4B8BD', 'rugosite': 0.32, 'metal': 0.65},
    'blanc': {'nom': 'Blanc', 'hex': '#ECECE8', 'rendu': '#ECECE8', 'rugosite': 0.45},
    'rouge': {'nom': 'Rouge', 'hex': '#B0141A', 'rendu': '#B0141A', 'rugosite': 0.38},
    'socle': {'nom': 'Socle noir', 'hex': '#222326', 'rendu': '#222326', 'rugosite': 0.55, 'eclat': 0.18},
}
PALETTE = {'carrosserie': {'nom': 'Carrosserie', 'hex': '#EEC818'}}
# teintes de la gamme Megane R.S., approchees a l'ecran
TEINTES = [['Jaune Sirius', '#EEC818'], ['Orange Tonic', '#E2641C'], ['Rouge Flamme', '#B3141F'],
           ['Bleu Iron', '#3F5068'], ['Gris Titanium', '#686B70'], ['Blanc Nacré', '#ECEAE3'],
           ['Noir Étoilé', '#191A1E']]
VUES = [['3/4 avant', [1, 0.38, -0.95]], ['Profil', [0, 0.05, -1]], ['Face', [1, 0.12, 0]], ['Dessus', [-0.02, 1, 0]],
        ['3/4 arrière', [-1, 0.42, 0.95]], ['Arrière', [-1, 0.14, 0]],
        ['Roue', [0.55, 0.12, -1.0], ['pneu_avg', 'jante_avg', 'disque_avg', 'etrier_avg']]]


def vers_viseur(V):
    """repere voiture (m : x avant, y gauche, z haut) -> repere de la visionneuse (mm : X avant, Y haut, Z droite)."""
    V = np.asarray(V, float)
    return np.column_stack([V[:, 0], V[:, 2], -V[:, 1]]) * MM


def recul(p, par_nom):
    """distance (mm) dont la piece s'ecarte dans la vue eclatee, le long de sa direction de pose."""
    fixes = {'caisse': 0, 'socle': 62, 'antenne': 20, 'plancher': 38, 'lame_arriere': 38}
    if p.nom in fixes:
        return fixes[p.nom]
    for debut, d in (('pneu', 45), ('disque', 53), ('etrier', 61), ('jante', 71), ('passage', 22), ('essieu', 22),
                     ('bas_', 34), ('retroviseur', 32)):
        if p.nom.startswith(debut):
            return d
    if p.parent:
        return recul(par_nom[p.parent], par_nom) + 8
    return 14


def groupe(g, o, s, gid, nm, col, e, V, F, **extra):
    q = np.clip(np.round((V - o) / s), 0, 65535).astype('<u2')
    grand = len(V) > 65535
    g.append(dict(id=gid, nm=nm, k=col, e=e, p=base64.b64encode(q.tobytes()).decode(),
                  i=base64.b64encode(np.asarray(F).astype('<u4' if grand else '<u2').tobytes()).decode(), b=grand,
                  **extra))


def separer(V, F, garde):
    """sous-maillage des faces retenues, sommets renumerotes."""
    G = F[garde]
    u, inv = np.unique(G, return_inverse=True)
    return V[u], inv.reshape(-1, 3)


def construire_modele(L):
    par_nom = {p.nom: p for p in L}
    brut = []                                              # (id, nom, cle, ecart, V, F, extra)
    for p in L:
        m = p.m if p.nom == 'socle' else p.m.simplify(LISSAGE_VUE)
        mesh = m.to_mesh()
        V = vers_viseur(np.asarray(mesh.vert_properties)[:, :3])
        F = np.asarray(mesh.tri_verts)
        a = p.a * recul(p, par_nom)
        e = [round(float(a[0]), 2), round(float(a[2]), 2), round(float(-a[1]), 2)]
        if p.nom == 'socle':                               # fond de la gravure eclairci : le texte se lit a l'ecran
            fond = (PC.Z_SOCLE[1] - 0.008) * MM
            lettres = np.all(np.abs(V[F][:, :, 1] - fond) < 1e-3, axis=1)
            brut.append(('socle', p.label, 'socle', e, *separer(V, F, ~lettres), {}))
            brut.append(('socle_texte', p.label, 'socle', e, *separer(V, F, lettres), {'r': '#9BA1A9', 'sub': True}))
            continue
        brut.append((p.nom, p.label, FILAMENT[p.couleur], e, V, F, {}))
    tout = np.concatenate([b[4] for b in brut])
    o = tout.min(0)
    s = float((tout.max(0) - o).max()) / 65535.0
    g = []
    for gid, nm, col, e, V, F, extra in brut:
        groupe(g, o, s, gid, nm, col, e, V, F, **extra)
    return dict(o=[round(float(x), 4) for x in o], s=s, g=g), brut


def cm(x):
    return f"{x / 10:.1f}".replace('.', ',')


def config(L, brut):
    auto = np.concatenate([b[4] for b in brut if not b[0].startswith('socle')])
    toit = np.concatenate([b[4] for b in brut if not b[0].startswith(('socle', 'antenne'))])
    etendue = auto.max(0) - auto.min(0)
    date = datetime.datetime.now(zoneinfo.ZoneInfo('America/Martinique')).strftime('%d/%m/%Y')
    return {
        "titre": "Mégane R.S. 2020", "sous_titre": "Maquette à assembler au 1:20, tracée d'après ton plan",
        "statut": f"À valider · {VERSION}", "version": f"Version 1 ({date})", "version_id": VERSION_ID,
        "modele": "m/megane.json", "socle": ["socle"], "eclate": 1.0, "vues": VUES,
        "exemple": "Par exemple : changer la forme des jantes, épaissir la lame avant, ajouter un détail…",
        "couleurs": COULEURS, "palette": PALETTE, "teintes": TEINTES, "liens": {"carrosserie": "carrosserie"},
        "chiffres": [[f"{cm(etendue[0])} cm", "de long"], [f"{cm(etendue[2])} cm", "de large, rétros compris"],
                     [f"{cm(toit[:, 1].max())} cm", "de haut, hors antenne"], [str(len(L)), "pièces, socle compris"]],
        "points": [
            {"t": "À valider d'abord : la forme",
             "d": "Elle vient de ton plan vectoriel. Comparée au plan au-dessus du bas de caisse : 99 % de recouvrement "
                  "de profil et de dessus (au pire 2,3 mm sur la maquette, à la pointe de la lame avant), 97,7 % de face "
                  "et 98,2 % de l'arrière (au pire 3 mm, aux coins bas)."},
            {"t": "La teinte de la carrosserie",
             "d": "Jaune Sirius par défaut. Les pastilles sous la scène montrent d'autres teintes de la gamme, approchées "
                  "à l'écran ; ta demande garde la teinte essayée."},
            {"t": "Six filaments",
             "d": "Carrosserie, noir (vitres comprises, pas d'habitacle), gris foncé, gris argent, blanc, rouge. Le rendu "
                  "réel dépendra des bobines choisies."},
            {"t": "Impression",
             "d": "La carrosserie s'imprime debout sur son fond plat, avec des supports dans les passages de roue et les "
                  "logements. Les autres pièces sont prévues sans support. Chaque pièce tient sur le plateau de "
                  "256 mm de la A1."},
            {"t": "Montage sans colle",
             "d": "Chaque pièce se pose en ligne droite dans son logement (jeu de 0,1 mm par côté) : contrôle fait, aucun "
                  "chevauchement ni chemin de pose bloqué. Les côtes d'écrasement qui retiennent les petites pièces "
                  "seront ajoutées au kit."},
            {"t": "L'antenne",
             "d": "C'est le fouet dessiné sur ton plan. La Trophy restylée est décrite avec une antenne aileron : dis-moi "
                  "si tu préfères celle-là."},
            {"t": "Logos et plaques",
             "d": "Aucun logo Renault ni R.S. dans le modèle. Les plaques sont lisses : on peut y graver un texte. Le "
                  "socle porte « NEXFORM 3D · 1:20 »."},
            {"t": "Détails simplifiés",
             "d": "Portes, capot, hayon et poignées sont des lignes gravées, les grilles des mailles en creux ; pas "
                  "d'intérieur."},
            {"t": "Demander une retouche",
             "d": "Touche la voiture : un repère vert se pose à l'endroit visé, et « Demander une modification » "
                  "l'enregistre avec la vue. Quand tout est bon, « Valider cette version »."},
        ],
        "pied": ["Programme : dépôt nexform-maquettes, dossier megane_rs4/plan.",
                 "Les fichiers d'impression, la notice de montage et la place dans la marina Nexform viennent après la "
                 "validation de cette version.",
                 "Nexform 3D Marine."],
    }


def produire(L):
    """ecrit la page a publier (sorties/vision3d) pour les pieces L de maquette.construire()."""
    modele, brut = construire_modele(L)
    cfg = config(L, brut)
    os.makedirs(OUT + '/m', exist_ok=True)
    json.dump(modele, open(OUT + '/m/megane.json', 'w'), separators=(',', ':'))
    page = open(ICI + '/vision3d.html', encoding='utf-8').read()
    page = (page.replace('__CFG__', json.dumps(cfg, ensure_ascii=False).replace('<', '\\u003c'))
            .replace('__TITRE__', cfg['titre']).replace('__EXEMPLE__', cfg['exemple']))
    open(OUT + '/index.html', 'w', encoding='utf-8').write(page)
    total = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(OUT) for f in fs)
    faces = sum(len(b[5]) for b in brut)
    print(f"vision 3D : {len(L)} pieces, {faces} faces, {total / 1e6:.1f} Mo -> {OUT}")
    print('chiffres :', cfg['chiffres'])


if __name__ == '__main__':
    produire(M.construire())
