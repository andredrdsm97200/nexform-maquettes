"""Carrosserie de la Renault Megane RS Trophy (Megane IV, 5 portes) : coque pleine, profil par stations.

Cotes en metres reels. Repere : x vers l'avant, y vers la gauche (babord), z vers le haut, sol z = 0,
origine au milieu de l'empattement. Cotes constructeur : longueur 4,372 ; empattement 2,669 ;
porte-a-faux avant 0,916 / arriere 0,786 ; largeur 1,874 (1,814 aux portes) ; hauteur 1,435.
Le reste (profil, largeurs, rayons) est ajuste sur les silhouettes des 5 photos du client (donnees/forme.json).

La coque est un loft de sections (une section tous les 1 a 3 cm) : chaque section est un polygone de
points de controle arrondis par des raccords (coins). Le meme nombre de points par section permet de
donner a chaque sommet une coordonnee de texture (u = distance au nez, v = position autour de la section) :
c'est le « patron » du covering.
"""
import json
import os
import numpy as np
from scipy.interpolate import PchipInterpolator
import trimesh
from manifold3d import Manifold, Mesh

L_TOT = 4.372
EMPATTEMENT = 2.669
PAF_AV = 0.916
XA = EMPATTEMENT / 2
X_NEZ = XA + PAF_AV            # x du nez
R_ROUE = 0.327                 # 245/35 R19
R_ARCHE = 0.372                # rayon de la decoupe de passage de roue
Y_FOND_ARCHE = 0.60            # fond du passage de roue (la roue est entre 0,675 et 0,92)


def X(d): return X_NEZ - np.asarray(d, float)
def D(x): return X_NEZ - np.asarray(x, float)


def _tab(pts):
    a = np.array(pts, float)
    return PchipInterpolator(a[:, 0], a[:, 1], extrapolate=True)

# ---- tables en fonction de d (distance au nez, m) -----------------------------------------------------------
ZT = _tab([(0.000, 0.690), (0.010, 0.730), (0.035, 0.762), (0.090, 0.787), (0.30, 0.806), (0.80, 0.855),
           (1.20, 0.915), (1.45, 0.953), (1.56, 0.978), (1.70, 1.062), (1.90, 1.188), (2.10, 1.298),
           (2.30, 1.385), (2.45, 1.417), (2.70, 1.432), (2.95, 1.436), (3.40, 1.430), (3.80, 1.412),
           (3.96, 1.398), (4.06, 1.368), (4.16, 1.285), (4.23, 1.180), (4.285, 1.080), (4.33, 0.945),
           (4.372, 0.800)])                                   # dessus, sur l'axe
ZB = _tab([(0.000, 0.200), (0.02, 0.160), (0.06, 0.130), (0.12, 0.120), (3.90, 0.120), (4.00, 0.200),
           (4.10, 0.270), (4.20, 0.300), (4.372, 0.310)])     # dessous
WS = _tab([(0.000, 0.560), (0.015, 0.650), (0.050, 0.745), (0.110, 0.815), (0.200, 0.870), (0.380, 0.912),
           (0.650, 0.934), (0.916, 0.937), (1.25, 0.926), (1.60, 0.912), (2.20, 0.907), (2.90, 0.907),
           (3.30, 0.918), (3.585, 0.937), (3.85, 0.936), (4.05, 0.926), (4.18, 0.905), (4.27, 0.868),
           (4.33, 0.810), (4.372, 0.700)])                    # demi-largeur maxi
WSH = _tab([(0.000, 0.525), (0.015, 0.615), (0.050, 0.710), (0.110, 0.780), (0.200, 0.835), (0.380, 0.877),
            (0.650, 0.899), (0.916, 0.902), (1.25, 0.891), (1.60, 0.877), (2.20, 0.872), (2.90, 0.872),
            (3.30, 0.883), (3.585, 0.902), (3.85, 0.901), (4.05, 0.891), (4.18, 0.870), (4.27, 0.833),
            (4.33, 0.775), (4.372, 0.665)])                   # demi-largeur a l'epaule (bas des vitres) : WS - 0,035 a l'origine
ZW = _tab([(0.0, 0.40), (0.10, 0.55), (0.30, 0.62), (0.90, 0.66), (1.8, 0.66), (2.8, 0.68), (3.585, 0.74),
           (4.1, 0.78), (4.30, 0.76), (4.372, 0.70)])         # hauteur de la largeur maxi
