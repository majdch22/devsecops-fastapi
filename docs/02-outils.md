# 2. Presentation des technologies

> Repond a l'exigence *"Presenter la technologie et son utilite"* de l'enonce.

## 2.1 Qu'est-ce que le DevSecOps ?

Le DevOps a rapproche le developpement (*Dev*) et l'exploitation (*Ops*) en
automatisant la construction, les tests et le deploiement. La securite, elle,
est longtemps restee **en dehors** de cette boucle : un audit en fin de cycle,
juste avant la mise en production, mene par une equipe separee.

Ce modele pose trois problemes :

1. **Le cout de correction.** Une faille trouvee en production coute des ordres
   de grandeur plus cher a corriger qu'une faille trouvee a l'ecriture du code.
2. **Le goulot d'etranglement.** Un audit manuel ne tient pas le rythme de
   plusieurs deploiements par jour.
3. **La responsabilite diluee.** Si la securite est "le probleme de l'equipe
   securite", le developpeur n'a aucun retour sur son propre code.

Le **DevSecOps** repond par le principe du ***shift-left*** : deplacer les
controles de securite **vers la gauche** de la chaine, c'est-a-dire au plus tot
et au plus pres du developpeur. Concretement, cela veut dire : des controles
**automatises**, dans le **pipeline CI/CD**, declenches a **chaque commit**, dont
les resultats reviennent au developpeur **en minutes** et non en semaines.

La devise usuelle : *"Security as Code"* — la politique de securite devient un
fichier versionne dans le depot, au meme titre que les tests.

## 2.2 Les six familles de controles automatises

Aucun outil ne couvre tout. Une chaine DevSecOps credible combine plusieurs
familles, qui regardent le logiciel sous des angles differents :

| Famille | Question posee | Sur quoi | Quand | Outil retenu ici |
|---|---|---|---|---|
| **SAST** | Mon *propre code* est-il vulnerable ? | Code source | Secondes | **Semgrep** |
| **SCA** | Mes *dependances* sont-elles vulnerables ? | `requirements.txt` | Secondes | **Trivy fs**, pip-audit |
| **Secrets** | Ai-je commite un mot de passe / token ? | Code + historique Git | Secondes | **Trivy secret**, Gitleaks |
| **Conteneur** | Mon *image de base* est-elle vulnerable ? | Image Docker | ~1 min | **Trivy image** |
| **IaC / config** | Ma configuration est-elle dangereuse ? | `Dockerfile`, compose | Secondes | **Trivy config**, Hadolint |
| **DAST** | L'app *qui tourne* est-elle exploitable ? | App deployee | Minutes | **OWASP ZAP** |

