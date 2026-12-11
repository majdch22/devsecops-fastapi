# 1. Qu'est-ce que le DevSecOps

## Le probleme que cela resout

Dans une chaine DevOps classique, la securite arrive **a la fin**. On developpe,
on teste, on livre — puis, parfois, un audit de securite passe en revue ce qui a
ete construit. Ce decoupage a deux consequences.

**La premiere est economique.** Une faille trouvee apres la livraison coute
beaucoup plus cher a corriger qu'une faille trouvee pendant l'ecriture du code.
Non pas parce que la correction est techniquement plus difficile, mais parce que
tout ce qui a ete construit par-dessus doit etre revu : le code qui en depend,
les tests, la documentation, les donnees deja en production.

**La seconde est humaine.** Quand la securite est un controle exterieur qui
arrive en fin de course, elle est vecue comme un obstacle. L'equipe apprend que
son travail est refuse, sans avoir eu les moyens de le savoir plus tot.

## Le principe : deplacer les controles vers la gauche

Le DevSecOps consiste a integrer les controles de securite **dans** la chaine
d'integration continue, de facon automatique, a chaque commit. C'est ce qu'on
appelle le *shift-left* : deplacer la verification vers la gauche de la ligne du
temps, au plus pres du moment ou le code est ecrit.

Trois consequences concretes :

| | Securite en fin de chaine | DevSecOps |
|---|---|---|
| **Quand** | avant une livraison, parfois | a chaque commit, toujours |
| **Qui** | une equipe separee | la chaine, automatiquement |
| **Retour** | en jours ou semaines | en minutes |

Le point important n'est pas « ajouter des outils ». C'est que le resultat des
outils ait un **effet** : qu'un probleme detecte empeche effectivement le code
d'avancer. Un outil qui produit un rapport que personne ne lit n'a rien change.

## Les familles de controles

Aucun outil ne voit tout. Chaque famille regarde un objet different, a un moment
different — et c'est leur combinaison qui donne une couverture utile.

| Famille | Ce qu'elle examine | Ce qu'elle trouve |
|---|---|---|
| **SAST** | le code source, sans l'executer | injections, mauvaises configurations, motifs dangereux |
| **SCA** | les dependances declarees | bibliotheques vulnerables (CVE connues) |
| **Secrets** | le code et l'historique git | mots de passe, cles d'API en dur |
| **Conteneur** | l'image construite | CVE des paquets systeme, image non durcie |
| **IaC / config** | Dockerfile, manifestes | execution en root, absence de controle de sante |
| **DAST** | l'application **en marche** | en-tetes manquants, comportement reel |

![Figure 2 — Qui regarde quoi, et a quel moment](figures/fig-2-familles.png)

La difference entre SAST et DAST est la plus importante a saisir : le SAST lit le
code et peut donc designer la ligne fautive, mais il ne sait pas ce que
l'application fait reellement une fois demarree. Le DAST interroge l'application
comme le ferait un attaquant, et voit donc le comportement reel — mais il ne peut
pas dire *ou* est le probleme dans le code.

---

# 2. Le point de depart

## L'application

Une API REST ecrite avec **FastAPI**, heritee du TP3. Quatre routes :

| Methode | Route | Fonction |
|---|---|---|
| `GET` | `/` | message d'accueil |
| `GET` | `/greeting` | salutation personnalisee |
| `POST` | `/soustraction` | soustraction de deux nombres |
| `DELETE` | `/remove/{id}` | suppression d'un element |

## Ce qui existait deja

Le pipeline du TP3 contenait trois controles, tous de **qualite**, aucun de
securite :

- `pylint` — style et qualite du code, note sur 10
- `pytest` — 14 tests unitaires
- `pytest-cov` — couverture de code, seuil a 90 %

Ce pipeline etait **vert**. C'est le point de depart le plus instructif du
projet : un pipeline vert ne dit rien de la securite d'une application s'il ne
contient aucun controle de securite. Il dit seulement que le code est propre et
que les tests passent.

> Avant ce projet, l'onglet *Security* du depot etait vide. Non pas parce qu'il
> n'y avait aucune faille, mais parce que **rien ne les cherchait**.

## Methode : deux branches

Pour pouvoir prouver qu'une correction corrige quelque chose, il faut pouvoir
montrer l'etat « avant ». Le depot est donc organise en deux branches
permanentes :

