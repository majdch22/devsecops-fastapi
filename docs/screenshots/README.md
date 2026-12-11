# Captures d'ecran — liste de prise de vue

**Depot :** <https://github.com/majdch22/devsecops-fastapi>

## Liens directs

| Page | URL |
|---|---|
| Executions du pipeline | <https://github.com/majdch22/devsecops-fastapi/actions> |
| Onglet Security (alertes SARIF) | <https://github.com/majdch22/devsecops-fastapi/security/code-scanning> |
| Creer la Pull Request | <https://github.com/majdch22/devsecops-fastapi/pull/new/fix/durcissement-securite> |
| Protection de branche | <https://github.com/majdch22/devsecops-fastapi/settings/branches> |
| Inviter l'enseignante (role Write) | <https://github.com/majdch22/devsecops-fastapi/settings/access> |
| Pull Requests de Dependabot | <https://github.com/majdch22/devsecops-fastapi/pulls> |

## Les deux captures les plus importantes

Si le temps manque, ce sont celles-la qu'il faut :

1. **La barriere de securite sur la branche de base** — onglet *Summary* d'une
   execution sur `main`. Le tableau y liste chaque controle avec son verdict,
   et l'on voit quatre controles bloquants en echec. C'est la preuve que la
   chaine detecte ET bloque.
2. **La meme vue sur la branche corrigee** — tous les controles au vert. La
   paire avant/apres vaut tous les commentaires.

> **Comment lire un job rouge.** Deux episodes de ce projet (sections 3.2 et
> 3.3 de [`../03-findings.md`](../03-findings.md)) ont montre qu'un job rouge
> peut signifier « le controle a trouve quelque chose » **ou** « le controle
> n'a pas demarre », et qu'un job vert peut signifier « rien a signaler »
> **ou** « le controle n'a rien verifie ». Pour les captures du rapport,
> ouvrir le job et montrer la sortie de l'outil, pas seulement la pastille de
> couleur.

L'enonce exige un *"Rapport de realisation (Captures d'ecran des differentes
etapes et des tests)"*. La valeur d'une capture ne vient pas de l'outil qu'elle
montre, mais de la **paire avant / apres** qu'elle permet de constituer : une
capture qui montre une alerte, puis la meme vue sans l'alerte apres correction,
prouve que le controle fonctionne. Une capture isolee d'un terminal ne prouve
rien.

Convention de nommage : `NN-description.png`, numerotation par section du
rapport.

---

## Serie 0 — Mise en place

| # | Capture | Ou |
|---|---|---|
| `00-repo-cree.png` | Le depot GitHub, public, avec l'historique TP2/TP3 conserve | GitHub > Code |
| `01-invitation-enseignante.png` | Invitation de l'enseignante avec le role **Write** | Settings > Collaborators |
| `02-protection-branche.png` | `main` protegee, `security-gate` en *required status check* | Settings > Branches |

## Serie 1 — Etat initial (avant securite)

| # | Capture | Ou |
|---|---|---|
| `10-pipeline-tp3-vert.png` | L'ancien pipeline TP3 : pylint 10/10, tests verts, couverture >= 90 % | Actions |
| `11-app-swagger.png` | L'application qui tourne, Swagger sur `/docs` | Navigateur |
| `12-aucune-alerte-securite.png` | Onglet Security **vide** avant integration des outils | Security |

> La capture `12` est importante : elle etablit qu'avant le projet, **aucune
> faille n'etait connue — non pas parce qu'il n'y en avait pas, mais parce que
> rien ne les cherchait.**

## Serie 2 — Decouverte des vulnerabilites (etat baseline)

> **A prendre AVANT toute correction.** Ce sont les preuves de l'existence des
> failles. Une fois le code corrige, elles ne sont plus reproductibles.

| # | Capture | Ou |
|---|---|---|
| `20-pipeline-rouge.png` | Le pipeline complet **en echec** sur `security-gate` | Actions > execution |
| `21-gate-resume.png` | Le tableau recapitulatif de la barriere de securite | Actions > Summary |
| `22-semgrep-log.png` | Les findings Semgrep dans le log du job | Actions > job Semgrep |
| `23-semgrep-regle-custom.png` | **Nos deux regles personnalisees** qui remontent | idem |
| `24-security-tab-liste.png` | Toutes les alertes centralisees, par outil | Security > Code scanning |
| `25-security-tab-detail-cors.png` | Le detail d'une alerte, annotee sur la ligne de code | Security > alerte |
| `26-trivy-fs.png` | Trivy filesystem : dependances et configuration | Actions > job Trivy fs |
| `27-trivy-image-cve.png` | Le tableau des CVE de l'image `python:3.12` | Actions > job Trivy image |
| `28-hadolint.png` | Les regles `Dockerfile` violees | Actions > job Hadolint |
| `29-bandit.png` | Les findings Bandit | Actions > job Bandit |
| `30-zap-resume.png` | Le resume ZAP dans le Summary du pipeline | Actions > Summary |
| `31-zap-rapport-html.png` | **Le rapport HTML ZAP complet**, artefact telecharge | Artefact `zap-report` |
| `32-zap-alerte-detail.png` | Le detail d'une alerte ZAP (en-tete manquant, CORS) | idem |

## Serie 3 — Corrections

| # | Capture | Ou |
|---|---|---|
| `40-diff-cors.png` | Le diff de la correction CORS | GitHub > commit |
| `41-diff-dockerfile.png` | Dockerfile v1 vs v2 durci, cote a cote | GitHub > commit |
| `42-diff-requirements.png` | Dependances epinglees | GitHub > commit |
| `43-pr-securite.png` | La Pull Request de correction | Pull requests |

## Serie 4 — Verification (apres correction)

> Chaque capture de cette serie doit **repondre a une capture de la serie 2**.
> C'est la paire qui constitue la preuve.

| # | Capture | Repond a |
|---|---|---|
| `50-pipeline-vert.png` | `20-pipeline-rouge.png` |
| `51-gate-resume-pass.png` | `21-gate-resume.png` |
| `52-semgrep-clean.png` | `22-semgrep-log.png` |
| `53-security-tab-corrigees.png` | `24-security-tab-liste.png` — alertes passees en *Closed / Fixed* |
| `54-trivy-image-apres.png` | `27-trivy-image-cve.png` — chute du nombre de CVE |
| `55-zap-apres.png` | `30-zap-resume.png` — chute du nombre d'alertes |
| `56-image-taille.png` | Comparaison de la taille de l'image avant / apres |

## Serie 5 — Demonstration que la barriere bloque reellement

> La serie la plus convaincante du rapport. Elle ne montre pas que les outils
> *trouvent* des choses, elle montre que la chaine **empeche** une regression
> de securite d'etre fusionnee.

| # | Capture | Ou |
|---|---|---|
| `60-pr-vulnerable-rouge.png` | La PR depuis `demo/regression-securite` : tous les controles rouges | Pull request |
| `61-merge-bloque.png` | **Le bouton *Merge* desactive** par la protection de branche | idem |
| `62-detail-detections.png` | Quel outil a attrape quoi | Checks |

## Serie 6 — Bonus

| # | Capture | Ou |
|---|---|---|
| `70-dependabot-pr.png` | Une PR ouverte automatiquement par Dependabot | Pull requests |
| `71-sbom.png` | Le SBOM CycloneDX telecharge | Artefact `sbom` |
| `72-gitleaks.png` | Gitleaks sur l'historique complet | Actions |
