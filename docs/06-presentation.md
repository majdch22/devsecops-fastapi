# Guide de presentation

Deroule en 6 etapes, environ 12 minutes. Chaque etape indique **ce qu'on dit**,
**ce qu'on montre**, et **ou c'est dans le depot**.

Depot : <https://github.com/majdch22/devsecops-fastapi>

---

## Avant de commencer : les 3 onglets a ouvrir

| Onglet | URL |
|---|---|
| 1. Executions du pipeline | <https://github.com/majdch22/devsecops-fastapi/actions> |
| 2. Onglet Security | <https://github.com/majdch22/devsecops-fastapi/security/code-scanning> |
| 3. Le code (branche `main`) | <https://github.com/majdch22/devsecops-fastapi> |

Et dans l'explorateur de fichiers, ouvrir le dossier `docs/`.

---

## Etape 1 — Le point de depart (1 min)

**Ce qu'on dit**

> Le projet de depart est l'API FastAPI du TP3 : quatre endpoints, des tests
> unitaires, un pipeline qui fait pylint + tests + couverture. Il n'y avait
> aucun controle de securite. Le travail a consiste a en ajouter, puis a
> corriger ce qu'ils ont trouve.

**Ce qu'on montre** — `docs/01-etat-initial.md`

**Pourquoi deux branches** (a dire maintenant, c'est la cle de toute la demo)

> `main` garde volontairement le code **vulnerable**, avec le pipeline de
> securite complet. C'est la photo « avant ».
> `fix/durcissement-securite` contient les corrections. C'est la photo
> « apres ».
> On peut donc rejouer la detection a tout moment : la preuve n'est pas une
> capture d'ecran, c'est une branche qui tourne.

---

## Etape 2 — Les outils et pourquoi ceux-la (2 min)

**Ce qu'on dit**

> Le sujet demande Semgrep, Trivy et OWASP ZAP. Ces trois outils ne se
> recouvrent pas : ils regardent trois choses differentes.

| Outil | Regarde | Moment |
|---|---|---|
| **Semgrep** | le code source (SAST) | sans executer |
| **Trivy** | dependances, image, configuration | sans executer |
| **OWASP ZAP** | l'application qui tourne (DAST) | en execution |

> On a ajoute cinq outils en bonus : Gitleaks (secrets dans l'historique),
> Hadolint (Dockerfile), Bandit (second avis SAST), pip-audit (base
> officielle PyPA) et Dependabot (mises a jour automatiques).

**Ce qu'on montre** — `docs/02-outils.md`, et `.semgrep/rules/fastapi-projet.yml`
pour les deux regles ecrites specialement pour ce projet.

---

## Etape 3 — La demonstration principale : avant / apres (4 min)

**C'est le coeur de la presentation.** On montre la meme page sur les deux
branches.

### 3a. La branche vulnerable

Aller dans **Actions** -> derniere execution sur **`main`** -> onglet
**Summary**.

La barriere de securite y affiche son tableau de verdicts :

```
[echec]   Semgrep (SAST)
[echec]   Trivy filesystem (SCA)
[echec]   Trivy image (conteneur)
[echec]   OWASP ZAP (DAST)
[warning] Hadolint (Dockerfile)      <- non bloquant, volontairement
```

**Ce qu'on dit**

> Quatre controles bloquants en echec : le pipeline refuse ce code. Hadolint
> est en avertissement parce qu'on l'a classe non bloquant : il signale des
> bonnes pratiques, pas des failles exploitables.

### 3b. La branche corrigee

Meme chose sur **`fix/durcissement-securite`** : tout est au vert.

### 3c. Les chiffres

**Ce qu'on montre** — `docs/04-corrections.md`

| Mesure | Avant | Apres |
|---|---|---|
| Semgrep | 3 findings bloquants | **0** |
| Trivy config (Dockerfile) | DS-0002 HIGH + DS-0026 | **0** |
| Trivy image (CVE HIGH) | 9 | **0** |
| Hadolint | DL3042 | **0** |
| Taille de l'image | 1.74 Go | **243 Mo** |
| Tests unitaires | 14 | **21** |
| Couverture de `main.py` | >= 90 % | **100 %** |
| Pylint | 10.00/10 | **10.00/10** |

> Ces chiffres ne sont pas recopies a la main : les sorties brutes des outils
> sont dans le depot, dans `docs/security/baseline/` et
> `docs/security/after/`.

---

## Etape 4 — Une faille en detail (2 min)

Prendre **une seule** faille et la raconter en entier. La plus parlante est
VULN-01.

**Ce qu'on montre** — `docs/03-findings.md`, section VULN-01

**Ce qu'on dit**

> Le code avait `allow_origins=["*"]` **avec** `allow_credentials=True`.
> Pris separement, chacun se defend. Ensemble, c'est une faille : on est alle
> lire le code de Starlette, et dans ce cas la bibliotheque renvoie l'origine
> de l'appelant au lieu de l'etoile, avec l'autorisation d'envoyer les
> cookies. La protection que le navigateur applique normalement a l'etoile
> est donc contournee. N'importe quel site peut appeler l'API avec la session
> de la victime.
>
> Semgrep l'a trouve avec la regle `wildcard-cors`. La correction est une
> liste blanche d'origines, configurable par variable d'environnement.

Puis montrer le test de non-regression correspondant dans `test_main.py` :

> Et surtout : chaque correction a un test. Si quelqu'un remet l'etoile, le
> test casse. La correction est verrouillee.

---

## Etape 5 — Le point fort du projet (2 min)

C'est ce qui distingue le travail d'une simple installation d'outils.

**Ce qu'on montre** — `docs/03-findings.md`, sections **3.2** et **3.3**

**Ce qu'on dit**

> En faisant tourner la chaine sur du code volontairement vulnerable, on a
> verifie que les outils trouvaient bien quelque chose. Deux surprises.
>
> **Premiere surprise : quatre controles sur huit sont passes au vert.**
> Le plus instructif est ZAP. ZAP avait bel et bien signale les en-tetes de
> securite manquants... puis il a retourne le code de sortie 0. Son script
> `zap-api-scan.py` ne considere comme bloquant que les regles en mode FAIL,
> et par defaut elles sont en mode WARN. Le job etait vert alors que le
> rapport contenait les alertes.
> On a donc ecrit `scripts/zap-verdict.py` : il lit le rapport JSON et
> applique notre propre seuil, a partir de « moyen ».
>
> **Deuxieme surprise : deux controles n'ont jamais tourne, en affichant du
> rouge.** Le pipeline referencait `trivy-action@0.36.0` : ce tag n'existe
> pas, c'est `v0.36.0`. Les jobs Trivy echouaient a l'etape « Set up job »,
> avant tout scan. Et comme un job qui ne demarre pas s'affiche en rouge,
> exactement comme un job qui trouve des failles, on croyait que Trivy
> fonctionnait.
>
> La conclusion des deux : **la couleur d'un job ne dit rien de ce que le
> controle a reellement fait.** Un vert peut vouloir dire « rien a signaler »
> ou « je n'ai rien verifie ». Un rouge peut vouloir dire « j'ai trouve » ou
> « je n'ai pas demarre ».
>
> Ce qui a sauve la chaine, c'est la facon dont la barriere est ecrite : elle
> demande « ce controle a-t-il confirme son succes ? », et non « ce controle
> a-t-il signale un probleme ? ». Un controle qui n'a pas pu s'executer ne
> compte donc jamais comme un controle reussi. C'est l'echec en mode ferme.

> **Si on ne retient qu'une phrase :** un controle qui reussit silencieusement
> est pire qu'un controle absent, parce qu'il donne une fausse assurance.

---

## Etape 6 — L'architecture du pipeline (1 min)

**Ce qu'on montre** — `.github/workflows/ci.yml`, l'en-tete contient le schema
d'execution en ASCII. Sinon `docs/05-pipeline.md`.

**Ce qu'on dit**

> 14 jobs en 6 etages. Le principe de conception : **on scanne d'abord, on
> bloque a la fin.** Aucun scanner ne fait echouer le build directement.
> Chacun va jusqu'au bout, publie son rapport, et expose son verdict. Un
> dernier job, la barriere, applique la politique.
>
> La raison est pratique : si un scanner de la premiere etape faisait echouer
> le pipeline, il annulerait les jobs suivants et on perdrait justement les
> rapports qu'on veut lire. L'image, elle, n'est construite qu'une fois et
> partagee entre les jobs par un artefact.

---

## Si on demande « montre-moi que ca tourne »

### En ligne (le plus simple)

Faire un petit commit sur une branche, ou **Actions -> Run workflow**, et
suivre l'execution en direct.

### En local

```powershell
# Les tests et la couverture
pip install -r requirements.txt -r requirements-dev.txt
pytest --cov=main --cov-report=term-missing

# L'application
docker compose up --build
# puis http://localhost:8000/docs

# La chaine de securite en local (necessite Docker)
# voir la section "Lancer chaque outil soi-meme"
```

`scripts/scan-local.ps1` rejoue Semgrep, Trivy et Hadolint en conteneurs et
ecrit les resultats dans `docs/security/local/`.

---

## Les questions probables, et la reponse courte

**« Pourquoi la branche `main` est-elle rouge ? »**
> C'est voulu. `main` est la photo « avant » : le code vulnerable avec le
> pipeline complet. C'est ce qui rend la demonstration rejouable. La branche
> corrigee est verte.

**« Pourquoi Hadolint n'est-il pas bloquant ? »**
> Il signale des bonnes pratiques de Dockerfile, pas des failles
> exploitables. Le classement bloquant / non bloquant est explicite dans
> `docs/05-pipeline.md`.

**« Avez-vous supprime des alertes pour faire passer le pipeline ? »**
> Non, et c'est un point important. Pour VULN-11 on avait le choix entre
> ajouter le fichier a un `.trivyignore` et traiter la cause. On a traite la
> cause : le fichier `uv.lock` ne servait a rien, trois declarations de
> dependances se contredisaient, on en a garde une seule. Aucune suppression
> d'alerte dans tout le projet.

**« Quelle est la difference entre Semgrep et Bandit ? »**
> Les deux font du SAST sur Python, mais leurs modeles de regles different.
> Bandit est passe au vert sur ce code : ses regles ne couvrent ni le CORS ni
> l'authentification manquante. C'est documente en section 3.2 — c'est
> justement pour cela qu'on ne se fie pas a un seul outil.

**« Et les CVE de l'image, pourquoi `apt-get upgrade` ? »**
> Passer a `python:3.12-slim` a fait tomber l'image de 1.74 Go a 202 Mo, et
> on pouvait croire le sujet clos. Trivy a montre 9 CVE HIGH restantes, dans
> OpenSSL et la glibc, toutes deja corrigees par Debian : l'image de base
> avait simplement du retard. Choisir une image minimale reduit la surface
> d'attaque, ca ne la maintient pas a jour. Voir VULN-12.

---

## Ce qui reste a faire (a dire honnetement si la question vient)

- La Pull Request et la protection de branche rendant la barriere obligatoire
  ne sont pas encore en place : sans cela, un pipeline rouge laisse quand
  meme fusionner.
- Les captures d'ecran du rapport restent a prendre ; les sorties brutes des
  outils sont deja dans le depot, donc les chiffres sont verifiables sans
  elles.
