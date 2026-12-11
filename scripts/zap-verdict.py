#!/usr/bin/env python3
"""Applique notre propre seuil de blocage au rapport OWASP ZAP.

Pourquoi ce script existe
-------------------------
`zap-api-scan.py` sort en code 0 des lors qu'il n'a produit que des
avertissements, et ses regles sont en WARN par defaut. Sur la branche de base,
volontairement vulnerable, ZAP a donc fait passer son job au VERT alors qu'il
avait bel et bien remonte des alertes.

C'est le piege le plus dangereux d'une chaine DevSecOps : un controle qui
reussit silencieusement est pire qu'un controle absent, parce qu'il produit une
confiance injustifiee. Le seuil de blocage doit etre une decision explicite de
l'equipe, pas un effet de bord de la configuration par defaut d'un outil.

Seuil retenu : echec a partir du risque **Moyen** (riskcode >= 2).

Usage
-----
    python3 scripts/zap-verdict.py [chemin/vers/zap-report.json]

Sortie : 0 si aucune alerte Moyen/Eleve, 1 sinon (ou si le rapport manque).
"""

import json
import os
import pathlib
import sys

# Echelle de risque ZAP.
NIVEAUX = {0: "Informatif", 1: "Faible", 2: "Moyen", 3: "Eleve"}
SEUIL_BLOQUANT = 2


def charger_alertes(chemin: pathlib.Path) -> list[dict]:
    """Retourne la liste a plat des alertes du rapport JSON de ZAP."""
    rapport = json.loads(chemin.read_text(encoding="utf-8", errors="replace"))
    alertes = []
    for site in rapport.get("site", []):
        alertes.extend(site.get("alerts", []))
    return alertes


def risque(alerte: dict) -> int:
    """Extrait le niveau de risque d'une alerte, 0 si illisible."""
    try:
        return int(alerte.get("riskcode", 0))
    except (TypeError, ValueError):
        return 0


def construire_resume(alertes: list[dict]) -> tuple[str, list[dict]]:
    """Construit le tableau recapitulatif et la liste des alertes bloquantes."""
    compte = {niveau: 0 for niveau in NIVEAUX}
    bloquantes = []

    for alerte in alertes:
        niveau = risque(alerte)
        compte[niveau] = compte.get(niveau, 0) + 1
        if niveau >= SEUIL_BLOQUANT:
            bloquantes.append(alerte)

    lignes = [
        "## OWASP ZAP (DAST)",
        "",
        "| Niveau de risque | Alertes |",
        "|---|---|",
    ]
    for niveau in (3, 2, 1, 0):
        lignes.append(f"| {NIVEAUX[niveau]} | {compte.get(niveau, 0)} |")

    if bloquantes:
        lignes += ["", f"**Bloquantes (risque >= {NIVEAUX[SEUIL_BLOQUANT]}) :**", ""]
        for alerte in bloquantes:
            nom = alerte.get("alert", "?")
            instances = len(alerte.get("instances", []))
            lignes.append(
                f"- **{NIVEAUX[risque(alerte)]}** - {nom} ({instances} instance(s))"
            )
    else:
        lignes += ["", f"Aucune alerte de risque {NIVEAUX[SEUIL_BLOQUANT]} ou superieur."]

    return "\n".join(lignes), bloquantes


def main() -> int:
    """Point d'entree : lit le rapport, publie le resume, rend le verdict."""
    chemin = pathlib.Path(
        sys.argv[1] if len(sys.argv) > 1 else "zap-out/zap-report.json"
    )

    if not chemin.exists():
        print(f"::error::Rapport ZAP introuvable ({chemin}) : le scan n'a pas abouti.")
        return 1

    resume, bloquantes = construire_resume(charger_alertes(chemin))
    print(resume)

    # Publie aussi le resume dans l'onglet Summary du pipeline, quand on y tourne.
    sortie = os.environ.get("GITHUB_STEP_SUMMARY")
    if sortie:
        with open(sortie, "a", encoding="utf-8") as fichier:
            fichier.write(resume + "\n")

    if bloquantes:
        print(
            f"::error::{len(bloquantes)} alerte(s) ZAP de risque "
            f"{NIVEAUX[SEUIL_BLOQUANT]} ou superieur."
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
