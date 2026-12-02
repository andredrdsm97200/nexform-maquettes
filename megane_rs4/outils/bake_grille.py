"""Etape 1 du plaquage du covering : pour chaque texel de l'atlas, point 3D de la coque, puis pour chaque photo
la couleur vue et un poids (visibilite par tampon de profondeur, angle de vue, distance a la silhouette).
Sortie : livree/bake_<W>.npz  (couleurs BGR uint8, poids float16 par photo).
Usage : python3 outils/bake_grille.py [W]"""
import os, sys, json, time
import numpy as np, cv2
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, 'outils'))
import carrosserie as C, parties as PA
from zbuf import Cam, Scene

PHOTOS = {'p1': 'p1_dessus.jpg', 'p2': 'p2_face.jpg', 'p3': 'p3_arriere_droit.jpg', 'p4': 'p4_arriere.jpg', 'p5': 'p5_gauche.jpg'}
FIABILITE = {'p1': 0.55, 'p2': 0.7, 'p3': 1.0, 'p4': 1.0, 'p5': 1.0}     # calage plus ou moins precis


def scene_complete():
    tm = C.coque_avec_arches()
    parts = {'coque': (np.asarray(tm.vertices), np.asarray(tm.faces))}
    for n, vf in PA.toutes().items():
        if n != 'socle':
            parts[n] = vf
    return Scene(parts)


_COQUE = {}


def coque():
    if 'tm' not in _COQUE:
        _COQUE['tm'] = C.coque_avec_arches()
    return _COQUE['tm']


def points_atlas(patron):
    """(H, W, 3) points et normales pour tout l'atlas : zone principale (formule) + bouchons avant / arriere (trame des triangles).
    Z : 0 principale, 1 bouchon avant, 2 bouchon arriere, 255 rien."""
    from uvraster import trame_bouchons
    W, H, HP, HB = patron.W, patron.H, patron.H_PRINC, patron.H_BAND
    G, N = patron.grille_surface()
    P = np.zeros((H, W, 3)); Nn = np.zeros((H, W, 3)); Z = np.zeros((H, W), np.uint8)
    P[:HP] = G; Nn[:HP] = N
    tm = coque()
    V = np.asarray(tm.vertices); F = np.asarray(tm.faces)
    kind = patron.choix_faces(V, F)
    vn = np.asarray(tm.vertex_normals)
    uv_px, P3, N3, zone, cle = [], [], [], [], []
    for k, arriere in ((2, False), (3, True)):
        tri = F[kind == k]
        if not len(tri):
            continue
        uv = patron.uv_bouchon(V[tri].reshape(-1, 3), arriere).reshape(-1, 3, 2)
        uv_px.append(uv * np.array([W, H]))
        P3.append(V[tri]); N3.append(vn[tri])
        zone.append(np.full(len(tri), 2 if arriere else 1))
        x = V[tri][:, :, 0]
        cle.append(-x if arriere else x)                      # a profondeur egale, la face la plus en avant (ou en arriere) l'emporte
    bP, bN, bZ = trame_bouchons(np.concatenate(uv_px)[:, :, :], np.concatenate(P3), np.concatenate(N3), np.concatenate(zone),
                                np.concatenate(cle), H, W)
    band = slice(HP, H)
    P[band] = bP[band]; Nn[band] = bN[band]; Z[band] = bZ[band]
    nn = np.linalg.norm(Nn, axis=2, keepdims=True)
    Nn = np.where(nn > 1e-9, Nn / np.maximum(nn, 1e-12), 0)  # texel vide : normale nulle -> jamais visible
    return P, Nn, Z


