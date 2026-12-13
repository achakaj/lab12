---
title: "Lab 12 : étude comparative des performances et des architectures backend"
subtitle: "Spring Boot, Express.js et Laravel"
author: "Master, module M10 Développement backend"
lang: fr
---

# 1. Contexte et objectifs

Le but du lab est de comparer trois frameworks backend courants (Spring Boot en Java, Express.js en Node.js et
Laravel en PHP) sur trois axes : les performances sous charge (latence, débit, erreurs), la consommation de
ressources (CPU, mémoire) et la maintenabilité (taille du code, dépendances, image, démarrage). Pour que la
comparaison ait un sens, j'ai écrit trois API qui respectent exactement le même contrat, sur la même base MySQL,
avec les mêmes limites de ressources, et j'ai automatisé tout le protocole pour qu'il soit reproductible.

Le sujet fournit un tableau de résultats d'exemple : il est explicitement fictif et je ne l'ai pas utilisé.
Tous les chiffres de ce rapport sortent des fichiers `.jtl` de JMeter et des relevés `docker stats` via
`scripts/aggregate.py`.

**État des mesures dans cette version du rapport.** Les résultats présentés en section 4 viennent uniquement
d'un **test de fumée** (`QUICK=1` : 10 s par palier, une seule répétition) lancé sur une machine qui n'était pas
dédiée : d'autres builds Docker, Maven et Composer tournaient en parallèle au même moment. Ces chiffres servent
à vérifier que toute la chaîne fonctionne (plan JMeter, collecte, agrégation, graphiques) ; ils ne sont **pas
représentatifs** et je n'en tire aucune conclusion sur les frameworks. La section 4.3 explique comment produire
les mesures finales.

# 2. Protocole expérimental

## 2.1 Machine et versions

| Élément | Valeur |
|---|---|
| CPU | Intel Core i7-10510U à 1,80 GHz, 4 cœurs, 8 threads logiques |
| RAM | 16 Go (16135 Mo) |
| Système | Windows 11 Pro (10.0.26300), Docker Desktop sur WSL2 |
| VM Docker | 8 CPU et environ 7,6 Go visibles (noyau 6.6.87.2 WSL2) |
| Docker | 29.2.0, Compose v2 |
| JMeter | 5.6.3 (archive Apache, sha512 vérifié), lancé sur l'hôte avec le JDK 21 |
| Spring | Spring Boot 3.5.16, Java 21 (eclipse-temurin 21 JRE alpine), Hibernate 6.6, Hikari |
| Express | Express 5.3, mysql2 3.26, Node 22 (node:22-alpine) |
| Laravel | Laravel 12, PHP 8.4 FPM (php:8.4-fpm-alpine), nginx, OPcache |
| MySQL | 8.0.46 (image mysql:8.0) |

Le fichier `results/<mode>/machine.txt` est régénéré à chaque lancement par `scripts/machine_info.sh`.

Écarts de versions par rapport au sujet : Node 20 est en fin de vie depuis avril 2026, j'ai donc pris l'image
node:22-alpine (même version que ma machine). Pour PHP j'ai pris 8.4 (la version de mon poste) au lieu de 8.2 ;
Laravel 12 accepte les deux.

## 2.2 Configuration des conteneurs

| Service | Conteneur | Limites | Rôle |
|---|---|---|---|
| mysql | mysql_lab | 1 CPU, 1 Go, buffer pool 256 Mo | base partagée |
| spring | spring_app | 0.5 CPU, 512M | port 8080 dans le conteneur |
| express | express_app | 0.5 CPU, 512M | port 3000 |
| laravel | laravel_app | 0.5 CPU, 512M (nginx + php-fpm ensemble) | port 8000 (nginx) |

Les limites sont posées avec `deploy.resources.limits`, que Compose v2 applique sans swarm. Je l'ai vérifié
dans le conteneur : `/sys/fs/cgroup/cpu.max` vaut `50000 100000` (0,5 CPU) et `docker inspect` donne
`NanoCpus=500000000` et `Memory=536870912`.

MySQL a sa propre limite (1 CPU, 1 Go) et un buffer pool fixe : la base n'est donc pas une variable libre, et
comme elle a deux fois plus de CPU qu'une API, elle ne devrait pas être le goulot pour une table de 3 lignes.
Son CPU est relevé pendant chaque test pour le vérifier.

