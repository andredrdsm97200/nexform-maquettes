#!/usr/bin/env bash
# Mégane R.S. 2020 au 1:20, tracée d'après le plan : construction, contrôles, vision 3D à valider et fichier 3D assemblé.
set -euo pipefail
cd "$(dirname "$0")"
python3 construire.py
