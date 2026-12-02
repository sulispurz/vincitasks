# Rapport de TP – CI/CD M1

Nom(s) : Suliman Mouffok (sulispurz) et Tarmikan (Tarmi95)
Dépôt : https://github.com/sulispurz/vincitasks

## Jour 1 – Contrôle des changements et premier pipeline

### 1. Règles de protection choisies et justification

Ruleset `protection-main`, statut **Active**, appliqué à la branche par défaut (`main`).

| Règle activée | Risque couvert |
|---|---|
| Liste de contournement (bypass) vide | Personne, même l'administrateur du dépôt, ne peut passer outre les règles : elles s'appliquent à tout le monde. |
| Restrict deletions | Empêche la suppression de la branche `main`, et donc la perte de tout l'historique de référence. |
| Block force pushes | Empêche de réécrire ou d'effacer l'historique de `main` ; une erreur se corrige par un `git revert`, qui reste tracé. |
| Require a pull request before merging | Plus aucun push direct sur `main` : chaque modification passe par une PR, visible et discutée avant d'arriver en production. |
| 1 approbation obligatoire | Chaque modification est relue par une deuxième personne (principe des « quatre yeux ») : c'est le contrôle qui a manqué lors des deux incidents de production. |
| Dismiss stale pull request approvals when new commits are pushed | Une approbation ne vaut que pour le code relu : si de nouveaux commits arrivent après l'approbation, il faut relire à nouveau. |
| Require review from Code Owners | Les responsables désignés dans `.github/CODEOWNERS` valident les changements de leur périmètre, en particulier les workflows CI. |
| Require conversation resolution before merging | Une remarque de relecture ne peut pas être ignorée : la PR ne se fusionne qu'une fois toutes les discussions résolues. |
| Require status checks to pass : `Lint (ruff)`, `Tests (Python 3.11)`, `Tests (Python 3.12)` | Un code qui ne passe pas le lint ou les tests ne peut pas être fusionné, même s'il a été approuvé : le contrôle ne dépend plus de la vigilance humaine. |
| Require branches to be up to date before merging | La CI doit avoir tourné sur la branche à jour avec `main` : le code fusionné est exactement celui qui a été testé. |

Fichiers de contribution ajoutés par la PR #1 :
- `.github/CODEOWNERS` : désigne les relecteurs obligatoires par chemin (tout le dépôt et `/.github/workflows/` attribués à sulispurz) ;
- `.github/pull_request_template.md` : impose une description structurée de chaque PR (pourquoi, quoi, comment tester, impact sécurité).

