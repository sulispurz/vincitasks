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

## Jour 4 – DAST, non-régression, performance du pipeline