Point cle a comprendre : ces familles sont **complementaires, pas redondantes**.
Un scanner SAST ne verra jamais un en-tete HTTP manquant (il n'y a pas de
requete HTTP a l'analyse statique). Un scanner DAST ne verra jamais une cle API
commitee dans un fichier qui n'est pas servi. Un scanner de dependances ne
verra jamais une faille dans le code qu'on a ecrit soi-meme.

---

## 2.3 Semgrep — analyse statique (SAST)

### Ce que c'est

**Semgrep** (*semantic grep*) est un analyseur statique open source edite par
Semgrep, Inc. Son principe : au lieu de chercher du texte comme `grep`, il
**analyse le code en arbre syntaxique abstrait (AST)** puis applique des motifs.

Consequence pratique : il n'est pas trompe par la mise en forme. Le motif
`eval(...)` detecte `eval(x)`, `eval( x )`, et `eval(\n  x\n)` indifferemment,
ce qu'une expression reguliere ne sait pas faire de facon fiable.

### Pourquoi dans une chaine DevSecOps

C'est le controle le **moins cher** de toute la chaine : il ne demande ni
compilation, ni installation des dependances, ni application demarree. Il tourne
en quelques secondes sur le code source brut, donc il peut tourner a **chaque
commit** sans ralentir personne. C'est la definition meme du *shift-left*.

Il detecte typiquement : injections (SQL, commande, template), deserialisation
non sure, cryptographie faible, secrets en dur, et **mauvaises configurations de
framework** — c'est cette derniere categorie qui nous concerne ici.

### Les regles

Semgrep s'appuie sur le **Semgrep Registry**, des milliers de regles
communautaires regroupees en *packs* :

| Pack | Contenu |
|---|---|
| `p/python` | Regles generales Python |
| `p/security-audit` | Regles orientees securite, tous langages |
| `p/secrets` | Detection de secrets en dur |
| `p/owasp-top-ten` | Regles mappees sur l'OWASP Top 10 |

Une regle s'ecrit en YAML et **ressemble au code qu'elle detecte** — c'est le
principal argument de Semgrep face a des outils ou ecrire une regle demande de
connaitre l'API interne de l'analyseur.

### Semgrep face a pylint (deja dans notre pipeline)

| | pylint | Semgrep |
|---|---|---|
| Objet | **Qualite** : style, code mort, docstrings | **Securite** : motifs exploitables |
| Notre score | 10.00/10 | voir `03-findings.md` |

Les deux font de l'analyse statique, mais ne cherchent pas la meme chose. Notre
pipeline TP3 avait deja un 10/10 pylint **sans qu'aucune faille n'ait ete
cherchee**. Les deux outils cohabitent dans le stage `code_quality`.

### Utilisation

```bash
# Local, via Docker (aucune installation)
docker run --rm -v "${PWD}:/src" -w /src semgrep/semgrep \
  semgrep scan --config=p/python --config=p/security-audit --config=p/secrets .

# En CI : sortie SARIF, consommee par l'onglet Security de GitHub
semgrep scan --config=p/python --sarif --output=semgrep.sarif
```

---

## 2.4 Trivy — SCA, conteneurs, configuration, secrets

### Ce que c'est

**Trivy** (Aqua Security, open source) est un scanner **polyvalent** : un seul
binaire, plusieurs moteurs d'analyse. C'est devenu l'outil de reference du
scan de conteneurs, notamment parce qu'il est rapide et sans serveur a
installer.

| Scanner | Detecte |
|---|---|
| `vuln` | CVE dans les paquets OS (Debian, Alpine...) **et** les dependances applicatives |
| `secret` | Credentials en dur (regex + entropie) |
| `misconfig` | Mauvaises configurations : Dockerfile, Compose, Kubernetes, Terraform |
| `license` | Licences des dependances |

Il genere aussi des **SBOM** (*Software Bill of Materials*) aux formats
CycloneDX et SPDX : l'inventaire exhaustif de tout ce que contient l'image.

### Pourquoi dans une chaine DevSecOps

Parce que **la majorite du code qui part en production n'est pas le notre**.
Notre `main.py` fait 130 lignes ; l'image qui l'execute contient un systeme
d'exploitation Debian complet, un interpreteur Python, et tout l'arbre de
dependances de FastAPI. C'est Trivy qui repond a la question *"combien de CVE
connues embarquons-nous sans le savoir ?"*.

### Les quatre usages retenus dans ce projet

| Usage | Commande | Trouve |
|---|---|---|
| Systeme de fichiers | `trivy fs --scanners vuln,secret,misconfig .` | Dependances vulnerables, secrets commites |
| Image | `trivy image --severity HIGH,CRITICAL --ignore-unfixed IMG` | CVE de l'OS et de l'image de base |
| Configuration | `trivy config .` | Dockerfile : `root`, pas de `HEALTHCHECK`, tag `latest` |
| SBOM | `trivy image --format cyclonedx --output sbom.json IMG` | Inventaire complet, archive en artefact |

### Les options qui relevent d'une *politique*, pas de la technique

| Option | Effet | Decision a justifier |
|---|---|---|
| `--exit-code 1` | Fait **echouer** le pipeline | Transforme un rapport en **barriere** |
| `--severity` | Filtre les niveaux | Ou place-t-on le seuil de blocage ? |
| `--ignore-unfixed` | Ignore les CVE sans correctif | On ne bloque pas sur ce qu'on ne peut pas corriger |
| `.trivyignore` | Exceptions documentees | Toute exception doit etre **datee et justifiee** |

C'est le point le plus souvent rate : un pipeline qui echoue sur la moindre CVE
`LOW` est desactive par l'equipe en une semaine ; un pipeline qui n'echoue
jamais est du theatre. La politique de blocage retenue est detaillee dans
[`05-pipeline.md`](05-pipeline.md).

---

## 2.5 OWASP ZAP — analyse dynamique (DAST)

### Ce que c'est

**OWASP ZAP** (*Zed Attack Proxy*) est le scanner d'applications web de la
fondation OWASP, open source et gratuit. Contrairement aux deux precedents, il
ne lit pas le code : il **attaque l'application qui tourne**. Il se comporte
comme un proxy d'interception, explore l'application, puis envoie des requetes
malformees ou malveillantes et observe les reponses.

### Pourquoi dans une chaine DevSecOps

Parce que SAST et SCA sont **aveugles au comportement d'execution**. Ils ne
peuvent pas voir :

- un en-tete de securite manquant (`Content-Security-Policy`, `HSTS`...) ;
- une erreur 500 qui renvoie une trace d'execution a l'attaquant ;
- une authentification presente dans le code mais pas appliquee sur une route ;
- la configuration CORS **telle qu'elle est reellement servie** par le serveur.

ZAP est le seul des trois outils qui teste l'application **du point de vue de
l'attaquant**.

### Les trois modes en CI

| Mode | Comportement | Duree | Pertinence ici |
|---|---|---|---|
| **Baseline** | Passif seulement : explore, inspecte les reponses, **n'attaque pas** | ~1 min | Sur, rapide, premiere mesure |
| **API scan** | Importe une spec **OpenAPI** et sollicite **chaque endpoint** avec des charges d'attaque | ~2-5 min | **Le plus adapte** |
| **Full scan** | Spider + attaque active complete | long, bruyant | Bonus |

Le mode **API scan** est le bon choix pour ce projet : FastAPI expose
automatiquement sa specification OpenAPI sur `/openapi.json`. ZAP n'a donc pas
besoin de deviner les routes en explorant des liens HTML (il n'y en a pas, c'est
une API) : on lui fournit la liste exacte des endpoints, des methodes et des
parametres. La couverture du scan est complete par construction.

```yaml
- uses: zaproxy/action-api-scan@v0.9.0
  with:
    target: 'http://localhost:8000/openapi.json'
    format: openapi
```

### Regle d'usage imperative

ZAP envoie du **trafic d'attaque reel**. On ne scanne **que** une application
dont on est responsable. Dans ce projet, ZAP attaque un conteneur lance a
l'interieur du runner de CI : la cible est notre propre application, isolee, et
detruite a la fin du job. C'est la facon correcte et confinee de proceder.

---

## 2.6 Outils complementaires (bonus)

Les trois outils ci-dessus sont ceux exiges par l'enonce. Les suivants ont ete
ajoutes parce qu'ils comblent des angles morts reels, pour un cout de mise en
place faible.

| Outil | Comble quel angle mort | Pourquoi il ne fait pas doublon |
|---|---|---|
| **Gitleaks** | Secrets dans **tout l'historique Git** | Trivy ne scanne que l'arbre de travail courant. Un secret supprime au commit suivant reste present dans l'historique — et reste compromis |
| **Hadolint** | Bonnes pratiques `Dockerfile` | Linter specialise, remonte des regles que `trivy config` ne couvre pas |
| **pip-audit** | CVE des dependances Python | Edite par la **PyPA** et adosse a la base d'avis officielle de PyPI : second avis sur une base de donnees differente de celle de Trivy |
| **Bandit** | SAST specifique Python | Recouvre partiellement Semgrep — **le recouvrement est lui-meme un resultat a analyser** |
| **Dependabot** | *Remediation* automatique | Les autres **detectent** ; Dependabot **ouvre la Pull Request de correction**. Il ferme la boucle |
| **SARIF + onglet Security** | Centralisation | Sans lui, chaque outil a son format et ses logs ; avec lui, tout arrive dans une seule interface native |
| **Branch protection** | Application de la politique | Sans protection de branche, les jobs de securite sont **consultatifs** : on peut merger malgre le rouge |
