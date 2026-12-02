"""Etape 2 : classer les couleurs vues par chaque photo (orange / noir / blanc), fusionner les photos pondérees,
combler ce qu'aucune photo ne voit. Sortie : livree/classes_<W>.npy  (H, W, 4) float32 : P(orange), P(noir), P(blanc), P(gris),
et livree/apercu_classes_<W>.png (palette de controle).
Usage : python3 outils/classer.py [W]"""
import os, sys
import numpy as np, cv2
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, 'outils'))
import carrosserie as C
import bake_grille as B

PALETTE_APERCU = {'orange': (0, 102, 255), 'noir': (30, 28, 28), 'blanc': (238, 238, 236), 'gris': (150, 150, 150)}   # BGR
NOMS = ['orange', 'noir', 'blanc', 'gris']


def sigm(x): return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))


def probas_couleur(bgr):
    """(H, W, 3) uint8 BGR -> (H, W, 3) probabilites orange / noir / blanc (somme <= 1 : le reste = 'ne sait pas')."""
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[..., 0]; a = lab[..., 1] - 128.0; b = lab[..., 2] - 128.0
    chroma = np.hypot(a, b)
    ang = np.degrees(np.arctan2(b, a))                          # orange : autour de 50 deg
    p_or = sigm((chroma - 34) / 7) * sigm((ang - 28) / 5) * sigm((75 - ang) / 5) * sigm((L - 48) / 12)
    p_noir = (1 - p_or) * sigm((88 - L) / 9) * sigm((26 - chroma) / 6)
    p_blanc = (1 - p_or) * sigm((L - 138) / 9) * sigm((22 - chroma) / 5)
    return np.stack([p_or, p_noir, p_blanc], axis=-1)


