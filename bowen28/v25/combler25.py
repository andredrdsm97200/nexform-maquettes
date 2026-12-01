"""Coussins de plat-bord ajustés à la coque déjà imprimée (v25.4, v25.5).

v25.4 (26 novembre 2026, coque déjà imprimée) : un jour entre le coussin de plat-bord 3 et la paroi du cockpit, des 2
côtés (la paroi est courbe en plan, la face du coussin v23 était plane) : la face côté coque a suivi la paroi au jeu de
0,1 mm, et les coussins se sont imprimés debout sur leur dessous aplani.

v25.5 (27 novembre 2026, demandes d'André, sur la coque telle qu'elle est imprimée) : un seul coussin de plat-bord
d'un seul tenant par côté, qui s'arrête en bas là où s'arrêtent les bandes blanches (ses traits violets), avec le même
arrondi que le blanc, des courbes douces, clipsé sur les bandes, sans jour.
Les bandes blanches sont des nervures de la coque : dalles inclinées de 15° vers l'avant, prolongées sous un coude
(y ≈ 50 à 52 mm) par une languette verticale qui suit le chanfrein du bas jusqu'à la paroi. Le coussin est maintenant
dessiné sur elles :
  - carte de saillie : la paroi du cockpit vue depuis l'axe (carte de profondeur de la coque), la paroi lissée
    (paroi), et ce qui en dépasse : les 6 nervures de chaque côté (nervures) ;
  - profil nominal de chaque bord de nervure, de la paroi jusqu'au haut de la nervure : moyenne des 2 côtés (la coque
    est symétrique), défauts d'impression courts écartés (médiane glissante sur 3 mm), angles adoucis (lissage de
    0,5 mm) ;
  - le coussin est une suite de sections (pas de 0,5 mm) : son avant passe par les bords des nervures (interpolé
    entre elles, ramené à la hauteur relative entre le bas et le haut des nervures), descend jusqu'à la paroi là où le
    coussin n'a plus que 0,3 mm d'épaisseur ; en haut, une courbe tangente rejoint le dessus, plan (0,95 mm au-dessus
    des hauts de nervure des paires 1 et 3), pour l'impression ;
  - on retire la coque, grossie du jeu (0,1 mm) et balayée dans le sens de la pose (le coussin glisse tout droit vers
    la paroi, règle 1), et les fentes des nervures, traversantes (les bandes blanches restent visibles sur toute leur
    hauteur) ; une rainure au dos devant chaque anneau de pare-battage laisse passer la ficelle ;
  - clipsé : une côte d'écrasement de chaque côté de chaque fente (commun/emboitements.py, règle 2), sur la pièce
    imprimée seulement ;
  - il s'imprime à l'envers, posé sur son dessus plan : ses 7 morceaux entre les fentes ne tiennent ensemble que par
    le dessus (au-dessus des nervures), qui est alors sur le plateau ; aucun support ;
  - contrôle de la règle 3 (affleurement) : bandes blanches et coussin à 0,2 mm près le long de chaque fente, bas du
    coussin à 0,4 mm près de la fin du blanc ; s4_coussins.py arrête la construction sinon.
(Versions abandonnées le 27 novembre : bas descendu de 4 mm, puis remonté pour centrer les bandes ; le bout arrondi des
bandes dépassait sous le coussin.)
Repère de la visionneuse (mm, x avant, y haut, z tribord), comme coussins_v25.pkl.
"""
import math
import os
import sys
import numpy as np
from scipy.ndimage import median_filter, gaussian_filter, gaussian_filter1d, label
from manifold3d import Manifold, Mesh, CrossSection, OpType, JoinType

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'commun'))
import emboitements as EMB

