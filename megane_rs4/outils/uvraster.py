"""Trame les triangles des bouchons (faces avant / arriere) dans l'atlas : pour chaque texel du bandeau, le point 3D de la
coque qui s'y projette et sa normale (c'est le sens « texel -> point 3D » que la zone principale obtient par formule).
Usage interne : bake_grille.points_atlas."""
import numpy as np
from numba import njit


@njit(cache=True)
def _trame(uvpx, P, N, cle, zone, H, W, outP, outN, outK, outZ):
    n = uvpx.shape[0]
    for t in range(n):
        x0 = uvpx[t, 0, 0]; y0 = uvpx[t, 0, 1]
        x1 = uvpx[t, 1, 0]; y1 = uvpx[t, 1, 1]
        x2 = uvpx[t, 2, 0]; y2 = uvpx[t, 2, 1]
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-12:
            continue
        xmin = max(int(np.floor(min(x0, min(x1, x2)) - 1.0)), 0)
        xmax = min(int(np.ceil(max(x0, max(x1, x2)) + 1.0)), W - 1)
        ymin = max(int(np.floor(min(y0, min(y1, y2)) - 1.0)), 0)
        ymax = min(int(np.ceil(max(y0, max(y1, y2)) + 1.0)), H - 1)
        for j in range(ymin, ymax + 1):
            py = j + 0.5
            for i in range(xmin, xmax + 1):
                px = i + 0.5
                l0 = ((y1 - y2) * (px - x2) + (x2 - x1) * (py - y2)) / den
                l1 = ((y2 - y0) * (px - x2) + (x0 - x2) * (py - y2)) / den
                l2 = 1.0 - l0 - l1
                if l0 >= -1e-4 and l1 >= -1e-4 and l2 >= -1e-4:
                    k = l0 * cle[t, 0] + l1 * cle[t, 1] + l2 * cle[t, 2]
                    if k > outK[j, i]:
                        outK[j, i] = k
                        for c in range(3):
                            outP[j, i, c] = l0 * P[t, 0, c] + l1 * P[t, 1, c] + l2 * P[t, 2, c]
                            outN[j, i, c] = l0 * N[t, 0, c] + l1 * N[t, 1, c] + l2 * N[t, 2, c]
                        outZ[j, i] = zone[t]


@njit(cache=True)
def _etendre(outP, outN, outZ, vide, passes):
    """prolonge de quelques texels les ilots (les bords de texture ne doivent pas laisser de trou) : copie du voisin."""
    H, W = outZ.shape
    for _ in range(passes):
        nouveaux = []
        for j in range(H):
            for i in range(W):
                if not vide[j, i]:
                    continue
                trouve = False
                for dj in range(-1, 2):
                    for di in range(-1, 2):
                        jj = j + dj; ii = i + di
                        if 0 <= jj < H and 0 <= ii < W and not vide[jj, ii] and not trouve:
                            trouve = True
                            nouveaux.append((j, i, jj, ii))
        for q in nouveaux:
            j, i, jj, ii = q
            for c in range(3):
                outP[j, i, c] = outP[jj, ii, c]
                outN[j, i, c] = outN[jj, ii, c]
            outZ[j, i] = outZ[jj, ii]
            vide[j, i] = False


def trame_bouchons(uv_px, P3, N3, zone_tri, cle_tri, H, W, marge=4):
    """uv_px (n,3,2) en pixels de l'atlas ; P3, N3 (n,3,3) ; zone_tri (n,) ; cle_tri (n,3) : le plus grand l'emporte.
    Retourne P (H,W,3), N (H,W,3), Z (H,W) uint8 (255 = rien)."""
    outP = np.zeros((H, W, 3)); outN = np.zeros((H, W, 3)); outK = np.full((H, W), -1e30); outZ = np.full((H, W), 255, np.uint8)
    _trame(np.ascontiguousarray(uv_px, np.float64), np.ascontiguousarray(P3, np.float64), np.ascontiguousarray(N3, np.float64),
           np.ascontiguousarray(cle_tri, np.float64), np.ascontiguousarray(zone_tri, np.uint8), H, W, outP, outN, outK, outZ)
    vide = outZ == 255
    _etendre(outP, outN, outZ, vide, marge)
    return outP, outN, outZ