## 2.3 Scénarios

Un seul plan JMeter (`jmeter/testplan.jmx`) paramétré par propriétés (`host`, `port`, `threads`, `ramp`,
`duration`, `scenario`, `pause`) sert à tous les tests :

- **Lecture** : `GET /api/products` en boucle, assertion code 200.
- **Écriture** : à chaque itération, `POST /api/products` (201) puis extraction de l'id avec un JSON Extractor,
  `PUT /api/products/{id}` (200) puis `DELETE /api/products/{id}` (204). Chaque thread travaille sur sa
  propre ligne et la table revient à 3 lignes à la fin (vérifié après chaque test, colonne « Lignes après test »).

Paliers (identiques pour les deux scénarios et les trois API) :

| Utilisateurs | Montée | Durée (complet) | Durée (smoke) |
|---:|---:|---:|---:|
| 10 | 5 s | 60 s | 10 s (montée 1 s) |
| 50 | 10 s | 120 s | 10 s (montée 2 s) |
| 100 | 15 s | 180 s | 10 s (montée 3 s) |
| 200 | 20 s | 240 s | 10 s (montée 4 s) |

Pas de temps de réflexion (pause 0 ms) : c'est un test en boucle fermée, chaque utilisateur renvoie une
requête dès qu'il reçoit la réponse. Le groupe de threads a le planificateur activé (sinon la durée est
ignorée) et une boucle infinie ; un gestionnaire d'en-têtes envoie `Content-Type` et `Accept: application/json`.
Pas de gestionnaire de cookies ni de cache.

Seuils du sujet utilisés pour les verdicts : 10 utilisateurs, moyenne < 200 ms et aucun 5xx ; 50 utilisateurs,
moyenne < 300 ms et moins de 1 % d'erreurs ; 200 utilisateurs, POST < 500 ms et moins de 2 % d'erreurs. Le sujet
ne donne rien pour 100 utilisateurs : j'applique le seuil de 200 utilisateurs, marqué « indicatif ».

## 2.4 Déroulement (scripts/run_all.sh)

1. Construction des images, démarrage de MySQL et des trois API, attente de l'état healthy.
2. Vérification du contrat : `check_contract.py` compare 18 réponses des trois API (statut et JSON normalisé) ;
   le protocole s'arrête au moindre écart.
3. Pour chaque série (3 par défaut) et chaque framework, dans un ordre qui tourne à chaque série
   (Spring, Express, Laravel puis Express, Laravel, Spring puis Laravel, Spring, Express) :
   - arrêt des deux autres API (`docker compose stop`), redémarrage de l'API testée et mesure du temps
     jusqu'à l'état healthy ;
   - pour chaque scénario : échauffement de 30 s à 10 utilisateurs (résultats écartés : JIT de la JVM,
     OPcache, pools de connexions), pause, puis les quatre paliers avec une pause de 45 s entre chaque ;
   - avant chaque test : `reset_db.sh` (TRUNCATE puis les 3 lignes de départ, contrôle que la table a bien
     3 lignes, sinon arrêt) ; après chaque test : contrôle du nombre de lignes puis nouveau reset.
4. Pendant chaque test : `collect_stats.sh` relève `docker stats` toutes les 2 s (API et MySQL), et le plan
   JMeter mesure lui-même le CPU de son processus (thread de mesure dans un groupe setUp, qui ne produit aucun
   échantillon dans le `.jtl`).
5. Après chaque test : logs de l'API (`docker logs --since`), comptage des lignes d'erreur, contrôle
   `OOMKilled`, tableau de bord HTML JMeter dans un dossier vide propre à l'exécution.
6. Une série supplémentaire « Laravel artisan serve » (le montage du sujet) est jouée une fois, à titre de
   démonstration.
7. Agrégation : `aggregate.py` calcule, par framework, scénario, palier et type de requête : moyenne, médiane,
   P90, P95, P99, débit, taux d'erreur, CPU moyen et max (en % de la limite et de l'hôte), mémoire moyenne et
   pic ; puis la médiane des répétitions, les tableaux Markdown et les graphiques.

