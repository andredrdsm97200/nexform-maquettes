"""Lance l'ajustement : python3 outils/ajustement/lancer.py NOM [--depart reference|actuel] [--passes 4] [--nfev 40] [--adopter]
Part du modele de reference (donnees/forme_reference.json) et des cameras de donnees/cameras.json ; ecrit
livree/ajustement/forme_NOM.json. --adopter copie le resultat dans donnees/forme.json et donnees/cameras.json."""
import argparse, json, os, time
import numpy as np
import ajustement as A
from chemins import DONNEES, SORTIE
import masques_ref


def ecrire_forme(vals, chemin, version):
    out = {"_lisez_moi": "Tables de la carrosserie ajustees sur les silhouettes des 5 photos (outils/ajustement/). d = distance au nez (m), "
                         "valeurs en m. Lues par carrosserie.py ; sans ce fichier, ce sont les tables d'origine (v1).",
           "version": version,
           "tables": {n: {"d": [float(k) for k in A.KNOTS[n]], "v": [round(float(x), 4) for x in vals[n]]} for n in A.ORDRE}}
    json.dump(out, open(chemin, 'w'), indent=1, ensure_ascii=False)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('nom')
    ap.add_argument('--depart', default='reference', choices=['reference', 'actuel'])
    ap.add_argument('--passes', type=int, default=4)
    ap.add_argument('--nfev', type=int, default=40)
    ap.add_argument('--adopter', action='store_true')
    a = ap.parse_args()
    masques_ref.fabriquer()
    cams0 = {k: np.r_[v[:6], A.F_COMMUN] for k, v in A.lire_cameras().items()}
    ref = A.lire_tables(os.path.join(DONNEES, 'forme_reference.json'))
    dn = A.Donnees(cams=cams0)
    pb = A.Probleme(dn, ref, cams0)
    u0 = np.zeros(pb.n) if a.depart == 'reference' else pb.u_depuis(A.vals_courantes())
    for it in range(a.passes):
        t = time.time(); s = pb.resoudre(u0=u0, max_nfev=a.nfev); u0 = s.x
        print('passe %d : %.0f s, cout %.0f' % (it, time.time() - t, s.cost), flush=True)
    vals, cams = pb.decode(s.x)
    cm = A.cm_par_px(cams)
    for k, (a1, a2) in A.bilan(pb, s.x).items():
        print('  %s : photo -> modele %.1f px (%.1f cm), modele -> photo %.1f px (%.1f cm)' % (k, a1, a1 * cm[k], a2, a2 * cm[k]))
    print('hauteur maxi %.3f m, demi-largeur maxi %.3f m' % (vals['ZT'].max(), vals['WS'].max()))
    os.makedirs(SORTIE, exist_ok=True)
    json.dump({'vals': {n: list(map(float, vals[n])) for n in vals}, 'knots': A.KNOTS, 'cams': {k: list(map(float, cams[k])) for k in cams}},
              open(os.path.join(SORTIE, f'forme_{a.nom}.json'), 'w'), indent=1)
    if a.adopter:
        ecrire_forme(vals, os.path.join(DONNEES, 'forme.json'), a.nom)
        json.dump({k: [round(float(x), 5) for x in cams[k]] for k in cams}, open(os.path.join(DONNEES, 'cameras.json'), 'w'), indent=1)
        print('adopte : donnees/forme.json et donnees/cameras.json')
