# Ou chaque outil est implemente, et comment le lancer soi-meme

Deux questions, deux parties : **ou c'est ecrit** dans le depot, puis
**comment le rejouer** a la main.

---

## 1. Carte d'implementation

Tout le pipeline tient dans un seul fichier : **`.github/workflows/ci.yml`**.
Chaque outil y occupe un *job* distinct. Les numeros de ligne ci-dessous
renvoient a ce fichier.

### Les trois outils exiges par le sujet

| Outil | Role | Job | Ligne | Fichiers de configuration |
|---|---|---|---|---|
| **Semgrep** | SAST — analyse du code source | `semgrep` | **118** | `.semgrep/rules/fastapi-projet.yml` |
| **Trivy** | SCA, image, configuration, secrets | `trivy_fs` **206**, `trivy_image` **477**, `sbom` **531** | | — (options dans le workflow) |
| **OWASP ZAP** | DAST — attaque l'application en marche | `zap` | **565** | `scripts/zap-verdict.py` |

**Trivy occupe trois jobs** parce qu'il sait faire trois choses differentes a
trois moments differents :

| Job | Ligne | Ce qu'il examine |
|---|---|---|
| `trivy_fs` | 206 | le depot : dependances, secrets, configuration (`requirements.txt`, `Dockerfile`) |
| `trivy_image` | 477 | l'image Docker construite : CVE des paquets systeme et Python |
| `sbom` | 531 | inventaire CycloneDX de ce qui est livre |

### Les cinq outils ajoutes en bonus

| Outil | Role | Job | Ligne | Configuration |
|---|---|---|---|---|
| **Gitleaks** | secrets dans tout l'historique git | `gitleaks` | **263** | — |
| **Bandit** | SAST Python, second avis | `bandit` | **283** | — |
| **pip-audit** | CVE des dependances, base PyPA | `pip_audit` | **315** | — |
| **Hadolint** | bonnes pratiques Dockerfile | `hadolint` | **334** | — |
| **Dependabot** | mises a jour automatiques | *hors pipeline* | — | `.github/dependabot.yml` |

### Les jobs qui n'etaient pas des outils de securite

Herites du TP3 et conserves : `pylint` (91), `run_test` (371),
`coverage` (398), `build` (448).

### La piece centrale

| | Job | Ligne |
|---|---|---|
| **La barriere de securite** | `security_gate` | **668** |

C'est elle qui decide. Chaque job de scan expose son verdict ; la barriere les
lit tous, affiche un tableau recapitulatif, et sort en erreur si un controle
**bloquant** a echoue. Aucun scanner ne fait echouer le pipeline tout seul.

### Les fichiers qu'on a ecrits pour la securite

| Fichier | A quoi il sert |
|---|---|
| `.github/workflows/ci.yml` | tout le pipeline |
| `.semgrep/rules/fastapi-projet.yml` | 2 regles Semgrep ecrites pour ce projet |
| `.github/dependabot.yml` | mises a jour automatiques, 3 ecosystemes |
| `scripts/zap-verdict.py` | applique notre seuil au rapport ZAP |
| `scripts/verifier-actions.sh` | verifie que les actions referencees existent |
| `scripts/scan-local.ps1` | rejoue toute la chaine en local |
| `conftest.py` | variables d'environnement pour les tests |
| `Dockerfile` | image durcie, multi-etapes, non-root |

---

## 2. Lancer chaque outil soi-meme

Prerequis : **Docker Desktop demarre**. Tous les outils tournent en conteneur,
il n'y a donc rien a installer.

Se placer d'abord a la racine du projet :

```powershell
cd "C:\Users\chorf\OneDrive\Bureau\devops\projet\devsecops-fastapi"
```

### Tout d'un coup

```powershell
./scripts/scan-local.ps1
```

Rejoue Semgrep, Trivy et Hadolint, et ecrit les resultats dans
`docs/security/local/`. Pour n'en sauter qu'un : `-Skip semgrep`.

### Semgrep — analyse du code