JMeter tourne en mode non graphique uniquement, sur l'hôte (Windows), avec 1 Go de tas (`JMETER_HEAP`). Les
requêtes passent donc par la redirection de ports de Docker Desktop (hôte vers VM WSL2), ce qui ajoute une
latence fixe identique pour les trois API.

Durée totale estimée du protocole complet : environ 13 min par bloc framework et scénario, soit environ 4 h
pour 3 séries, plus 25 min pour la série artisan serve. Avec `REPEATS=1` on descend vers 1 h 30.

# 3. Architecture des trois applications et choix équitables

## 3.1 Contrat commun

Les trois API exposent les mêmes routes (`GET/POST /api/products`, `GET/PUT/DELETE /api/products/{id}`,
`GET /health`), les mêmes règles de validation (`name` chaîne non vide de 255 caractères au plus, `price` nombre
entre 0 et 99999999.99) et le même format d'erreur JSON (400 pour la validation et le JSON invalide, 404 pour un
id inconnu ou non numérique). `price` est un nombre JSON partout, alors que par défaut mysql2 renvoie les
DECIMAL en chaîne et que le cast `decimal` de Laravel renvoie aussi une chaîne : j'ai mis `decimalNumbers: true`
dans mysql2 et un cast `float` dans le modèle Laravel. `created_at` est sérialisé au même format ISO UTC.

Pour que le travail SQL soit le même, chaque opération fait le même nombre de requêtes dans les trois API :
liste = 1 SELECT ; POST = INSERT puis SELECT (pour relire `created_at` calculé par MySQL) ; PUT = SELECT puis
UPDATE ; DELETE = un seul DELETE (requête JPQL `@Modifying` côté Spring, `whereKey()->delete()` côté Laravel).

## 3.2 Base de données

Le schéma est créé uniquement par `db/init.sql`, monté dans `/docker-entrypoint-initdb.d` (exécution
automatique au premier démarrage). Aucune API ne touche au schéma : `ddl-auto=none` côté Spring, aucune
migration côté Laravel, pas de `CREATE TABLE` côté Express. En plus, `db/02-privileges.sh` retire au compte
applicatif tous les droits sauf SELECT, INSERT, UPDATE et DELETE : j'ai vérifié qu'un `ALTER TABLE` avec ce compte
est refusé (`ERROR 1142 ... ALTER command denied`).

## 3.3 Spring Boot

Spring Boot 3.5 avec Spring MVC (Tomcat), Spring Data JPA et Bean Validation. Pool Hikari de 10 connexions,
`open-in-view` désactivé, coercition des scalaires désactivée dans Jackson (pour refuser `"12"` comme prix, comme
les deux autres). Image multi-étapes : compilation avec le wrapper Maven dans `eclipse-temurin:21-jdk-alpine`,
exécution dans `eclipse-temurin:21-jre-alpine` avec un utilisateur non root et `-XX:MaxRAMPercentage=75` pour
que le tas soit calculé sur les 512M du conteneur. Avec 0,5 CPU, la JVM se voit avec un seul processeur et
choisit d'elle-même le ramasse-miettes Serial.

## 3.4 Express.js

Express 5 avec `mysql2/promise`, pool de 10 connexions, `NODE_ENV=production`, un seul processus (pas de
cluster : avec 0,5 CPU, plusieurs processus se partageraient le même quota). Validation écrite à la main dans
`src/validation.js`. Image `node:22-alpine`, `npm ci --omit=dev`, utilisateur `node`, healthcheck avec wget.

## 3.5 Laravel