| Branche | Contenu | Pipeline attendu |
|---|---|---|
| `main` | code **vulnerable** + chaine de securite complete | **rouge** |
| `fix/durcissement-securite` | les corrections | **vert** |

La preuve n'est donc pas une capture d'ecran que l'on pourrait contester : c'est
une branche que l'on peut relancer a tout moment, et qui redetecte les memes
failles.

---

# 3. Les outils integres

## Les trois outils exiges par le sujet

### Semgrep — analyse du code source (SAST)

Semgrep cherche des **motifs** dans le code. Sa force est d'etre a mi-chemin
entre le `grep` et l'analyse syntaxique complete : une regle Semgrep s'ecrit
presque comme le code qu'elle cherche, mais elle est appliquee sur l'arbre
syntaxique, elle resiste donc au formatage, aux noms de variables et aux sauts
de ligne.

On l'utilise avec trois paquets publics de regles (`p/python`,
`p/security-audit`, `p/secrets`) **et deux regles ecrites specialement pour ce
projet** — c'est la partie la plus interessante, detaillee en section 4.

### Trivy — dependances, image, configuration, secrets

Trivy est le couteau suisse de la chaine. Il fait a lui seul quatre familles de
controles, et c'est pour cela qu'il apparait a plusieurs endroits du pipeline :

| Usage | Ce qu'il examine |
|---|---|
| `trivy fs` | dependances declarees, secrets, configuration du Dockerfile |
| `trivy image` | CVE des paquets systeme et Python **dans l'image construite** |
| `trivy image --format cyclonedx` | SBOM : inventaire de ce qu'on livre |

La distinction entre les deux premiers est essentielle. `trivy fs` lit ce que le
projet **declare** ; `trivy image` examine ce qui est **reellement livre**. Les
deux peuvent differer, et c'est precisement la que les problemes se cachent.

### OWASP ZAP — attaque l'application en marche (DAST)

ZAP est le seul outil de la chaine qui ne lit pas le code. Il demarre
l'application, l'interroge, et observe ses reponses — exactement comme le ferait
un attaquant.

Pour une API, on utilise `zap-api-scan.py` pilote par la specification
**OpenAPI** que FastAPI expose gratuitement sur `/openapi.json`. ZAP recoit ainsi
la liste exacte des routes, methodes et parametres : il n'a rien a deviner, et la
couverture du scan est complete par construction.

## Les cinq outils ajoutes en complement

| Outil | Pourquoi l'ajouter alors qu'on a deja les trois precedents |
|---|---|
| **Gitleaks** | Trivy ne voit que l'arbre de travail courant. Un secret commite puis retire au commit suivant **reste dans l'historique git**, et reste donc compromis. Gitleaks parcourt tout l'historique. |
| **Bandit** | Second SAST Python, modele de regles different de Semgrep. Le recouvrement est volontaire : comparer deux SAST sur le meme code est un resultat en soi (voir section 6). |
| **pip-audit** | Edite par la PyPA, il s'appuie sur la base d'avis officielle de PyPI, **differente** de celle de Trivy. Deux bases valent mieux qu'une. |
| **Hadolint** | Specialise Dockerfile. Il connait des regles que Trivy n'a pas — et inversement : Hadolint ne detecte **pas** l'execution en root quand aucune directive `USER` n'est presente. |
| **Dependabot** | Les autres outils *signalent*. Dependabot *propose la correction*, sous forme de pull request automatique. |

---

# 4. Comment les outils sont integres dans nos fichiers

## Vue d'ensemble : quatre jobs

Tout le pipeline tient dans **`.github/workflows/ci.yml`**, organise en quatre
jobs :

```
  qualite            pylint, tests unitaires, couverture
  securite_code      Semgrep, Trivy (depot), Bandit, pip-audit,
                     Gitleaks, Hadolint
  securite_image     build, Trivy (CVE image), SBOM, puis OWASP ZAP
                     contre l'application demarree
                            |
                            v
  barriere           lit tous les verdicts et decide : rouge ou vert
```

![Figure 1 — Le pipeline : quatre jobs](figures/fig-1-pipeline.png)

## Le principe de conception : scanner d'abord, bloquer a la fin

C'est le choix d'architecture le plus important du projet.

**Aucun scanner ne fait echouer le pipeline directement.** Chaque etape de scan
porte `continue-on-error: true`, va jusqu'au bout, publie son rapport, et expose
son resultat sous forme de verdict. Un seul job — `barriere` — applique la
politique et decide de la couleur finale.

