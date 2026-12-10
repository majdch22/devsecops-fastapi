# Projet DevOps — DevSecOps sur une API FastAPI

> **Sujet n°1** de l'enonce *Projet DevOps 2026-2027* :
> *integration des outils de securite dans un pipeline CI/CD
> (**Trivy**, **OWASP ZAP**, **Semgrep**).*
>
> Module : Plateforme collaborative et integration continue (DevOps) — ISIMS
> Application support : l'API FastAPI developpee pendant les TP.

---

## En une phrase

Le pipeline d'integration continue du TP3 mesurait la **qualite** du code
(pylint 10/10) et sa **correction fonctionnelle** (14 tests, couverture >= 90 %)
— sans jamais mesurer sa **securite**. Ce projet ajoute cette dimension
manquante : sept controles automatises, declenches a chaque commit, et une
**barriere** qui empeche une regression de securite d'etre fusionnee.

## Documentation

La documentation complete est dans [`docs/`](docs/), dans l'ordre de lecture :

| Document | Contenu |
|---|---|
| [`00-plan.md`](docs/00-plan.md) | Perimetre, methode, reponse aux exigences de l'enonce |
| [`01-etat-initial.md`](docs/01-etat-initial.md) | L'application et son pipeline **avant** toute securite |
| [`02-outils.md`](docs/02-outils.md) | Presentation du DevSecOps et de chaque outil |
| [`03-findings.md`](docs/03-findings.md) | **Registre des vulnerabilites decouvertes** |
| [`04-corrections.md`](docs/04-corrections.md) | Corrections apportees, avant / apres |
| [`05-pipeline.md`](docs/05-pipeline.md) | Architecture du pipeline et politique de blocage |
| [`screenshots/`](docs/screenshots/README.md) | Liste de prise de vue des captures d'ecran |

Les sorties brutes des scanners sont archivees :
`docs/security/baseline/` (avant correction) et `docs/security/after/` (apres).

## Les controles integres

| Stage | Outil | Famille | Bloquant |
|---|---|---|---|
| 1 | pylint | Qualite (TP3) | oui |
| 1 | **Semgrep** | SAST — code source | oui |
| 1 | Bandit | SAST — Python | oui |
| 1 | Gitleaks | Secrets — historique Git complet | oui |
| 1 | **Trivy** `fs` | SCA + secrets + configuration | oui |
| 1 | pip-audit | SCA — base PyPA | oui |
| 1 | Hadolint | Lint `Dockerfile` | consultatif |
| 2 | pytest | Tests + couverture (TP3) | oui |
| 3 | docker build | Construction de l'image | oui |
| 4 | **Trivy** `image` | CVE de l'image | oui |
| 4 | Trivy SBOM | Inventaire CycloneDX | — |
| 5 | **OWASP ZAP** | DAST — application demarree | oui |
| 6 | `security-gate` | Application de la politique | **la barriere** |

Les trois outils en gras sont ceux exiges par l'enonce ; les autres sont des
ajouts justifies dans [`02-outils.md`](docs/02-outils.md#26-outils-complementaires-bonus).

---

## Lancer l'application

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux / macOS
pip install -r requirements-dev.txt

uvicorn main:app --reload
```

- API : <http://127.0.0.1:8000>
- Swagger : <http://127.0.0.1:8000/docs>
- Specification OpenAPI (la cible de ZAP) : <http://127.0.0.1:8000/openapi.json>

Avec Docker :

```bash
docker compose up --build
```

## Rejouer les scans en local

Aucune installation n'est necessaire : les trois outils tournent en conteneur.

```bash
# --- Semgrep (SAST), packs publics + nos regles personnalisees --------------
docker run --rm -v "${PWD}:/src" -w /src semgrep/semgrep \
  semgrep scan --config=p/python --config=p/security-audit \
               --config=p/secrets --config=.semgrep/rules .

# --- Trivy : dependances, secrets, configuration ---------------------------
docker run --rm -v "${PWD}:/src" -w /src aquasec/trivy \
  fs --scanners vuln,secret,misconfig .

# --- Trivy : CVE de l'image ------------------------------------------------
docker build -t devsecops-fastapi:local .
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy \
  image --severity HIGH,CRITICAL --ignore-unfixed devsecops-fastapi:local

# --- OWASP ZAP (DAST) : l'application doit tourner sur le port 8000 --------
mkdir -p zap-out && chmod 777 zap-out
docker run --rm --network host -v "${PWD}/zap-out:/zap/wrk:rw" \
  -t ghcr.io/zaproxy/zaproxy:stable \
  zap-api-scan.py -t http://localhost:8000/openapi.json -f openapi \
                  -r zap-report.html
# rapport : zap-out/zap-report.html
```

## Endpoints de l'API

| Methode | Route | Exemple |
|---|---|---|
| GET | `/` | `{"message": "it works !"}` |
| GET | `/addition` | `/addition?a=7&b=5` |
| GET | `/soustraction` | `/soustraction?a=5&b=3` |
| GET | `/greeting` | `/greeting?name=Majd` |
| POST | `/multiply` | `{"a": 6, "b": 7}` |
| POST | `/divide` | `{"a": 10, "b": 4}` — `400` si `b = 0` |
| GET | `/items` | liste des items en memoire |
| DELETE | `/remove/{id}` | `404` si absent |

## Note sur la plateforme

L'enonce des TP decrivait GitLab CI. Le projet etant heberge sur GitHub, le
pipeline est implemente avec **GitHub Actions**. Les notions se correspondent
une a une : un *stage* devient un job, l'ordre entre stages est exprime par
`needs:`, et une *merge request* est une *pull request*.
