"""Controle : la silhouette du modele (donnees/forme.json + donnees/cameras.json) colle au contour de la voiture sur chacune des 5 photos.

Les contours viennent des ancres relevees a la main (ajustement/ancres.py) ; ils sont suivis sur les photos (masques_ref.py).
L'ecart est mesure dans les deux sens (photo -> modele et modele -> photo), en centimetres reels au niveau de la voiture ; les
retroviseurs et l'antenne ne comptent pas. Limite : 7 cm sur chaque vue. Sinon le programme s'arrete (la forme ne colle plus aux photos)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ajustement'))
import numpy as np
import ajustement as A
import masques_ref

LIMITE_CM = 7.0


def mesurer():
    masques_ref.fabriquer()
    cams = A.lire_cameras()
    dn = A.Donnees(cams=cams)
    P = A.loft()
    cm = A.cm_par_px(cams)
    res = {}
    for k in A.VUES:
        r, _ = A.residus_vue(dn, k, P, cams[k])
        n = len(r) // 2
        res[k] = (float(np.sqrt((r[:n] ** 2).mean())) * cm[k], float(np.sqrt((r[n:] ** 2).mean())) * cm[k])
    return res


if __name__ == '__main__':
    res = mesurer()
    mauvais = 0
    for k, (a, b) in res.items():
        ok = max(a, b) <= LIMITE_CM
        mauvais += (not ok)
        print('  %s : photo -> modele %.1f cm, modele -> photo %.1f cm %s' % (k, a, b, '' if ok else ' <-- trop loin'))
    print('silhouettes hors tolerance (> %.0f cm) : %d' % (LIMITE_CM, mauvais))
    sys.exit(1 if mauvais else 0)