JEU = 0.10                   # jeu contre la coque (fit25.C)
RES = 0.05                   # mm : pas de la carte de saillie
ZONE = (60.0, 250.0, 43.0, 69.0)      # x0, x1, y0, y1 : la paroi du cockpit au droit des coussins
T15 = math.tan(math.radians(15))      # inclinaison des bandes (vers l'avant)
P_BAS = 0.40                 # bas du coussin : là où il n'est plus qu'à 0,4 mm de la paroi (0,3 mm d'épaisseur)
NU = 160                     # points du profil avant
PAS_X = 0.5                  # mm : pas des sections
PONT = 0.95                  # dessus plan : 0,95 mm au-dessus des hauts de nervure des paires 1 et 3
LISSE = 0.5                  # mm : arrondi des angles du profil
FILTRE = 3.0                 # mm : médiane glissante qui écarte les petits défauts d'impression des nervures
RAINURE = (0.75, 1.0)        # rainure de la ficelle au dos du coussin : demi-largeur, profondeur
COTE_Y = 58.0                # hauteur des côtes d'écrasement (face avant des nervures, pleine profondeur)
COTE_ENTREE = 1.0            # la côte commence 1 mm après l'entrée de la fente (le coussin s'engage sans forcer)
COTE_AVANT = 0.7             # et s'arrête 0,7 mm avant la face avant (cachée)
# règle 3 (LIGNE_DE_CONDUITE.md) : contrôlée sur chaque coussin à chaque construction
AFFLEURE = 0.20              # mm : écart permis entre une bande blanche et le coussin à côté d'elle
DEFAUT = 0.30                # mm : bande imprimée qui s'écarte de son profil nominal = défaut de la coque (signalé)
BAS = 0.40                   # mm : écart permis entre le bas du coussin et la fin du blanc à la paroi (dont le
                             # bout du biseau blanc plus fin que P_BAS, qu'un bord de coussin ne peut pas suivre)


def _boite(x, y, z):
    return Manifold.cube([x[1] - x[0], y[1] - y[0], z[1] - z[0]]).translate([x[0], y[0], z[0]])


def _tris(m):
    me = m.to_mesh()
    return np.asarray(me.vert_properties, float)[:, :3], np.asarray(me.tri_verts, np.int64)


def paroi_z(coque, x, s, y=57.0):
    """Face intérieure de la paroi du cockpit en (x, y), côté s."""
    z0, z1 = (-75.0, -30.0) if s < 0 else (30.0, 75.0)
    b = (coque ^ _boite((x - 0.2, x + 0.2), (y - 0.2, y + 0.2), (z0, z1))).bounding_box()
    return b[5] if s < 0 else b[2]


# ---- carte de saillie -------------------------------------------------------------------------------------------------
def carte(coque, s, dmin=40.0, dmax=60.0):
    """Profondeur d = |z| de la surface de la coque la plus proche de l'axe, vue depuis l'axe vers la paroi s (rendu en
    z-buffer, au pas RES). Renvoie (xs, ys, D) ; ligne j : y croissant."""
    X0, X1, Y0, Y1 = ZONE
    V, F = _tris(coque)
    W = int(round((X1 - X0) / RES)); H = int(round((Y1 - Y0) / RES))
    D = np.full((H, W), np.inf)
    dd = s * V[:, 2]
    T = V[F]; TD = dd[F]
    keep = ((T[:, :, 0].max(1) >= X0) & (T[:, :, 0].min(1) <= X1) & (T[:, :, 1].max(1) >= Y0) & (T[:, :, 1].min(1) <= Y1)
            & (TD.max(1) >= dmin) & (TD.min(1) <= dmax))
    for t, td in zip(T[keep], TD[keep]):
        px = (t[:, 0] - X0) / RES - 0.5; py = (t[:, 1] - Y0) / RES - 0.5
        i0, i1 = int(max(0, math.ceil(px.min()))), int(min(W - 1, math.floor(px.max())))
        j0, j1 = int(max(0, math.ceil(py.min()))), int(min(H - 1, math.floor(py.max())))
        if i1 < i0 or j1 < j0:
            continue
        ii, jj = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1))
        (ax, bx, cx), (ay, by, cy) = px, py
        de = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(de) < 1e-12:
            continue
        l1 = ((by - cy) * (ii - cx) + (cx - bx) * (jj - cy)) / de
        l2 = ((cy - ay) * (ii - cx) + (ax - cx) * (jj - cy)) / de
        l3 = 1 - l1 - l2
        m = (l1 >= -1e-9) & (l2 >= -1e-9) & (l3 >= -1e-9)
        if not m.any():
            continue
        z = l1 * td[0] + l2 * td[1] + l3 * td[2]
        sub = D[j0:j1 + 1, i0:i1 + 1]
        upd = m & (z < sub) & (z >= dmin) & (z <= dmax)
        sub[upd] = z[upd]
    xs = X0 + (np.arange(W) + 0.5) * RES; ys = Y0 + (np.arange(H) + 0.5) * RES
    return xs, ys, D


