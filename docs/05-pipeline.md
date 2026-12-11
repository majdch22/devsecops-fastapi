# 5. Architecture du pipeline et politique de blocage

## 5.1 Pourquoi un seul workflow

Le pipeline du TP3 n'a pas ete duplique dans un fichier `security.yml` separe :
les stages de securite ont ete **integres a la meme chaine**. Deux raisons.

**Une raison conceptuelle.** Un workflow "securite" a part, qui tourne en
parallele du vrai pipeline, redevient un audit : il observe sans rien
conditionner. Le propos du DevSecOps est que la securite soit une **etape de la
chaine de livraison**, au meme titre que les tests.

**Une raison technique.** Le mot-cle `needs:` ne traverse pas les fichiers de
workflow. Or le scan d'image a besoin de l'image produite par le build, et le
scan DAST a besoin de cette meme image demarree. Cette chaine de dependances
impose un workflow unique.

## 5.2 Les six stages

```
            push / pull_request
                    |
  ===== STAGE 1 : code_quality (7 jobs en parallele, ~1 min) ==============
   pylint       qualite du code            (TP3, conserve)
   semgrep      SAST                       -> SARIF -> onglet Security
   bandit       SAST specifique Python     -> SARIF
   gitleaks     secrets, historique complet
   trivy_fs     SCA + secrets + misconfig  -> SARIF
   pip_audit    SCA, base PyPA
   hadolint     lint Dockerfile            -> SARIF
                    |
  ===== STAGE 2 : test (needs: pylint) ===================================
   run_test     pytest + rapport JUnit
   coverage     couverture, seuil 90 %
                    |
  ===== STAGE 3 : build (needs: stage 2) =================================
   build        image Docker -> artefact partage aux stages suivants
                    |
          +---------+---------+
          |                   |
  === STAGE 4 : container ==  === STAGE 5 : dast ==========================
   trivy_image  CVE image      zap   OWASP ZAP API scan contre l'app lancee
   sbom         CycloneDX
          |                   |
          +---------+---------+
                    |
  ===== STAGE 6 : gate ===================================================
   security_gate   applique la politique -> rend le pipeline vert ou rouge
```

### Deux details d'implementation qui ont leur importance

**Les identifiants de job utilisent des underscores** (`trivy_fs` et non
`trivy-fs`). Dans une expression GitHub Actions, `needs.trivy-fs.outputs.status`
contient un tiret au milieu d'un chemin de contexte, ce que l'analyseur
d'expressions peut interpreter comme une soustraction. L'underscore supprime
toute ambiguite.

**Semgrep tourne via `pip`, pas via `container: semgrep/semgrep`.** Dans un job
`container:`, les actions JavaScript (`checkout`, `upload-sarif`) s'executent
avec le Node.js du runner monte dans l'image, ce qui suppose une image
compatible glibc. Passer par `pip install semgrep` sur `ubuntu-latest` supprime
cette dependance et, accessoirement, reproduit exactement la commande qu'on
lance en local.

## 5.3 Le choix de conception central : scanner d'abord, bloquer ensuite

Aucun job de scan ne fait echouer le pipeline directement. Chaque scanner :

1. tourne jusqu'au bout (`continue-on-error: true`) ;
2. publie son rapport (`if: always()`) en artefact et en SARIF ;
3. expose son verdict reel via `outputs.status` (`steps.<id>.outcome`, qui
   conserve le resultat **avant** `continue-on-error`).

C'est le job final `security_gate` qui lit ces verdicts et applique la
politique.

**Pourquoi ce detour.** Si Semgrep faisait echouer le pipeline immediatement,
tous les jobs suivants seraient annules : on n'aurait ni le scan de l'image, ni
le rapport ZAP. On perdrait exactement l'information qu'on cherche. Avec cette
structure, **un pipeline rouge fournit malgre tout la totalite des rapports** —
ce qui est la seule facon utile d'echouer.

C'est aussi ce qui a permis de produire la campagne de mesure de l'etat initial
(`docs/security/baseline/`) en une seule execution, alors que tous les scanners
etaient en echec.

## 5.4 Politique de blocage