ZBELT = _tab([(0.0, 0.60), (0.1, 0.72), (0.4, 0.82), (0.9, 0.92), (1.4, 0.945), (1.75, 1.010), (2.1, 1.040),
              (2.6, 1.075), (3.1, 1.110), (3.6, 1.130), (4.0, 1.135), (4.15, 1.125), (4.28, 1.000),
              (4.372, 0.760)])                                # ligne de ceinture (bas des vitres)
WT = _tab([(0.0, 0.50), (0.05, 0.62), (0.3, 0.72), (0.9, 0.77), (1.45, 0.80), (1.56, 0.80), (1.70, 0.775),
           (1.90, 0.735), (2.1, 0.70), (2.3, 0.675), (2.7, 0.685), (3.2, 0.69), (3.7, 0.675), (3.96, 0.655),
           (4.1, 0.66), (4.2, 0.72), (4.28, 0.78), (4.33, 0.76), (4.372, 0.66)])  # demi-largeur du dessus (capot, toit)
EDGE = _tab([(0.0, 0.004), (1.4, 0.008), (1.8, 0.020), (2.5, 0.026), (3.9, 0.026), (4.1, 0.020), (4.3, 0.006),
             (4.372, 0.004)])                                 # chute du bord du dessus (bombe)
R_CAPOT = _tab([(0.0, 0.10), (1.4, 0.10), (1.75, 0.025), (4.0, 0.025), (4.25, 0.10), (4.372, 0.10)])  # rayon des angles hauts

# ---- forme ajustee sur les photos ------------------------------------------------------------------------------
# donnees/forme.json (outils/ajustement/) remplace les tables ci-dessus par celles qui collent aux silhouettes des 5 photos
# du client. TABLES_ORIGINE garde les tables d'avant l'ajustement (v1) : c'est le point de depart de l'ajustement.
TABLES_AJUSTEES = ('ZT', 'WS', 'WT', 'ZB', 'ZW', 'WSH')
TABLES_ORIGINE = {_nom: globals()[_nom] for _nom in TABLES_AJUSTEES}
FORME_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'donnees', 'forme.json')
if os.path.exists(FORME_JSON):
    with open(FORME_JSON, encoding='utf-8') as _f:
        for _nom, _t in json.load(_f)['tables'].items():
            globals()[_nom] = PchipInterpolator(_t['d'], _t['v'], extrapolate=True)

N_ECH = 5                      # points par coin arrondi


def _raccords(P, rayons):
    """Polyligne ouverte P[0..n-1] ; coins 1..n-2 arrondis (Bezier quadratique, rayon approx.). -> points."""
    out = [P[0]]
    for i in range(1, len(P) - 1):
        a, b, c = P[i - 1], P[i], P[i + 1]
        u, v = a - b, c - b
        lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        u, v = u / lu, v / lv
        cosang = np.clip(u @ v, -1, 1)
        ang = np.arccos(cosang)                     # angle interieur
        r = rayons[i]
        t = r / max(np.tan(ang / 2), 1e-6) if ang < np.pi - 1e-4 else 0.0
        t = min(t, 0.45 * lu, 0.45 * lv)
        t = max(t, 0.0015)
        t1, t2 = b + u * t, b + v * t
        for s in np.linspace(0, 1, N_ECH):
            out.append((1 - s) ** 2 * t1 + 2 * s * (1 - s) * b + s ** 2 * t2)
    out.append(P[-1])
    return np.array(out)