La raison est pratique : si un scanner de la deuxieme etape faisait echouer le
pipeline immediatement, il annulerait les jobs suivants, et l'on perdrait
justement les rapports que l'on veut lire. On veut **tous** les resultats, puis
une decision.

Concretement, chaque outil est une etape avec un identifiant :

```yaml
- name: Semgrep (SAST)
  id: semgrep
  continue-on-error: true      # ne fait pas tomber le job
  run: semgrep scan --config=... --error .
```

Le job expose ensuite ce resultat :

```yaml
outputs:
  semgrep:  ${{ steps.semgrep.outcome }}
  trivy_fs: ${{ steps.trivy_fs.outcome }}
```

## Carte d'implementation

| Outil | Job | Fichier de configuration |
|---|---|---|
| **Semgrep** | `securite_code` | `.semgrep/rules/fastapi-projet.yml` |
| **Trivy** (depot) | `securite_code` | options dans le workflow |
| **Trivy** (image + SBOM) | `securite_image` | options dans le workflow |
| **OWASP ZAP** | `securite_image` | `scripts/zap-verdict.py` |
| Gitleaks | `securite_code` | — |
| Bandit | `securite_code` | — |
| pip-audit | `securite_code` | — |
| Hadolint | `securite_code` | — |
| Dependabot | hors pipeline | `.github/dependabot.yml` |
| **La barriere** | `barriere` | politique en section 4.6 |

## Semgrep : nos deux regles maison

C'est la partie la plus specifique du travail. Les paquets publics ne connaissent
pas les conventions de *notre* application ; deux regles ont donc ete ecrites
dans `.semgrep/rules/fastapi-projet.yml`.

**Regle 1 — une route destructrice sans authentification** (CWE-306)

Elle signale tout `@app.delete` ou `@app.put` qui n'a **ni** un parametre
`Depends(...)`, **ni** un `dependencies=[...]` dans le decorateur :

```yaml
- id: fastapi-route-destructrice-sans-authentification
  severity: ERROR
  patterns:
    - pattern-either:
        - pattern: |
            @$APP.delete(...)
            def $FONC(...): ...
        - pattern: |
            @$APP.put(...)
            def $FONC(...): ...
    - pattern-not: |
        @$APP.$METHODE(..., dependencies=[...], ...)
        def $FONC(...): ...
    - pattern-not: |
        @$APP.$METHODE(...)
        def $FONC(..., $X = Depends(...), ...): ...
```

**Regle 2 — divulgation d'informations d'infrastructure** (CWE-200)

Elle signale un appel a `socket.gethostname()` a l'interieur d'une route : le nom
de machine et l'IP interne n'ont rien a faire dans une reponse HTTP.

Les deux regles ont ete **verifiees comme declenchant reellement** sur le code de
la branche `main` ; la sortie est archivee dans
`docs/security/baseline/semgrep-regles-custom-baseline.txt`.

## ZAP : pourquoi un script de verdict

C'est le point le plus instructif de toute l'integration.

`zap-api-scan.py` **sort avec le code 0 meme quand il a trouve des alertes.** Ses
regles sont en mode WARN par defaut, et seules les regles en mode FAIL
influencent le code de sortie.

Sur la branche vulnerable, ZAP avait donc parfaitement detecte les en-tetes de
securite manquants, les avait ecrits dans son rapport — **et le job etait vert.**

D'ou `scripts/zap-verdict.py` : il lit le rapport JSON, compte les alertes par
niveau de risque, et applique **notre** seuil.

```python
SEUIL_BLOQUANT = 2        # 0 informatif, 1 faible, 2 moyen, 3 eleve

for alerte in rapport["site"][0]["alerts"]:
    niveau = int(alerte["riskcode"])
    compte[niveau] += 1

if bloquantes > 0:
    sys.exit(1)           # c'est CE code de sortie qui devient le verdict
```

Le workflow prend alors son verdict de l'etape d'evaluation, **pas** de ZAP :

```yaml
outputs:
  zap: ${{ steps.verdict.outcome }}     # et non steps.scan.outcome
```

## La barriere : la politique de blocage

| Controle | Bloquant | Pourquoi |
|---|---|---|
| Semgrep | **oui** | failles dans notre code |
| Trivy depot | **oui** | dependances vulnerables, secrets |
| Trivy image | **oui** | CVE de ce qu'on livre reellement |
| OWASP ZAP | **oui** | comportement reel de l'application |
| Bandit | **oui** | second avis SAST |
| Gitleaks | **oui** | un secret fuite est definitif |
| pip-audit | **oui** | second avis SCA |
| Hadolint | non | bonnes pratiques, pas des failles exploitables |

