"""Chemins communs des outils d'ajustement (la sortie va dans livree/ajustement/ : hors depot, comme les photos du client)."""
import os, sys
ICI = os.path.dirname(os.path.abspath(__file__))
OUTILS = os.path.dirname(ICI)
REPO = os.path.dirname(OUTILS)                       # megane_rs4/
for _p in (REPO, OUTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)
PHOTOS = os.path.join(REPO, 'livree', 'photos')
SORTIE = os.path.join(REPO, 'livree', 'ajustement')
DONNEES = os.path.join(REPO, 'donnees')
FICH = {'p1': 'p1_dessus.jpg', 'p2': 'p2_face.jpg', 'p3': 'p3_arriere_droit.jpg', 'p4': 'p4_arriere.jpg', 'p5': 'p5_gauche.jpg'}
os.makedirs(os.path.join(SORTIE, 'masques'), exist_ok=True)
