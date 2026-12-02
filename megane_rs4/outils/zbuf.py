"""Camera, tampon de profondeur (numba) et surimpression modele / photo."""
import numpy as np, cv2
from numba import njit


class Cam:
    """Camera a la OpenCV : x droite, y bas, z devant. rvec/tvec : repere voiture -> camera."""
    def __init__(self, rvec, tvec, f, w=1280, h=960):
        self.rvec = np.asarray(rvec, float).reshape(3)
        self.tvec = np.asarray(tvec, float).reshape(3)
        self.f, self.w, self.h = float(f), int(w), int(h)
        self.R = cv2.Rodrigues(self.rvec)[0]

    @classmethod
    def from_x(cls, x, w=1280, h=960):
        return cls(x[:3], x[3:6], x[6], w, h)

    def to_x(self):
        return np.r_[self.rvec, self.tvec, self.f]

    @property
    def centre(self):
        return -self.R.T @ self.tvec

    def pts_cam(self, P):
        return np.asarray(P, float) @ self.R.T + self.tvec

    def project(self, P):
        Pc = self.pts_cam(P)
        z = Pc[:, 2]
        zz = np.where(np.abs(z) < 1e-9, 1e-9, z)
        return np.column_stack([self.f * Pc[:, 0] / zz + self.w / 2, self.f * Pc[:, 1] / zz + self.h / 2]), z


@njit(cache=True)
def _raster(uv, z, F, depth, tid, w, h):
    for k in range(F.shape[0]):
        a, b, c = F[k, 0], F[k, 1], F[k, 2]
        za, zb, zc = z[a], z[b], z[c]
        if za <= 0.05 or zb <= 0.05 or zc <= 0.05:
            continue
        x0, y0 = uv[a, 0], uv[a, 1]
        x1, y1 = uv[b, 0], uv[b, 1]
        x2, y2 = uv[c, 0], uv[c, 1]
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-9:
            continue
        minx = max(int(np.floor(min(x0, min(x1, x2)))), 0)
        maxx = min(int(np.ceil(max(x0, max(x1, x2)))), w - 1)
        miny = max(int(np.floor(min(y0, min(y1, y2)))), 0)
        maxy = min(int(np.ceil(max(y0, max(y1, y2)))), h - 1)
        for py in range(miny, maxy + 1):
            cy = py + 0.5
            for px in range(minx, maxx + 1):
                cx = px + 0.5
                w0 = ((x1 - cx) * (y2 - cy) - (x2 - cx) * (y1 - cy)) / area
                w1 = ((x2 - cx) * (y0 - cy) - (x0 - cx) * (y2 - cy)) / area
                w2 = 1.0 - w0 - w1
                if w0 < -1e-6 or w1 < -1e-6 or w2 < -1e-6:
                    continue
                zz = 1.0 / (w0 / za + w1 / zb + w2 / zc)
                if zz < depth[py, px]:
                    depth[py, px] = zz
                    tid[py, px] = k


class Scene:
    """Assemblage de maillages (nom -> (V, F)) pour le rendu et la visibilite."""
    def __init__(self, parts):
        self.names = list(parts)
        Vs, Fs, mid, off = [], [], [], 0
        for i, n in enumerate(self.names):
            V, F = parts[n]
            Vs.append(np.asarray(V, float)); Fs.append(np.asarray(F, np.int64) + off)
            mid.append(np.full(len(F), i)); off += len(V)
        self.V = np.vstack(Vs); self.F = np.vstack(Fs); self.mid = np.concatenate(mid)
        A, B, C = self.V[self.F[:, 0]], self.V[self.F[:, 1]], self.V[self.F[:, 2]]
        n = np.cross(B - A, C - A)
        self.N = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)

    def depth(self, cam):
        uv, z = cam.project(self.V)
        depth = np.full((cam.h, cam.w), np.inf)
        tid = np.full((cam.h, cam.w), -1, np.int64)
        _raster(uv.astype(np.float64), z.astype(np.float64), self.F, depth, tid, cam.w, cam.h)
        return depth, tid

    def shade(self, cam, tid, couleurs=None):
        """image BGR ombree (lumiere venant de l'appareil, un peu d'en haut)."""
        h, w = tid.shape
        img = np.full((h, w, 3), 0, np.uint8)
        m = tid >= 0
        n = self.N[tid[m]]
        l = np.array([0.35, -0.55, -0.75]); l /= np.linalg.norm(l)
        # direction de la lumiere dans le repere voiture : depuis l'appareil, legerement en haut
        Lw = cam.R.T @ l
        s = np.clip(-(n @ Lw), 0, 1) * 0.75 + 0.25
        col = np.array([200, 200, 200], float)
        if couleurs is not None:
            cs = np.array([couleurs.get(self.names[i], (200, 200, 200)) for i in range(len(self.names))], float)
            col = cs[self.mid[tid[m]]]
        img[m] = np.clip(col * s[:, None], 0, 255).astype(np.uint8)
        return img