Le Dockerfile du sujet démarre `php artisan serve`, c'est-à-dire le serveur de développement intégré de PHP,
qui traite une requête à la fois : le comparer à Tomcat ou à la boucle d'événements de Node serait trompeur. J'ai
monté une vraie pile de production dans une seule image (pour que la limite 0,5 CPU et 512M s'applique à toute
la pile, comme pour les deux autres) : php-fpm avec 10 workers fixes (`pm = static`), nginx avec un seul
worker, supervisord pour lancer les deux. OPcache actif sans vérification des fichiers, `composer install
--no-dev` avec autoloader optimisé, `route:cache` au build et `config:cache` au démarrage (pour prendre les
variables d'environnement réelles). Seules les routes API sont chargées : pas de session, pas de cookie, cache et
session en driver `array`. J'ai retiré les middlewares globaux CORS, TrimStrings et ConvertEmptyStringsToNull
pour que les chaînes soient traitées comme dans les deux autres API. PHP n'a pas de pool de connexions : chaque
requête ouvre et ferme sa connexion MySQL, c'est une différence de modèle et non de configuration.

La variante du sujet reste disponible dans `docker-compose.artisan-serve.yml`.

## 3.6 Journalisation

Niveau INFO partout et aucun log par requête : pas de morgan côté Express, pas d'access log côté Spring,
`access_log off` dans nginx et `access.log = /dev/null` dans php-fpm (l'image officielle loggue chaque requête
par défaut).

# 4. Résultats

## 4.1 Contrôles préalables

<!-- CONTROLES:DEBUT -->
<!-- CONTROLES:FIN -->

## 4.2 Résultats du test de fumée (smoke, machine non dédiée, N=1, non représentatif)

> **Attention.** Ces tableaux et graphiques viennent du mode `QUICK=1` : 10 s par palier, une seule
> répétition, sur une machine où trois autres projets se construisaient en même temps. Ils prouvent que le
> protocole tourne de bout en bout ; ils ne permettent pas de classer les frameworks.

<!-- RESULTATS_SMOKE:DEBUT -->
<!-- RESULTATS_SMOKE:FIN -->

## 4.3 Mesures finales (à produire sur une machine dédiée)

Les mesures finales n'ont pas été lancées dans cette version : la machine était partagée avec d'autres builds
lourds, donc un run de 4 h aurait donné des chiffres biaisés et non reproductibles. Pour les produire :

1. Fermer les autres applications et conteneurs gourmands, brancher le portable sur secteur, désactiver la mise
   en veille.
2. Lancer **`./scripts/run_all.sh`** depuis la racine du lab (une seule commande, environ 4 h ; `REPEATS=1`
   pour environ 1 h 30).
3. Le script termine par `python scripts/aggregate.py --mode full`, qui écrit `results/full/summary.csv`,
   `docs/results_full.md`, les graphiques de `docs/charts/full/` et **remplace automatiquement la section
   ci-dessous** dans ce rapport. Ensuite `./scripts/maintainability.sh full` met à jour le tableau de la
   section 5.3, et la commande pandoc de l'annexe régénère le PDF.

<!-- RESULTATS_FULL:DEBUT -->
*Section vide : le protocole complet n'a pas encore été exécuté.*
<!-- RESULTATS_FULL:FIN -->

# 5. Analyse critique

Cette section donne le cadre d'interprétation. Les explications ci-dessous sont des mécanismes connus des trois
plateformes ; elles devront être confrontées aux mesures complètes, et je signale à chaque fois ce que les
mesures doivent montrer pour les confirmer ou les infirmer.

## 5.1 Caractéristiques intrinsèques

- **JVM (Spring).** Le code est d'abord interprété puis compilé à chaud par le JIT : les premières secondes
  sont lentes, d'où l'échauffement de 30 s écarté. Le ramasse-miettes (Serial avec un seul CPU visible)
  provoque des pauses qui se voient surtout dans le P99 et le maximum, pas dans la moyenne. La JVM a aussi le
  plus gros coût fixe en mémoire (tas, métaspace, threads Tomcat) et le démarrage le plus long ; sous 0,5 CPU ce
  démarrage s'allonge fortement (plus de 80 s rien que pour initialiser le contexte pendant mes essais sur une
  machine chargée). Tomcat sert les requêtes avec un pool de threads (200 par défaut) mais seulement 10
  connexions JDBC : au-delà, les threads attendent une connexion libre.
- **Node.js (Express).** Une seule boucle d'événements : les entrées-sorties MySQL ne bloquent pas, mais tout le
  travail CPU (analyse HTTP, JSON, validation) passe par un seul thread. Avec 0,5 CPU ce n'est pas une
  limitation de plus, puisque de toute façon le quota ne permet pas d'utiliser deux cœurs. Les requêtes en
  attente s'accumulent dans la file du pool mysql2 (10 connexions) et dans la boucle, ce qui fait monter la
  latence linéairement avec le nombre d'utilisateurs une fois le CPU saturé.