def paroi(xs, ys, D):
    """Paroi lissée W(x, y) : la surface la plus profonde localement, sans nervures ni poches d'anneau."""
    Dn = np.where(np.isfinite(D), D, np.nan)
    ref = median_filter(np.where(np.isnan(Dn), np.nanmedian(Dn), Dn), size=(1, int(12 / RES)), mode='nearest')
    ok = np.isfinite(Dn) & (np.abs(Dn - ref) < 0.35)
    for it in range(3):
        Wl = np.full_like(Dn, np.nan)
        for j in range(Dn.shape[0]):
            g = ok[j]
            if g.sum() > 10:
                Wl[j] = np.interp(xs, xs[g], Dn[j, g])
        bon = np.isfinite(Wl).all(axis=1)          # lignes sans paroi (au-dessus du plat-bord) : la plus proche
        jb = np.where(bon)[0]
        for j in np.where(~bon)[0]:
            Wl[j] = Wl[jb[np.argmin(abs(jb - j))]]
        Wl = gaussian_filter(Wl, sigma=(0.5 / RES, 1.0 / RES), mode='nearest')
        ok = np.isfinite(Dn) & (np.abs(Dn - Wl) < 0.25)
    return Wl


def nervures(xs, ys, P):
    """Les 6 nervures (saillie de plus de 2 mm, du coude au haut) : bords nominaux (bord - 15° constant), hauteur du
    coude et du haut ; et, ligne par ligne, leur empreinte réelle (pour les fentes)."""
    lab, n = label(P > 2.0)
    out = []
    for k in range(1, n + 1):
        jj, ii = np.where(lab == k)
        if len(jj) < 2000 or not (46.0 < ys[jj].min() < 50.0 and ys[jj].max() > 60.0):
            continue
        rows = []
        for j in np.unique(jj):
            c = np.where(lab[j] == k)[0]
            if len(c) >= 20:
                rows.append((ys[j], xs[c.min()], xs[c.max()]))
        r = np.array(rows); y = r[:, 0]
        hautes = (y > 52.5) & (y < y.max() - 0.5)
        L0 = float(np.median(r[hautes, 1] - T15 * (y[hautes] - 56.0)))
        R0 = float(np.median(r[hautes, 2] - T15 * (y[hautes] - 56.0)))
        dev = np.abs(r[:, 1] - T15 * (y - 56.0) - L0)
        bas = np.where((dev > 0.06) & (y < 54.0))[0]
        y_coude = float(y[bas.max()] + RES) if len(bas) else float(y.min())
        # empreinte reelle : partie forte, puis languette (colonnes pleines 1,5 mm plus haut) jusqu'a son bout
        jl = np.unique(jj)
        jref = min(jl.min() + int(1.5 / RES), jl.max())
        cols = np.where(lab[jref] == k)[0]
        emp = {}
        j = jref
        while j > 0 and (P[j - 1, cols] > 0.15).sum() >= 10:
            j -= 1
        for jx in range(j, jl.max() + 1):
            c = np.where(lab[jx] == k)[0] if jx >= jref else cols[P[jx, cols] > 0.15]
            if len(c) >= 5:
                emp[jx] = (xs[c.min()], xs[c.max()])
        out.append(dict(k=k, L0=L0, R0=R0, y_coude=y_coude, y_haut=float(y.max()), emp=emp))
    return sorted(out, key=lambda q: q['L0'])


def bord_x(n, y, c):
    """x du bord c ('L' ou 'R') de la nervure n à la hauteur y (languette verticale sous le coude)."""
    return (n['L0'] if c == 'L' else n['R0']) + T15 * (max(y, n['y_coude']) - 56.0)


def profil_bords(xs, ys, P, nerv):
    """Saillie le long de chaque bord de nervure (6 colonnes à l'intérieur), ligne par ligne."""
    out = []
    for n in nerv:
        for c in ('L', 'R'):
            v = np.full(len(ys), np.nan)
            for j, y in enumerate(ys):
                if 44.5 <= y <= n['y_haut'] - 0.1:
                    i = int(round((bord_x(n, y, c) - xs[0]) / RES))
                    v[j] = np.median(P[j, i + 3:i + 9] if c == 'L' else P[j, i - 8:i - 2])
            out.append(v)
    return out