```powershell
docker run --rm -v "${PWD}:/src" -w /src semgrep/semgrep `
  semgrep scan --config=p/python --config=p/security-audit `
               --config=p/secrets --config=.semgrep/rules --metrics=off .
```

> Attention : `--output` ne peut pas etre repete. Un seul format par appel.

**A quoi s'attendre** : sur `main`, 3 findings bloquants. Sur la branche
corrigee, 0.

### Trivy — dependances, secrets et configuration du depot

```powershell
docker run --rm -v "${PWD}:/src" -v trivy-cache:/root/.cache/trivy `
  aquasec/trivy fs --scanners vuln,secret,misconfig `
                   --severity CRITICAL,HIGH --ignore-unfixed /src
```

### Trivy — CVE de l'image

Construire l'image d'abord :

```powershell
docker build -t devsecops-fastapi:local .

docker run --rm -v trivy-cache:/root/.cache/trivy `
  -v //var/run/docker.sock:/var/run/docker.sock `
  aquasec/trivy image --severity CRITICAL,HIGH --ignore-unfixed `
                      devsecops-fastapi:local
```

**A quoi s'attendre** : 0 sur la branche corrigee. La legende compte :
`-` signifie « pas analyse », `0` signifie « analyse, rien trouve ».

### Trivy — le SBOM

```powershell
docker run --rm -v "${PWD}:/out" -v trivy-cache:/root/.cache/trivy `
  -v //var/run/docker.sock:/var/run/docker.sock `
  aquasec/trivy image --format cyclonedx --output /out/sbom.cdx.json `
                      devsecops-fastapi:local
```

### Hadolint — le Dockerfile

```powershell
docker run --rm -i hadolint/hadolint hadolint --failure-threshold warning - < Dockerfile
```

Pas de sortie = rien a signaler.

### OWASP ZAP — attaque l'application en marche

En deux temps : lancer l'application, puis l'attaquer.

```powershell
# 1. demarrer l'application
docker run -d --name api-test -p 8000:8000 devsecops-fastapi:local

# 2. l'attaquer (l'image ZAP pese ~1,5 Go au premier telechargement)
docker run --rm --network host -v "${PWD}:/zap/wrk" `
  zaproxy/zap-stable zap-api-scan.py `
  -t http://localhost:8000/openapi.json -f openapi `
  -J zap-report.json -r zap-report.html

# 3. appliquer notre seuil
python scripts/zap-verdict.py

# 4. nettoyer
docker rm -f api-test
```

> **Le point important.** `zap-api-scan.py` sort avec le code 0 meme quand il
> a trouve des alertes, parce que ses regles sont en mode WARN par defaut.
> C'est pour cela que l'etape 3 existe : `zap-verdict.py` lit le rapport JSON
> et bloque a partir de la severite « moyen ». Sans elle, le job serait vert
> alors que le rapport contient les alertes.

### Bandit et pip-audit

```powershell
pip install bandit pip-audit
bandit -r main.py
pip-audit -r requirements.txt
```

### Gitleaks — secrets dans l'historique

```powershell
docker run --rm -v "${PWD}:/repo" zricethezav/gitleaks:latest detect --source=/repo -v
```

### Les tests et la couverture

```powershell
pip install -r requirements.txt -r requirements-dev.txt
pytest --cov=main --cov-report=term-missing
pylint main.py test_main.py conftest.py
```

**A quoi s'attendre** : 21 tests, 100 % de couverture sur `main.py`,
pylint 10.00/10.

### L'application elle-meme

```powershell
docker compose up --build
```

Puis <http://localhost:8000/docs>.

Les routes destructrices demandent une cle API :

```powershell
curl -X DELETE http://localhost:8000/remove/1 -H "X-API-Key: <votre-cle>"
```

Sans la cle : `401`. C'est la correction de VULN-05.

---

## 3. Relancer le pipeline en ligne

Deux faons :

1. **Le bouton.** Actions -> *CI/CD DevSecOps* -> **Run workflow** -> choisir
   la branche. C'est ce que permet `workflow_dispatch`.
2. **Un commit.** N'importe quel push sur `main` ou sur une branche de
   travail declenche la chaine.