Le code applique une regle qui merite d'etre soulignee :

```bash
if [ "$verdict" = "success" ]; then
    # PASS
elif [ "$bloquant" = "oui" ]; then
    echec=1
fi
```

La condition teste `= "success"`, et **tout le reste** compte comme un echec —
y compris un verdict **vide**, qui signifie que l'etape n'a jamais tourne. C'est
l'**echec en mode ferme** : un controle qui n'a pas pu s'executer ne doit jamais
passer pour un controle reussi. La section 6 montre que cette precaution a servi.

---

# 5. Les vulnerabilites decouvertes

Douze vulnerabilites, toutes corrigees. Le registre complet se trouve dans
`docs/03-findings.md` ; voici la synthese, puis trois cas en detail.

| # | Vulnerabilite | Severite | Detecte par |
|---|---|---|---|
| 01 | CORS permissif combine aux credentials | **Elevee** | Semgrep (regle publique) |
| 02 | Suppression de donnees sans authentification | **Elevee** | Semgrep (**regle maison**) |
| 03 | Divulgation du hostname et de l'IP interne | Moyenne | Semgrep (**regle maison**) |
| 04 | Dependances non epinglees | Moyenne | Constat + Trivy |
| 05 | Conteneur execute en `root` | **Elevee** | Trivy config |
| 06 | Outils de developpement livres en production | Moyenne | Constat |
| 07 | Image de base complete : 1,74 Go | **Elevee** | Trivy image |
| 08 | `COPY . .` sans `.dockerignore` : `.git` dans l'image | Moyenne | Trivy secret |
| 09 | Absence de `HEALTHCHECK` | Faible | Trivy config |
| 10 | En-tetes de securite HTTP absents | Moyenne | **OWASP ZAP** |
| 11 | Fichier de verrouillage orphelin : 1 CVE critique | **Critique** | Trivy fs |
| 12 | Image de base en retard : 9 CVE HIGH | **Elevee** | Trivy image |

## VULN-01 — CORS permissif combine aux credentials

Le code contenait :

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],        # n'importe quelle origine
    allow_credentials=True,     # ... avec les cookies
)
```

Pris separement, chacun de ces deux reglages se defend. **Ensemble, ils forment
une faille**, et c'est ce que la regle `wildcard-cors` de Semgrep a signale.

Pour comprendre pourquoi, il a fallu aller lire le code de Starlette, la
bibliotheque sous FastAPI. Normalement, un navigateur refuse d'envoyer les
cookies vers une reponse portant `Access-Control-Allow-Origin: *` : c'est une
protection du navigateur lui-meme. Mais dans ce cas precis, Starlette ne renvoie
pas l'etoile — il **renvoie l'origine de l'appelant**, accompagnee de
`Access-Control-Allow-Credentials: true`.

La protection du navigateur est donc contournee : n'importe quel site peut
appeler l'API **avec la session de la victime**, et lire la reponse.

**Correction** — liste blanche d'origines, configurable par variable
d'environnement, qui refuse explicitement l'etoile :

```python
ORIGINES_AUTORISEES = [
    origine.strip()
    for origine in os.getenv("CORS_ALLOW_ORIGINS", "http://localhost:3000").split(",")
    if origine.strip() and origine.strip() != "*"
]
```

## VULN-02 — Suppression de donnees sans authentification

```python
@app.delete("/remove/{item_id}")      # aucune authentification
def remove(item_id: int):
    ...
```

N'importe qui pouvait supprimer n'importe quel element. C'est **notre regle
Semgrep maison** qui l'a trouve — aucun paquet public ne connait cette
convention.

**Correction** — une dependance d'authentification par cle d'API, avec une
comparaison a **temps constant** :

```python
def verifier_cle_api(x_api_key: str = Header(default="")) -> None:
    if not secrets.compare_digest(x_api_key, CLE_API):
        raise HTTPException(status_code=401, ...)