| Controle | Branche de travail | PR vers `main` | Justification |
|---|---|---|---|
| Secrets (Gitleaks, Trivy secret) | **Echec** | **Echec** | Tolerance zero : un secret pousse est deja compromis, meme supprime au commit suivant |
| Semgrep severite `ERROR` | **Echec** | **Echec** | C'est notre propre code : corrigeable immediatement |
| Semgrep severite `WARNING` | Rapport | Rapport | A trier, ne doit pas bloquer le travail quotidien |
| Bandit `HIGH` | **Echec** | **Echec** | Idem SAST |
| Trivy / pip-audit `CRITICAL` | **Echec** | **Echec** | |
| Trivy / pip-audit `HIGH` | Rapport | **Echec** | Pression au moment de la fusion, pas pendant le developpement |
| Trivy `MEDIUM` / `LOW` | Rapport | Rapport | Volume trop important pour bloquer |
| CVE sans correctif (`--ignore-unfixed`) | Ignore | Ignore | On ne bloque pas sur ce qu'on ne peut pas corriger — on le suit via le SBOM |
| ZAP risque `High` | Rapport | **Echec** | |
| Hadolint | Avertissement | Avertissement | Bonnes pratiques : qualite, pas exploitabilite directe |
| Couverture < 90 % | **Echec** | **Echec** | Regle du TP3, conservee |

**Le raisonnement derriere ces seuils.** C'est la partie la plus souvent
negligee, et c'est pourtant celle qui determine si une chaine DevSecOps survit
au contact d'une vraie equipe :

- Un pipeline qui echoue sur la moindre CVE `LOW` **sera desactive** par
  l'equipe en une semaine, ou contourne a coups de `--no-verify`. On aura alors
  zero controle au lieu d'un controle imparfait.
- Un pipeline qui n'echoue jamais est du **theatre de securite** : il produit
  des rapports que personne ne lit.

Le compromis retenu : bloquer sur ce qui est **grave et corrigeable**, signaler
le reste, et durcir le seuil au moment de la fusion vers `main` — le moment ou
le cout de correction est encore faible mais ou la dette va devenir permanente.

## 5.5 L'etape sans laquelle tout le reste est consultatif

La **protection de branche** sur `main` : exiger que `security_gate` soit un
*required status check*. Sans elle, un pipeline rouge n'empeche rien du tout —
le bouton *Merge* reste cliquable.

C'est le passage du **rapport** a la **barriere**. Une chaine DevSecOps sans
protection de branche detecte les failles et les laisse passer.

## 5.6 Centralisation des resultats : SARIF

Chaque outil a son format de sortie natif. **SARIF** (*Static Analysis Results
Interchange Format*, norme OASIS) est le format pivot : Semgrep, Trivy, Bandit
et Hadolint savent tous l'emettre, et GitHub sait tous les ingerer.

Interet concret : au lieu de lire sept logs de jobs differents, toutes les
alertes arrivent dans l'**onglet Security** du depot, dedupliquees, annotees
directement sur les lignes de code concernees, et avec un suivi d'etat
(ouverte / corrigee / rejetee) d'une execution a l'autre. Le parametre
`category:` separe les resultats par outil pour qu'ils ne s'ecrasent pas.

> Note : l'ingestion SARIF dans l'onglet Security est gratuite sur les depots
> **publics**. Sur un depot prive elle requiert GitHub Advanced Security. C'est
> l'une des raisons pour lesquelles ce depot est public — les rapports restent
> par ailleurs disponibles en artefacts de build dans tous les cas.


## 5.7 Autres garde-fous du pipeline

**`concurrency` avec `cancel-in-progress`.** Une nouvelle execution sur la meme
branche annule la precedente. Scanner un commit deja remplace consomme des
minutes de CI pour un resultat qui n'interesse plus personne, et brouille la
lecture des resultats.

**L'image est construite une seule fois.** Le job `build` produit l'image et la
partage aux stages 4 et 5 via un artefact. Reconstruire l'image dans chaque job
serait non seulement plus lent, mais surtout **faux** : Trivy et ZAP
analyseraient alors deux binaires potentiellement differents, et leurs
resultats ne seraient plus comparables.

**L'attente active avant le scan DAST.** Le job `zap` interroge `/` en boucle
jusqu'a ce que l'application reponde, avant de lancer ZAP. Sans cette attente,
ZAP scannerait une application pas encore demarree et rendrait un rapport
vide — c'est-a-dire **faussement rassurant**. Un scan de securite qui echoue
silencieusement est pire qu'un scan absent : il donne une confiance injustifiee.