def section(d):
    """Contour (y,z) de la section a la distance d du nez : du dessous (axe) vers le haut cote gauche (y>0),
    puis retour cote droit. Retourne un tableau (N,2)."""
    d = float(np.clip(d, 0, L_TOT))
    zt, zb, ws, zw = float(ZT(d)), float(ZB(d)), float(WS(d)), float(ZW(d))
    wt, e = float(WT(d)), float(EDGE(d))
    wsh = float(WSH(d))
    zbelt = min(float(ZBELT(d)), zt - 0.035)
    wb = max(ws - 0.075, 0.1)
    if d < 0.12:                                    # le nez : dessous plein largeur
        wb = ws - 0.03
    hood = np.clip((1.62 - d) / 0.25, 0, 1) if d < 1.9 else 0.0   # 1 = capot / ailes, 0 = habitacle
    tail = np.clip((d - 4.12) / 0.15, 0, 1)
    hood = max(hood, tail)
    # coin d'epaule P4 et debut de vitre P5
    p4 = np.array([wsh, zbelt])
    p5 = np.array([wsh - 0.040, zbelt + 0.012])
    if hood > 0:
        p4h = np.array([ws - 0.04, zt - 0.06])
        p5h = np.array([(ws - 0.04 + wt) / 2, zt - 0.025])
        p4 = p4 * (1 - hood) + p4h * hood
        p5 = p5 * (1 - hood) + p5h * hood
    P = np.array([[0.0, zb],
                  [wb, zb],
                  [ws, zw],
                  p4,
                  p5,
                  [wt, zt - e],
                  [0.5 * wt, zt - 0.25 * e],
                  [0.0, zt]])
    r_haut = float(R_CAPOT(d))
    rayons = [0, 0.035, 0.28, 0.02 + 0.08 * hood, 0.02 + 0.04 * hood, r_haut, 0.4, 0]
    # garde-fou : p5 ne doit pas depasser wt vers l'exterieur ; en cas d'inversion on rapproche
    if P[4, 0] < P[5, 0]:
        P[4, 0] = P[5, 0] + 0.002
    if P[3, 0] < P[4, 0]:
        P[3, 0] = P[4, 0] + 0.002
    half = _raccords(P, rayons)
    # contour complet : axe-bas -> gauche -> axe-haut -> droite -> (retour)
    right = half[::-1][1:-1].copy()
    right[:, 0] *= -1
    return np.vstack([half, right])


N_PTS = len(section(2.0))


def stations(pas_nez=0.0125):
    d = np.unique(np.concatenate([
        np.linspace(0, 0.20, 17), np.linspace(0.20, 1.50, 44), np.linspace(1.50, 2.40, 31),
        np.linspace(2.40, 4.00, 48), np.linspace(4.00, 4.372, 38)]))
    return d


def vref():
    """Position v (0..1) de chaque point de section = abscisse curviligne de la section de reference."""
    c = section(2.5)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([c, c[:1]]), axis=0), axis=1))]
    return (s[:-1] / s[-1])


V_REF = vref()


def loft_points(ds):
    pts = []
    for d in ds:
        yz = section(d)
        pts.append(np.column_stack([np.full(len(yz), X(d)), yz[:, 0], yz[:, 1]]))
    return np.array(pts)                           # (S, N, 3)


def _faces_loft(S, N):
    F = []
    for i in range(S - 1):
        for j in range(N):
            a, b = i * N + j, i * N + (j + 1) % N
            c, d = (i + 1) * N + (j + 1) % N, (i + 1) * N + j
            F += [[a, b, c], [a, c, d]]
    return np.array(F)


def coque_brute():
    """Loft ferme (avec bouchons plans) -> (V, F, nb_sommets_loft, caps)."""
    ds = stations()
    P = loft_points(ds)
    S, N, _ = P.shape
    V = P.reshape(-1, 3)
    F = _faces_loft(S, N)
    c0, c1 = P[0].mean(axis=0), P[-1].mean(axis=0)
    V = np.vstack([V, c0, c1])
    i0, i1 = len(V) - 2, len(V) - 1
    base = (S - 1) * N
    cap = []
    for j in range(N):
        cap.append([i0, (j + 1) % N, j])
        cap.append([i1, base + j, base + (j + 1) % N])
    F = np.vstack([F, cap])
    tm = trimesh.Trimesh(V, F, process=False)
    if tm.volume < 0:
        F = F[:, ::-1]
    return V, F, ds


def _cylindre_y(xc, zc, r, y0, y1, n=96):
    return (Manifold.cylinder(abs(y1 - y0), r, r, n, True)
            .rotate([90, 0, 0]).translate([xc, (y0 + y1) / 2, zc]))


def coque_avec_arches():
    """Coque pleine avec les 4 passages de roue. Retourne trimesh.Trimesh."""
    V, F, ds = coque_brute()
    m = Manifold(Mesh(vert_properties=V.astype(np.float32), tri_verts=F.astype(np.uint32)))
    assert m.status().name == "NoError", m.status()
    cut = None
    for sx in (+1, -1):
        for sy in (+1, -1):
            c = _cylindre_y(sx * XA, R_ROUE, R_ARCHE, sy * Y_FOND_ARCHE, sy * 1.3)
            cut = c if cut is None else cut + c
    m = m - cut
    mm = m.to_mesh()
    return trimesh.Trimesh(np.asarray(mm.vert_properties[:, :3], float), np.asarray(mm.tri_verts), process=False)