Organisation qui en découle : la combinaison « Require review from Code Owners » et « `/.github/workflows/` @sulispurz » impose qu'une PR modifiant les workflows soit approuvée par sulispurz. Comme l'auteur d'une PR ne peut pas l'approuver lui-même, les PR de CI (#3 et #4) ont été ouvertes par Tarmi95 et approuvées par sulispurz.

![Ruleset protection-main actif](captures/j1-ruleset.png)

![Checks obligatoires](captures/j1-checks-obligatoires.png)

### 2. Preuve du refus de push direct

Commit de test poussé directement sur `main` : le push est refusé avec `GH013: Repository rule violations found for refs/heads/main` et `Changes must be made through a pull request`. Le commit local a ensuite été annulé avec `git reset --hard origin/main`.

![Push direct refusé](captures/j1-push-refuse.png)

### 3. Pull Request « priorite » (#2)

- Branche : `feat/priorite-taches`
- Commits au format Conventional Commits :
  - `feat: ajout du champ priorite` (colonne `priority` en base, valeur par défaut `normale`, validation des valeurs `basse`, `normale`, `haute`, ajout dans `_to_dict`)
  - `test: priorite par defaut et priorite invalide refusee` (`test_priority_default`, `test_priority_invalid` : code 400)
- Résultat en local : `ruff check .` → `All checks passed!` ; `pytest` → `8 passed`.
- À l'ouverture, la fusion était bloquée (« Review required », « Merging is blocked »).
- Revue : approbation de Tarmi95 puis fusion ; le commentaire de revue a été ajouté après la fusion. Pour les PR suivantes, l'ordre a été respecté : commentaire, puis approbation, puis fusion (PR #3 : commentaire de sulispurz sur la ligne `permissions` du workflow, puis approbation).

![PR bloquée en attente de revue](captures/j1-pr-bloquee.png)

![Revue de la PR #2](captures/j1-pr-revue.png)

### 4. Premier pipeline CI (PR #3)

Workflow `.github/workflows/ci.yml` déclenché à chaque PR vers `main` et à chaque push sur `main`, avec des permissions limitées à la lecture du code (`contents: read`).

| Mesure (premier pipeline) | Durée |
|---|---|
| Durée totale du job | 11 s |
| Étape `pip install -r requirements-dev.txt` | 5 s |

![Étapes du premier pipeline](captures/j1-ci-etapes.png)

### 5. Analyse de l'échec volontaire

`test_health` a été modifié pour attendre `"ko"`, puis poussé à 13:52:10. Le job a échoué après 7 s d'exécution ; en comptant le démarrage de la machine GitHub, l'échec était visible sur la PR en moins de 30 secondes. Les logs indiquent la cause : `1 failed, 7 passed`, puis `Error: Process completed with exit code 1` (c'est ce code de retour de pytest qui fait échouer l'étape et le pipeline). La modification a été annulée par `git revert HEAD`, qui crée un commit inverse et garde l'historique, et le pipeline est repassé au vert.

Pourquoi cette durée compte : plus l'erreur est signalée tôt, moins elle coûte. En moins d'une minute, l'auteur a encore le contexte en tête et corrige immédiatement, avant que d'autres ne construisent par-dessus ou qu'un relecteur n'approuve. Sans CI, la même erreur aurait été découverte en production, comme lors des deux incidents du mois dernier.

![CI rouge sur la PR](captures/j1-ci-rouge.png)

![Cause de l'échec dans les logs](captures/j1-ci-logs-echec.png)

![Retour au vert après le revert](captures/j1-ci-retour-vert.png)

### 6. Pipeline industrialisé (PR #4)

- Deux jobs : `Lint (ruff)`, puis `Tests` qui dépend du lint (`needs: lint`) : inutile de lancer les tests si le code ne respecte pas le style.
- Matrice Python 3.11 et 3.12 : les tests tournent en parallèle sur les deux versions supportées.
- Rapport JUnit archivé avec `actions/upload-artifact@v4` et `if: always()`, pour qu'il soit disponible même en cas d'échec ; un artefact par version de Python.
- Bloc `concurrency` (`group: ci-${{ github.ref }}`, `cancel-in-progress: true`) : un nouveau push sur une branche annule l'exécution précédente encore en cours, on ne teste que la dernière version.
- Badge CI ajouté en haut du README.

![Résumé : needs, matrice et artefacts](captures/j1-ci-summary.png)

![Trois checks sur la PR](captures/j1-ci-3-checks.png)

### 7. Durée du pipeline avant / après cache

Mesures sur le job `Tests (Python 3.12)` :

| Passage | `pip install` | Job complet |
|---|---|---|
| Sans cache (exécution #5) | 4 s | 10 s |
| Avec cache, premier passage (#6, tentative 1) | 3 s | 13 s |
| Avec cache, second passage (#6, tentative 2) | 3 s | 7 s |

Analyse : au premier passage, le cache est vide (`Cache not found`) ; les paquets sont téléchargés puis le cache est enregistré, ce qui rallonge le job (13 s). Au second passage, le cache est retrouvé grâce à sa clé calculée à partir de `requirements-dev.txt` (`Cache restored successfully`, environ 15 Mo), et le job tombe à 7 s. Le gain sur l'étape `pip install` elle-même est faible (4 s → 3 s) : le cache évite le téléchargement mais pas l'installation, et VinciTasks n'a que quelques dépendances. Sur un projet avec des centaines de paquets, le gain se compterait en minutes.

![Cache restauré](captures/j1-cache-restored.png)

### 8. Preuve du blocage d'une PR en échec

Avec les checks obligatoires actifs, un test a de nouveau été cassé volontairement sur la PR #4, et la PR a été approuvée. Résultat : « Changes approved », mais « Some checks were not successful » et bouton **Merge pull request** grisé. La fusion est impossible malgré l'approbation. On observe aussi le comportement « fail-fast » de la matrice : dès l'échec de `Tests (Python 3.11)`, GitHub a annulé `Tests (Python 3.12)`. Après `git revert`, les checks sont repassés au vert ; l'approbation, rendue caduque par le nouveau commit (règle « Dismiss stale approvals »), a été redonnée avant la fusion.

![Fusion bloquée par la CI](captures/j1-merge-bloque-ci.png)

### 9. Difficultés rencontrées

- Le binôme doit accepter l'invitation de collaborateur avant de pouvoir être désigné comme relecteur.
- Avec « Require review from Code Owners », l'auteur d'une PR ne peut pas valider seul les fichiers dont il est l'unique propriétaire : les PR de CI ont donc été ouvertes par le binôme.
- Un fichier modifié mais non commité suit Git d'une branche à l'autre : il faut ajouter les fichiers un par un (`git add <fichier>`) plutôt que `git commit -a`, pour ne pas mélanger les changements.
- Le premier commentaire de revue a été ajouté après la fusion de la PR #2 ; l'ordre commentaire, approbation, fusion a ensuite été respecté.

## Jour 2 – Build, versionnement et déploiement continu

> [!NOTE]
> **Objectif du jour.** Transformer le code de VinciTasks en une **image Docker versionnée**, la **publier** dans un registre, la **déployer automatiquement** en recette puis en production (avec une approbation humaine), publier une **release**, et savoir **revenir en arrière** en cas d'incident.

### 0. Vue d'ensemble

#### 0.1 La chaîne complète mise en place

```mermaid
flowchart LR
    A["Fusion dans main<br/>ou tag v*.*.*"] --> B["Job image<br/>build + push GHCR"]
    B --> C["Job deploy-recette<br/>automatique"]
    C --> D{"Approbation<br/>de Tarmi95"}
    D -->|approuvé| E["Job deploy-production"]
    E --> F{"Est-ce un tag ?"}
    F -->|oui| G["Job release<br/>GitHub Release"]
    F -->|non| H["release ignorée<br/>(skipped)"]
    I["Incident en production"] -.-> J["Workflow rollback<br/>lancé à la main"]
    J -.-> D
```

#### 0.2 Chronologie des Pull Requests du jour

| PR | Titre | Créée par | Approuvée par | Contenu |
|---|---|---|---|---|
| #7 | Conteneurisation et publication GHCR | Tarmi95 | sulispurz | `Dockerfile`, `.dockerignore`, `cd.yml` (job image) |
| #8 | Ajout de Tarmi95 comme code owner | Tarmi95 | sulispurz | `CODEOWNERS` |
| #9 | Déploiement continu recette et production | sulispurz | Tarmi95 | jobs de déploiement, scripts, `.gitattributes` |
| #10 | Release automatique et retour arrière | sulispurz | Tarmi95 | job `release`, `rollback.yml` |

| Tag | Résultat |
|---|---|
| `v1.0.0` | Image `1.0.0` publiée sur GHCR |
| `v1.1.0` | Image `1.1.0` publiée, déployée en recette puis en production, release GitHub créée |

#### 0.3 Où trouver chaque exigence du sujet

| Exigence du sujet | Où c'est fait | Preuve dans ce rapport |
|---|---|---|
| Dockerfile multi-stage, slim, non root, gunicorn, HEALTHCHECK | `Dockerfile` | §1 |
| `.dockerignore` | `.dockerignore` | §1.3 |
| Taille slim contre complète | test local | §2 |
| Publication GHCR, permissions minimales, cache | `cd.yml`, job `image` | §3 |
| Tags `sha-…` et SemVer, digest de la 1.0.0 | `metadata-action` | §3.3 et §3.4 |
| Environnements recette et production protégés | Settings > Environments | §4 |
| Déploiement par digest, test de fumée, résumé | `cd.yml`, scripts | §5 |
| Release automatique sur tag uniquement | `cd.yml`, job `release` | §6 |
| Retour arrière avec échec explicite | `rollback.yml` | §7.1 et §7.4 (testé avec `9.9.9`) |
| Temps de restauration mesuré | exercice d'incident | §7.3 |
| Trois pistes d'amélioration | — | §8 |
| Bonus : Compose et Kubernetes | `docker-compose.yml`, `k8s/` | §10 |

---

### 1. Conteneurisation de VinciTasks (PR #7)

#### 1.1 Le principe

```mermaid
flowchart LR
    A["Dockerfile<br/>(la recette)"] -->|docker build| B["Image<br/>(le paquet figé)"]
    B -->|docker run| C["Conteneur<br/>(l'appli qui tourne)"]
    B -->|docker push| D["Registre GHCR<br/>(le stockage partagé)"]
```

> [!TIP]
> **Ce que j'ai compris.** Le Dockerfile est la recette, l'image est le résultat figé de cette recette, et le conteneur est une instance de l'image en train de tourner. Une même image peut lancer autant de conteneurs qu'on veut, en recette comme en production : c'est le principe **« build once, deploy many »**.

#### 1.2 Le Dockerfile (extrait, le fichier complet est à la racine du dépôt)

```dockerfile
# Étape 1 : build (installe les dépendances)
FROM python:3.12-slim AS build
WORKDIR /src
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# Étape 2 : image finale
FROM python:3.12-slim
ARG APP_VERSION=0.0.0-dev
ENV APP_VERSION=${APP_VERSION} VINCITASKS_DB=/tmp/vincitasks.db ...
COPY --from=build /install /usr/local
WORKDIR /app
COPY app/ ./app/
COPY wsgi.py .
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin appuser
USER 10001
EXPOSE 8000
HEALTHCHECK ... CMD python -c "...urlopen('http://localhost:8000/health')..."
CMD ["gunicorn", "-b", "0.0.0.0:8000", "wsgi:app"]
```

| Exigence | Instruction | Pourquoi ce choix |
|---|---|---|
| **Multi-stage** | `FROM … AS build` puis `COPY --from=build` | L'étape `build` installe les dépendances ; l'image finale ne récupère que le résultat, sans cache pip ni fichiers temporaires. |
| **Image slim** | `python:3.12-slim` | Base minimale : plus légère, et moins de paquets donc moins de failles possibles. |
| **Ordre pour le cache** | `COPY requirements.txt` + `pip install` **avant** `COPY app/` | Docker réutilise une couche tant que ce qui la précède n'a pas changé. Si seul le code change, l'installation des dépendances n'est pas refaite. |
| **Utilisateur non root** | `useradd --uid 10001` puis `USER 10001` | Si l'application est compromise, l'attaquant n'a pas les droits root dans le conteneur. |
| **Version injectée** | `ARG APP_VERSION` recopié dans `ENV` | `ARG` n'existe que pendant le build ; `ENV` le rend lisible par l'application, qui l'affiche dans `/health`. |
| **Base de données** | `VINCITASKS_DB=/tmp/vincitasks.db` | L'utilisateur 10001 ne peut pas écrire dans `/app`, mais peut écrire dans `/tmp`. |
| **Serveur de production** | `gunicorn -b 0.0.0.0:8000 wsgi:app` | Le serveur intégré de Flask est réservé au développement. `0.0.0.0` rend l'appli joignable depuis l'extérieur du conteneur. |
| **Healthcheck** | `HEALTHCHECK` appelant `/health` en Python | Docker sait si l'appli répond vraiment. On utilise Python car l'image slim ne contient pas `curl`. |

#### 1.3 Le `.dockerignore`

| Exclu | Raison |
|---|---|
| `.git`, `.github` | Historique et pipelines : inutiles pour faire tourner l'appli. |
| `.venv`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.ruff_cache/` | Fichiers locaux, recréés si besoin. |
| `tests`, `captures`, `*.md`, `rapport-tests.xml` | Pas nécessaires en production. |
| `*.db` | Une base locale ne doit jamais partir dans l'image. |
| `.env` | **Sécurité** : un fichier de secrets ne doit jamais se retrouver dans une image publiée. |

#### 1.4 Test en local

| Commande | Rôle | Résultat obtenu |
|---|---|---|
| `docker build --build-arg APP_VERSION=0.0.1-local -t vincitasks:local .` | Construire l'image en lui passant une version | Image `vincitasks:local` créée |
| `docker run -d --name vt -p 8000:8000 vincitasks:local` | Lancer un conteneur en arrière-plan | Conteneur `vt` démarré |
| `curl http://localhost:8000/health` | Vérifier que l'appli répond avec la bonne version | `{"status":"ok","version":"0.0.1-local"}` |
| `docker exec vt id` | Vérifier l'utilisateur | `uid=10001(appuser)` : pas root |

![Test local de l'image](captures/j2-test-local.png)

---

### 2. Taille de l'image : slim contre complète

| Image de base | Taille sur le disque | Taille compressée (téléchargée) |
|---|---|---|
| `python:3.12` (complète) | 1,62 Go | 416 Mo |
| `python:3.12-slim` | **196 Mo** | **47,3 Mo** |
| **Gain** | **environ 8 fois plus petite** | **environ 9 fois plus petite** |

> [!TIP]
> **Ce que j'ai compris.** Une image plus petite se télécharge plus vite sur chaque serveur, donc les déploiements et les retours arrière sont plus rapides. Elle contient aussi beaucoup moins de paquets système, donc moins de vulnérabilités à surveiller.

![Comparaison des tailles](captures/j2-tailles-images.png)

---

### 3. Publication de l'image sur GHCR

#### 3.1 Ce que fait le job `image`

| Étape | Action utilisée | Rôle |
|---|---|---|
| Récupérer le code | `actions/checkout@v4` | Le runner démarre vide. |
| Installer Buildx | `docker/setup-buildx-action@v3` | Moteur de build avancé, nécessaire pour le cache. |
| Se connecter à GHCR | `docker/login-action@v3` | Avec le `GITHUB_TOKEN` temporaire : **aucun mot de passe stocké**. |
| Calculer les tags | `docker/metadata-action@v5` | `type=sha` donne `sha-<commit>`, `type=semver` donne `1.0.0` sur un tag Git. |
| Construire et publier | `docker/build-push-action@v6` | Build avec `APP_VERSION`, push sur GHCR, cache `type=gha`. |

#### 3.2 Déclencheurs et permissions

| Paramètre | Valeur | Justification |
|---|---|---|
| Déclencheurs | `push` sur `main` et tags `v*.*.*` | Une image à chaque fusion, et une image versionnée à chaque release. |
| Permissions globales | `permissions: {}` | Rien par défaut : **moindre privilège**. |
| Permissions du job `image` | `contents: read`, `packages: write` | Lire le code et écrire dans le registre, rien de plus. |

![Premier run CD sur main](captures/j2-cd-image.png)
![Run CD sur le tag v1.0.0](captures/j2-cd-tag-v1.png)

#### 3.3 Version 1.0.0 publiée

| Élément | Valeur |
|---|---|
| Image | `ghcr.io/sulispurz/vincitasks:1.0.0` |
| Digest | `sha256:1ecf6560451e8bb2b4378c46e10ec0eaae62399bd4eb8acd7ced45d286837759` |
| Visibilité | Public (hérité du dépôt) |

![Version 1.0.0 et son digest](captures/j2-package-1.0.0.png)

#### 3.4 Tag ou digest : la différence observée

| | Tag (`1.0.0`, `sha-39345da`, `latest`) | Digest (`sha256:…`) |
|---|---|---|
| Nature | Étiquette lisible | Empreinte calculée à partir du contenu |
| Peut changer ? | **Oui**, on peut la déplacer vers une autre image | **Non**, toujours la même image |
| Usage | Repère humain | **Référence fiable pour déployer** |

Nous l'avons constaté concrètement :

| Moment | Tag `sha-39345da` pointait vers |
|---|---|
| Après la fusion de la PR #7 (run CD #1) | `sha256:b8fc86…` |
| Après le tag `v1.0.0` (run CD #2, même commit reconstruit avec `APP_VERSION=1.0.0`) | `sha256:1ecf65…` |

> [!IMPORTANT]
> **Ce que j'ai compris.** Le même tag a désigné deux images différentes en quelques minutes. Si on déployait par tag, on ne serait jamais sûr de ce qui part en production. C'est pour ça que nos jobs de déploiement utilisent le **digest** : la production reçoit exactement l'image testée en recette.

![Trois tags sur la même image](captures/j2-package-tags.png)

---

### 4. Environnements recette et production

#### 4.1 Configuration

| Réglage | `recette` | `production` |
|---|---|---|
| Approbation obligatoire | Non : déploiement automatique | **Oui : Tarmi95** |
| Prevent self-review | — | **Oui** |
| Contournement par un admin | — | **Désactivé** |
| Branches et tags autorisés | `main` et `v*` | `main` et `v*` |

> [!TIP]
> **Ce que j'ai compris.**
> - La **recette** sert à vérifier automatiquement chaque version dans un environnement proche de la production, sans bloquer personne.
> - La **production** exige un humain : **Prevent self-review** empêche celui qui déclenche le déploiement (celui qui fusionne) de l'approuver lui-même, et le contournement admin est désactivé pour que même le propriétaire du dépôt ne puisse pas passer outre.
> - Restreindre à `main` et `v*` empêche de déployer depuis une branche de travail non relue.

![Environnement recette](captures/j2-env-recette.png)
![Environnement production](captures/j2-env-production.png)

#### 4.2 Mise à jour de CODEOWNERS (PR #8)

| | Avant | Après |
|---|---|---|
| `*` | `@sulispurz` | `@sulispurz @Tarmi95` |
| `/.github/workflows/` | `@sulispurz` | `@sulispurz @Tarmi95` |

Avec un seul propriétaire, sulispurz ne pouvait pas ouvrir de PR sur ses propres fichiers (on ne peut pas approuver sa propre PR). Désormais, chacun peut ouvrir une PR et l'autre la valide. La PR #9 l'a confirmé : la fusion attendait la revue du code owner Tarmi95.

![PR #9 en attente du code owner](captures/j2-pr9-attente-codeowner.png)

---

### 5. Déploiement continu (PR #9)

#### 5.1 Les jobs et leur enchaînement

| Job | Dépend de | Environnement | Permissions | Ce qu'il fait |
|---|---|---|---|---|
| `image` | — | — | `contents: read`, `packages: write` | Construit, publie, et **expose 2 sorties** : `version` et `image` (référence par digest) |
| `deploy-recette` | `image` | `recette` | `contents: read`, `packages: read` | Déploie par digest, puis test de fumée |
| `deploy-production` | `image`, `deploy-recette` | `production` | `contents: read`, `packages: read` | **Attend l'approbation**, déploie par digest, test de fumée, résumé |

`contents: read` s'ajoute au `packages: read` demandé : il faut pouvoir faire le `checkout` pour récupérer les scripts.

#### 5.2 Les scripts

| Fichier | Rôle |
|---|---|
| `scripts/deploy.sh` | Supprime l'ancien conteneur s'il existe, puis lance la nouvelle image (`docker run -d … <image@digest>`). |
| `scripts/smoke-test.sh` | Interroge `/health` jusqu'à 20 fois (toutes les 2 s). **Réussit seulement si la version renvoyée est celle attendue**, sinon le job échoue. |
| `.gitattributes` | `*.sh text eol=lf` : force les fins de ligne Linux. Sans lui, des scripts édités sous Windows (CRLF) planteraient sur le runner. |

> [!TIP]
> **Ce que j'ai compris.** Le **test de fumée** est une vérification rapide après déploiement : il ne teste pas tout, mais il prouve que l'appli démarre et que c'est **la bonne version** qui tourne. Si la recette échoue, la production n'est même pas proposée.

#### 5.3 Qui fait quoi

| Action | Personne | Raison |
|---|---|---|
| Fusionner la PR (déclenche le CD) | sulispurz | — |
| Approuver la production | Tarmi95 | *Prevent self-review* : celui qui a déclenché ne peut pas approuver |

#### 5.4 Preuves

Production en attente d'approbation, après réussite de l'image et de la recette :

![Production en attente d'approbation](captures/j2-attente-approbation.png)

Chaîne complète au vert après approbation (image 24 s, recette 13 s, production 13 s) :

![Chaîne complète au vert](captures/j2-cd-complet.png)

Résumé écrit par le job de production :

| Élément | Valeur |
|---|---|
| Image | `ghcr.io/sulispurz/vincitasks@sha256:357e56…` (par digest) |
| Version | `sha-e8e3a35` |
| Commit | `e8e3a35884c6…` |
| Auteur | sulispurz |

![Résumé du déploiement en production](captures/j2-resume-deploiement.png)

---

#### 5.5 Preuve du test de fumée

Après chaque déploiement, le script `scripts/smoke-test.sh` interroge l'endpoint `/health`
de l'application (jusqu'à 20 tentatives) et vérifie que la version renvoyée correspond
exactement à l'image déployée. En cas d'échec, le script sort en `exit 1` et le pipeline
s'arrête ; en cas de succès, il sort en `exit 0`.

![Test de fumée réussi](captures/j2-smoke-test-ok.png)

- Version attendue : `sha-1f7498b` (commit du merge)
- Réponse de l'application : `{"status":"ok","version":"sha-1f7498b"}`
- Résultat : ✅ test réussi (`exit 0`), la version déployée est bien la bonne.

### 6. Release v1.1.0 (PR #10)

#### 6.1 Le job `release`

| Paramètre | Valeur | Justification |
|---|---|---|
| Condition | `if: startsWith(github.ref, 'refs/tags/v')` | Une release seulement pour une version taguée, pas à chaque fusion. |
| Dépendance | `needs: deploy-production` | On ne publie une release qu'une fois la version **réellement en production**. |
| Permission | `contents: write` (ce job uniquement) | Nécessaire pour créer une release, et accordée nulle part ailleurs. |
| Commande | `gh release create "$GITHUB_REF_NAME" --generate-notes --verify-tag` | Notes générées automatiquement à partir des PR fusionnées. |

| Déclencheur | Comportement du job `release` | Preuve |
|---|---|---|
| Fusion de la PR #10 dans `main` | **Ignoré** (*skipped*) | ![Release ignorée sur main](captures/j2-release-skipped-main.png) |
| Tag `v1.1.0` | **Exécuté** après la production | ![Run CD de la v1.1.0](captures/j2-cd-v1.1.0-release.png) |

![Release v1.1.0](captures/j2-release-v1.1.0.png)

#### 6.2 Justification SemVer

| Type de changement | Partie incrémentée | Exemple |
|---|---|---|
| Correction de bug, sans changement de comportement attendu | PATCH | 1.0.0 → 1.0.1 |
| **Nouvelle fonctionnalité rétrocompatible** | **MINOR** | **1.0.0 → 1.1.0** |
| Changement qui casse l'API | MAJOR | 1.0.0 → 2.0.0 |

Le sujet associe la 1.1.0 au champ `priority` : il est **facultatif**, vaut `normale` par défaut, et les clients qui ne l'envoient pas continuent de fonctionner. C'est une fonctionnalité nouvelle et **rétrocompatible**, donc un incrément **MINOR**.

> [!NOTE]
> Dans notre dépôt, le champ `priority` avait été fusionné dès le jour 1, avant le tag `v1.0.0`. Entre 1.0.0 et 1.1.0, seuls le pipeline et les scripts ont changé. Le retour arrière reste vérifiable, car `/health` renvoie la version de l'image réellement déployée.

---

### 7. Exercice d'incident : retour arrière vers la 1.0.0

#### 7.1 Le workflow `rollback.yml`

| Étape | Ce qu'elle fait |
|---|---|
| Déclenchement | Manuel (`workflow_dispatch`) avec une entrée obligatoire `version` |
| Environnement | `production` : **la même approbation** que pour un déploiement normal |
| Contrôle du format | Refuse tout ce qui n'est pas `X.Y.Z` (protège aussi contre une saisie malveillante) |
| Récupération de l'image | `docker pull ghcr.io/sulispurz/vincitasks:<version>` ; **si l'image n'existe pas, échec explicite** avec le message « L'image … n'existe pas sur GHCR » |
| Déploiement et vérification | `deploy.sh`, puis `smoke-test.sh` avec la version demandée |
| Résumé | Image restaurée, version, auteur, heure de début et heure du test réussi |

![Lancement du retour arrière](captures/j2-rollback-lancement.png)

#### 7.2 Déroulé de l'exercice

| Heure (Paris) | Événement |
|---|---|
| 12:29 | Premier lancement (run #1) |
| 12:29 → 13:47 | Run #1 bloqué : l'approbateur n'était pas disponible |
| 13:47 | Run #1 annulé (attente de 1 h 17) |
| **13:51** | **Décision de restaurer la 1.0.0**, approbateur prévenu, lancement du run #2 |
| 13:53:16 | Image 1.0.0 tirée, début du déploiement |
| **13:53:19** | **Test de fumée réussi sur la 1.0.0** |

![Premier rollback annulé faute d'approbation](captures/j2-rollback1-annule.png)

#### 7.3 Temps de restauration

| Mesure | Durée |
|---|---|
| **De la décision au test de fumée réussi** | **environ 2 min 20 s** |
| Durée totale du run #2 (attente du runner et approbation comprises) | 1 min 23 s |
| Déploiement effectif (de l'image tirée au test réussi) | **3 s** |

> [!IMPORTANT]
> **Ce que j'ai compris.** La technique est rapide (3 s pour redéployer), ce qui ralentit la restauration, c'est **l'humain** : le temps de lancer le workflow et surtout d'obtenir l'approbation. Le run #1 l'a montré de façon extrême : sans approbateur disponible, la production ne peut pas être restaurée.

![Retour arrière réussi](captures/j2-rollback2-succes.png)
![Résumé du retour arrière](captures/j2-rollback-resume.png)

#### 7.4 Test du cas d'erreur : version inexistante

Le sujet exige que le retour arrière **échoue explicitement si l'image n'existe pas**. Nous l'avons vérifié en lançant le workflow avec la version `9.9.9`, qui n'a jamais été publiée.

| Étape | Résultat |
|---|---|
| Lancement de *Rollback production* avec `9.9.9` (run #3) | Le run attend l'approbation de la production, comme un vrai retour arrière |
| Approbation par Tarmi95 (« Test d'échec : version inexistante ») | Le job démarre |
| Contrôle du format `X.Y.Z` | Réussi : `9.9.9` est bien formé |
| `docker pull ghcr.io/sulispurz/vincitasks:9.9.9` | Échec : `not found` |
| Message affiché | `Error: L'image ghcr.io/sulispurz/vincitasks:9.9.9 n'existe pas sur GHCR` |
| Résultat du run | **Failure** : rien n'est déployé, la production en place n'est pas touchée |

> [!TIP]
> **Ce que j'ai compris.** Le workflow vérifie que l'image existe **avant** de supprimer le conteneur en place. Une erreur de saisie pendant un incident ne peut donc pas aggraver la situation en arrêtant la production pour rien, et le message dit clairement pourquoi le retour arrière a échoué.

![Run de rollback en échec](captures/j2-rollback-echec.png)
![Message d'erreur explicite](captures/j2-rollback-echec-message.png)

---

### 8. Pistes d'amélioration

| # | Problème constaté | Amélioration proposée | Bénéfice |
|---|---|---|---|
| 1 | Un seul approbateur : le run #1 a attendu 1 h 17 | Déclarer plusieurs approbateurs ou une équipe d'astreinte sur `production` | La restauration ne dépend plus d'une seule personne |
| 2 | Le rollback utilise le tag `1.0.0`, qui est déplaçable | Enregistrer le digest de chaque version dans les notes de release et restaurer **par digest** | Garantie de remettre exactement l'image validée à l'époque |
| 3 | Retour arrière manuel, test de fumée limité à `/health` | Rollback **automatique** si le test de fumée échoue en production ; test de fumée qui crée puis relit une tâche | Restauration plus rapide et détection de pannes plus fines |

---

### 9. Difficultés rencontrées et solutions

| Difficulté | Solution |
|---|---|
| Un seul code owner : l'auteur d'une PR ne pouvait pas faire valider ses propres fichiers | Rôles inversés pour la PR #7, puis ajout de Tarmi95 comme code owner (PR #8, proposée par lui car elle modifiait `CODEOWNERS`) |
| PR #9 en retard sur `main` après la fusion de la PR #8 | « Update branch » **avant** l'approbation, sinon elle aurait été annulée (*Dismiss stale approvals*) |
| *Prevent self-review* : celui qui fusionne ne peut pas approuver la production | La fusion est faite par sulispurz, l'approbation par Tarmi95 |
| Deux runs CD presque identiques dans l'onglet Actions | Distinguer le run de la fusion (`main`, release ignorée) de celui du tag (`v1.1.0`, release exécutée) |
| Premier rollback bloqué faute d'approbateur | Run annulé, mesure refaite avec l'approbateur prévenu, et piste d'amélioration n°1 |

### 10. Bonus

| Bonus proposé | Réalisé ? | Raison |
|---|---|---|
| `docker-compose.yml` pour lancer en local | ✅ Oui | Testé : appli démarrée et `healthy` |
| Manifeste Kubernetes (Deployment + Service) | ✅ Oui | Validé avec **kubeconform** contre les schémas Kubernetes officiels (2 ressources valides, 0 erreur) |
| release-please | ❌ Non, choix argumenté | Voir §10.3 |

#### 10.1 `docker-compose.yml` : lancer VinciTasks en une commande

| Paramètre | Valeur | Rôle |
|---|---|---|
| `build` | contexte `.`, `APP_VERSION=0.0.0-compose` | Reconstruit l'image depuis notre Dockerfile |
| `ports` | `127.0.0.1:8000:8000` | Appli accessible **uniquement depuis le poste**, pas depuis le réseau |
| `restart` | `unless-stopped` | Redémarre l'appli si elle plante |
| Healthcheck | hérité de l'image | Compose affiche l'état `healthy` |

| Commande | Résultat |
|---|---|
| `docker compose up -d --build` | Image construite, réseau créé, conteneur démarré |
| `curl http://localhost:8000/health` | `{"status":"ok","version":"0.0.0-compose"}` |
| `docker compose ps` (après le premier contrôle) | `Up … (healthy)` |
| `docker compose down` | Conteneur et réseau supprimés |

![Démarrage avec Compose](captures/j2-bonus-compose-up.png)
![Conteneur healthy](captures/j2-bonus-compose-healthy.png)

> [!TIP]
> **Ce que j'ai compris.** Compose remplace une suite de commandes `docker build` et `docker run` avec leurs options par un fichier versionné. Tout le monde lance l'appli de la même façon, avec une seule commande.

#### 10.2 Manifeste Kubernetes (`k8s/deployment.yaml`, `k8s/service.yaml`)

| Élément | Valeur | Pourquoi |
|---|---|---|
| `replicas` | 3 | Si un pod tombe, les autres continuent de répondre |
| `strategy` | `RollingUpdate`, `maxSurge: 1`, `maxUnavailable: 0` | Mise à jour pod par pod : un nouveau pod démarre **avant** qu'un ancien s'arrête, donc aucune coupure |
| `readinessProbe` | `GET /health` sur le port 8000, toutes les 5 s | Un pod ne reçoit du trafic **que lorsqu'il répond** |
| `livenessProbe` | `GET /health`, toutes les 10 s | Un pod bloqué est redémarré automatiquement |
| `securityContext` | `runAsNonRoot`, `runAsUser: 10001`, `readOnlyRootFilesystem`, `allowPrivilegeEscalation: false` | Même logique de sécurité que le Dockerfile |
| Volume `/tmp` | `emptyDir` | Seul endroit inscriptible, pour la base SQLite |
| `resources` | requests 50m / 64Mi, limits 250m / 256Mi | Un pod ne peut pas accaparer le nœud |
| Image | `ghcr.io/sulispurz/vincitasks:1.1.0` | Version publiée par notre pipeline |
| Service | `ClusterIP`, port 80 vers 8000 | Adresse stable qui répartit le trafic entre les 3 pods |

```mermaid
flowchart LR
    S["Service vincitasks<br/>port 80"] --> P1["Pod 1<br/>:8000"]
    S --> P2["Pod 2<br/>:8000"]
    S --> P3["Pod 3<br/>:8000"]
    R["readinessProbe /health"] -.->|autorise le trafic| P1
```

Validation : `kubeconform -summary k8s/` donne `2 resources found in 2 files - Valid: 2, Invalid: 0, Errors: 0`.

> [!IMPORTANT]
> **Limite connue.** Avec SQLite dans `/tmp`, chaque pod a **sa propre base**, perdue au redémarrage. En production réelle, il faudrait une base partagée (PostgreSQL par exemple). Pour un vrai déploiement, on référencerait aussi l'image **par digest** plutôt que par tag.

#### 10.3 release-please : pourquoi nous ne l'avons pas mis en place

release-please calcule la version à partir des Conventional Commits et crée lui-même le tag et la release. Mais un tag créé avec le `GITHUB_TOKEN` **ne déclenche aucun autre workflow** : notre `cd.yml`, déclenché par les tags `v*.*.*`, ne se lancerait plus et les versions ne seraient plus déployées. Il faudrait un jeton personnel ou une GitHub App stockés en secret, ce qui ajoute un secret à gérer. Nous avons préféré garder une chaîne qui fonctionne, et notons ce point comme amélioration possible.

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

### Partie A – Chasse aux secrets et durcissement

> [!NOTE]
> **Contexte.** Le RSSI a publié la PSSI applicable aux développements et prépare un audit. Il soupçonne que le code de VinciTasks contient des secrets et des vulnérabilités. **Objectif de la partie A :** trouver les secrets, les retirer proprement, empêcher qu'ils reviennent (en CI et sur le poste du développeur), et durcir les workflows.

#### A.0 Vue d'ensemble

```mermaid
flowchart LR
    A["Poste du développeur<br/>hook pre-commit gitleaks"] -->|commit refusé si secret| B["git push"]
    B --> C["GitHub Push protection<br/>push refusé si secret connu"]
    C --> D["Pull Request"]
    D --> E["Checks obligatoires<br/>Lint, Tests 3.11 / 3.12,<br/>Secrets (gitleaks)"]
    E --> F["Fusion dans main"]
    G["Scan complet de l'historique<br/>à la demande + chaque lundi"] -.-> F
    H["Dependabot<br/>pip, actions, docker"] -.->|PR de mise à jour| D
```

Les secrets sont arrêtés à **trois niveaux** : sur le poste (pre-commit), au moment du push (Push protection de GitHub) et dans la PR (check gitleaks obligatoire).

| PR | Contenu | Étape |
|---|---|---|
| #15 | Secrets lus depuis l'environnement, `SECRET_KEY` injectée en production | 3 |
| #16 | Workflow `security.yml`, job « Secrets (gitleaks) » | 4 |
| #17 | `.gitleaksignore` (empreintes des secrets révoqués) | 4 |
| #18 | Hook pre-commit gitleaks | 4 |
| #19 | Durcissement des 4 workflows | 5 |
| #20 | Configuration Dependabot | 6 |

**Outils installés (prérequis)** : gitleaks 8.21.2, bandit, pip-audit et pre-commit (dans le `.venv`).

---

#### A.1 Inventaire des secrets (étape 1)

Commandes lancées à la racine du dépôt : `gitleaks git -v` (tout l'historique) et `bandit -r app wsgi.py`.

| Outil | Résultat |
|---|---|
| gitleaks | **26 commits scannés, 2 fuites** |
| bandit | 5 alertes, dont **2 B105** (mot de passe en dur) |

![gitleaks : clé AWS](captures/j3-gitleaks-aws.png)
![gitleaks : clé générique](captures/j3-gitleaks-generic.png)
![gitleaks : résumé](captures/j3-gitleaks-resume.png)
![bandit](captures/j3-bandit.png)

| Fichier et ligne | Détecté par | Règle | Vrai secret ou faux positif ? | Justification |
|---|---|---|---|---|
| `app/config.py:8` `SECRET_KEY` | bandit seul | B105 | **Vrai secret** | Clé Flask qui signe les sessions : la connaître permet de forger une session valide. gitleaks ne la voit pas car elle ressemble à du texte normal (faible entropie). |
| `app/config.py:9` `STORAGE_ACCESS_KEY_ID` (`AKIA…0001`) | gitleaks seul | `aws-access-token` | **Vrai secret** | Format d'identifiant de clé AWS. Il forme une paire avec la ligne 10. bandit ne le voit pas car le nom de la variable ne contient ni « secret » ni « password ». |
| `app/config.py:10` `STORAGE_SECRET_ACCESS_KEY` (`u7Kp…9Pq`) | gitleaks et bandit | `generic-api-key`, B105 | **Vrai secret** | Clé secrète du stockage (entropie 5,13). Avec la ligne 9, elle donne un accès complet. |
| `wsgi.py:6` | bandit | B104 | **Pas un secret** | Écoute sur `0.0.0.0` : sujet de configuration réseau, nécessaire dans un conteneur. |

Les valeurs sont fictives (TP), mais leur **forme** est celle de vrais secrets : conformément à la règle **R1**, elles sont traitées comme réelles. Les secrets sont entrés dans l'historique au **premier commit** (`8191db4`, 30/11).

**Les deux outils ne trouvent pas la même chose :**

| | gitleaks | bandit |
|---|---|---|
| Ce qu'il regarde | La **forme** du secret : motifs connus (`AKIA…`), entropie | Le **nom** de la variable (`secret`, `password`, `token`…) |
| Où il cherche | **Tout l'historique** Git | Le **code actuel** seulement |
| Ce qu'il rate ici | `SECRET_KEY` (texte peu aléatoire) | La clé `AKIA…` (nom de variable neutre) |

> [!TIP]
> **Ce que j'ai compris.** Aucun outil ne voit les 3 secrets à lui seul. Ils sont complémentaires : c'est de la **défense en profondeur**.

---

#### A.2 Procédure de remédiation (étape 2)

Procédure qu'appliquerait l'équipe si ces secrets étaient réels :

| Ordre | Action | Pourquoi dans cet ordre |
|---|---|---|
| **1. Révoquer** | Désactiver immédiatement la clé de stockage et changer la `SECRET_KEY`. | Un secret poussé est **compromis** : le retirer du code ne le rend pas inutilisable. La PSSI (R1) impose la révocation **sous 24 h**. Sur un dépôt public, on révoque tout de suite, même au prix d'une courte coupure. |
| **2. Prévenir** (en parallèle) | Le **RSSI**, le responsable de l'application et l'équipe. Tracer l'incident (heures de détection et de révocation). | Le RSSI décide de la suite et l'incident doit être documenté. |
| **3. Remplacer** | Générer de nouveaux secrets et les stocker dans un **gestionnaire de secrets** (ici les secrets d'environnement GitHub), jamais dans le code (R7). | Le service doit continuer de fonctionner avec des secrets sains. |
| **4. Vérifier** | Consulter les **journaux** du fournisseur de stockage depuis le 30/11 (adresses IP inconnues, volumes inhabituels) et les sessions actives. Les sessions signées avec l'ancienne clé deviennent invalides. | Savoir si le secret a été **utilisé** avant la révocation. |
| **5. Corriger et prévenir** | Lire les secrets depuis l'environnement, ajouter gitleaks en CI et en pre-commit. | Pour que cela ne se reproduise pas. |

**Faut-il réécrire l'historique Git ?**

| | |
|---|---|
| **Avantages** | Le secret disparaît de l'historique : les futurs clones ne le contiennent plus. |
| **Risques** | Nécessite un **force push** sur `main` (interdit par notre ruleset). Tous les hash de commits changent : copies locales du binôme et PR ouvertes cassées, tout le monde doit recloner. |
| **Ce que cela ne résout pas** | Le secret a **déjà été exposé** (dépôt public) : il peut être dans des forks, des clones, des caches ou chez des robots qui scannent GitHub. **Seule la révocation protège.** |

**Notre choix :** ne pas réécrire l'historique. Les secrets sont révoqués et leurs empreintes sont déclarées dans `.gitleaksignore` (A.4). Sur un dépôt privé, on pourrait réécrire l'historique (`git filter-repo`) **en plus** de la révocation, jamais à la place.

La preuve que le code corrigé ne suffit pas : l'ancien fichier reste lisible par tous dans l'historique du dépôt public.

![Secret toujours visible dans l'historique](captures/j3-secret-visible-historique.png)

---

#### A.3 Externaliser les secrets (étape 3, PR #15)

| Fichier | Modification |
|---|---|
| `app/config.py` | Les 3 valeurs en dur deviennent `os.environ.get("NOM", "")` |
| `scripts/deploy.sh` | `docker run … -e SECRET_KEY …` : la variable est transmise au conteneur sans que sa valeur apparaisse dans la commande |
| `cd.yml` (job `deploy-production`) et `rollback.yml` | `SECRET_KEY: ${{ secrets.SECRET_KEY }}` dans `env:` |
| GitHub, environnement `production` | Secret d'environnement `SECRET_KEY` (valeur aléatoire de 64 caractères hexadécimaux) |

Le secret n'est accessible qu'aux jobs liés à l'environnement `production`, donc **après approbation** : la recette ne le reçoit pas (moindre privilège, R7).

| | Avant | Après |
|---|---|---|
| `config.py` | ![Avant](captures/j3-avant-config.png) | ![Après](captures/j3-apres-config.png) |

| Contrôle | Avant | Après |
|---|---|---|
| `gitleaks dir .` (fichiers actuels) | 2 fuites | **no leaks found** ✅ |
| bandit B105 | 2 alertes | **0** ✅ |
| `gitleaks git` (historique) | 2 fuites | **toujours 2** ⚠️ |
| `pytest` | 8 passed | **8 passed** ✅ |

![gitleaks dir avant](captures/j3-avant-gitleaks-dir.png)
![gitleaks dir après](captures/j3-apres-gitleaks-dir.png)
![bandit après](captures/j3-apres-bandit.png)
![gitleaks historique après](captures/j3-apres-gitleaks-historique.png)
![Tests après](captures/j3-apres-pytest.png)

> [!IMPORTANT]
> **Ce que j'ai compris.** Le code est propre, mais les secrets restent dans le commit `8191db4`. Corriger le code empêche seulement d'en ajouter de nouveaux : c'est la **révocation** qui neutralise les anciens.

![Secret d'environnement production](captures/j3-secret-production.png)
![PR #15 approuvée](captures/j3-pr15-approuvee.png)
![CD après la PR #15](captures/j3-cd-pr15.png)

Dans le log du déploiement en production, GitHub affiche `SECRET_KEY: ***` : le secret est bien transmis, **masqué**.

![Secret masqué dans les logs](captures/j3-secret-masque.png)

---

#### A.4 gitleaks en CI, en pre-commit, et protection GitHub (étape 4)

##### Le workflow `security.yml` (PR #16)

| Paramètre | Valeur | Pourquoi |
|---|---|---|
| Déclencheurs | `push` et `pull_request` sur `main`, `workflow_dispatch`, `schedule` (lundi 6 h UTC) | Sur une PR ou un push, gitleaks-action ne scanne que les **nouveaux commits**. Le lancement manuel et le planifié scannent **tout l'historique**. |
| `fetch-depth: 0` | Historique complet | Sinon gitleaks ne verrait que le dernier commit |
| Permissions | `{}` puis `contents: read`, `pull-requests: read` | Moindre privilège |

##### Le job échoue-t-il alors que les secrets sont retirés ?

| Run | Déclencheur | Commits scannés | Résultat |
|---|---|---|---|
| #1 | PR #16 | Le nouveau commit | ✅ vert |
| #2 | Fusion dans `main` | Les commits du push | ✅ vert |
| **#3** | **Lancement manuel** | **Tout l'historique** | ❌ **rouge : 2 fuites** |

**Oui, il échoue.** Les secrets ont été retirés du **code actuel**, mais ils sont toujours dans l'**historique** (commit `8191db4`, lignes 9 et 10 de l'ancien `config.py`). Un scan complet les retrouve.

![Runs #1 et #2 verts](captures/j3-securite-runs-verts.png)
![Run #3 en échec](captures/j3-securite-echec.png)
![Détail des fuites](captures/j3-securite-echec-detail.png)

##### Le fichier `.gitleaksignore` (PR #17)

```
# Secrets de l'ancien app/config.py (commit 8191db4), retirés du code par la PR #15.
# Révoqués le 2026-12-02 (procédure de remédiation, RAPPORT.md jour 3).
# PSSI R8 : dérogation validée par le RSSI, à réexaminer avant le 2027-01-01 (30 jours maximum).
8191db4f9776c3120370c422ec785955bb490ead:app/config.py:aws-access-token:9
8191db4f9776c3120370c422ec785955bb490ead:app/config.py:generic-api-key:10
```

Chaque ligne est l'**empreinte** (*Fingerprint*) d'un secret précis : seuls ces deux secrets révoqués sont ignorés, **tout nouveau secret reste détecté**. Le commentaire donne la date de révocation.

| Contrôle | Résultat |
|---|---|
| `gitleaks git` en local | 28 commits scannés, **no leaks found** |
| Run manuel de *Sécurité* sur `main` (#6) | ✅ **vert** |

![gitleaks local avec .gitleaksignore](captures/j3-gitleaksignore-local.png)
![Sécurité vert](captures/j3-securite-vert.png)

Le check **Secrets (gitleaks)** a été ajouté aux **checks obligatoires** du ruleset : une PR contenant un secret ne peut plus être fusionnée (R4 : anomalies bloquantes).

![PR avec 4 checks](captures/j3-pr-gitleaksignore-4-checks.png)
![4 checks obligatoires](captures/j3-checks-obligatoires-4.png)

##### Le hook pre-commit (PR #18)

```yaml
repos:
  - repo: https://github.com/gitleaks/gitleaks
    rev: v8.21.2
    hooks:
      - id: gitleaks-system
```

Le hook `gitleaks-system` (dépôt officiel gitleaks) utilise le gitleaks installé sur le poste. Le hook `gitleaks` recompile l'outil depuis ses sources au premier lancement, ce qui est plus long et dépend du réseau.

| Test | Résultat |
|---|---|
| `pre-commit install` | Hook installé dans `.git/hooks/pre-commit` |
| Commit de `.pre-commit-config.yaml` | *Detect hardcoded secrets… **Passed*** |
| Commit d'un faux jeton `ghp_` suivi de 36 caractères | **leaks found: 1**, règle `github-pat` : **commit refusé** |
| `git log --oneline -1` | Le dernier commit reste `9e747b6` : le faux jeton n'a jamais été enregistré |

![pre-commit installé](captures/j3-precommit-install.png)
![Commit propre accepté](captures/j3-precommit-passed.png)
![Faux jeton refusé](captures/j3-precommit-refuse.png)
![Aucun commit créé](captures/j3-precommit-log.png)
![PR #18](captures/j3-pr18-precommit.png)

##### Secret Protection et Push protection

Les deux sont **activées** sur le dépôt (Settings > Advanced Security). Push protection refuse côté GitHub un `git push` contenant un secret reconnu : c'est une barrière supplémentaire si le pre-commit n'est pas installé sur un poste.

![Secret Protection et Push protection](captures/j3-secret-protection.png)

---

#### A.5 Durcissement des workflows (étape 5, PR #19)

| Exigence | Avant | Après |
|---|---|---|
| `permissions: {}` au niveau du workflow, droits job par job | `cd`, `rollback`, `security` : déjà conformes. `ci.yml` : `contents: read` au niveau global | **Les 4 workflows** : `{}` en haut, droits job par job (`ci.yml` corrigé) |
| `persist-credentials: false` sur `actions/checkout` | Absent | Sur les **8** `checkout` : aucun job ne pousse de code (la release passe par l'API) |
| Épinglage par SHA complet | `actions/checkout@v4`, `actions/setup-python@v5` | `actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4.4.0` et `actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065 # v5.6.0` |
| Aucun `${{ github.event… }}` dans un `run:` | Déjà conforme | Vérifié bloc par bloc : toutes les valeurs passent par `env:` |

| Mesure | Risque couvert |
|---|---|
| `permissions: {}` | Une action compromise n'a que les droits strictement nécessaires (R7) |
| `persist-credentials: false` | Par défaut, `checkout` laisse le jeton dans `.git/config` pendant tout le job : une étape suivante pourrait le lire |
| SHA complet | Un tag (`v4`) peut être déplacé vers un autre code, y compris malveillant. Un SHA désigne un code figé, comme le digest d'une image Docker |
| Pas de `${{ github.event… }}` dans `run:` | Ces valeurs (titre de PR, nom de branche) sont contrôlées par l'utilisateur : insérées dans une commande shell, elles permettent une **injection de commande** |

Les 4 checks de la PR #19 sont passés avec les workflows durcis.

![PR #19 fusionnée](captures/j3-pr19-durcissement.png)

---

#### A.6 Dependabot (étape 6, PR #20)

```yaml
version: 2
updates:
  - package-ecosystem: "pip"
    directory: "/"
    schedule:
      interval: "weekly"
  - package-ecosystem: "github-actions"
    directory: "/"
    schedule:
      interval: "weekly"
  - package-ecosystem: "docker"
    directory: "/"
    schedule:
      interval: "weekly"
```

| Écosystème | Fichier surveillé | PR ouvertes | Exemples |
|---|---|---|---|
| pip | `requirements-dev.txt` (et `requirements.txt`) | 5 (#27 à #31) | flask 3.0.3 → 3.1.3, gunicorn 22.0.0 → 27.0.1, requests, pytest, ruff |
| github-actions | les workflows | 5 (#21, #23 à #26) | checkout 4.4.0 → 7.0.1, setup-python 5.6.0 → 7.1.0, gitleaks-action 2 → 3, upload-artifact, docker/login-action |
| docker | `Dockerfile` | 1 (#22) | `python` 3.12-slim → 3.15-slim |

![Écosystèmes surveillés](captures/j3-dependabot-ecosystemes.png)
![PR Dependabot](captures/j3-dependabot-prs.png)
![PR Dependabot (suite)](captures/j3-dependabot-prs-suite.png)

> [!NOTE]
> **Les triangles rouges ne sont pas des erreurs de configuration.** Dans *Insights > Dependency graph > Dependabot*, les lignes pip et GitHub Actions affichent « *Dependabot cannot open any more pull requests* ». Dependabot a atteint sa **limite par défaut de 5 PR ouvertes par écosystème** (`open-pull-requests-limit`) : il a bien détecté les mises à jour et ouvert ses 5 PR (« *Affected #27 and 4 more* », « *Affected #21 and 4 more* »). Les suivantes seront proposées quand les PR existantes seront fusionnées ou fermées. Cette limite évite de submerger l'équipe. **Tout fonctionne.**

![Limite atteinte pour pip](captures/j3-dependabot-limite-pip.png)
![Limite atteinte pour GitHub Actions](captures/j3-dependabot-limite-actions.png)

Les PR Dependabot passent par les mêmes contrôles que les autres (revue obligatoire, 4 checks). La PR #28 (flask 3.1.3) a un check en échec : la CI joue son rôle en testant chaque mise à jour **avant** fusion. Conformément à l'énoncé, **aucune PR Dependabot n'a été fusionnée**.

![PR #20 fusionnée](captures/j3-pr20-dependabot.png)

---

#### A.7 Couverture de la PSSI après la partie A

| Règle | Ce qui la couvre maintenant |
|---|---|
| **R1** Aucun secret dans le code ni l'historique, révocation sous 24 h | Secrets retirés du code (PR #15), procédure de remédiation, `.gitleaksignore` daté, gitleaks en pre-commit, en CI et Push protection |
| **R2** Revue par une personne distincte, approbation tracée | Ruleset et CODEOWNERS (jours 1 et 2), inchangés |
| **R3** Pas de vulnérabilité haute ou critique corrigeable | Dependabot propose les mises à jour chaque semaine (traitement en partie B) |
| **R4** Analyse automatisée, anomalies bloquantes | gitleaks est un **check obligatoire** (l'analyse du code avec bandit relève de la partie B) |
| **R7** Moindre privilège, secrets dans un gestionnaire dédié | `permissions: {}` partout, `persist-credentials: false`, `SECRET_KEY` dans les secrets de l'environnement production |
| **R8** Dérogation justifiée, 30 jours maximum | Commentaire du `.gitleaksignore` |

---

#### A.8 Difficultés rencontrées

| Difficulté | Solution |
|---|---|
| Le bouton *Run workflow* n'apparaît pas pour un workflow qui n'existe que sur une branche | Fusion de `security.yml` dans `main` (PR #16), puis lancement manuel sur `main` |
| Sur une PR ou un push, gitleaks-action ne scanne que les nouveaux commits : le job restait vert | Lancement manuel (`workflow_dispatch`) pour scanner tout l'historique et observer l'échec |
| Le hook pre-commit `gitleaks` recompile l'outil avec Go au premier lancement | Utilisation du hook officiel `gitleaks-system`, qui s'appuie sur le gitleaks installé |
| pre-commit refuse de tourner tant que `.pre-commit-config.yaml` n'est pas commité | Commit de la configuration avant le test du faux jeton |
| Triangles rouges dans la page Dependabot | Limite de 5 PR par écosystème atteinte, pas une erreur (voir A.6) |


## Jour 4 – DAST, non-régression, performance du pipeline