- **PHP-FPM (Laravel).** Modèle « une requête par processus » : chaque requête relance le cycle de vie du
  framework (amorçage de Laravel, conteneur de services, routes), ce qui coûte du CPU à chaque appel même avec
  OPcache. Le nombre de requêtes traitées en parallèle est plafonné par `pm.max_children` (10) ; au-delà, nginx
  met les requêtes en file d'attente. Pas de pool de connexions : une connexion MySQL par requête.

## 5.2 Effets de configuration

- **Pools de connexions** : 10 pour Spring et Express, 10 workers FPM pour Laravel (donc au plus 10 connexions
  simultanées). C'est le même plafond de parallélisme côté base, mais pas le même coût : PHP paie
  l'ouverture de connexion à chaque requête.
- **Limites CPU et mémoire** : avec 0,5 CPU, toutes les API seront saturées en CPU bien avant 200 utilisateurs
  sur un scénario sans pause. Les paliers élevés mesurent donc surtout le comportement en file d'attente (la
  latence croît à peu près comme utilisateurs / débit maximal), pas une capacité « réelle ». Le CPU moyen proche
  de 100 % de la limite dans `docker stats` le confirmera.
- **JMeter** : 0 ms de pause, donc boucle fermée ; le débit est plafonné par l'API et la latence absorbe la
  surcharge. Avec des temps de réflexion réalistes les écarts seraient plus faibles.
- **Valeurs de docker stats** : la mesure est instantanée et sur Docker Desktop elle peut dépasser brièvement la
  limite (j'ai vu 107 % pour Spring pendant son démarrage alors que `cpu.max` vaut bien 0,5 CPU). Je donne
  donc la moyenne comme indicateur principal et le maximum avec prudence.

## 5.3 Maintenabilité

<!-- MAINTENABILITE:DEBUT -->
<!-- MAINTENABILITE:FIN -->

Au-delà des chiffres :

- **Validation** : Spring déclare les règles par annotations (Bean Validation), Laravel par tableau de règles
  avec messages personnalisés, Express n'a rien en standard (fonction écrite à la main ou bibliothèque à
  ajouter). Aligner exactement les messages et les cas limites a été le plus long côté Spring (gestion des
  erreurs de type de Jackson) et côté Laravel (middlewares qui modifient les chaînes, code 422 par défaut).
- **Typage et refactorisation** : Java est le plus sûr pour faire évoluer le code (compilateur, IDE) ; PHP et
  JavaScript reposent sur les tests.
- **Écosystème** : les trois sont matures. Spring apporte le plus de choses intégrées (sécurité, actuator,
  transactions), Laravel est très productif pour une application complète, Express est minimal et laisse
  tous les choix à l'équipe.
- **Exploitation** : Spring est une seule image et un seul processus ; Laravel en production demande deux
  processus (FPM et nginx) et plus de configuration ; Express est le plus simple à empaqueter.

## 5.4 Biais et limites

- **Machine non dédiée** : c'est la limite principale de cette version. Pendant le smoke, d'autres builds
  consommaient le CPU (le CPU global de l'hôte relevé par JMeter était déjà élevé à vide).
- **JMeter sur la même machine** : l'injecteur prend du CPU à l'hôte. Le plan le mesure (colonne « CPU JMeter »)
  pour vérifier qu'il ne sature pas ; si son CPU dépasse environ 50 % de l'hôte, le palier doit être considéré
  comme limité par l'injecteur.
- **Réseau Docker Desktop** : sous Windows, les requêtes traversent la redirection de ports vers la VM WSL2.
  C'est un coût fixe commun aux trois API, mais il gonfle les latences absolues par rapport à un serveur Linux.
- **Ordre des tests** : l'ordre des frameworks tourne à chaque série pour exposer un éventuel biais (chauffe
  de la machine, cache disque) ; avec N=1 (smoke) ce biais n'est pas contrôlé.
- **État de la base** : reset avant et après chaque test, contrôle à 3 lignes. La table reste minuscule : on
  mesure le coût du framework, pas celui de MySQL.
- **Caches** : buffer pool InnoDB chaud après le premier test, OPcache et JIT chauds après l'échauffement.
  C'est voulu (régime établi), mais le premier palier d'une série peut rester un peu plus lent.
