"""Fichier 3D de la maquette assemblee, en couleurs, a valider : un 3MF en millimetres (z vers le haut, socle pose a
z = 0), une piece nommee par objet avec la couleur de son filament, et un objet d'assemblage. Ce n'est pas le kit
d'impression (plateaux, cotes d'ecrasement, notice) : il vient apres la validation.

    python3 export_3mf.py            ecrit sorties/Megane RS 2020 maquette assemblee.3mf et le relit pour le verifier
"""
import os
import sys
import zipfile
from xml.sax.saxutils import quoteattr

import numpy as np
from manifold3d import Manifold, Mesh

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import maquette as M                                       # noqa: E402
import vision3d as V3                                      # noqa: E402

SORTIE = os.path.join(ICI, 'sorties', 'Megane RS 2020 maquette assemblee.3mf')
MM = V3.MM
LISSAGE = 0.00012                                          # m reels : facettes fusionnees a 0,006 mm pres

TYPES = ('<?xml version="1.0" encoding="UTF-8"?>\n'
         '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
         '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
         '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
         '</Types>')
LIENS = ('<?xml version="1.0" encoding="UTF-8"?>\n'
         '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
         '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
         'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')


def matieres():
    """(cles, [(nom, couleur)]) : une matiere par filament montre dans la page, le socle a part."""
    cles = ['carrosserie', 'vitre', 'noir', 'anthracite', 'gris', 'blanc', 'rouge', 'socle']
    noms = {'carrosserie': 'Carrosserie jaune Sirius'}
    return cles, [(noms.get(k, V3.COULEURS[k]['nom']), V3.COULEURS[k]['hex']) for k in cles]


def souder(V, F):
    """points confondus a la precision ecrite (0,00001 mm) fusionnes, triangles aplatis retires : le solide reste
    ferme pour un logiciel qui soude les points a l'ouverture."""
    u, inv = np.unique(np.round(V, 5), axis=0, return_inverse=True)
    F = inv.reshape(-1)[F]
    return u, F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]


def ecrire(L, chemin):
    cles, liste = matieres()
    maillages = []
    for p in L:
        g = p.m.as_original().simplify(LISSAGE).to_mesh()
        V = np.asarray(g.vert_properties, float)[:, :3] * MM
        maillages.append((p, V, np.asarray(g.tri_verts)))
    tout = np.concatenate([V for _, V, _ in maillages])
    dec = np.array([-(tout[:, 0].min() + tout[:, 0].max()) / 2, -(tout[:, 1].min() + tout[:, 1].max()) / 2,
                    -tout[:, 2].min()])
    x = ['<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="fr-FR" '
         'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
         '<metadata name="Title">Mégane R.S. 2020, maquette 1:20 assemblée (à valider)</metadata>'
         '<metadata name="Designer">Nexform 3D Marine</metadata><resources><basematerials id="1">']
    x += [f'<base name={quoteattr(n)} displaycolor="{c.upper()}FF"/>' for n, c in liste]
    x.append('</basematerials>')
    for i, (p, V, F) in enumerate(maillages):
        k = 'socle' if p.nom == 'socle' else V3.FILAMENT[p.couleur]
        x.append(f'<object id="{i + 2}" type="model" name={quoteattr(p.label)} pid="1" pindex="{cles.index(k)}">'
                 '<mesh><vertices>')
        V, F = souder(V + dec, F)
        x += ['<vertex x="%.5f" y="%.5f" z="%.5f"/>' % tuple(v) for v in V]
        x.append('</vertices><triangles>')
        x += ['<triangle v1="%d" v2="%d" v3="%d"/>' % tuple(f) for f in F]
        x.append('</triangles></mesh></object>')
    n = len(maillages) + 2
    x.append(f'<object id="{n}" type="model" name="Mégane R.S. 2020 assemblée"><components>')
    x += [f'<component objectid="{i + 2}"/>' for i in range(len(maillages))]
    x.append(f'</components></object></resources><build><item objectid="{n}"/></build></model>')
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with zipfile.ZipFile(chemin, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', TYPES)
        z.writestr('_rels/.rels', LIENS)
        z.writestr('3D/3dmodel.model', ''.join(x))


def relire(chemin, attendu):
    """relecture du fichier ecrit : chaque objet doit redonner un solide ferme."""
    import xml.etree.ElementTree as ET
    ns = {'m': 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
    with zipfile.ZipFile(chemin) as z:
        racine = ET.fromstring(z.read('3D/3dmodel.model'))
    objets = [o for o in racine.findall('.//m:object', ns) if o.find('m:mesh', ns) is not None]
    mauvais, mini, maxi = [], np.full(3, np.inf), np.full(3, -np.inf)
    for o in objets:
        V = np.array([[float(v.get(c)) for c in 'xyz'] for v in o.iterfind('.//m:vertex', ns)])
        F = np.array([[int(t.get(c)) for c in ('v1', 'v2', 'v3')] for t in o.iterfind('.//m:triangle', ns)])
        s = Manifold(Mesh(vert_properties=V.astype(np.float32), tri_verts=F.astype(np.uint32)))
        aretes = np.sort(np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], axis=1)
        deux = (np.unique(aretes, axis=0, return_counts=True)[1] == 2).all()     # chaque arete entre deux triangles
        if s.is_empty() or s.volume() <= 0 or not deux or len(np.unique(V, axis=0)) != len(V):
            mauvais.append(o.get('name'))
        mini, maxi = np.minimum(mini, V.min(0)), np.maximum(maxi, V.max(0))
    print(f'relu : {len(objets)} pieces (attendu {attendu}), solides non fermes : {len(mauvais)} {mauvais[:5]}')
    print('encombrement %.1f x %.1f x %.1f mm, base a z = %.3f' % (*(maxi - mini), mini[2]))
    return len(objets) == attendu and not mauvais


def produire(L):
    """ecrit et relit le fichier assemble des pieces L de maquette.construire() ; renvoie la liste des erreurs."""
    ecrire(L, SORTIE)
    ok = relire(SORTIE, len(L))
    print('%s (%.1f Mo)' % (SORTIE, os.path.getsize(SORTIE) / 1e6))
    return [] if ok else ['fichier 3MF assemble : relecture en echec']


if __name__ == '__main__':
    sys.exit(1 if produire(M.construire()) else 0)
