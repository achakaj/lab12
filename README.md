# Lab 12 : étude comparative Spring Boot, Express.js et Laravel

Ce dépôt contient les trois API produits (même contrat), la base MySQL partagée, le plan JMeter,
les scripts qui déroulent tout le protocole de mesure, et le rapport (`docs/RAPPORT.md`, `docs/RAPPORT.pdf`).

**Important : les chiffres présents dans le dépôt viennent d'un test de fumée** (`QUICK=1`, 10 s par palier,
une seule répétition, machine partagée avec d'autres builds au même moment). Ils valident la chaîne de mesure
mais les valeurs absolues ne sont pas fiables. Je n'ai pas lancé le protocole complet (machine partagée avec
d'autres projets) : les conclusions du rapport (partie 6) s'appuient sur les tendances du smoke et sont
présentées comme indicatives. Le protocole complet se lance avec la commande ci-dessous, sur une machine calme.

## Reproduire en une commande

```bash
cp .env.example .env          # puis remplacer les CHANGE_ME (mots de passe, clé Laravel)
./scripts/run_all.sh          # protocole complet : durées du sujet, 3 répétitions (environ 4 h)
QUICK=1 ./scripts/run_all.sh  # test de fumée (plus d'une heure sur ma machine chargée)
```

`run_all.sh` construit les images, démarre MySQL et les trois API, vérifie que les trois renvoient exactement
le même JSON, puis enchaîne les tests (une seule API démarrée à la fois), agrège les résultats et produit les
tableaux et graphiques. Variables utiles : `REPEATS=1` pour une seule série, `FRAMEWORKS="spring express"`,
`SCENARIOS=read`, `ARTISAN=0` pour sauter la série "artisan serve", `COOLDOWN=60`.

La machine ne doit pas se mettre en veille pendant le protocole (un de mes passages a été faussé par une mise en
veille). Sous Windows, `run_all.sh` lance `scripts/keep_awake.ps1` qui bloque la veille tant qu'il tourne ;
sous Linux, lancer `systemd-inhibit ./scripts/run_all.sh`. Un test dont la durée réelle dépasse nettement la
durée prévue est signalé dans `logs/<mode>/anomalies.txt` et doit être rejoué.

Pour régénérer le rapport après un run complet :

```bash
python scripts/aggregate.py --mode full     # results/full/summary.csv, docs/results_full.md, docs/charts/full/
./scripts/maintainability.sh full           # docs/maintainability.md (LOC, dépendances, images, démarrage)
```

Prérequis : Docker avec Compose v2, JMeter 5.6.x (Java 17 ou plus), Python 3 avec pandas et matplotlib,
bash (Linux, macOS ou Git Bash sous Windows). Pour développer hors Docker : Java 21, Node 20 ou plus,
PHP 8.2 ou plus avec Composer.

## Organisation

```
lab12/
  springboot/        API Spring Boot 3.5 (JPA, Hikari 10 connexions), Dockerfile multi-étapes
  express/           API Express 5 (mysql2, pool de 10), src/index.js
  laravel/           API Laravel 12, php-fpm + nginx (supervisord) dans une image, config nginx dans docker/
  db/init.sql        schéma unique + 3 produits, exécuté automatiquement au premier démarrage
  docker-compose.yml MySQL + 3 API, limites 0.5 CPU / 512M par API, healthchecks
  docker-compose.artisan-serve.yml  variante "php artisan serve" du sujet (à titre de démonstration)
  jmeter/testplan.jmx plan unique paramétré (lecture ou écriture)
  scripts/           run_all.sh, run_scenario.sh, reset_db.sh, wait_healthy.sh, collect_stats.sh,
                     check_contract.py, aggregate.py, machine_info.sh, maintainability.sh
  results/           .jtl, docker stats, CPU de JMeter, summary.csv (results/full ignoré par git)
  reports/           tableaux de bord HTML JMeter (un dossier vide par exécution, ignorés par git)
  logs/              logs JMeter et logs des API par exécution
  docs/              RAPPORT.md, RAPPORT.pdf, tableaux et graphiques produits par les scripts
```

## Ports et fichier .env