- **Durée** : 10 s par palier en smoke, c'est moins que la montée en charge de la JVM ; les chiffres smoke
  mélangent régime transitoire et établi.
- **Percentiles** : `aggregate.py` utilise l'interpolation linéaire de pandas, alors que le tableau de bord
  JMeter utilise sa propre méthode ; les deux peuvent différer de quelques millisecondes.

## 5.5 Ressources matérielles : sujet et réalité

Le texte du sujet raisonne sur « 1 CPU partagé et 2 Go de RAM ». Or le compose limite chaque API à 0,5 CPU et
512M, plus MySQL. Dans mon protocole une seule API tourne à la fois : la charge réelle pendant un test est donc
0,5 CPU pour l'API, jusqu'à 1 CPU pour MySQL et ce que prend JMeter sur l'hôte. Ma machine a 8 threads logiques
et 16 Go (8 CPU et 7,6 Go pour la VM Docker) : la contrainte ne vient donc pas de la machine mais des limites
cgroups, ce qui est justement ce qui rend la comparaison équitable. Si les trois API tournaient en même temps,
la somme des limites (1,5 CPU et 1,5 Go plus MySQL) dépasserait le budget « 1 CPU et 2 Go » du sujet et les API
se gêneraient entre elles : c'est pour cela que le protocole les fait tourner une par une.

## 5.6 Solidité statistique

Avec 3 répétitions par point, je retiens la médiane et je considère qu'un écart entre deux frameworks est
significatif seulement s'il dépasse nettement la dispersion entre répétitions (comparer le min et le max des
trois runs dans `results/full/summary_runs.csv`). En pratique : les débits et latences moyennes aux paliers
saturés devraient être solides (beaucoup d'échantillons, phénomène de file d'attente stable) ; les P99 et
maxima, la mémoire pic et les écarts de quelques millisecondes au palier 10 sont à traiter comme du bruit. Les
résultats smoke actuels (N=1, 10 s) sont entièrement dans la catégorie « bruit ».

# 6. Conclusion et recommandations

À ce stade je ne conclus pas sur un classement : les seules mesures disponibles sont des tests de fumée sur une
machine chargée. Ce que le lab montre déjà de manière solide :

- la chaîne de mesure est complète et reproductible en une commande, avec des garde-fous (contrat vérifié,
  base remise à zéro et contrôlée, une API à la fois, échauffement, rotation de l'ordre, CPU de l'injecteur
  relevé) ;
- plusieurs pièges du sujet faussent complètement une comparaison s'ils ne sont pas corrigés (artisan serve,
  identifiants PUT et DELETE fixes, durée JMeter ignorée, stats prises après le test) ;
- aucun framework ne domine par principe : le modèle d'exécution (JVM avec JIT, boucle d'événements, processus
  PHP) détermine où se trouve le coût (démarrage et mémoire pour la JVM, CPU par requête pour PHP, un seul fil
  pour Node).

Recommandations à vérifier avec les mesures complètes : pour une équipe Java et un service amené à grossir,
Spring Boot apporte robustesse et outillage au prix de la mémoire et du démarrage ; pour une API légère
orientée entrées-sorties, Express est simple et sobre ; pour une application métier complète développée vite par
une équipe PHP, Laravel reste pertinent à condition de le servir avec FPM et OPcache, jamais avec artisan serve.
Dans tous les cas, la mise à l'échelle horizontale (plusieurs conteneurs derrière un répartiteur) compte plus
que le choix du framework une fois la limite CPU d'une instance atteinte.

# 7. Annexes

## 7.1 Commandes

```bash
cp .env.example .env                         # puis adapter les valeurs
QUICK=1 ./scripts/run_all.sh                 # test de fumée
./scripts/run_all.sh                         # protocole complet
REPEATS=1 ARTISAN=0 ./scripts/run_all.sh     # protocole réduit
scripts/run_scenario.sh spring read 50 10 120 r1   # un seul test (MODE=full par défaut)
python scripts/check_contract.py spring=http://localhost:8080 express=http://localhost:3000 laravel=http://localhost:8000
python scripts/aggregate.py --mode full
./scripts/maintainability.sh full
# rapport PDF (depuis docs/)
docker run --rm -v "$PWD:/data" pandoc/latex:latest RAPPORT.md -o RAPPORT.pdf --pdf-engine=xelatex -V geometry:margin=2cm
```

