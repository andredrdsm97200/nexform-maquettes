"""Apercu de l'atlas livre : decode la texture du covering (poids orange / noir / blanc) en couleurs et surligne les matieres.
Usage : python3 outils/apercu.py [W] [sortie.png]   (bleu : verre, jaune : phare, rouge : feu, vert : grille)"""
import os, sys
import numpy as np
from PIL import Image
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def decode(W=2048, matieres=True):
    l = np.array(Image.open(os.path.join(RACINE, 'livree', 'livree_%d.png' % W)).convert('RGB')).astype(float) / 255
    w = np.clip((l - 0.28) / 0.44, 0, 1); w = w * w * (3 - 2 * w)
    s = w.sum(-1, keepdims=True); s[s < 1e-3] = 1; w = w / s
    col = w[..., 0:1] * np.array([1.0, 0.42, 0.0]) + w[..., 1:2] * np.array([0.1, 0.1, 0.12]) + w[..., 2:3] * np.array([0.93, 0.93, 0.94])
    vis = (col * 255).astype(np.uint8)
    if matieres:
        m = np.array(Image.open(os.path.join(RACINE, 'livree', 'matieres_%d.png' % W)).convert('RGBA'))
        for k, c in ((0, (60, 170, 255)), (1, (255, 255, 0)), (2, (255, 0, 0)), (3, (0, 255, 0))):
            sel = m[..., k] > 128
            vis[sel] = (0.45 * vis[sel] + 0.55 * np.array(c)).astype(np.uint8)
    return vis


if __name__ == '__main__':
    W = int(sys.argv[1]) if len(sys.argv) > 1 else 2048
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(RACINE, 'livree', 'apercu_atlas_%d.png' % W)
    Image.fromarray(decode(W)).save(out)
    print(out)
