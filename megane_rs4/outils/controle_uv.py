"""Controle du patron : densite de texture (pixels de l'atlas par metre, dans le sens le moins bien servi) de chaque triangle de la coque,
vue depuis les cameras des photos. Vert : bon (>= 400 px/m) ; jaune : moyen ; rouge : ecrase (< 200 px/m) ; bleu : bouchon avant / arriere.
Usage : python3 outils/controle_uv.py [sortie]"""
import sys, os, json, numpy as np, cv2
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, 'outils'))
import carrosserie as C
from zbuf import Cam, Scene
from bake_grille import PHOTOS


def densites(patron, V, F, kind):
    V2, F2, UV2 = patron.uv_atlas(V, F, kind)
    # l'ordre des triangles de uv_atlas : principale, parois, bouchon avant, bouchon arriere -> on retrouve l'ordre d'origine
    ordre = np.concatenate([np.where(kind == k)[0] for k in (0, 1, 2, 3)])
    Pt = V2.reshape(-1, 3, 3); Ut = UV2.reshape(-1, 3, 2) * np.array([patron.W, patron.H])
    e1, e2 = Pt[:, 1] - Pt[:, 0], Pt[:, 2] - Pt[:, 0]
    u1, u2 = Ut[:, 1] - Ut[:, 0], Ut[:, 2] - Ut[:, 0]
    # base orthonormee du plan du triangle
    a = e1 / np.maximum(np.linalg.norm(e1, axis=1, keepdims=True), 1e-12)
    n = np.cross(e1, e2); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    b = np.cross(n, a)
    X1 = np.stack([np.einsum('ij,ij->i', e1, a), np.einsum('ij,ij->i', e1, b)], 1)
    X2 = np.stack([np.einsum('ij,ij->i', e2, a), np.einsum('ij,ij->i', e2, b)], 1)
    dens = np.zeros(len(F)); 
    for i in range(len(Pt)):
        M = np.array([X1[i], X2[i]]).T            # plan -> (e1, e2)
        U = np.array([u1[i], u2[i]]).T
        det = M[0, 0] * M[1, 1] - M[0, 1] * M[1, 0]
        if abs(det) < 1e-14:
            dens[ordre[i]] = 1e6; continue
        J = U @ np.linalg.inv(M)                  # metres -> pixels
        dens[ordre[i]] = np.linalg.svd(J, compute_uv=False).min()
    return dens


def main(sortie=os.path.join(RACINE, 'livree', 'controle', 'uv')):
    os.makedirs(sortie, exist_ok=True)
    tm = C.coque_avec_arches(); V = np.asarray(tm.vertices); F = np.asarray(tm.faces)
    patron = C.Patron(2048); kind = patron.choix_faces(V, F)
    dens = densites(patron, V, F, kind)
    for k in range(4):
        d = dens[kind == k]
        if len(d): print('zone', k, len(d), 'triangles ; densite mini (px/m) : min %.0f, 5%% %.0f, mediane %.0f' % (d.min(), np.percentile(d, 5), np.median(d)))
    col = np.zeros((len(F), 3))
    t = np.clip((dens - 200) / 200, 0, 1)
    col[:] = np.stack([60 * np.ones_like(t), 90 + 140 * t, 60 + 160 * (1 - t)], 1)   # BGR : rouge (ecrase) -> vert (bon)
    col[kind >= 2] = (230, 140, 60)
    col[kind == 1] = (90, 90, 90)
    scene = Scene({'coque': (V, F)})
    cams = json.load(open(os.path.join(RACINE, 'donnees', 'cameras.json')))
    for k in ('p3', 'p4', 'p2', 'p5'):
        im = cv2.imread(os.path.join(RACINE, 'livree', 'photos', PHOTOS[k])); h, w = im.shape[:2]
        cam = Cam.from_x(np.array(cams[k]), w, h)
        depth, tid = scene.depth(cam)
        m = tid >= 0
        n = scene.N[tid[m]]
        l = np.array([0.35, -0.55, -0.75]); l /= np.linalg.norm(l); Lw = cam.R.T @ l
        s = np.clip(-(n @ Lw), 0, 1) * 0.5 + 0.5
        out = (im * 0.35).astype(np.uint8)
        out[m] = np.clip(col[tid[m]] * s[:, None], 0, 255).astype(np.uint8)
        cv2.imwrite(os.path.join(sortie, f'uv_{k}.png'), out)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(RACINE, 'livree', 'controle', 'uv'))
