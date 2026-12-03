"""Toute la chaine : construit la maquette une fois, la controle, puis ecrit la vision 3D a valider et le fichier 3D
assemble. Au premier controle en echec, rien n'est ecrit et la sortie vaut 1.

    ./construire.sh
"""
import os
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

import maquette as M                                       # noqa: E402
import controle                                            # noqa: E402
import controle_impression                                 # noqa: E402
import controle_silhouettes                                # noqa: E402
import export_3mf                                          # noqa: E402
import vision3d                                            # noqa: E402

if __name__ == '__main__':
    t = time.time()
    L = M.construire()
    print(f'construit en {time.time() - t:.0f} s : {len(L)} pieces')
    err = controle.controle({p.nom: p.m for p in L}, [(p.nom, p.a) for p in L[1:]], ['caisse'])
    err += controle_silhouettes.controle(L)
    err += controle_impression.controle(L)
    if err:
        print('CONTROLES EN ECHEC : rien n\'est ecrit')
        sys.exit(1)
    vision3d.produire(L)
    err = export_3mf.produire(L)
    print(f'total {time.time() - t:.0f} s')
    sys.exit(1 if err else 0)