class Patron:
    """Atlas de texture de la coque, carre en haut (coque : u = d / L, v = abscisse curviligne de la section de reference)
    et bandeau en bas (bouchon avant a gauche, bouchon arriere a droite, projection plane). Taille : W x 1,25 W."""

    def __init__(self, W=2048):
        self.W = int(W)
        self.H_PRINC = self.W
        self.H = int(round(self.W * 1.25))
        self.H_BAND = self.H - self.H_PRINC
        self.dg = np.linspace(0, L_TOT, 2049)
        self.sec = np.array([section(d) for d in self.dg])           # (n, N, 2)

    # ---- sens direct : texel -> point 3D -------------------------------------------------------------------
    def grille_surface(self):
        """points 3D (W, W, 3) [ligne, colonne] et normales sortantes de la coque pour chaque texel de la zone principale."""
        W = self.W
        d = (np.arange(W) + 0.5) / W * L_TOT
        secs = np.array([section(x) for x in d])                     # (W, N, 2)
        v = (np.arange(self.H_PRINC) + 0.5) / self.H_PRINC
        vr = np.r_[V_REF, 1.0]
        k = np.clip(np.searchsorted(vr, v, side='right') - 1, 0, len(V_REF) - 1)
        t = (v - vr[k]) / (vr[k + 1] - vr[k])
        k2 = (k + 1) % len(V_REF)
        Y = secs[:, k, 0] * (1 - t) + secs[:, k2, 0] * t             # (W colonnes, H lignes)
        Z = secs[:, k, 1] * (1 - t) + secs[:, k2, 1] * t
        P = np.zeros((self.H_PRINC, W, 3))
        P[..., 0] = X(d)[None, :]
        P[..., 1] = Y.T
        P[..., 2] = Z.T
        # normales : produit vectoriel des tangentes
        du = np.gradient(P, axis=1)
        dv = np.gradient(P, axis=0)
        n = np.cross(du, dv)
        n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-12)
        # orientation : la normale du toit doit pointer vers le haut
        ir = int(np.argmin(np.abs(d - 3.0)))
        jr = int(np.argmax(P[:, ir, 2]))
        if n[jr, ir, 2] < 0:
            n = -n
        return P, n

    # ---- sens inverse : point 3D -> (u, v) ------------------------------------------------------------------
    def inverse(self, V):
        """pour des points 3D : (u, v, ecart) ; v = position sur la section (0..1 selon V_REF), ecart = distance a la section."""
        d = D(V[:, 0])
        gi = np.clip(np.rint(d / L_TOT * (len(self.dg) - 1)).astype(int), 0, len(self.dg) - 1)
        out_v = np.zeros(len(V)); out_e = np.zeros(len(V))
        for k in range(0, len(V), 4000):
            idx = slice(k, k + 4000)
            S = self.sec[gi[idx]]                                    # (m, N, 2)
            A = S
            B = np.roll(S, -1, axis=1)
            p = V[idx][:, 1:3][:, None, :]
            ab = B - A
            t = np.clip(np.sum((p - A) * ab, axis=2) / np.maximum(np.sum(ab * ab, axis=2), 1e-12), 0, 1)
            q = A + ab * t[..., None]
            dist = np.linalg.norm(p - q, axis=2)
            j = dist.argmin(axis=1)
            rows = np.arange(len(j))
            tj = t[rows, j]
            vr = np.r_[V_REF, 1.0]
            out_v[idx] = vr[j] + (vr[j + 1] - vr[j]) * tj
            out_e[idx] = dist[rows, j]
        return d / L_TOT, out_v, out_e

    # ---- bouchons : les faces qui regardent l'avant (nez) ou l'arriere (hayon) sont projetees a plat -----------------
    # (vue de face / vue de dos) sur le bandeau du bas : le plaquage y est net, au lieu d'etre ecrase dans la zone principale
    Y_DEMI_BANDE = 0.90                              # demi-largeur couverte par chaque bouchon (m)
    ZONE_BOUCHON = {False: (0.82, 0.10), True: (1.40, 0.12)}   # (z haut, z bas) couverts : avant, arriere (m)
    SEUIL_NX = 0.45                                  # une face est « de face / de dos » si sa normale regarde l'axe de la voiture a plus de cela
    D_AVANT_MAX, D_ARRIERE_MIN = 1.00, 3.90          # et seulement dans le nez / le hayon (distance au nez, m)

    @staticmethod
    def sur_arche(V, F, tol=1.5e-3):
        """triangles des passages de roue (paroi du cylindre de decoupe et fond plat) : tous leurs sommets sont sur la decoupe."""
        T = V[F]
        bon = np.zeros(len(F), bool)
        for sx in (+1, -1):
            r = np.hypot(T[:, :, 0] - sx * XA, T[:, :, 2] - R_ROUE)
            cyl = np.all(np.abs(r - R_ARCHE) < tol, axis=1) & np.all(np.abs(T[:, :, 1]) > Y_FOND_ARCHE - tol, axis=1)
            fond = np.all(np.abs(np.abs(T[:, :, 1]) - Y_FOND_ARCHE) < tol, axis=1) & np.all(r < R_ARCHE + tol, axis=1)
            bon |= cyl | fond
        return bon

    def choix_faces(self, V, F):
        """Pour chaque triangle : 0 zone principale, 1 paroi de passage de roue (pixel noir), 2 bouchon avant, 3 bouchon arriere."""
        cent = V[F].mean(axis=1)
        n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        dc = D(cent[:, 0])
        bout_av = np.all(D(V[F][:, :, 0]) < 1e-4, axis=1)
        bout_ar = np.all(D(V[F][:, :, 0]) > L_TOT - 1e-4, axis=1)
        paroi = self.sur_arche(V, F)
        avant = ~paroi & (bout_av | ((dc < self.D_AVANT_MAX) & (n[:, 0] > self.SEUIL_NX)))
        arriere = ~paroi & (bout_ar | ((dc > self.D_ARRIERE_MIN) & (n[:, 0] < -self.SEUIL_NX)))
        kind = np.zeros(len(F), np.uint8)
        kind[paroi] = 1; kind[avant] = 2; kind[arriere] = 3
        return kind

    def uv_bouchon(self, verts, arriere):
        """UV (0..1) des points d'un bouchon plan. Avant : moitie gauche de la bande ; arriere : moitie droite."""
        # vu de l'exterieur : a l'avant (regard vers -x) la droite de la voiture est a gauche de l'image ; a l'arriere, l'inverse
        s = (0.5 + verts[:, 1] / (2 * self.Y_DEMI_BANDE)) if arriere else (0.5 - verts[:, 1] / (2 * self.Y_DEMI_BANDE))
        u = (0.5 * arriere) + 0.5 * np.clip(s, 0, 1)
        z_haut, z_bas = self.ZONE_BOUCHON[bool(arriere)]
        r = (z_haut - verts[:, 2]) / (z_haut - z_bas)
        v = (self.H_PRINC + np.clip(r, 0, 1) * self.H_BAND) / self.H
        return np.column_stack([u, v])

    def pixel_noir(self):
        return np.array([(self.W - 3.0) / self.W, (self.H - 3.0) / self.H])

    def uv_atlas(self, V, F, kind=None):
        """UV (0..1, origine en haut a gauche de l'image : texture.flipY = false) pour le maillage de la coque.
        Retourne (V2, F2, UV2) : sommets dupliques par triangle. Les triangles de paroi des passages de roue pointent sur
        un pixel noir reserve ; les bouchons avant/arriere sont projetes sur la bande du bas."""
        u, v, ecart = self.inverse(V)
        kind = self.choix_faces(V, F) if kind is None else kind
        V2, UV2 = [], []
        def add(idx, uvfun):
            if not idx.any(): return
            tri = F[idx]
            V2.append(V[tri].reshape(-1, 3))
            UV2.append(uvfun(tri))
        def uv_main(tri):
            uu = u[tri]; vv = v[tri].copy()
            # couture sous la caisse : un triangle a cheval sur v = 0 / 1 prend v = 1 pour ses sommets proches de 0
            bas = (vv.max(axis=1) - vv.min(axis=1)) > 0.5
            vv[bas & True] = np.where(vv[bas] < 0.5, vv[bas] + 1.0, vv[bas])
            return np.column_stack([uu.reshape(-1), (vv * self.H_PRINC / self.H).reshape(-1)])
        add(kind == 0, uv_main)
        add(kind == 1, lambda tri: np.tile(self.pixel_noir(), (tri.size, 1)))
        add(kind == 2, lambda tri: self.uv_bouchon(V[tri].reshape(-1, 3), False))
        add(kind == 3, lambda tri: self.uv_bouchon(V[tri].reshape(-1, 3), True))
        V2 = np.vstack(V2); UV2 = np.vstack(UV2)
        F2 = np.arange(len(V2)).reshape(-1, 3)
        return V2, F2, UV2


if __name__ == '__main__':
    tm = coque_avec_arches()
    print('sommets', len(tm.vertices), 'triangles', len(tm.faces), 'etanche', tm.is_watertight, 'volume m3 %.3f' % tm.volume)
    print('bbox', tm.bounds.round(3).tolist())
