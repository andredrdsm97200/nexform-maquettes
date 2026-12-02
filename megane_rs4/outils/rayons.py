import numpy as np
def rayon(cam, px):
    """origine et direction (repere voiture) du rayon passant par le pixel px."""
    d_cam = np.array([(px[0] - cam.w / 2) / cam.f, (px[1] - cam.h / 2) / cam.f, 1.0])
    d = cam.R.T @ d_cam
    return cam.centre, d / np.linalg.norm(d)
def sur_plan(cam, px, axe, val):
    """intersection du rayon avec le plan (coordonnee d'indice axe = val)."""
    o, d = rayon(cam, px)
    t = (val - o[axe]) / d[axis] if False else (val - o[axe]) / d[axe]
    return o + t * d