@app.delete("/remove/{item_id}", dependencies=[Depends(verifier_cle_api)])
def remove(item_id: int): ...
```

`secrets.compare_digest` plutot que `==` : une comparaison ordinaire s'arrete au
premier caractere different, et le temps de reponse renseigne alors un attaquant
sur le nombre de caracteres corrects. C'est une **attaque temporelle**, et elle
permet de reconstruire une cle caractere par caractere.

## VULN-11 — Un fichier de verrouillage que personne n'utilisait

Celui-ci n'etait pas prevu, et c'est le plus instructif.

La chaine a tourne sur la branche **deja corrigee**. Tout etait vert, sauf Trivy,
qui signalait deux CVE dans `uv.lock` — un fichier herite du TP2 :

| Bibliotheque | CVE | Severite |
|---|---|---|
| `certifi` | CVE-2026-144304 | **CRITIQUE** |
| `dnspython` | CVE-2026-128089 | Elevee |

Verification faite, **rien** ne referencait ce fichier : ni le `Dockerfile`, ni le
workflow, ni `.dockerignore`. Le projet portait **trois declarations de
dependances concurrentes** — `requirements.txt` (la seule reellement installee),
`pyproject.toml` et `uv.lock` — et les deux dernieres ne servaient a rien. C'est
exactement pour cela que personne ne les avait jamais mises a jour.

**Correction** — une seule source de verite : `uv.lock` supprime, dependances
retirees de `pyproject.toml`.

Le choix de methode importe : on pouvait faire taire l'alerte avec un
`.trivyignore`. Cela aurait masque le probleme sans le resoudre. Supprimer le
fichier n'est defendable que parce qu'il **n'etait la source de verite de rien** —
et c'est verifie, pas suppose.

> **On ne corrige pas ce qu'on ne sait pas qu'on livre.** Le danger n'etait pas
> la CVE : c'etait l'existence d'un fichier que plus personne ne regardait.

---

# 6. Le resultat le plus important : des controles qui mentent

En faisant tourner la chaine sur du code **volontairement vulnerable**, on a
verifie que les outils trouvaient bien quelque chose. Deux surprises, opposees.

## 6.1 Quatre controles sur huit sont passes au vert

| Controle | Attendu | Obtenu | Pourquoi |
|---|---|---|---|
| **OWASP ZAP** | echec | **vert** | sort en 0 : ses regles sont en WARN par defaut |
| **Hadolint** | echec | **vert** | l'action ne tombe pas sur un avertissement, contrairement a la CLI |
| **Bandit** | echec | vert | ses regles ne couvrent ni le CORS ni l'authentification manquante |
| **pip-audit** | echec | vert | il resout les versions non epinglees et audite la derniere, pas celle livree |

Le cas de ZAP est le plus frappant : il **avait** detecte les en-tetes manquants
et les avait ecrits dans son rapport. Le job etait vert quand meme.

**Corrections apportees a la chaine** : `scripts/zap-verdict.py` pour ZAP,
`failure-threshold: warning` explicite pour Hadolint. Pour Bandit et pip-audit,
rien a corriger — c'est leur perimetre, et c'est la raison d'etre du
recouvrement entre outils.

## 6.2 Deux controles n'ont jamais tourne, en affichant du rouge

Le pipeline referencait `aquasecurity/trivy-action@0.36.0`. **Ce tag n'existe
pas** : le vrai est `v0.36.0`, avec un `v`. Les jobs Trivy echouaient donc a
l'etape « Set up job », **avant d'executer le moindre scan** — a chaque
execution, y compris sur la branche de base.

L'erreur a failli passer inapercue, parce qu'un job qui n'arrive pas a demarrer
s'affiche **en rouge**, exactement comme un job qui a trouve des vulnerabilites.
Sur du code vulnerable, « Trivy : echec » est precisement ce qu'on attend.

Le meme piege s'est produit avec Semgrep : l'etape passait
`--text --output=a.txt --sarif --output=b.sarif`, or Semgrep refuse un `--output`
repete et sort sur une erreur d'usage, avant tout scan.

## 6.3 Ce qu'il faut en retenir

| | Apparence | Realite |
|---|---|---|
| Section 6.1 | **vert** | le controle n'a rien verifie |
| Section 6.2 | **rouge** | le controle n'a jamais demarre |

> **La couleur d'un job ne dit rien de ce que le controle a reellement fait.**

Ce qui a sauve la chaine, c'est la facon dont la barriere est ecrite : elle
demande « ce controle a-t-il **confirme son succes** ? » et non « ce controle
a-t-il signale un probleme ? ». Un verdict vide compte donc comme un echec. Si
la logique avait ete inversee, trois controles absents seraient passes pour trois
controles satisfaits.

Un garde-fou a ete ajoute : `scripts/verifier-actions.sh` verifie que chaque
action referencee par le workflow existe reellement.

> **Un controle qui reussit silencieusement est pire qu'un controle absent**,
> parce qu'il donne une assurance injustifiee.

---

# 7. Les corrections et les resultats mesures

## Ce qui a change dans le code

| # | Correction | Fichier |
|---|---|---|
| 01 | Liste blanche d'origines CORS, l'etoile refusee | `main.py` |
| 02 | Cle d'API, comparaison a temps constant | `main.py` |
| 03 | `socket.gethostname()` retire de la reponse | `main.py` |
| 04 | Dependances epinglees, runtime et dev separes | `requirements*.txt` |
| 05 | `USER 1001:1001`, compte de service sans shell | `Dockerfile` |
| 06 | Build multi-etapes : outils de build non livres | `Dockerfile` |
| 07 | Image de base `python:3.12-slim` | `Dockerfile` |
| 08 | `.dockerignore`, `COPY` cible | `.dockerignore` |
| 09 | `HEALTHCHECK` en forme JSON | `Dockerfile` |
| 10 | Six en-tetes de securite par middleware | `main.py` |
| 11 | Source de verite unique pour les dependances | `uv.lock` supprime |
| 12 | `apt-get upgrade` au build | `Dockerfile` |

### Un detail d'implementation qui compte : l'ordre des middlewares

```python
app.add_middleware(CORSMiddleware, ...)      # enregistre en premier