def nominal(pb, pt):
    """Profil nominal d'un bord : moyenne des 2 côtés, petits défauts écartés, angles adoucis.
    Le bas n'est pas lissé : le coussin s'arrête là où s'arrête le blanc imprimé, avec la même forme (en bas de la
    paire 3, le blanc finit par une marche franche de 1,5 mm ; lissée, elle faisait descendre le coussin 0,4 mm plus
    bas que le blanc et laissait le bout des bandes dépasser de 0,5 mm). Les filtres ne voient donc que le profil
    au-dessus du bas, prolongé vers le bas par sa propre pente pour ne pas biaiser les premiers points."""
    out = []
    marge = int(FILTRE / RES) + int(3 * LISSE / RES) + 2
    for a, b in zip(pb, pt):
        m = np.where(np.isfinite(a) & np.isfinite(b), 0.5 * (a + b), np.fmax(a, b))
        idx = np.where(np.isfinite(m))[0]
        seg = idx[idx >= idx[np.argmax(m[idx] >= P_BAS)]]          # du bas du coussin jusqu'en haut
        debut = m[seg[:int(1.0 / RES)]]
        pente_bas = np.polyfit(np.arange(len(debut)), debut, 1)[0]
        w = np.r_[m[seg[0]] + pente_bas * np.arange(-marge, 0), m[seg]]
        v = median_filter(w, size=int(FILTRE / RES) + 1, mode='nearest')
        r = m.copy(); r[seg] = gaussian_filter1d(v, sigma=LISSE / RES, mode='nearest')[marge:]
        out.append(r)
    return out


# ---- le coussin -----------------------------------------------------------------------------------------------------
def _loft(secs):
    """Solide fermé d'une suite de sections (même nombre de points), bouts fermés en éventail."""
    n = len(secs[0]); m = len(secs)
    V = np.vstack(secs)
    a = np.arange(m - 1)[:, None] * n; k = np.arange(n)[None, :]; k2 = (k + 1) % n
    F = np.r_[np.stack([a + k, a + n + k, a + n + k2], -1).reshape(-1, 3), np.stack([a + k, a + n + k2, a + k2], -1).reshape(-1, 3)]
    c0 = len(V); V = np.vstack([V, secs[0].mean(0), secs[-1].mean(0)])
    kk = np.arange(n); kk2 = (kk + 1) % n
    F = np.r_[F, np.c_[np.full(n, c0), kk, kk2], np.c_[np.full(n, c0 + 1), (m - 1) * n + kk2, (m - 1) * n + kk]]
    M = Manifold(Mesh(V.astype(np.float32), F.astype(np.uint32)))
    if M.status() != M.status().__class__.NoError or M.volume() <= 0:
        M = Manifold(Mesh(V.astype(np.float32), F[:, ::-1].copy().astype(np.uint32)))
    assert M.volume() > 0, M.status()
    return M