def surimpression(photo_bgr, scene, cam, alpha=0.45, arretes=True, couleurs=None):
    depth, tid = scene.depth(cam)
    rend = scene.shade(cam, tid, couleurs)
    m = (tid >= 0).astype(np.uint8)
    out = photo_bgr.copy().astype(np.float32)
    ma = (m[..., None] > 0)
    out = np.where(ma, out * (1 - alpha) + rend.astype(np.float32) * alpha, out)
    out = out.astype(np.uint8)
    if arretes:
        cont, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(out, cont, -1, (0, 255, 255), 1)
        # arretes entre pieces et plis nets
        g = cv2.cvtColor(rend, cv2.COLOR_BGR2GRAY).astype(np.float32)
        gx = cv2.Sobel(g, cv2.CV_32F, 1, 0); gy = cv2.Sobel(g, cv2.CV_32F, 0, 1)
        e = (np.hypot(gx, gy) > 60) & ma[..., 0]
        out[e] = (255, 255, 0)
    return out, depth, tid


def surimpression_gauche_droite(photo_bgr, scene, cam, **kw):
    out, _, _ = surimpression(photo_bgr, scene, cam, **kw)
    return np.hstack([photo_bgr, out])


def _poly_visible(img, cam, depth, P3, color, tol=0.05, th=1):
    """trace une polyligne 3D (N,3) avec masquage par le tampon de profondeur."""
    uv, z = cam.project(P3)
    for i in range(len(P3) - 1):
        a, b = uv[i], uv[i + 1]
        n = int(max(abs(b[0] - a[0]), abs(b[1] - a[1]), 1))
        ok = True
        for t in np.linspace(0, 1, 3):
            p = a + (b - a) * t
            x, y = int(p[0]), int(p[1])
            zz = z[i] + (z[i + 1] - z[i]) * t
            if 0 <= x < cam.w and 0 <= y < cam.h:
                if depth[y, x] < zz - tol:
                    ok = False; break
        if ok:
            cv2.line(img, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), color, th, cv2.LINE_AA)


def filaire(photo_bgr, scene, cam, carro, ds_sections=None, lignes=None, depth=None):
    """superpose : sections de la coque (cyan) et lignes de caractere (couleurs) sur la photo."""
    if depth is None:
        depth, _ = scene.depth(cam)
    out = photo_bgr.copy()
    ds_sections = np.arange(0, 4.4, 0.25) if ds_sections is None else ds_sections
    for d in ds_sections:
        yz = carro.section(d)
        P = np.column_stack([np.full(len(yz), carro.X(d)), yz[:, 0], yz[:, 1]])
        _poly_visible(out, cam, depth, np.vstack([P, P[:1]]), (255, 255, 0), th=1)
    couleurs = {3: (0, 0, 255), 8: (0, 165, 255), 13: (0, 255, 0), 18: (255, 0, 255), 23: (255, 0, 0), 28: (0, 255, 255)}
    dd = np.linspace(0, carro.L_TOT, 220)
    secs = np.array([carro.section(d) for d in dd])
    lignes = lignes or couleurs
    for j, col in lignes.items():
        for jj in (j, 62 - j):
            P = np.column_stack([carro.X(dd), secs[:, jj, 0], secs[:, jj, 1]])
            _poly_visible(out, cam, depth, P, col, th=2)
    return out
