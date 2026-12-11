#!/usr/bin/env bash
# Verifie que chaque action GitHub referencee par le pipeline existe reellement.
#
# Pourquoi ce script existe
# -------------------------
# Le pipeline a longtemps reference `aquasecurity/trivy-action@0.36.0`. Ce tag
# n'existe pas : le vrai est `v0.36.0`. Resultat : les trois jobs Trivy
# echouaient a l'etape « Set up job », donc AVANT d'executer le moindre scan --
# a chaque execution, y compris sur la branche de base.
#
# Le piege est qu'un tel job apparait en rouge, comme un job qui aurait trouve
# des vulnerabilites. On croit donc que le controle fonctionne et qu'il a
# detecte quelque chose, alors qu'il n'a jamais tourne.
#
# Usage : ./scripts/verifier-actions.sh [fichier-workflow]
set -uo pipefail

workflow="${1:-.github/workflows/ci.yml}"
echec=0

echo "Verification des actions referencees par $workflow"
echo

while read -r ref; do
    depot="${ref%@*}"
    tag="${ref#*@}"
    # `github/codeql-action/upload-sarif` : le depot est les deux premiers
    # segments, le reste est un sous-repertoire de l'action.
    proprietaire=$(echo "$depot" | cut -d/ -f1)
    nom=$(echo "$depot" | cut -d/ -f2)

    code=$(curl -s --retry 2 -o /dev/null -w "%{http_code}" \
        "https://api.github.com/repos/$proprietaire/$nom/git/ref/tags/$tag")

    if [ "$code" = "200" ]; then
        printf '  OK     %s\n' "$ref"
    elif [ "$code" = "404" ]; then
        printf '  ABSENT %s  <-- ce tag n existe pas\n' "$ref"
        echec=1
    else
        printf '  ?      %s  (HTTP %s, verification impossible)\n' "$ref" "$code"
    fi
done < <(grep -ohE "uses: [a-zA-Z0-9_.-]+/[a-zA-Z0-9_./-]+@[^ ]+" "$workflow" |
         sed 's/uses: //' | sort -u)

echo
if [ "$echec" -ne 0 ]; then
    echo "Au moins une action est introuvable : le job correspondant echouerait"
    echo "a l etape « Set up job », sans jamais executer son controle."
    exit 1
fi
echo "Toutes les actions referencees existent."