def remplir(P, conf, prior, iters=6):
    """diffusion pousser-tirer : les texels sans confiance prennent la valeur de leurs voisins ; sinon l'a priori."""
    H, W = conf.shape
    num = P * conf[..., None]
    den = conf.copy()
    # pyramide
    nums, dens = [num], [den]
    for _ in range(iters):
        n = cv2.resize(nums[-1], None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
        d = cv2.resize(dens[-1], None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
        nums.append(n); dens.append(d)
    # remontee : a chaque niveau, on complete avec le niveau grossier la ou la confiance est faible
    out_n, out_d = nums[-1], dens[-1]
    for lvl in range(iters - 1, -1, -1):
        up_n = cv2.resize(out_n, (nums[lvl].shape[1], nums[lvl].shape[0]), interpolation=cv2.INTER_LINEAR)
        up_d = cv2.resize(out_d, (nums[lvl].shape[1], nums[lvl].shape[0]), interpolation=cv2.INTER_LINEAR)
        # l'info du niveau fin domine ; l'info grossiere complete (poids reduit)
        k = np.clip(dens[lvl] * 20.0, 0, 1)
        out_n = nums[lvl] + (1 - k)[..., None] * up_n * 0.999
        out_d = dens[lvl] + (1 - k) * up_d * 0.999
    res = out_n / np.maximum(out_d[..., None], 1e-9)
    k = np.clip(out_d * 6.0, 0, 1)[..., None]
    return res * k + prior * (1 - k)


def main(W=2048):
    bake = np.load(os.path.join(RACINE, 'livree', 'bake_%d.npz' % W))
    cams = ['p1', 'p2', 'p3', 'p4', 'p5']
    H = bake['p1_c'].shape[0]
    num = np.zeros((H, W, 3), np.float32); den = np.zeros((H, W), np.float32); dens_vis = np.zeros((H, W), np.float32)
    for k in cams:
        pr = probas_couleur(bake[k + '_c'])
        conf = pr.sum(axis=2)
        wk = bake[k + '_w'].astype(np.float32) ** 1.5
        num += pr * wk[..., None]                                  # = P_normalisee * (conf * wk)
        den += conf * wk
        dens_vis += wk
    fic = os.path.join(RACINE, 'livree', 'matieres_%d.npy' % W)
    mat = np.load(fic) if os.path.exists(fic) else np.zeros((H, W), np.uint8)
    a_combler = (mat == 5)                                        # logo retire : aucune photo ne compte, le covering voisin le remplace
    num[a_combler] = 0; den[a_combler] = 0; dens_vis[a_combler] = 0
    P3 = num / np.maximum(den[..., None], 1e-9)                   # probabilites normalisees (orange, noir, blanc)
    conf = np.clip(den / np.maximum(dens_vis, 1e-9), 0, 1) * np.clip(dens_vis * 400, 0, 1)   # confiance : part d'info sure x quantite d'info
    # a priori par position : dessous noir, haut arriere du toit blanc (gauche) / orange (droite), sinon noir
    patron = C.Patron(W)
    Pm, _ = patron.grille_surface()
    Patlas, _, _ = B.points_atlas(patron)
    prior = np.zeros((H, W, 3), np.float32)
    prior[..., 1] = 1.0
    zone = bake['zone']
    prior_m = prior[:patron.H_PRINC]
    d = C.D(Pm[..., 0]); y = Pm[..., 1]; z = Pm[..., 2]
    toit = (d > 2.9) & (z > 1.25)
    g = np.clip(0.5 + y / 0.30, 0, 1)                           # 1 a gauche (blanc), 0 a droite (orange), transition douce
    t = toit.astype(np.float32)
    prior_m[..., 0] = np.where(toit, 1 - g, prior_m[..., 0])
    prior_m[..., 1] = np.where(toit, 0, prior_m[..., 1])
    prior_m[..., 2] = np.where(toit, g, prior_m[..., 2])
    P3f = remplir(P3, conf, prior)
    # ailes avant : orange sur tout le cote, au-dessus du bas de caisse. Aucune photo ne les voit bien (p5 et p3 de trop loin, p2 de biais),
    # mais le profil et la face le montrent ; l'orange ne s'impose que la ou les photos ne disent rien (poids 1 - confiance)
    aile = np.zeros((H, W), np.float32)
    aile[:patron.H_PRINC] = (np.clip((z - 0.30) / 0.10, 0, 1) * np.clip((0.95 - d) / 0.15, 0, 1) * np.clip((np.abs(y) - 0.45) / 0.15, 0, 1))
    aile *= (1 - np.clip(conf, 0, 1))
    P3f = P3f * (1 - aile[..., None]) + np.array([1, 0, 0], np.float32) * aile[..., None]
    # le dessous de la caisse et l'interieur des passages de roue sont noirs
    z_atlas = Patlas[..., 2].astype(np.float32)
    bas = 1 - np.clip((z_atlas - 0.20) / 0.12, 0, 1)
    bas[(z_atlas == 0)] = 0                                       # texels sans surface (hors des ilots du bandeau) : rien a forcer
    P3f = P3f * (1 - bas[..., None]) + np.array([0, 1, 0], np.float32) * bas[..., None]
    # matieres : verre, phares, grille et feux sont neutres (noirs) dans le covering ; leur aspect vient de la matiere
    neutre = np.isin(mat, (1, 2, 3, 4)).astype(np.float32)
    P3f = P3f * (1 - neutre[..., None]) + np.array([0, 1, 0], np.float32) * neutre[..., None]
    P3f[-10:, -10:] = np.array([0, 1, 0], np.float32)                # pixel noir reserve (parois des passages de roue)
    res = np.concatenate([P3f, np.zeros((H, W, 1), np.float32)], axis=2)
    np.save(os.path.join(RACINE, 'livree', 'classes_%d.npy' % W), res.astype(np.float16))
    # textures livrees : covering (orange, noir, blanc en RGB) et matieres (verre, phare, feu, grille en RGBA, adoucies)
    rgb = np.clip(P3f / np.maximum(P3f.sum(axis=2, keepdims=True), 1e-6), 0, 1)
    cv2.imwrite(os.path.join(RACINE, 'livree', 'livree_%d.png' % W), cv2.cvtColor((rgb * 255 + 0.5).astype(np.uint8), cv2.COLOR_RGB2BGR),
                [cv2.IMWRITE_PNG_COMPRESSION, 9])
    m4 = np.stack([(mat == k).astype(np.float32) for k in (1, 2, 3, 4)], axis=-1)
    m4 = cv2.GaussianBlur(m4, (0, 0), 1.2 * W / 1024)
    cv2.imwrite(os.path.join(RACINE, 'livree', 'matieres_%d.png' % W), cv2.cvtColor((np.clip(m4, 0, 1) * 255 + 0.5).astype(np.uint8), cv2.COLOR_RGBA2BGRA),
                [cv2.IMWRITE_PNG_COMPRESSION, 9])
    # apercu
    pal = np.array([PALETTE_APERCU[n] for n in NOMS], np.float32)
    ap = (res[..., :, None] * pal[None, None, :, :]).sum(axis=2)
    cv2.imwrite(os.path.join(RACINE, 'livree', 'apercu_classes_%d.png' % W), np.clip(ap, 0, 255).astype(np.uint8))
    cv2.imwrite(os.path.join(RACINE, 'livree', 'confiance_%d.png' % W), (np.clip(conf, 0, 1) * 255).astype(np.uint8))
    print('ok', res.shape)


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2048)