def affleurement(cous, s, xs, ys, W, P, nerv, prof, yb_bord):
    """Règle 3 : une pièce posée sur une pièce déjà imprimée l'épouse. Le long de chaque bord de nervure, la bande
    blanche (0,15 à 0,4 mm à l'intérieur du bord, comme le profil nominal) et le coussin (0,45 mm à l'extérieur, au-delà
    du jeu de la fente) ont la même saillie à AFFLEURE près. Là où la bande imprimée s'écarte de son profil nominal de
    plus de DEFAUT (et 0,5 mm autour), c'est un défaut de la coque, que le coussin contourne : il est signalé, pas compté.
    En bas, le coussin s'arrête à BAS près là où le blanc rejoint la paroi (saillie de plus de 0,1 mm au milieu de la
    languette) : le bout du blanc plus fin que le bas du coussin (P_BAS) reste au ras de la paroi."""
    _, _, Dc = carte(cous, s)
    Pc = W - Dc
    ix = lambda x: int(round((x - xs[0]) / RES))
    ecart, ou, defauts, erreurs = 0.0, None, [], []
    marge = int(0.5 / RES)
    for e, p in enumerate(prof):
        n = nerv[e // 2]; c = 'L' if e % 2 == 0 else 'R'; sg = -1.0 if c == 'L' else 1.0
        J, bande, pc = [], [], []
        for j, y in enumerate(ys):
            if not (yb_bord[e] + 0.15 <= y <= n['y_haut'] - 0.3) or not np.isfinite(p[j]):
                continue
            i = ix(bord_x(n, y, c))
            J.append(j)
            bande.append(float(np.median(P[j, i + 3:i + 9] if c == 'L' else P[j, i - 8:i - 2])))
            pc.append(Pc[j, ix(bord_x(n, y, c) + sg * 0.45)])
        J, bande, pc = np.array(J), np.array(bande), np.array(pc)
        dev = np.abs(bande - p[J]) > DEFAUT
        zone = np.convolve(dev.astype(int), np.ones(2 * marge + 1, int), 'same') > 0
        ok = np.isfinite(pc)
        d = np.abs(bande - pc)
        for q in np.where(ok & ~zone)[0]:
            if d[q] > ecart:
                ecart, ou = float(d[q]), (e // 2 + 1, c, round(float(ys[J[q]]), 2))
            if d[q] > AFFLEURE:
                erreurs.append(('affleure', e // 2 + 1, c, round(float(ys[J[q]]), 2), round(float(bande[q] - pc[q]), 2)))
        if (ok & zone).any():
            q = np.where(ok & zone)[0][np.argmax(d[ok & zone])]
            defauts.append((e // 2 + 1, c, round(float(ys[J[q]]), 1), round(float(bande[q] - pc[q]), 2)))
    bas = []
    for k, n in enumerate(nerv):
        gL, gR = bord_x(n, 48.0, 'L'), bord_x(n, 48.0, 'R')
        col = P[:, ix(0.5 * (gL + gR))]
        j = int(round((50.0 - ys[0]) / RES))
        while j > 0 and col[j - 1] > 0.1:                   # du milieu de la languette jusqu'au bout du blanc
            j -= 1
        y_blanc = float(ys[j])
        y_cous = []
        for x in (gL - 0.6, gR + 0.6):
            ok = np.where(np.isfinite(Pc[:, ix(x)]) & (ys < 56.0))[0]
            y_cous.append(float(ys[ok.min()]) if len(ok) else float('nan'))
        d = max(y_cous) - y_blanc
        bas.append((k + 1, round(y_blanc, 2), round(d, 2)))
        if not abs(d) <= BAS + 1e-6:
            erreurs.append(('bas', k + 1, round(y_blanc, 2), round(d, 2)))
    return dict(ecart=round(ecart, 2), ou=ou, defauts=defauts, bas=bas, erreurs=erreurs)


def coussins(coque, places, bouts=(64.23, 244.72)):
    """Les 2 coussins de plat-bord, sur les nervures de la coque imprimée. coque : Manifold (visionneuse, mm) ;
    places : abscisses des anneaux de pare-battage (rainure de la ficelle). Rend {s: dict(nominal=Manifold de la
    maquette, imprime=Manifold avec ses côtes (même place), Tm=matrice 3x4 d'impression à l'envers, infos)}."""
    mesures = {}
    for s in (-1, 1):
        xs, ys, D = carte(coque, s)
        W = paroi(xs, ys, D)
        P = W - D; P[~np.isfinite(P)] = 0.0
        mesures[s] = (xs, ys, W, P, nervures(xs, ys, P))
    nb, nt = mesures[-1][4], mesures[1][4]
    assert len(nb) == len(nt) == 6, (len(nb), len(nt))
    for a, b in zip(nb, nt):                                  # coude : le plus bas des 2 cotes
        a['y_coude'] = b['y_coude'] = min(a['y_coude'], b['y_coude'])
    ys = mesures[-1][1]
    prof = nominal(profil_bords(mesures[-1][0], ys, mesures[-1][3], nb), profil_bords(mesures[1][0], ys, mesures[1][3], nt))
    # dessus plan, parallele a la ligne des hauts de nervure des paires 1 et 3
    tops = np.array([[bord_x(n, n['y_haut'], 'L'), n['y_haut']] for n in nb])
    pente = (tops[4:, 1].mean() - tops[:2, 1].mean()) / (tops[4:, 0].mean() - tops[:2, 0].mean())
    h0 = tops[:2, 1].mean() - pente * tops[:2, 0].mean() + PONT
    y_dessus = lambda x: h0 + pente * x
    U = np.linspace(0.0, 1.0, NU)
    out = {}
    for s in (-1, 1):
        xs, _, W, P, nerv = mesures[s]
        E = []
        for e, p in enumerate(prof):
            n = nerv[e // 2]; c = 'L' if e % 2 == 0 else 'R'
            ok = np.isfinite(p); y = ys[ok]; v = p[ok]
            k = np.where(v >= P_BAS)[0][0]
            yb = y[k - 1] + (P_BAS - v[k - 1]) / (v[k] - v[k - 1]) * (y[k] - y[k - 1])
            yh = n['y_haut'] - 0.12
            yy = yb + U * (yh - yb)
            Pe = np.interp(yy, y, v)
            Pe[0] = max(Pe[0], v[k])                         # bas franc comme le blanc (marche de la paire 3)
            E.append(dict(e=e, yb=yb, yh=yh, x=np.array([bord_x(n, q, c) for q in yy]), P=Pe))
        E.sort(key=lambda e: e['x'][0])
        xb0 = np.array([e['x'][0] for e in E]); xh0 = np.array([e['x'][-1] for e in E])
        XU = np.array([e['x'] for e in E]); PU = np.array([e['P'] for e in E])

        def lin(xq, xp, fp, pe=None):
            if xq < xp[0]:
                return fp[0] + (0.0 if pe is None else pe * (xq - xp[0]))
            if xq > xp[-1]:
                return fp[-1] + (0.0 if pe is None else pe * (xq - xp[-1]))
            return float(np.interp(xq, xp, fp))

        def section(x, avance=0.0, dos=JEU, d_haut=0.0, d_bas=0.0):
            yb = lin(x, xb0, np.array([e['yb'] for e in E]), pente) - d_bas
            yh = lin(x, xh0, np.array([e['yh'] for e in E]), pente)
            Pu = np.array([lin(x, XU[:, k], PU[:, k]) for k in range(NU)])
            yu = yb + U * (yh - yb)
            yt = y_dessus(x) + d_haut
            S0 = np.array([Pu[-1], yu[-1]])                  # haut de l'avant -> dessus : courbe tangente
            sl = float(np.clip((Pu[-1] - Pu[-12]) / (yu[-1] - yu[-12]), -1.5, 0.2))
            C = np.array([S0[0] + sl * (yt - S0[1]), yt])
            E1 = np.array([C[0] - np.linalg.norm(C - S0), yt])
            t = np.linspace(0, 1, 28)[1:]
            cap = ((1 - t) ** 2)[:, None] * S0 + (2 * (1 - t) * t)[:, None] * C + (t ** 2)[:, None] * E1
            yd = np.linspace(yt, yb, 22)
            pr = np.r_[np.c_[Pu + avance, yu], cap + [avance, 0.0], np.c_[np.full(len(yd), dos), yd]]
            i = int(np.clip(np.searchsorted(xs, x), 1, len(xs) - 1))
            f = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            Wc = (1 - f) * W[:, i - 1] + f * W[:, i]
            d = np.interp(pr[:, 1], ys, Wc) - pr[:, 0]
            pts = np.c_[np.full(len(pr), x), pr[:, 1], s * d]
            return pts if s < 0 else pts[::-1]

        xa, xb = bouts
        X = np.arange(xa - 1.0, xb + 1.0 + 1e-9, PAS_X)
        corps = _loft([section(x) for x in X])
        grand = _loft([section(x, avance=0.4, dos=-3.0, d_haut=1.2, d_bas=1.0) for x in X])
        # la coque proche, grossie du jeu et balayee dans le sens de la pose (le coussin vient du cockpit)
        proche = coque ^ grand
        z0, z1 = sorted([-s * JEU, s * 16.0])
        interdit = proche.minkowski_sum(Manifold.cube([2 * JEU, 2 * JEU, z1 - z0]).translate([-JEU, -JEU, z0]))
        # fentes traversantes : empreinte de chaque nervure (nominale, elargie la ou l'impression deborde) + jeu
        fentes = []
        for n in nerv:
            rows = []
            for j, y in enumerate(ys):
                if not (44.0 <= y <= n['y_haut'] + JEU):
                    continue
                q = min(y, n['y_haut'])
                aL, aR = bord_x(n, q, 'L'), bord_x(n, q, 'R')
                if j in n['emp'] and y <= n['y_haut']:
                    aL, aR = min(aL, n['emp'][j][0]), max(aR, n['emp'][j][1])
                rows.append((y, aL - JEU, aR + JEU))
            r = np.array(rows)
            r[:, 1] = median_filter(r[:, 1], size=5, mode='nearest'); r[:, 2] = median_filter(r[:, 2], size=5, mode='nearest')
            cs = CrossSection([np.r_[np.c_[r[::-1, 1], r[::-1, 0]], np.c_[r[:, 2], r[:, 0]]]]).simplify(0.005)
            assert cs.area() > 10, cs.area()
            fentes.append(Manifold.extrude(cs, 30.0).translate([0, 0, -60.0 if s < 0 else 30.0]))
        S = corps - interdit - Manifold.batch_boolean(fentes, OpType.Add)
        lo, hi = np.array(S.bounding_box()[:3]), np.array(S.bounding_box()[3:])
        for xc in places:                                     # rainure de la ficelle (pare-battages), du bas au haut
            if xa < xc < xb:
                zw = paroi_z(coque, xc, s)
                dz = sorted([zw + s * 3.0, zw - s * (JEU + RAINURE[1])])
                S = S - _boite((xc - RAINURE[0], xc + RAINURE[0]), (lo[1] - 5.0, hi[1] + 2.0), tuple(dz))
        # bouts : 0,02 mm en retrait (banquette avant), la simplification deplace les sommets de 5 microns
        S = S ^ _boite((xa + 0.02, xb - 0.02), (30.0, 80.0), (-90.0, -30.0) if s < 0 else (30.0, 90.0))
        parts = sorted(S.decompose(), key=lambda q: -q.volume())
        neuf = parts[0].as_original().simplify(0.005)
        regle3 = affleurement(neuf, s, xs, ys, W, P, nerv, prof, {q['e']: q['yb'] for q in E})
        # cotes d'ecrasement (regle 2) : une de chaque cote de chaque fente, sur la piece imprimee
        cotes = []
        for n in nerv:
            i = int(round((bord_x(n, COTE_Y, 'L') - xs[0]) / RES)); j = int(round((COTE_Y - ys[0]) / RES))
            wall = W[j, i]
            prof_av = float(np.median(P[j, i + 8:i + 40]))                  # saillie de la nervure a cette hauteur
            for c, sg in (('L', -1.0), ('R', 1.0)):
                xf = bord_x(n, COTE_Y, c)                                  # flanc de la nervure (incline de 15 deg)
                xc = xf + sg * (EMB.RAYON - EMB.SERRAGE) / math.cos(math.radians(15))
                d0, d1 = wall - JEU - COTE_ENTREE, wall - prof_av + COTE_AVANT
                p0 = np.array([xc, COTE_Y, s * d0])
                cotes.append(EMB.cotes(p0, [0.0, 0.0, -s], [0.0, 1.0, 0.0], 0.0, [0.0], 0.0, d0 - d1, EMB.RAYON))
        imprime = (neuf + Manifold.batch_boolean(cotes, OpType.Add)).as_original().simplify(0.005)
        # impression a l'envers, posee sur son dessus plan : Z = vers le bas du coussin, X le long
        nz = np.array([-pente, 1.0, 0.0]) / math.hypot(1.0, pente)
        Xv = np.array([1.0, pente, 0.0]) / math.hypot(1.0, pente)
        Zv = -nz
        Rm = np.array([Xv, np.cross(Zv, Xv), Zv])
        Tm = np.c_[Rm, -Rm @ np.array([0.0, h0, 0.0])]
        out[s] = dict(nominal=neuf, imprime=imprime, Tm=Tm,
                      infos=dict(morceaux=len(parts), ecartes=[round(q.volume(), 3) for q in parts[1:] if q.volume() > 0.01],
                                 longueur=float(xb - xa), dessus=(float(h0), float(pente)),
                                 bas=(round(float(E[0]['yb']), 2), round(float(E[-1]['yb']), 2)), regle3=regle3,
                                 ponts=[round(float(y_dessus(bord_x(q, q['y_haut'], 'L')) - q['y_haut']), 2) for q in nerv],
                                 nervures=[(round(q['L0'], 2), round(q['R0'], 2), round(q['y_coude'], 2), round(q['y_haut'], 2)) for q in nerv]))
    return out
