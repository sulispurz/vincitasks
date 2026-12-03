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


### Partie B – Pipeline de sécurité

> [!NOTE]
> **Objectif de la partie B.** Compléter `security.yml` pour que chaque modification passe automatiquement par une analyse de code (SAST), une analyse des dépendances (SCA), une analyse de l'image et la production d'un SBOM, puis rendre ces contrôles **obligatoires** sur `main`.

#### B.0 Vue d'ensemble

```mermaid
flowchart LR
    T["push / PR sur main<br/>lundi 6 h<br/>lancement manuel"] --> S["secrets<br/>gitleaks"]
    T --> A["sast<br/>Semgrep → Code scanning"]
    T --> B["bandit<br/>sévérité ≥ moyenne"]
    T --> C["sca<br/>pip-audit + Trivy fs"]
    T --> I["image<br/>Trivy image + SBOM"]
    S --> M{"Fusion dans main"}
    B --> M
    C --> M
    I --> M
    A -.->|rapport, non bloquant| M
```

| PR | Contenu |
|---|---|
| #33 | `security.yml` complété (jobs `sast`, `bandit`, `sca`, `image`), puis 2 corrections dans la même PR (nom du pack Semgrep, épinglage par SHA) |

---

#### B.1 Étape 7 : compléter `security.yml`

**Déclencheurs** : `push` sur `main`, `pull_request` vers `main`, `schedule` hebdomadaire (`cron: "0 6 * * 1"`) et `workflow_dispatch`. Les jobs n'ont aucun `needs:` : ils tournent **en parallèle**.

| Job | Outil | Configuration | Bloquant ? | Permissions |
|---|---|---|---|---|
| `secrets` | gitleaks | historique complet (partie A) | Oui | `contents: read`, `pull-requests: read` |
| `sast` | Semgrep, conteneur `semgrep/semgrep` | `semgrep scan --config p/python --config p/owasp-top-ten --sarif --output semgrep.sarif`, puis `github/codeql-action/upload-sarif` | **Non** (rapport) | `contents: read`, `security-events: write` |
| `bandit` | Bandit | `bandit -r app wsgi.py --severity-level medium` | **Oui** | `contents: read` |
| `sca` | pip-audit et Trivy | `pip-audit -r requirements.txt`, puis `trivy-action` : `scan-type: fs`, `severity: HIGH,CRITICAL`, `ignore-unfixed: true`, `exit-code: "1"` | **Oui** | `contents: read` |
| `image` | Trivy et SBOM | `docker build`, scan de l'image (mêmes seuils), puis SBOM `format: cyclonedx` archivé avec `upload-artifact` (`retention-days: 90`) | **Oui** | `contents: read` |

**Choix de mise en œuvre**

| Choix | Pourquoi |
|---|---|
| `if: ${{ !cancelled() }}` sur l'upload SARIF, le scan Trivy du job `sca`, le SBOM et son archivage | Si une étape échoue, les suivantes s'exécutent quand même : on obtient **tous** les résultats et le SBOM est toujours produit (R6). Le job reste rouge, donc bloquant. |
| Règles de l'étape 5 appliquées aux nouveaux jobs | `permissions: {}` puis droits job par job, `persist-credentials: false`, checkout et setup-python épinglés par SHA |
| `trivy-action` épinglé par **SHA complet** (`ed142fd… # v0.36.0`) | En **mars 2026**, un attaquant a déplacé 76 des 77 tags de `aquasecurity/trivy-action` vers du code malveillant qui volait les secrets des pipelines. Un SHA ne peut pas être déplacé. |
| Rétention du SBOM de **90 jours** | Règles R6 (SBOM conservé) et R10 (preuves conservées au moins 90 jours) |

**Semgrep a trouvé un défaut dans notre propre pipeline.** Sur la PR #33, il a signalé que `upload-sarif@v3` et `upload-artifact@v4` étaient épinglés par un **tag modifiable**, en citant justement l'attaque contre trivy-action. Les deux ont été épinglés par SHA (`upload-sarif@74c1aea… # v3.39.5`, `upload-artifact@ea165f8… # v4.6.2`) avant la fusion.

Résultat sur la PR #33 :

| Check | Résultat |
|---|---|
| Lint, Tests 3.11 / 3.12, Secrets (gitleaks) | ✅ |
| SAST (Semgrep) | ✅ (non bloquant), résultats envoyés dans Code scanning |
| Bandit, SCA, Image | ❌ : ils détectent les vraies vulnérabilités du code |