@app.middleware("http")                      # enregistre APRES -> plus externe
async def ajouter_entetes_securite(request, call_next):
    reponse = await call_next(request)
    for nom, valeur in EN_TETES_SECURITE.items():
        reponse.headers[nom] = valeur
    return reponse
```

Dans Starlette, **le middleware enregistre en dernier est le plus externe**. Les
en-tetes de securite sont donc ajoutes apres CORS, ce qui garantit qu'ils
habillent aussi les reponses de pre-vol (`OPTIONS`). Enregistres avant, ils
auraient manque ces reponses.

## Les mesures, avant et apres

![Figure 3 — Mesures avant et apres durcissement](figures/fig-3-mesures.png)

Toutes ces valeurs proviennent de sorties d'outils brutes, archivees dans le
depot sous `docs/security/baseline/` et `docs/security/after/`.

| Mesure | Avant | Apres |
|---|---|---|
| Semgrep (3 paquets + 2 regles maison) | **3 findings bloquants** | **0** |
| Trivy config sur le Dockerfile | DS-0002 HIGH + DS-0026 LOW | **0** |
| Trivy image, CVE HIGH/CRITICAL | **9 HIGH** | **0** |
| Hadolint | DL3042 | **0** |
| Taille de l'image | **1,74 Go** | **243 Mo** |
| Tests unitaires | 14 | **21** |
| Couverture de `main.py` | >= 90 % | **100 %** |
| pylint | 10,00/10 | **10,00/10**, sans `disable` |

### L'image : trois etats, et une lecon

| Etat | Taille | CVE HIGH |
|---|---|---|
| v1 naive (`FROM python:3.12`) | 1,74 Go | base complete |
| v2 durcie (slim + multi-etapes) | 202 Mo | **9 HIGH** |
| v3 + correctifs distribution | 243 Mo | **0** |

Passer en `slim` fait tomber l'image de 88 % et donne l'impression que le sujet
est clos. Trivy a montre qu'il restait 9 CVE HIGH — dans OpenSSL, la glibc et
zstd — **toutes deja corrigees par Debian**. L'image de base avait simplement du
retard entre deux reconstructions amont.

> **Choisir une image de base minimale reduit la surface d'attaque ; cela ne la
> maintient pas a jour.** Deux problemes distincts, et le second est souvent
> oublie parce que le premier donne l'impression d'avoir traite le sujet.

L'arbitrage est assume : `apt-get upgrade` rend le build **moins
reproductible**, ce qui est l'inverse de ce qu'on exige pour les dependances
Python. Les correctifs de distribution sont retro-compatibles par construction et
portent sur des composants exposes au reseau ; pour une image exposee, la
fraicheur l'emporte. Et le **SBOM** publie a chaque build enregistre la liste
exacte de ce qui est livre : la tracabilite est conservee.

## Chaque correction est verrouillee par un test

Sept tests de non-regression ont ete ajoutes (14 -> 21 tests). Ils ne verifient
pas que le code fonctionne : ils verifient que **la faille ne revient pas**.

```python
def test_cors_refuse_le_joker():
    """Si quelqu'un remet allow_origins=["*"], ce test casse."""
