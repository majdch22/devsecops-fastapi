# 0. Plan du projet et perimetre

**Sujet retenu (enonce, sujet n°1) :** *DevSecOps — integration des outils de
securite dans un pipeline CI/CD (Trivy, OWASP ZAP, Semgrep).*

**Application support :** l'API FastAPI developpee pendant les TP, dont
l'historique Git complet est conserve dans ce depot.

## Perimetre

| Niveau | Outils | Justification |
|---|---|---|
| **Exige par l'enonce** | Semgrep, Trivy, OWASP ZAP | Nommes explicitement dans le sujet |
| **Prerequis techniques** | Dockerfile, `.dockerignore`, docker-compose, dependances epinglees | Sans image ni application demarrable, ni Trivy image ni ZAP ne peuvent fonctionner |
| **Bonus retenus** | Gitleaks, Hadolint, pip-audit, Bandit, Dependabot, SARIF, protection de branche | Comblent des angles morts reels des trois outils exiges, pour un cout de mise en place faible |
| **Hors perimetre** | Syft/Grype, Cosign, DefectDojo, SonarQube, OpenBao | Interessants mais hors sujet ou redondants ; OpenBao est d'ailleurs le sujet n°10 |

## Reponse aux cinq exigences de l'enonce

| Exigence | Ou elle est traitee |
|---|---|
| Presenter la technologie et son utilite | [`02-outils.md`](02-outils.md) |
| Installer et configurer les outils | [`05-pipeline.md`](05-pipeline.md), `.github/workflows/ci.yml`, `.semgrep/rules/` |
| Realiser une mise en oeuvre pratique | Le pipeline complet, execute sur chaque commit |
| Tester et verifier le fonctionnement | [`03-findings.md`](03-findings.md) + [`04-corrections.md`](04-corrections.md) : paires avant/apres, et la PR de regression volontaire |
| Documenter les etapes | Ce repertoire `docs/` + [`screenshots/`](screenshots/README.md) |

## Methode suivie

La demarche est volontairement **mesurable**, en quatre temps :

1. **Figer l'etat initial** ([`01-etat-initial.md`](01-etat-initial.md)) —
   decrire l'application et son pipeline avant toute intervention.
2. **Mesurer** — integrer les outils, lancer une campagne de scan complete sur
   ce code non corrige, et archiver les sorties brutes dans
   `security/baseline/`. C'est la **preuve** de l'existence des failles.
3. **Corriger** — traiter les findings un par un, chaque correction referencant
   l'identifiant du finding qu'elle ferme.
4. **Re-mesurer** — relancer la meme campagne, archiver dans `security/after/`,
   et comparer.

Le point 2 est celui qu'on saute le plus souvent, et c'est le plus important :
sans mesure initiale, on ne peut pas demontrer qu'une correction a corrige quoi
que ce soit. Un pipeline vert ne prouve rien si l'on n'a jamais vu le rouge.

## Une precision d'honnetete methodologique

L'application du TP3 ne contenait ni secret en dur, ni injection SQL (elle n'a
pas de base de donnees), ni deserialisation non sure. Les failles reellement
presentes sont donc : une configuration CORS permissive, une divulgation
d'informations serveur, une absence totale d'authentification, des dependances
non epinglees, et les CVE de l'image de base.

Deux elements de ce projet sont **construits** et non **trouves**, et le rapport
les presente comme tels :

- le **`Dockerfile` v1 naif** : le TP3 n'avait aucun Dockerfile. Il fallait en
  ecrire un ; il a ete ecrit tel qu'un developpeur sans formation securite
  l'ecrit, ce qui donne un point de depart realiste et mesurable ;
- la branche **`demo/regression-securite`** : des failles volontaires
  (secret en dur, `eval()`, dependance obsolete) introduites dans une Pull
  Request *dediee* pour verifier que la barriere bloque reellement. Elle n'est
  jamais fusionnee.

Tout le reste est constate sur le code tel qu'il a ete rendu au TP3.
