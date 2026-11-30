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
- `.github/CODEOWNERS` : désigne les relecteurs obligatoires par chemin (tout le dépôt pour le binôme, `/.github/workflows/` pour sulispurz) ;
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

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

## Jour 4 – DAST, non-régression, performance du pipeline