def visibilite(k, scene, cams, P, Nn):
    """projection de tous les texels dans la photo k. Retourne un dict : mx, my (H,W) ; visible (H,W) bool ;
    cos (H,W) ; poids (H,W) float32 ; img."""
    H, W = P.shape[:2]
    Pf = P.reshape(-1, 3); Nf = Nn.reshape(-1, 3)
    img = cv2.imread(os.path.join(RACINE, 'livree', 'photos', PHOTOS[k]))
    h, w = img.shape[:2]
    cam = Cam.from_x(cams[k], w, h)
    depth, tid = scene.depth(cam)
    # distance a la silhouette de la voiture (en pixels), pour ecarter les bords ou le calage est incertain
    sil = (tid >= 0).astype(np.uint8)
    dist = cv2.distanceTransform(sil, cv2.DIST_L2, 3)
    dmin = cv2.erode(np.where(np.isinf(depth), 1e3, depth).astype(np.float32), np.ones((5, 5), np.uint8))
    uv, z = cam.project(Pf)
    C0 = cam.centre
    vdir = C0[None, :] - Pf
    dloin = np.linalg.norm(vdir, axis=1)
    vdir /= np.maximum(dloin[:, None], 1e-9)
    cosv = np.sum(vdir * Nf, axis=1)
    mx = uv[:, 0].astype(np.float32); my = uv[:, 1].astype(np.float32)
    dans = (mx >= 1) & (mx <= w - 2) & (my >= 1) & (my <= h - 2) & (z > 0.1)
    xi = np.clip(mx.astype(int), 0, w - 1); yi = np.clip(my.astype(int), 0, h - 1)
    zmin = dmin[yi, xi]
    visible = dans & (z <= zmin + 0.04) & (cosv > (0.05 if k in ('p1', 'p2') else 0.12))
    dsil = dist[yi, xi]
    bord = np.clip((dsil - 3.0) / 10.0, 0, 1)                    # 0 a moins de 3 px de la silhouette, 1 au-dela de 13 px
    bord = bord * bord * (3 - 2 * bord)
    # le calage est moins sur loin de l'appareil : poids nul au-dela de 6,4 m, plein en dessous de 4,8 m
    pl = np.clip((6.4 - dloin) / 1.6, 0, 1) ** 2
    # p5 et p3 voient le nez de loin, avec un calage qui derive (jusqu'a 20 cm) : on les ecarte progressivement a l'avant
    dn = C.D(Pf[:, 0])
    avant = np.clip((dn - 0.55) / 0.95, 0, 1) if k in ('p5', 'p3') else np.ones(len(Pf))
    avant = avant * avant * (3 - 2 * avant)
    wgt = np.where(visible, np.clip(cosv, 0, 1) ** 2 * bord * pl * avant * FIABILITE[k], 0)
    return dict(mx=mx.reshape(H, W), my=my.reshape(H, W), visible=visible.reshape(H, W), cos=cosv.reshape(H, W),
                poids=wgt.reshape(H, W).astype(np.float32), img=img)


def main(W=2048):
    t0 = time.time()
    patron = C.Patron(W)
    P, Nn, Z = points_atlas(patron)
    H = patron.H
    print('grille', P.shape, '%.1fs' % (time.time() - t0))
    scene = scene_complete()
    cams = json.load(open(os.path.join(RACINE, 'donnees', 'cameras.json')))
    out = {}
    for k in PHOTOS:
        r = visibilite(k, scene, cams, P, Nn)
        col = cv2.remap(r['img'], r['mx'], r['my'], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        out[k + '_c'] = col
        out[k + '_w'] = r['poids'].astype(np.float16)
        print(k, 'visible %.1f%%' % (100 * r['visible'].mean()), '%.1fs' % (time.time() - t0))
    out['zone'] = Z
    os.makedirs(os.path.join(RACINE, 'livree'), exist_ok=True)
    np.savez_compressed(os.path.join(RACINE, 'livree', 'bake_%d.npz' % W), **out)
    # coup d'oeil : fusion brute des couleurs (moyenne ponderee) pour juger du calage
    num = np.zeros((H, W, 3), np.float32); den = np.zeros((H, W), np.float32)
    for k in PHOTOS:
        wk = out[k + '_w'].astype(np.float32) ** 2
        num += out[k + '_c'].astype(np.float32) * wk[..., None]; den += wk
    brut = np.where(den[..., None] > 1e-6, num / np.maximum(den[..., None], 1e-9), 0).astype(np.uint8)
    cv2.imwrite(os.path.join(RACINE, 'livree', 'atlas_brut_%d.png' % W), brut)
    print('fini %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2048)