Le sujet utilise 8080, 3000, 8000 et MySQL sur 3306. Sur ma machine plusieurs de ces ports étaient déjà pris
(d'autres projets tournent en parallèle, et 3307 est occupé), donc tous les ports publiés sont configurables
dans `.env` : `SPRING_HOST_PORT`, `EXPRESS_HOST_PORT`, `LARAVEL_HOST_PORT`, `MYSQL_HOST_PORT`.
`.env.example` garde les valeurs du sujet (8080, 3000, 8000, et 3307 pour MySQL pour ne pas gêner un MySQL local).
Dans mon `.env` local j'ai utilisé 28080, 23000, 28000 et 3313. Les scripts lisent ces valeurs dans `.env`.

MySQL n'est publié que sur 127.0.0.1. Les identifiants viennent de `.env` (jamais commité) : un compte root
pour l'administration et `reset_db.sh`, et un compte applicatif dédié qui n'a que SELECT, INSERT, UPDATE et
DELETE (`db/02-privileges.sh`), ce qui garantit qu'aucune API ne peut modifier le schéma.

## Contrat commun des trois API

| Méthode | Route | Réponse |
|---|---|---|
| GET | /api/products | 200, tableau JSON de `{id, name, price, created_at}` trié par id |
| GET | /api/products/{id} | 200, ou 404 `{"error":"NOT_FOUND","message":"Product not found"}` |
| POST | /api/products | 201 avec le produit créé, ou 400 |
| PUT | /api/products/{id} | 200 avec le produit modifié, 400 ou 404 |
| DELETE | /api/products/{id} | 204, ou 404 |
| GET | /health | 200 `{"status":"UP"}` (requête `SELECT 1`), 503 sinon |

Validation identique : `name` chaîne obligatoire non vide de 255 caractères au plus, `price` nombre JSON
obligatoire entre 0 et 99999999.99. Erreur de validation :
`{"error":"VALIDATION_ERROR","message":"Validation failed","fields":{"name":"name is required"}}` (400),
JSON invalide : `{"error":"BAD_REQUEST","message":"Malformed JSON body"}` (400).
`price` est toujours un nombre JSON (`decimalNumbers: true` pour mysql2, cast `float` côté Laravel,
`BigDecimal` côté Spring) et `created_at` est au format `2026-01-01T10:00:00Z` partout.
Chaque API fait le même nombre de requêtes SQL par opération (POST = INSERT + SELECT, PUT = SELECT + UPDATE,
DELETE = un seul DELETE).

`scripts/check_contract.py` rejoue 18 requêtes (cas nominaux et cas d'erreur) sur les trois API et compare les
réponses normalisées ; `run_all.sh` s'arrête si une différence apparaît.

Cas limites que je n'ai pas alignés (hors du périmètre testé) : requête sans en-tête Content-Type (Spring
répond 415, les deux autres 400), et si `name` et `price` ont tous deux un mauvais type, Spring ne signale que
le premier champ (Jackson s'arrête à la première erreur de désérialisation).

## Choix pour une comparaison équitable

- Une seule API démarrée pendant un test (les deux autres sont arrêtées), MySQL limité à 1 CPU et 1 Go avec un
  buffer pool fixe de 256 Mo pour que la base ne soit pas une variable non maîtrisée.
- Chaque API est limitée à 0.5 CPU et 512M (`deploy.resources.limits`, respecté par Compose v2 sans swarm).
- Spring : image JRE seule, `-XX:MaxRAMPercentage=75` pour dimensionner le tas sur la limite du conteneur.
- Express : un seul processus (pas de cluster), ce qui est le réglage cohérent avec 0.5 CPU.
- Laravel : php-fpm + nginx et non `php artisan serve` (serveur de développement mono-thread), OPcache actif,
  `config:cache` et `route:cache`, 10 workers FPM fixes, aucune session ni cache en base, aucune migration.
  PHP n'a pas de pool de connexions : chaque requête ouvre sa connexion MySQL (noté dans le rapport).
- Même niveau de log (INFO) partout et aucun log par requête (access log nginx et php-fpm désactivés).

## Tests unitaires

```bash
cd springboot && ./mvnw test          # 4 tests (contrat d'erreur, MockMvc)
cd express && npm test                # 4 tests (validation)
cd laravel && php artisan test        # 4 tests (CRUD, validation, health sur SQLite en mémoire)
```

## Exemple de format de tableau du sujet

Le sujet donne un tableau du type « Spring 120 ms / 200 req/s / 350 ms / 30 % / 256 Mo ». Ces valeurs sont
**fictives** : je ne les ai utilisées nulle part ailleurs. Les tableaux du rapport sont produits uniquement à
partir des fichiers `.jtl` et `docker stats` par `scripts/aggregate.py`.

## Pistes pour la suite

- Supervision avec Prometheus et Grafana (Lab 14) : actuator/micrometer côté Spring, prom-client côté Express,
  un exporter php-fpm côté Laravel, plus cAdvisor pour les conteneurs, au lieu de `docker stats`.
- Découpage en microservices (catalogue, commandes) pour voir le coût réseau et la scalabilité horizontale.
- Optimisation SQL : la table `products` n'a que sa clé primaire. Un filtre `WHERE name = ?` ferait un parcours
  complet ; il faudrait ajouter un index (`CREATE INDEX idx_products_name ON products(name)`) et comparer
  avec `EXPLAIN` et un scénario JMeter dédié sur une table de quelques centaines de milliers de lignes.
  Je ne l'ai pas mesuré dans ce lab.