![Checks en échec de la PR #33](captures/j3b-pr33-checks-rouges.png)
![Checks réussis de la PR #33](captures/j3b-pr33-checks-verts.png)

---

#### B.2 Étape 8 : contrôles obligatoires et lancement sur le code actuel

`secrets`, `bandit`, `sca` et `image` sont ajoutés aux **status checks requis** du ruleset `protection-main`, qui en compte désormais **7**.

![7 checks obligatoires](captures/j3b-checks-obligatoires-7.png)

Le workflow lancé à la main sur `main` (**Sécurité #35**) **échoue**, comme attendu :

| Job | Résultat |
|---|---|
| Secrets (gitleaks) | ✅ |
| SAST (Semgrep) | ✅ (rapport) |
| Bandit | ❌ |
| SCA (pip-audit, Trivy) | ❌ |
| Image (Trivy, SBOM) | ❌ |

![Run Sécurité #35 en échec](captures/j3b-run-main-echec.png)

> [!IMPORTANT]
> **Conséquence voulue.** Tant que ces problèmes ne sont pas corrigés, **aucune PR ne peut être fusionnée** dans `main` (y compris les PR Dependabot) : la PSSI est appliquée mécaniquement.

---

#### B.3 Problèmes détectés

##### Bandit (bloquant, sévérité ≥ moyenne)

| Outil | Règle | Fichier | Sévérité | Problème |
|---|---|---|---|---|
| Bandit | **B104** `hardcoded_bind_all_interfaces` | `wsgi.py:6` | Moyenne | Écoute sur toutes les interfaces (`0.0.0.0`) |
| Bandit | **B608** `hardcoded_sql_expressions` | `app/routes.py:69` | Moyenne | Requête SQL construite par concaténation : risque d'**injection SQL** |
| Bandit | **B506** `yaml_load` | `app/routes.py:77` | Moyenne | `yaml.load` non sûr : risque d'**exécution de code** à la désérialisation |

![Bandit](captures/j3-apres-bandit.png)

##### pip-audit (bloquant, toutes sévérités)

**25 alertes, soit 13 vulnérabilités distinctes (13 CVE)**, dans 4 paquets de `requirements.txt`. pip-audit liste certaines vulnérabilités plusieurs fois, et l'une d'elles (CVE-2024-49767) sous deux identifiants PYSEC.

| Outil | Paquet (version) | Identifiant | CVE | Corrigé en |
|---|---|---|---|---|
| pip-audit | flask 3.0.3 | PYSEC-2026-2151 | CVE-2026-27205 | 3.1.3 |
| pip-audit | werkzeug 3.0.3 | PYSEC-2026-2045 | CVE-2024-49766 | 3.0.6 |
| pip-audit | werkzeug 3.0.3 | PYSEC-2026-1860, PYSEC-2026-3417 | CVE-2024-49767 | 3.0.6 |
| pip-audit | werkzeug 3.0.3 | PYSEC-2026-2046 | CVE-2025-66221 | 3.1.4 |
| pip-audit | werkzeug 3.0.3 | PYSEC-2026-2044 | CVE-2026-21860 | 3.1.5 |
| pip-audit | werkzeug 3.0.3 | PYSEC-2026-2320 | CVE-2026-27199 | 3.1.6 |
| pip-audit | werkzeug 3.0.3 | PYSEC-2026-4312 | CVE-2026-102598 | 3.1.9 |
| pip-audit | jinja2 3.1.4 | PYSEC-2026-1475 | CVE-2024-56326 | 3.1.5 |
| pip-audit | jinja2 3.1.4 | PYSEC-2026-1472 | CVE-2024-56201 | 3.1.5 |
| pip-audit | jinja2 3.1.4 | PYSEC-2026-1471 | CVE-2025-27516 | 3.1.6 |
| pip-audit | requests 2.31.0 | PYSEC-2026-1873 | CVE-2024-35195 | 2.32.0 |
| pip-audit | requests 2.31.0 | PYSEC-2026-1872 | CVE-2024-47081 | 2.32.4 |
| pip-audit | requests 2.31.0 | PYSEC-2026-2275 | CVE-2026-25645 | 2.33.0 |

**Sévérité :** pip-audit ne l'affiche pas. Trivy, lancé sur le même `requirements.txt` avec le seuil HIGH/CRITICAL, n'en trouve **aucune** : ces vulnérabilités sont donc toutes de sévérité **moyenne ou faible**. Toutes ont un correctif.

![pip-audit](captures/j3b-pip-audit.png)

##### Trivy, dépendances du dépôt (`scan-type: fs`)

| Cible | Type | Vulnérabilités HIGH/CRITICAL corrigeables |
|---|---|---|
| `requirements.txt` | pip | **0** |

![Trivy fs](captures/j3b-trivy-fs.png)

| | pip-audit | Trivy fs |
|---|---|---|
| Seuil | Aucun : toutes les vulnérabilités connues | HIGH et CRITICAL avec correctif |
| Résultat | 25 alertes → **fait échouer le job `sca`** | 0 |

> [!TIP]
> **Ce que j'ai compris.** Les deux outils lisent la même liste de dépendances mais n'appliquent pas le même seuil. La règle R3 de la PSSI ne vise que les sévérités **haute et critique**, mais pip-audit bloque aussi sur les sévérités moyennes. Il est donc plus strict que la PSSI : c'est un choix de l'énoncé, qui force à maintenir les dépendances à jour.

##### Trivy, image (`scan-type: image`)

| Outil | CVE | Composant | Sévérité | Installé | Corrigé en |
|---|---|---|---|---|---|
| Trivy | **CVE-2026-124851** | `libzstd1` (paquet système Debian 13.8 de l'image de base) | **HIGH** | 1.5.7+dfsg-1 | 1.5.7+dfsg-1+deb13u1 |

Les 17 paquets Python présents dans l'image n'ont **aucune** vulnérabilité HIGH/CRITICAL corrigeable : le seul problème de l'image vient du **système de base**, pas de notre code.

![Trivy image](captures/j3b-trivy-image.png)
![Résumé du scan de l'image](captures/j3b-trivy-image-resume.png)
![Résumé du scan de l'image (suite)](captures/j3b-trivy-image-resume-suite.png)

Le SBOM CycloneDX de l'image est produit et archivé comme artefact `sbom-cyclonedx`, conservé 90 jours.

##### Semgrep, onglet Security › Code scanning (non bloquant)

**15 alertes ouvertes**, toutes détectées par Semgrep OSS :

| Outil | Règle | Fichier et ligne | Gravité |
|---|---|---|---|
| Semgrep | `python.lang.security.deserialization.avoid-pyyaml-load` | `app/routes.py:77` | **Error** |
| Semgrep | `python.flask.security.injection.tainted-sql-string` | `app/routes.py:69` | **Error** |
| Semgrep | `python.flask.security.audit.app-run-param-config.avoid_app_run_with_bad_host` | `wsgi.py:6` | Warning |
| Semgrep | `github-actions-mutable-action-tag` (×9) | `security.yml:26`, `rollback.yml:27`, `ci.yml:55`, `cd.yml:26, 29, 37, 46, 77, 107` | Warning |
| Semgrep | `dependabot-missing-cooldown` (×3) | `dependabot.yml:3, 8, 13` | Warning |

![Code scanning](captures/j3b-code-scanning.png)
![Code scanning (suite)](captures/j3b-code-scanning-suite.png)

**Recoupement des outils :**

| Problème | Bandit | Semgrep |
|---|---|---|
| Injection SQL (`routes.py:69`) | B608 | `tainted-sql-string` |
| `yaml.load` non sûr (`routes.py:77`) | B506 | `avoid-pyyaml-load` |
| Écoute sur `0.0.0.0` (`wsgi.py:6`) | B104 | `avoid_app_run_with_bad_host` |

Deux outils indépendants confirment les mêmes failles du code. Semgrep va plus loin : il analyse aussi les **workflows** (actions non épinglées par SHA, au-delà du minimum demandé à l'étape 5) et la **configuration Dependabot** (absence de délai de « refroidissement » avant de proposer une nouvelle version).

---

#### B.4 Synthèse

| Outil | Problèmes | Bloquant |
|---|---|---|
| Bandit | 3 (sévérité moyenne) | Oui |
| pip-audit | 13 vulnérabilités distinctes (25 alertes) dans 4 paquets | Oui |
| Trivy fs | 0 | Oui |
| Trivy image | 1 HIGH (`libzstd1`, image de base) | Oui |
| Semgrep | 15 alertes (2 Error, 13 Warning) | Non |

#### B.5 Difficultés rencontrées

| Difficulté | Solution |
|---|---|
| Le job SAST échouait avec le code **7** | Le pack `p/owasp-topten` n'existe pas (HTTP 404, vérifié en lançant le conteneur `semgrep/semgrep` en local). Le bon nom est **`p/owasp-top-ten`**. |
| La PR #33 restait bloquée après approbation | Règle « conversations résolues » : Semgrep avait commenté 2 lignes. Correction (épinglage par SHA) plutôt que masquage de l'alerte. |
| Choisir le bon check « Image » dans le ruleset | Sélection de **Image (Trivy, SBOM)**, et non « Image (build et publication) », qui est le job du CD |
| Une fois les checks obligatoires, plus aucune PR ne peut être fusionnée | Comportement voulu par l'énoncé : les corrections viendront ensuite |

![Semgrep : code de sortie 7](captures/j3b-semgrep-exit7.png)
![Semgrep : pack introuvable (HTTP 404)](captures/j3b-semgrep-404.png)


### Partie C – Remédiation, non-régression et conformité

> [!NOTE]
> **Objectif de la partie C.** Corriger toutes les failles trouvées en partie B, prouver chaque correction par un test de non-régression (échec sur l'ancien code, puis succès sur le nouveau), mettre les dépendances à jour, documenter une exception et vérifier la conformité du pipeline à la PSSI.

#### C.0 Vue d'ensemble

```mermaid
flowchart LR
    A["Branche fix/securite"] --> B["Étape 9<br/>tests d'abord<br/>4 échecs"]
    B --> C["Corrections<br/>routes.py + wsgi.py"]
    C --> D["13 tests OK<br/>Bandit : 0"]
    D --> E["Étape 10<br/>dépendances + image<br/>pip-audit : 0"]
    E --> F["Étape 11<br/>.trivyignore (R8)"]
    F --> G["PR #34<br/>7 checks verts<br/>approuvée par Tarmi95"]
    G --> H["Fusion dans main"]
```

| Commit | Étape | Contenu |
|---|---|---|
| `331e73a` fix(securite) | 9 | Requête SQL paramétrée, `yaml.safe_load`, serveur de dev sans `debug` ni `0.0.0.0`, `tests/test_security.py` |
| `42f8bee` fix(deps) | 10 | Flask, Werkzeug, Jinja2 et requests mis à jour |
| `b07f58d` fix(image) | 10 | Correctifs de sécurité Debian appliqués dans l'image finale |
| `90aa681` chore(securite) | 11 | `.trivyignore` avec exception documentée |

![Les 4 commits de la branche fix/securite](captures/j3c-commits.png)

---

#### C.1 Étape 9 : corriger le code (test d'abord)

**Méthode suivie :** écrire les tests dans `tests/test_security.py`, les lancer sur l'**ancien** code pour constater qu'ils échouent, puis corriger et les relancer.

##### Les tests de non-régression

| Test | Faille visée (B.3) | Ce que le test vérifie |
|---|---|---|
| `test_recherche_injection_sql` | Injection SQL (B608 / `tainted-sql-string`) | Avec 2 tâches en base, `GET /tasks/search?q=' OR '1'='1` renvoie **une liste vide** |
| `test_import_yaml_refuse_objet_python` | `yaml.load` non sûr (B506 / `avoid-pyyaml-load`) | Un document `!!python/object/apply:os.system [...]` est refusé avec le code **400** |
| `test_import_yaml_liste_valide_toujours_acceptee` | Aucune (garde-fou) | Un import normal (liste de 2 tâches) fonctionne toujours : code **201**, `imported: 2` |
| `test_serveur_dev_sans_debug` | `debug=True` | `wsgi.py` n'appelle pas `app.run(..., debug=True)` |
| `test_serveur_dev_pas_toutes_interfaces` | Écoute sur `0.0.0.0` (B104 / `avoid_app_run_with_bad_host`) | `wsgi.py` n'appelle pas `app.run(host="0.0.0.0", ...)` |

Les deux tests sur `wsgi.py` lisent le fichier avec le module `ast` de Python (analyse du code **sans l'exécuter**) : ils vérifient les vrais arguments passés à `app.run`, pas un simple texte, et sans démarrer de serveur.

##### Échec sur l'ancien code

`pytest -q tests/test_security.py` → **4 failed, 1 passed**

![Tests de sécurité en échec sur l'ancien code](captures/j3c-tests-echec.png)

| Test | Message de pytest | Ce que ça prouve |
|---|---|---|
| Injection SQL | `assert [{... 'Autre tâche'}] == []` | L'injection fait sortir **toutes** les tâches |
| Import YAML | `assert 201 == 400` | L'objet Python est **accepté** |
| Debug | `assert not (True and True is True)` | `debug=True` est présent |
| Interfaces | `assert '0.0.0.0' != '0.0.0.0'` | Le serveur écoute sur toutes les interfaces |

Le test de l'import normal passe déjà : il sert à vérifier que la correction ne cassera pas la fonctionnalité.

##### Les corrections

| Fichier | Avant | Après | Pourquoi c'est sûr |
|---|---|---|---|
| `app/routes.py` (recherche) | `"... LIKE '%" + q + "%'"` | `"... LIKE ?", (f"%{q}%",)` | **Requête paramétrée** : SQLite reçoit la saisie comme une **valeur**, jamais comme du SQL. `' OR '1'='1` devient un texte recherché tel quel. |
| `app/routes.py` (import) | `yaml.load(..., Loader=yaml.Loader)` | `yaml.safe_load(...)` + code 400 si `YAMLError` ou si le document n'est pas une liste | `safe_load` ne construit que des types simples (texte, nombres, listes, dictionnaires) : **aucun objet Python** ne peut être créé, donc aucune commande ne peut être exécutée. |
| `wsgi.py` | `app.run(host="0.0.0.0", port=8000, debug=True)` | `app.run(host="127.0.0.1", port=8000)` | Le serveur de développement n'écoute plus que sur la machine locale, et sans le débogueur interactif (qui permet d'exécuter du code Python depuis le navigateur). |

![Correction de la recherche](captures/j3c-diff-routes-sql.png)
![Correction de l'import YAML](captures/j3c-diff-routes-yaml.png)
![Correction de wsgi.py](captures/j3c-diff-wsgi.png)

> [!TIP]
> **Ce que j'ai compris.** La correction de `wsgi.py` ne change rien en production : l'image Docker lance l'application avec **gunicorn** (`CMD ["gunicorn", "-b", "0.0.0.0:8000", "wsgi:app"]`), et le bloc `if __name__ == "__main__"` n'est jamais exécuté. Dans le conteneur, écouter sur `0.0.0.0` est **nécessaire** pour que le port publié soit joignable. Ce qui est dangereux, c'est le **serveur de développement** de Flask lancé sur toutes les interfaces avec le débogueur actif.

##### Succès sur le nouveau code

| Vérification | Commande | Résultat |
|---|---|---|
| Tests | `pytest -q` | **13 passed** (8 anciens + 5 nouveaux) |
| Bandit | `bandit -r app wsgi.py --severity-level medium` | **0 problème** (B104, B506, B608 disparus) |

![13 tests réussis](captures/j3c-tests-succes.png)
![Bandit sans problème](captures/j3c-bandit-ok.png)

---

#### C.2 Étape 10 : mettre à jour les dépendances

| Paquet | Avant | Après | Vulnérabilités corrigées (B.3) |
|---|---|---|---|
| Flask | 3.0.3 | **3.1.3** | 1 |
| Werkzeug | 3.0.3 | **3.1.9** | 6 |
| Jinja2 | 3.1.4 | **3.1.6** | 3 |
| requests | 2.31.0 | **2.34.2** | 3 |
| gunicorn | 22.0.0 | 22.0.0 | aucune vulnérabilité connue : inchangé |
| PyYAML | 6.0.2 | 6.0.2 | aucune vulnérabilité connue : inchangé |

![Mise à jour de requirements.txt](captures/j3c-diff-requirements.png)

| Vérification | Commande | Résultat |
|---|---|---|
| Installation | `pip install -r requirements-dev.txt` | Flask 3.1.3, Werkzeug 3.1.9, Jinja2 3.1.6, requests 2.34.2 installés |
| Tests | `pytest -q` | **13 passed** : l'application fonctionne avec les nouvelles versions |
| SCA | `pip-audit -r requirements.txt` | **No known vulnerabilities found** (13 avant) |

![Tests après mise à jour](captures/j3c-tests-apres-maj.png)
![pip-audit sans vulnérabilité](captures/j3c-pip-audit-ok.png)

> [!TIP]
> **Ce que j'ai compris : pourquoi la PR Dependabot #28 échouait.** Elle ne montait que Flask en 3.1.3, alors que `requirements.txt` fige Werkzeug en 3.0.3. Or Flask 3.1.3 exige une version plus récente de Werkzeug : pip refuse d'installer les deux ensemble (*ResolutionImpossible*). Dependabot propose une mise à jour **par paquet** ; quand deux paquets sont liés, il faut les monter **ensemble**, ce que nous avons fait ici.

##### Image Docker : vulnérabilité de l'image de base

La faille HIGH de l'image (`libzstd1`, CVE-2026-124851, B.3) ne vient pas d'une dépendance Python mais d'un **paquet système Debian** de `python:3.12-slim`. Un correctif Debian existe : il est appliqué au début de l'image finale.

```dockerfile
FROM python:3.12-slim
# Correctifs de sécurité des paquets système de l'image de base (ex. CVE-2026-124851 sur libzstd1)
RUN apt-get update \
    && apt-get upgrade -y \
    && rm -rf /var/lib/apt/lists/*
```

| Choix | Pourquoi |
|---|---|
| `apt-get upgrade` dans l'image **finale** | C'est elle qui est livrée en production : c'est là que le paquet doit être corrigé |
| `rm -rf /var/lib/apt/lists/*` | Supprime le cache apt pour ne pas alourdir l'image |
| Placé **avant** `USER 10001` | L'installation demande les droits root ; l'application continue de tourner sans privilège (R5) |

L'image se construit sans erreur (7 étapes dans l'image finale au lieu de 6) :

![Build de l'image corrigée](captures/j3c-docker-build-ok.png)

---

#### C.3 Étape 11 : documenter une exception (`.trivyignore`)

Après les corrections, **aucune** vulnérabilité HIGH ou CRITICAL corrigeable ne subsiste. Conformément à l'énoncé, le fichier contient une **exception fictive**, clairement signalée comme telle, pour démontrer le format exigé par la règle R8.

| Champ exigé | Valeur |
|---|---|
| Identifiant | `CVE-0000-0000` (fictif) |
| Composant | bibliothèque système de l'image de base (exemple) |
| Justification | aucun correctif publié par l'éditeur ; fonction vulnérable non utilisée par VinciTasks |
| Validé par | RSSI VinciTasks (validation fictive pour le TP) |
| Date | 2026-12-02 |
| Date d'expiration | **2027-01-01**, soit 30 jours (maximum de R8) |

![Fichier .trivyignore](captures/j3c-trivyignore.png)

La dernière ligne, `CVE-0000-0000 exp:2027-01-01`, est celle que Trivy lit. L'option **`exp:`** fait expirer l'exception **automatiquement** : après le 1er janvier 2027, Trivy signale de nouveau la vulnérabilité et le check redevient bloquant. La limite des 30 jours n'est donc pas seulement écrite dans un commentaire, elle est **appliquée par l'outil**. Le fichier est placé à la racine du dépôt, où Trivy le lit par défaut (en local et dans les jobs `sca` et `image`).

> [!TIP]
> **Ce que j'ai compris.** Une exception n'est pas un oubli : c'est une **décision tracée** (qui, pourquoi, jusqu'à quand). Sans date d'expiration, une exception « temporaire » devient permanente et la vulnérabilité est oubliée.

---

#### C.4 PR #34 : vérification par le pipeline

| Check | Partie B (PR #33) | Partie C (PR #34) |
|---|---|---|
| Lint (ruff) | ✅ | ✅ |
| Tests (Python 3.11) | ✅ | ✅ |
| Tests (Python 3.12) | ✅ | ✅ |
| Secrets (gitleaks) | ✅ | ✅ |
| **Bandit** | ❌ | ✅ |
| **SCA (pip-audit, Trivy)** | ❌ | ✅ |
| **Image (Trivy, SBOM)** | ❌ | ✅ |
| SAST (Semgrep), non bloquant | ✅ | ✅ |

![Les 7 checks obligatoires réussis](captures/j3c-pr-checks.png)
![Semgrep terminé](captures/j3c-pr-semgrep-ok.png)

La PR a été **approuvée par Tarmi95** (revue par une personne distincte de l'auteur, R2), puis fusionnée dans `main` et la branche supprimée.

![PR #34 approuvée](captures/j3c-pr34-approuvee.png)
![PR #34 fusionnée](captures/j3c-pr34-merged.png)

> [!IMPORTANT]
> **Résultat.** Les 3 checks rouges de la partie B sont verts. Le blocage voulu de la partie B est levé **par la correction des problèmes**, pas en désactivant ou en contournant un contrôle.

---

#### C.5 Étape 12 : matrice de conformité PSSI

| Règle | Contrôle automatisé | Où dans le pipeline | Preuve produite | Limite ou risque résiduel |
|---|---|---|---|---|
| **R1** Aucun secret dans le code ni l'historique, révocation sous 24 h | gitleaks sur **tout l'historique** ; hook pre-commit `gitleaks-system` ; Push protection GitHub ; `SECRET_KEY` dans les secrets de l'environnement `production` | Poste du développeur (pre-commit), `git push` (Push protection), job `secrets` de `security.yml` (check obligatoire) | Log du job `secrets`, commit refusé en local, `.gitleaksignore` daté (A.4) | La **révocation sous 24 h** n'est pas automatisable : elle dépend de la procédure (A.2). Le pre-commit peut ne pas être installé sur un poste ou être contourné (`--no-verify`). Un secret peu aléatoire peut échapper à gitleaks (cas de `SECRET_KEY`, vue seulement par Bandit). |
| **R2** Revue par une personne distincte, approbation tracée avant déploiement | Ruleset `protection-main` (PR obligatoire, 1 approbation, CODEOWNERS, approbations annulées si nouveau commit, conversations résolues, aucun contournement) ; environnement `production` avec relecteur obligatoire (Tarmi95) et *Prevent self-review* | Fusion dans `main` ; job `deploy-production` de `cd.yml` | Historique des PR (approbation de Tarmi95 sur #34), historique des déploiements de l'environnement `production` | Équipe de **2 personnes** : si l'une est absente, rien ne peut être livré. Un administrateur du dépôt peut modifier le ruleset. La revue est humaine : elle peut être superficielle. |
| **R3** Aucune vulnérabilité haute ou critique corrigeable en production | pip-audit (toutes sévérités) ; Trivy `fs` et Trivy `image` (`HIGH,CRITICAL`, `ignore-unfixed`, `exit-code: 1`) ; Dependabot (pip, Actions, Docker) | Jobs `sca` et `image` de `security.yml` (checks obligatoires) ; lancement hebdomadaire le lundi à 6 h | Logs des jobs `sca` et `image`, PR Dependabot | Une vulnérabilité publiée **après** la fusion n'est pas bloquée : l'image déjà en production n'est pas rescannée (le scan hebdomadaire porte sur le code de `main`). Les vulnérabilités sans correctif (`ignore-unfixed`) ne bloquent pas. |
| **R4** Analyse de sécurité du code à chaque modification, anomalies ≥ moyenne bloquantes | Bandit `--severity-level medium` (bloquant) ; Semgrep `p/python` + `p/owasp-top-ten` (rapport SARIF) | Jobs `bandit` (check obligatoire) et `sast` de `security.yml`, à chaque PR et push sur `main` | Log Bandit, alertes dans *Security › Code scanning* | **Semgrep n'est pas bloquant** : une anomalie qu'il est le seul à voir ne bloque pas la fusion. Bandit ne couvre que le Python. Aucun outil SAST ne trouve toutes les failles (faux négatifs). |
| **R5** Image de base minimale maintenue, exécution sans root, image analysée avant publication | Trivy `image` sur l'image construite ; Dependabot surveille l'image de base | Job `image` de `security.yml` (check obligatoire) | Log du scan Trivy ; `Dockerfile` (`python:3.12-slim`, `USER 10001`) | **Exécution sans root non vérifiée automatiquement** : elle ne repose que sur le `Dockerfile` relu en PR. L'image publiée par `cd.yml` est **reconstruite** après la fusion : ce n'est pas exactement celle qui a été scannée. *Proposition :* ajouter `trivy config` (contrôle « pas de `USER` root ») et un scan Trivy dans `cd.yml` avant le push vers GHCR. |
| **R6** SBOM produit et conservé pour chaque version livrée | Trivy produit un SBOM **CycloneDX** de l'image | Job `image` de `security.yml`, archivé avec `upload-artifact` (`retention-days: 90`) | Artefact `sbom-cyclonedx` de chaque exécution | Le SBOM est lié à **l'exécution** du workflow, pas à la **version livrée**, et il est supprimé après 90 jours. *Proposition :* générer le SBOM dans `cd.yml` et le joindre à la **Release GitHub** de chaque version (conservée sans limite). |
| **R7** Moindre privilège, secrets dans un gestionnaire dédié | `permissions: {}` au niveau du workflow puis droits job par job ; `persist-credentials: false` ; actions épinglées par SHA ; secrets GitHub d'environnement | Tous les workflows (`ci.yml`, `cd.yml`, `rollback.yml`, `security.yml`) | Fichiers de workflow relus en PR (CODEOWNERS sur `/.github/workflows/`) ; Semgrep signale les actions non épinglées | Ce n'est pas vérifié par un check bloquant : un workflow trop permissif peut passer si la revue le rate. Quelques actions de `cd.yml` sont encore épinglées par tag (alertes Semgrep `mutable-action-tag`). Les secrets GitHub ne sont pas un **coffre dédié** (pas de rotation automatique). *Proposition :* épingler toutes les actions par SHA, ajouter `actionlint`/`zizmor` en check, utiliser un coffre (Vault, Azure Key Vault) via OIDC. |
| **R8** Dérogation justifiée, validée par le RSSI, 30 jours maximum | `.trivyignore` avec `exp:` : l'exception expire **automatiquement** | Lu par Trivy dans les jobs `sca` et `image` | `.trivyignore` et `.gitleaksignore` commentés (identifiant, justification, validé par, expiration) | La **validation par le RSSI** n'est pas vérifiée techniquement : elle est seulement écrite. L'expiration de `.gitleaksignore` n'est **pas** appliquée par gitleaks (seulement un commentaire). *Proposition :* déclarer le RSSI comme CODEOWNER de `.trivyignore` et `.gitleaksignore` pour que son approbation soit obligatoire. |
| **R9** Tests de sécurité dynamiques en recette avant la production | **Non couverte** | — | — | Aucun test dynamique (DAST) n'est lancé sur l'application en recette. *Proposition :* ajouter dans `cd.yml`, entre `deploy-recette` et `deploy-production`, un job **OWASP ZAP** (*baseline scan*) sur l'URL de recette, bloquant pour la production. |
| **R10** Journaux des pipelines et preuves conservés au moins 90 jours | Rétention GitHub Actions : **90 jours** par défaut pour les journaux et les artefacts ; SBOM avec `retention-days: 90` | Paramètres du dépôt (*Actions › General*) ; job `image` | Journaux des exécutions, artefacts, PR et alertes Code scanning | 90 jours est **exactement le minimum** : rien n'est conservé au-delà, et un administrateur peut réduire la durée. *Proposition :* exporter les journaux et les SBOM vers un stockage d'archives (par exemple un bucket en écriture seule) ou les joindre aux releases. |

**Synthèse de la couverture**

| Couverture | Règles |
|---|---|
| ✅ Couvertes par un contrôle automatique bloquant | R1, R2, R3, R4 |
| 🟡 Couvertes partiellement (limites ci-dessus) | R5, R6, R7, R8, R10 |
| ❌ Non couverte | **R9** (DAST) |

> [!TIP]
> **Ce que j'ai compris.** Une règle peut être « couverte » sans être **garantie** : l'outil vérifie ce qu'on lui demande (une sévérité, un format, un fichier), pas l'intention de la règle. La matrice sert à montrer à l'auditeur **ce qui est prouvé** et **ce qui reste un risque accepté ou à traiter**.

---

#### C.6 Difficultés rencontrées

| Difficulté | Solution |
|---|---|
| `pytest` introuvable dans le terminal | L'environnement virtuel `.venv` n'était pas activé : `source .venv/bin/activate` (au lieu d'installer pytest au niveau du système) |
| `git diff` s'ouvrait dans un lecteur page par page (`:`) | Touche `q` pour quitter, puis `git --no-pager diff` |
| La PR Dependabot #28 (Flask) échouait | Flask 3.1.3 est incompatible avec Werkzeug 3.0.3 : mise à jour des deux ensemble (C.2) |
| Le check Image restait rouge alors que les paquets Python étaient corrigés | La vulnérabilité venait d'un paquet **système** de l'image de base : `apt-get upgrade` dans l'image finale |
| Aucune vulnérabilité à exclure pour l'étape 11 | Exception **fictive**, clairement signalée, comme le prévoit l'énoncé |


## Jour 4 – DAST, non-régression, performance du pipeline

### 0. Vue d'ensemble

#### 0.1 Chronologie des Pull Requests du jour

| PR | Branche | Contenu | Étape du sujet |
|---|---|---|---|
| #37 | `ci/dast-zap` | Workflow `dast.yml` (OWASP ZAP baseline) et `zap-rules.tsv` | Étape 1 |
| #38 | `fix/en-tetes-securite` | En-têtes de sécurité (`@app.after_request`), `tests/test_en_tetes.py`, règles ZAP mises à jour | Étapes 1.3 et 2 |
| #39 | `test/iast` | Test IAST pédagogique `tests/test_iast.py` | Étape 3 |
| #40 | `ci/optimisations` | `paths-ignore`, cache Docker, `concurrency`, `timeout-minutes` | Étape 4 |
| #41 | `ci/retrait-cache-docker` | Retrait du cache Docker, mesuré plus lent | Étape 4 |

#### 0.2 Le pipeline de bout en bout

```text
 Pull Request ──► CI (lint, tests 3.11/3.12, dont test_en_tetes + test_iast)
              └─► Sécurité (gitleaks, Semgrep, Bandit, pip-audit + Trivy fs, Trivy image + SBOM)
                         │  revue CODEOWNERS (Tarmi95) + checks obligatoires
                         ▼
 Fusion dans main ──► CD : image GHCR ─► recette + test de fumée ─► [approbation Tarmi95] ─► production + test de fumée
                         │  (workflow_run, si le CD a réussi)
                         ▼
                     DAST : OWASP ZAP baseline sur l'application démarrée sur le runner (recette simulée)
```

---

### 1. DAST avec OWASP ZAP (PR #37)

#### 1.1 Le workflow `dast.yml`

| Élément | Choix | Pourquoi |
|---|---|---|
| Déclencheurs | `workflow_run` sur le workflow `CD` (`types: [completed]`) et `workflow_dispatch` | Le scan suit automatiquement chaque déploiement, et peut être relancé à la main |
| Condition | `if: github.event_name == 'workflow_dispatch' \|\| github.event.workflow_run.conclusion == 'success'` | On ne scanne pas une version dont le déploiement a échoué |
| Recette simulée | `docker build` puis `docker run -p 8000:8000`, attente de `/health`, création d'une tâche de test par `POST /tasks` | Même principe qu'au jour 2. La tâche de test donne à ZAP une réponse `/tasks` non vide à analyser. |
| Scan | `zap-baseline.py -t http://localhost:8000/tasks -c zap-rules.tsv -I` | *Baseline* = scan **passif** (ZAP observe les réponses sans attaquer). `-I` : les WARN ne font pas échouer le job, seules les règles en FAIL bloquent. |
| Rapports | `zap-rapport.html` et `zap-rapport.json` archivés avec `upload-artifact` et `if: always()` | Le rapport est conservé **même quand le scan échoue**, c'est-à-dire justement quand on en a besoin |
| Sécurité du workflow | `permissions: contents: read`, `persist-credentials: false`, actions épinglées par SHA, `timeout-minutes: 15` | Même niveau d'exigence que les autres workflows (PSSI R7) |

Le DAST s'est bien lancé tout seul après le CD (« Triggered via workflow run ») :

![DAST déclenché par le CD](captures/j4-dast-declenche-workflow-run.png)

#### 1.2 Une alerte Semgrep sur le workflow lui-même

Ma première version contenait `ref: ${{ github.event.workflow_run.head_sha }}` dans le `checkout`, pour scanner exactement le commit déployé. Semgrep l'a signalé dans la PR (règle `workflow-run-target-code-checkout`) : un workflow `workflow_run` s'exécute avec les droits du dépôt, et récupérer explicitement le code d'un autre run peut faire exécuter du code non fiable (venu d'une PR) avec ces droits.

![Alerte Semgrep workflow_run](captures/j4-semgrep-workflow-run.png)

Correction : suppression de la ligne `ref:`. Le `checkout` prend alors le dernier commit de `main`, c'est-à-dire celui que le CD vient de déployer. Le risque était faible ici (lecture seule, aucun secret), mais la PSSI demande de corriger plutôt que d'ignorer.

> [!TIP]
> **Ce que j'ai compris.** Le SAST ne protège pas seulement le code de l'application : il analyse aussi les **fichiers du pipeline**. Un workflow mal écrit est une porte d'entrée vers les secrets du dépôt.

#### 1.3 Premier scan : échec attendu (DAST #1)

Résultat : **1 FAIL, 3 WARN, 1 IGNORE, 63 PASS**, puis code de sortie 1.

![Fin du log ZAP, DAST #1](captures/j4-zap-scan-echec.png)
![DAST #1 en échec, rapport archivé](captures/j4-dast1-echec.png)

La ligne `Job spider error accessing URL http://localhost:8000/ … 404` n'est pas un problème : VinciTasks est une API sans route `/`, et ZAP teste cette adresse par défaut.

#### 1.4 Décision pour chaque alerte

| Règle | Alerte | Où | Décision | Justification (lien PSSI R9) |
|---|---|---|---|---|
| **10021** | X-Content-Type-Options absent | `/tasks` (200) | **FAIL** | Sans `nosniff`, un navigateur peut réinterpréter une réponse JSON comme du HTML ou du script. Les titres de tâches sont saisis par les utilisateurs : c'est une porte vers un XSS. Ce risque doit bloquer la mise en production. |
| **10038** | Content-Security-Policy absente | pages 404 | WARN → **FAIL après correction** | Une API JSON n'a besoin d'aucune ressource : `default-src 'none'` ne coûte rien et ne casse rien. Une fois l'en-tête en place, la règle est verrouillée en FAIL pour qu'il ne puisse plus disparaître (principe du cliquet). |
| **10063** | Permissions-Policy absente | pages 404 | **WARN** | Cet en-tête limite l'accès aux fonctions du navigateur (caméra, géolocalisation…). Une API JSON ne les utilise jamais : risque quasi nul, gardé visible mais non bloquant. |
| **90004** | Cross-Origin-Resource-Policy absente | `/tasks` | **WARN** | Protège contre certaines fuites entre sites. Risque faible tant que l'API n'utilise pas de cookie de session. À corriger si une authentification est ajoutée. |
| **10049** | Contenu mis en cache | 4 URL | **IGNORE** | Traité à la source : toutes les réponses portent désormais `Cache-Control: no-store`. L'alerte n'apporte plus d'information. |

Fichier `zap-rules.tsv` final (séparateurs = vraies tabulations, vérifiées avec `cat -A`) :

```text
10021	FAIL	(X-Content-Type-Options manquant : risque XSS par MIME sniffing, PSSI R9)
10038	FAIL	(CSP default-src none : verrouillée après correction, PSSI R9)
10063	WARN	(Permissions-Policy : API JSON sans fonction navigateur, risque faible)
90004	WARN	(CORP absent : risque faible sans cookie de session, à revoir)
10049	IGNORE	(Cache : traité par Cache-Control no-store)
```

---

### 2. Corriger et protéger (PR #38)

#### 2.1 La correction

Dans `app/__init__.py`, une fonction `@app.after_request` ajoute les en-têtes à **toutes** les réponses, y compris les erreurs 400 et 404 :

```python
    @app.after_request
    def en_tetes_securite(response):
        """En-têtes de sécurité HTTP ajoutés à toutes les réponses (PSSI R9, alertes ZAP)."""
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        response.headers["Cache-Control"] = "no-store"
        return response
```

`frame-ancestors 'none'` va au-delà du minimum demandé : l'application ne peut pas être affichée dans une iframe (protection contre le *clickjacking*).

#### 2.2 Le test de non-régression `tests/test_en_tetes.py`

Le test vérifie les 3 en-têtes sur 5 cas : `/health`, `/tasks`, `/tasks/search?q=test`, `/tasks/999` (**404**) et `POST /tasks` sans corps (**400**). Les réponses d'erreur sont un oubli fréquent.

| Code | Résultat | Preuve |
|---|---|---|
| Sans la correction (`git stash push app/__init__.py`) | **5 failed** : `X-Content-Type-Options absent ou incorrect sur …` | Le test détecte bien l'absence des en-têtes |
| Avec la correction | **5 passed**, et **18 passed** sur toute la suite | La correction fonctionne et ne casse rien |

![Test des en-têtes en échec sans la correction](captures/j4-tests-en-tetes-echec.png)
![Test des en-têtes réussi](captures/j4-tests-en-tetes-succes.png)
![18 tests réussis](captures/j4-tests-18-passed.png)

#### 2.3 Nouveau scan : DAST #2 réussi

Après la fusion de la PR #38, le CD #22 a déployé la correction, puis le DAST #2 s'est lancé automatiquement : **succès**, 0 FAIL.

![CD #22 réussi](captures/j4-cd22-succes.png)
![DAST #1 en échec, DAST #2 réussi](captures/j4-dast-runs.png)

> [!TIP]
> **Ce que j'ai compris.** Le DAST trouve le problème, mais il tourne **après** le déploiement et prend plus d'une minute. Le test `test_en_tetes.py` vérifie la même chose **en moins d'une seconde, dans la CI, avant la fusion**. On garde les deux : le test unitaire empêche la régression, le DAST vérifie l'application réellement démarrée (serveur gunicorn, image Docker).

---

### 3. IAST pédagogique (PR #39)

#### 3.1 Comment le test détecte une injection

1. **Puits instrumenté** : pendant les tests, `get_db()` est remplacé par une sonde (`SondeConnexion`) qui intercepte chaque appel à `execute()` avant qu'il n'atteigne SQLite.
2. **Marqueur** : les requêtes de test envoient une valeur traçable, `ZZTAINTZZ`, dans les trois entrées utilisateur (titre JSON, paramètre `q`, corps YAML).
3. **Flux** : la sonde vérifie si le marqueur apparaît dans le **texte** de la requête SQL, et pas seulement dans les paramètres liés.
4. Si c'est le cas, la donnée de l'utilisateur est allée de l'entrée HTTP jusqu'au SQL sans paramétrage : une injection est possible, et l'alerte est enregistrée.
5. Contrairement au SAST (lecture du code) et au DAST (attaque de l'extérieur), l'IAST observe l'application **de l'intérieur, pendant qu'elle s'exécute**.

#### 3.2 Échec sur le code de départ

`git switch --detach 8191db4` (premier commit, code de départ), puis `pytest tests/test_iast.py -v` → **1 failed, 2 passed**.

La sonde a intercepté la requête réellement exécutée : `SELECT * FROM tasks WHERE title LIKE '%ZZTAINTZZ%'`. Le marqueur est **dans le texte SQL** : c'est l'injection de la recherche corrigée au jour 3. `POST /tasks` et `/tasks/import` passaient déjà, car ils utilisaient des paramètres `?`.

![IAST en échec sur le code de départ](captures/j4-iast-echec.png)

#### 3.3 Succès sur le code corrigé

`git switch main`, puis `pytest tests/test_iast.py -v` → **3 passed**.

![IAST réussi sur le code corrigé](captures/j4-iast-succes.png)

#### 3.4 Ce que ce test ne peut pas détecter, et pourquoi

Le test n'observe **qu'un seul puits** (`execute()` SQL) et **seulement les 3 routes** appelées par les tests. Il ne voit donc pas :

| Faille de VinciTasks | Pourquoi l'IAST ne la voit pas | Qui la détecte |
|---|---|---|
| Désérialisation YAML dangereuse (`yaml.load`, code de départ) | La faille se déclenche dans le parseur YAML, pas dans une requête SQL. Le test **passait** sur l'ancien `/tasks/import`. | SAST (Bandit B506, Semgrep) |
| Mode debug, écoute sur `0.0.0.0`, secrets en dur | Ce sont des problèmes de configuration, pas des flux de données | SAST, gitleaks |
| Dépendances vulnérables (Flask, Werkzeug…) | Le test n'examine pas les versions des bibliothèques | SCA (pip-audit, Trivy) |
| En-têtes HTTP manquants | Ce n'est pas un flux vers un puits | DAST (ZAP) et `test_en_tetes.py` |
| Contrôle d'accès absent (n'importe qui peut lire ou terminer n'importe quelle tâche) | Une règle métier absente ne laisse aucune trace de marqueur | Revue de conception, tests fonctionnels |
| Routes non couvertes, données transformées (encodées, découpées) | Le marqueur n'est pas envoyé, ou n'apparaît plus tel quel | — |

> [!TIP]
> **Ce que j'ai compris.** L'IAST complète le SAST, la SCA et le DAST, mais ne les remplace pas : chaque outil voit une partie différente du risque. C'est pour ça que le pipeline les combine.

---

### 4. Performance du pipeline (PR #40 et #41)

#### 4.1 Mesures avant optimisation

Relevé avec un petit script basé sur `gh run list` / `gh run view`, sur les 5 dernières exécutions terminées de chaque workflow. Deux durées sont distinguées :
- **Total (horloge)** : du déclenchement à la fin, avec l'attente des runners et des approbations ;
- **Jobs (machine)** : la somme des durées des jobs, c'est-à-dire le temps réellement consommé.

![Durées avant optimisation](captures/j4-durees-avant.png)

| Workflow | Total (moyenne) | Jobs (moyenne) | Observation |
|---|---|---|---|
| CI | 31 s | 37 s | Déjà rapide (cache pip et `concurrency` depuis le jour 1) |
| Sécurité | 41 s | 1 min 57 s | Le plus coûteux en temps machine : 5 jobs en parallèle |
| CD | **6 min 41 s** | 59 s | **Environ 85 % du temps est de l'attente d'approbation** (jusqu'à 18 min sur le CD #9) |
| DAST | 1 min 12 s | 1 min 09 s | Surtout le téléchargement de l'image ZAP |

Constat principal : **chaque PR qui ne modifie que `RAPPORT.md`** relançait sur `main` la CI, la Sécurité, puis le CD avec une approbation de Tarmi95, et enfin le DAST. Soit environ 9 minutes de pipeline et une intervention humaine, pour un fichier de documentation.

#### 4.2 Optimisations appliquées

| Optimisation | Où | Effet attendu |
|---|---|---|
| `paths-ignore: ["**.md", "captures/**"]` sur les `push` vers `main` | `ci.yml`, `security.yml`, `cd.yml` (et donc le DAST, déclenché par le CD) | Une fusion de documentation ne relance plus rien. **Pas sur `pull_request`** : les checks obligatoires ne se lanceraient pas et la PR resterait bloquée. |
| Cache des couches Docker (`cache-from/cache-to: type=gha`) | Job `Image (Trivy, SBOM)` de `security.yml` | Reconstruire l'image plus vite |
| `concurrency` avec `cancel-in-progress` sur les PR | `security.yml` (la CI l'avait déjà) | Un nouveau push sur une PR annule l'analyse devenue inutile |
| `timeout-minutes` sur chaque job (5 à 15 min) | Tous les workflows | Un job bloqué ne consomme plus jusqu'à 6 h de runner (protection, pas de gain sur un run normal) |

Les deux actions Docker ajoutées pour le cache ont déclenché 2 alertes Semgrep (`github-actions-mutable-action-tag`) : elles étaient référencées par tag (`@v3`, `@v6`). Je les ai épinglées par SHA complet avant la fusion (PSSI R7).

![Alertes Semgrep sur les actions non épinglées](captures/j4-semgrep-action-non-epinglee.png)
![PR #40 : plus de nouvelle alerte](captures/j4-pr40-checks-ok.png)

#### 4.3 Mesures après optimisation

**Cache Docker : mesuré plus lent, donc retiré (PR #41).** Durée du job `Image (Trivy, SBOM)` :

| | Exécutions de Sécurité | Job Image |
|---|---|---|
| Avant (`docker build` simple) | #49, #50, #51 | **28 à 39 s** |
| Avec cache | #54 (remplissage du cache), #55 (cache utilisé) | **49 à 58 s** |

![Mesure du cache Docker](captures/j4-mesure-cache-docker.png)

L'image de VinciTasks est petite (Python slim et quelques paquets pip) : elle se reconstruit vite. Avec le cache, il faut en plus installer Buildx, télécharger le cache puis le renvoyer vers GitHub, et ces étapes coûtent plus que la reconstruction elle-même. J'ai donc retiré le cache, avec un commentaire dans `security.yml` qui explique pourquoi.

**Tableau de synthèse**

| Workflow | Durée avant | Optimisation | Durée après |
|---|---|---|---|
| CI | 31 s | `paths-ignore` (push), `timeout-minutes` | **0 s** pour une fusion de doc ; inchangée pour du code |
| Sécurité | 41 s (job Image 28-39 s) | `paths-ignore`, `concurrency`, `timeout-minutes` ; cache Docker testé puis retiré | **0 s** pour une fusion de doc ; job Image 49-58 s avec cache, donc retiré |
| CD | 6 min 41 s (jobs 59 s) | `paths-ignore`, `timeout-minutes` | **0 s et aucune approbation** pour une fusion de doc |
| DAST | 1 min 12 s | Hérite du `paths-ignore` du CD, `timeout-minutes` | **0 s** pour une fusion de doc |

La fusion de la PR #42 (rapport du jour 4, uniquement `RAPPORT.md` et `captures/`) sert de preuve pour `paths-ignore` : seuls les runs de la **PR** apparaissent (CI #98, Sécurité #68). **Aucune CI, Sécurité, aucun CD ni DAST** ne s'est lancé sur `main` après la fusion, et aucune approbation n'a été demandée.

![Aucun run sur main après la fusion d'une PR de documentation](captures/j4-paths-ignore.png)

> [!TIP]
> **Ce que j'ai compris.** Une « bonne pratique » appliquée sans mesurer peut **dégrader** les performances. Le cache Docker est utile pour une image lourde, pas pour une image de quelques secondes de build. Le vrai goulot de ce pipeline n'est pas technique : c'est **l'attente de l'approbation humaine**, qui bloque aussi le DAST placé derrière. Autre observation : un seul merge sur `main` a relancé d'un coup 6 PR Dependabot, et donc 6 analyses de Sécurité. Regrouper les mises à jour Dependabot (`groups` dans `dependabot.yml`) réduirait cette rafale.

---

### 5. Indicateurs DORA et SLO

`gh auth login`, puis `python scripts/dora.py --jours 7` :

![Sortie de dora.py](captures/j4-dora.png)

| Indicateur | Valeur sur 7 jours |
|---|---|
| Fréquence de déploiement | 12, soit 1,71 par jour |
| Délai de mise en production | médiane 2,85 min |
| Taux d'échec des changements | 25 % (0 CD en échec, 3 rollbacks) |
| Temps de restauration | médiane 1,4 min |
| CI : durée médiane / p95 | 0,5 min / 0,9 min |
| CI : taux de succès | 97 % |
| SLO « 95 % des CI < 10 min » | **respecté** |

#### 5.1 Critique des hypothèses du script

| Hypothèse du script | Problème | Effet sur l'indicateur |
|---|---|---|
| Un déploiement = une exécution réussie du CD | Avant `paths-ignore`, chaque fusion de `RAPPORT.md` relançait le CD et comptait comme un déploiement sans changement de code. Un tag `v*` et son commit sur `main` lancent deux CD pour la même version. | Fréquence **surestimée** |
| Un échec = un CD en échec ou un rollback | Mes 3 rollbacks étaient des **exercices** du jour 2, pas des incidents. À l'inverse, un CD qui échoue au build n'a jamais atteint la production. Et le DAST #1, qui a révélé un défaut **déjà en production** (en-tête manquant), n'est pas compté. | Taux faussé dans les deux sens : 25 % au lieu de 0 % d'incident réel, mais un vrai défaut ignoré |
| Restauration = durée du workflow de rollback | 1,4 min, c'est le temps d'exécution du script. Le vrai temps de restauration va de la **détection** de l'incident jusqu'au retour du service, en passant par la décision et l'approbation. | **Très sous-estimé** |
| Délai = date du commit → fin du CD | Pour un commit de fusion, la date du commit est celle de la fusion. On mesure « fusion → production », sans le temps de revue de la PR. | **Sous-estimé** |
| Fenêtre de 7 jours | Projet d'école, 2 contributeurs, runs Dependabot et exercices : échantillon trop petit et trop particulier | Pas de tendance fiable |

#### 5.2 Ce qu'il faudrait changer pour une vraie équipe

- Compter les déploiements à partir des **déploiements de l'environnement `production`** (API Deployments de GitHub), en excluant les changements de documentation et les doublons tag/branche.
- Mesurer le délai depuis le **premier commit de la PR** jusqu'à la production.
- Baser les échecs et la restauration sur de **vrais incidents** : tickets étiquetés `incident`, alertes de supervision (Prometheus, Alertmanager), avec l'horodatage de détection et de résolution, en excluant les exercices.
- Suivre les indicateurs sur 30 à 90 jours, en tendance.
- **SLO proposés :** p95 de la CI < 5 min (on est à 0,9 min, l'objectif de 10 min est trop large pour être utile), taux de succès de la CI ≥ 95 %, et un SLO sur le **service** lui-même (disponibilité de `/health` mesurée par la supervision), puisque les SLO actuels ne portent que sur le pipeline.

---

### 6. Analyse de cause d'un échec : le DAST #1

#### 6.1 Symptôme

| | |
|---|---|
| Workflow | `DAST` (exécution #1, déclenchée par le CD #21 après la fusion de la PR #37) |
| Job | `DAST (OWASP ZAP baseline)` |
| Étape | `Scan ZAP baseline` |
| Message | `FAIL-NEW: X-Content-Type-Options Header Missing [10021] x 1 — http://localhost:8000/tasks (200 OK)`, puis `FAIL-NEW: 1 … PASS: 63` et `Error: Process completed with exit code 1.` |

![Symptôme : fin du log ZAP](captures/j4-zap-scan-echec.png)

#### 6.2 Composant défaillant

**Le code** : `app/__init__.py` ne définissait aucun en-tête de sécurité HTTP. L'outil (ZAP), la configuration (`zap-rules.tsv`) et l'infrastructure (runner, Docker) ont fonctionné comme prévu : ils ont signalé un vrai défaut.

#### 6.3 Les cinq pourquoi

1. **Pourquoi le DAST a-t-il échoué ?** Parce que ZAP a déclenché la règle 10021, configurée en FAIL : la réponse de `/tasks` ne contenait pas `X-Content-Type-Options`.
2. **Pourquoi la réponse n'avait-elle pas cet en-tête ?** Parce que ni Flask ni gunicorn ne l'ajoutent par défaut, et qu'aucun reverse proxy (Nginx) ne se trouve devant l'application pour le faire.
3. **Pourquoi personne ne l'avait-il ajouté dans le code ?** Parce que l'exigence de la PSSI (R9, tests de sécurité dynamiques) n'avait jamais été traduite en **exigence testable** : aucun test ne vérifiait les en-têtes de réponse.
4. **Pourquoi les contrôles des jours 1 à 3 ne l'ont-ils pas vu ?** Parce que le SAST (Bandit, Semgrep), la SCA (pip-audit, Trivy) et les tests unitaires analysent le code et les dépendances, **pas les réponses HTTP réelles**. Avant le jour 4, aucun contrôle dynamique n'existait (R9 « non couverte » dans la matrice du jour 3).
5. **Pourquoi le défaut a-t-il atteint la production avant d'être détecté ?** Parce que le DAST est placé **après** le CD (`workflow_run`), donc après le déploiement en production, au lieu d'être une barrière entre la recette et la production.

**Cause principale :** une exigence de sécurité HTTP qui n'existait que dans la PSSI, sans test automatisé, et un contrôle dynamique placé trop tard dans la chaîne.

#### 6.4 Correction et contrôle ajouté

| | |
|---|---|
| Correction appliquée | En-têtes ajoutés dans `@app.after_request` (PR #38). Le DAST #2 est vert. |
| Contrôle ajouté (détection plus tôt) | `tests/test_en_tetes.py` dans la **CI** : bloquant sur chaque PR, avant la fusion, en moins d'une seconde. Prouvé : 5 failed sans la correction, 5 passed avec. |
| Contrôle ajouté (non-régression du DAST) | Règle 10038 (CSP) passée de WARN à **FAIL** : si un en-tête disparaît, le DAST bloque aussi. |
| Prochaine étape | Déplacer le scan ZAP **dans `cd.yml`, entre `deploy-recette` et `deploy-production`**, sur l'URL de recette, pour qu'un FAIL empêche le déploiement en production. C'est ce que demande réellement la règle R9 (« en recette **avant** toute mise en production »). |

---

### 7. Mise à jour de la matrice PSSI

| Règle | Avant (jour 3) | Après (jour 4) | Preuve | Limite restante |
|---|---|---|---|---|
| **R9** Tests de sécurité dynamiques en recette avant la production | ❌ Non couverte | 🟡 **Couverte partiellement** : DAST ZAP après chaque CD, règles justifiées (FAIL/WARN/IGNORE), rapport archivé, et `test_en_tetes.py` bloquant dans la CI | DAST #1 (échec), DAST #2 (succès), artefact `rapport-zap`, `zap-rules.tsv` | Le scan tourne **après** la production, sur une recette simulée. Scan *baseline* uniquement (passif) : pas de scan actif ni authentifié. |
| **R2** Approbation tracée avant déploiement | ✅ | ✅ Confirmé : approbation de la production réservée à Tarmi95 | Capture « Review needed from Tarmi95 » | L'approbation est aussi le principal goulot du pipeline (85 % de la durée du CD) |
| **R7** Moindre privilège | 🟡 | 🟡 Amélioré : nouvelles actions épinglées par SHA, `timeout-minutes` partout, alerte `workflow_run` corrigée | Alertes Semgrep des PR #37 et #40 résolues | Les actions Docker de `cd.yml` restent épinglées par tag |

![Approbation de la production réservée à Tarmi95](captures/j4-approbation-production.png)

---

### 8. Difficultés rencontrées

- **Projet dans WSL** : les fichiers fournis (`Ressources_TP4.zip`) étaient dans le dossier Téléchargements de Windows. Je les ai extraits depuis WSL avec `unzip /mnt/c/Users/sulim/Downloads/Ressources_TP4.zip -d .`.
- **`pytest` introuvable** dans un nouveau terminal : l'environnement virtuel n'était pas activé (`source .venv/bin/activate`).
- **Commandes collées en bloc** : les résultats intermédiaires défilaient hors de l'écran. J'ai pris l'habitude de lancer les commandes une par une pour garder chaque preuve.
- **DAST qui ne démarrait pas** : il attendait la fin du CD, lui-même bloqué sur l'approbation de la production par Tarmi95. Il a aussi fallu annuler d'anciens CD restés en attente, pour ne pas redéployer de vieilles versions.
- **Rafale de runs Dependabot** après chaque fusion sur `main`, qui a retardé mes mesures dans la file d'attente des runners.