```

C'est la difference entre corriger une faille et empecher son retour.

---

# 8. Rejouer la chaine

## En ligne

- **Relance manuelle** : Actions -> *CI/CD DevSecOps* -> **Run workflow**,
  choisir la branche. Possible grace a `workflow_dispatch`.
- **Automatique** : tout push ou pull request declenche la chaine.

## En local

Tous les outils tournent en conteneur : rien a installer hormis Docker.

```powershell
cd "C:\Users\chorf\OneDrive\Bureau\devops\projet\devsecops-fastapi"
```

**Semgrep**

```powershell
docker run --rm -v "${PWD}:/src" -w /src semgrep/semgrep `
  semgrep scan --config=p/python --config=p/security-audit `
               --config=p/secrets --config=.semgrep/rules --metrics=off .
```

**Trivy — depot**

```powershell
docker run --rm -v "${PWD}:/src" -v trivy-cache:/root/.cache/trivy `
  aquasec/trivy fs --scanners vuln,secret,misconfig `
                   --severity CRITICAL,HIGH --ignore-unfixed /src
```

**Trivy — image**

```powershell
docker build -t devsecops-fastapi:local .
docker run --rm -v trivy-cache:/root/.cache/trivy `
  -v //var/run/docker.sock:/var/run/docker.sock `
  aquasec/trivy image --severity CRITICAL,HIGH --ignore-unfixed `
                      devsecops-fastapi:local
```

> Lire la legende de Trivy : `-` signifie « pas analyse », `0` signifie
> « analyse, rien trouve ». La difference est tout l'objet de VULN-04.

**Hadolint**

```powershell
docker run --rm -i hadolint/hadolint hadolint --failure-threshold warning - < Dockerfile
```

**OWASP ZAP** — en trois temps : demarrer, attaquer, juger.

```powershell
docker run -d --name api-test -p 8000:8000 -e API_KEY=test devsecops-fastapi:local

docker run --rm --network host -v "${PWD}:/zap/wrk" `
  ghcr.io/zaproxy/zaproxy:stable zap-api-scan.py `
  -t http://localhost:8000/openapi.json -f openapi -J zap-report.json

python scripts/zap-verdict.py zap-report.json
docker rm -f api-test
```

**Tests, couverture, qualite**

```powershell
pip install -r requirements.txt -r requirements-dev.txt
pytest --cov=main --cov-report=term-missing
pylint *.py
```

**L'application**

```powershell
docker compose up --build        # puis http://localhost:8000/docs
```

La route de suppression exige desormais la cle :

```powershell
curl -X DELETE http://localhost:8000/remove/1 -H "X-API-Key: <la-cle>"
```

Sans cle : `401`. C'est la correction de VULN-02.

---

# 9. Conclusion

Le travail demande etait d'integrer trois outils de securite dans un pipeline
CI/CD. Ils le sont, avec cinq outils complementaires, et la chaine detecte puis
bloque effectivement : la branche `main` est rouge, la branche corrigee est
verte, et la demonstration est rejouable a volonte.

Mais le resultat le plus utile n'est pas la liste des outils installes. C'est ce
qu'on a appris en verifiant qu'ils fonctionnaient :

- **quatre controles sur huit sont passes au vert sur du code vulnerable**, dont
  un qui avait pourtant ecrit les alertes dans son propre rapport ;
- **deux controles affichaient du rouge sans avoir jamais demarre.**

Installer un outil de securite ne suffit donc pas. Il faut verifier qu'il
detecte reellement, en le confrontant a du code dont on sait qu'il est
vulnerable — c'est exactement le role de la branche `main` dans ce projet — et
construire la barriere de facon a ce qu'un controle muet ne puisse jamais passer
pour un controle satisfait.

## Ce qui reste a faire

- La **protection de branche** rendant la barriere obligatoire n'est pas encore
  activee : sans elle, un pipeline rouge laisse malgre tout fusionner. C'est la
  derniere piece qui transforme un rapport en garde-fou.
- Une branche de demonstration portant une regression deliberee (un secret en
  dur, un `eval()`) permettrait de prouver le blocage d'une fusion.