Un test isolé avec JMeter :

```bash
jmeter -n -t jmeter/testplan.jmx -Jhost=localhost -Jport=8080 -Jthreads=50 -Jramp=10 -Jduration=120 \
  -Jscenario=crud -l results/full/spring_crud_50_r1.jtl -j logs/full/jmeter_spring_crud_50_r1.log
jmeter -g results/full/spring_crud_50_r1.jtl -o reports/full/spring_crud_50_r1
```

## 7.2 Problèmes connus du sujet et corrections

| N° | Problème dans le sujet | Correction |
|---:|---|---|
| 1 | Laravel lancé avec `php artisan serve` (serveur de dev mono-thread) : comparaison injuste | php-fpm (10 workers) + nginx dans une image, OPcache ; variante artisan conservée dans `docker-compose.artisan-serve.yml` et jouée comme série de démonstration |
| 2 | Pas de composer dans l'image Laravel et `php artisan migrate` au build sans base | `COPY --from=composer:2`, `composer install --no-dev` puis `dump-autoload -o`, aucune migration (schéma par init.sql) |
| 3 | Durée JMeter ignorée sans planificateur, extraits incomplets (pas d'en-têtes, pas de boucle, pas d'assertions) | `testplan.jmx` complet : `scheduler=true`, boucle infinie, HTTP Request Defaults, Header Manager JSON, assertions 200, 201, 204, paramètres `-J` |
| 4 | PUT et DELETE fixés sur l'id 1 (404 dès le premier DELETE) et JSON mal échappé | Chaîne POST, extraction de `$.id`, PUT et DELETE sur `${createdId}`, corps JSON valides |
| 5 | `reset_db.sh` cité mais jamais fourni | `scripts/reset_db.sh` : TRUNCATE, 3 lignes, contrôle du compte, code de sortie non nul sinon |
| 6 | `docker stats --no-stream` une fois après le test (instantané au repos) | `collect_stats.sh` toutes les 2 s pendant le test, en arrière-plan |
| 7 | `jmeter -g -o reports` échoue si le dossier existe | un dossier vide par exécution : `reports/<mode>/<fw>_<scenario>_<users>_<run>` |
| 8 | `depends_on` simple (n'attend pas MySQL), root/root et 3306 en dur | healthchecks + `condition: service_healthy`, identifiants dans `.env`, compte applicatif dédié, ports configurables (3307 par défaut) |
| 9 | Tableau de résultats fictif | jamais réutilisé ; tous les chiffres viennent des `.jtl` et de `docker stats` |
| 10 | Analyse sur « 1 CPU partagé et 2 Go » alors que le compose donne 3 x 0,5 CPU et 3 x 512M | une API à la fois, limites vérifiées dans les cgroups, explication en 5.5 |
| 11 | Base partagée : risque que les API modifient le schéma, tests simultanés | `ddl-auto=none`, aucune migration, droits SQL limités au CRUD, une API à la fois |
| 12 | Type de `price` différent selon la pile (chaîne ou nombre) | `decimalNumbers: true` (mysql2), cast `float` (Laravel), BigDecimal (Spring), vérifié par `check_contract.py` |
| 13 | Dockerfile Spring : jar préconstruit et JDK complet | build multi-étapes dans Docker, exécution sur JRE alpine, utilisateur non root, healthcheck, `MaxRAMPercentage=75` |

## 7.3 Problèmes rencontrés pendant le lab

- Le script de restriction des droits MySQL échouait (`ERROR 1141`) : l'image accorde les droits sur
  `` `products\_db` `` (souligné échappé), donc mon `REVOKE` sur `products_db` ne correspondait à rien. Corrigé
  avec un `REVOKE ALL PRIVILEGES, GRANT OPTION` global.
- Démarrage de Spring très lent sous 0,5 CPU sur la machine chargée : le healthcheck passait « unhealthy »
  avant la fin du démarrage. J'ai porté la période de grâce à 180 s et l'attente du script à 480 s.
- JMeter ajoute les résultats à un `.jtl` existant : le script supprime le fichier avant chaque exécution.
