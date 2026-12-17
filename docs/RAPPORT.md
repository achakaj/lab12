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
  propre ligne et chaque chaîne complète laisse la table inchangée. À la fin de la durée, JMeter coupe les
  chaînes en cours : il reste donc quelques lignes. Je vérifie après chaque test que le nombre de lignes vaut
  exactement 3 + POST réussis - DELETE réussis (colonnes « Lignes après test » et « Lignes attendues ») : une
  égalité prouve qu'aucune écriture n'a été perdue ni dupliquée.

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
4. Pendant chaque test : `collect_stats.sh` relève `docker stats` toutes les 2 s (API et MySQL) ainsi que le
   compteur cgroup `usage_usec` de l'API, et le plan JMeter mesure lui-même le CPU de son processus (thread de
   mesure dans un groupe setUp, qui ne produit aucun échantillon dans le `.jtl`).
5. Après chaque test : vidange (attente que la table ne bouge plus, pour les requêtes encore en file côté
   serveur), comptage des lignes, logs de l'API (`docker logs --since`), comptage des lignes d'erreur, contrôle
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
Vérifications réellement exécutées avant les mesures :

| Contrôle | Commande | Résultat |
|---|---|---|
| Tests Spring | `./mvnw clean package` | 4 tests, 0 échec |
| Tests Express | `npm test` | 4 tests, 0 échec |
| Tests Laravel | `php artisan test` | 4 tests (18 assertions), 0 échec |
| Contrat identique | `scripts/check_contract.py` | 18 requêtes, mêmes statuts et même JSON normalisé sur les 3 API |
| Limites des conteneurs | `docker inspect`, `/sys/fs/cgroup/cpu.max` | `NanoCpus=500000000`, `Memory=536870912`, `cpu.max = 50000 100000` |
| Droits SQL | `ALTER TABLE` avec le compte applicatif | refusé (`ERROR 1142`) |
| Plan JMeter | `jmeter -n -t jmeter/testplan.jmx ...` | chargé et exécuté en mode non graphique (JMeter 5.6.3) |
| Scripts bash | `koalaman/shellcheck` (Docker) | aucun avertissement |
| Healthchecks | `docker compose ps` | les 4 conteneurs `healthy` |

Le détail du contrôle de contrat du dernier passage est dans `results/smoke/contract_check.txt`.
<!-- CONTROLES:FIN -->

## 4.2 Résultats du test de fumée (smoke, machine non dédiée, N=1, non représentatif)

> **Attention.** Ces tableaux et graphiques viennent du mode `QUICK=1` : 10 s par palier, une seule
> répétition, sur une machine où trois autres projets se construisaient en même temps. Ils prouvent que le
> protocole tourne de bout en bout ; ils ne permettent pas de classer les frameworks.

<!-- RESULTATS_SMOKE:DEBUT -->
<!-- fichier produit par scripts/aggregate.py --mode smoke, ne pas modifier a la main -->
### Resultats mode `smoke` (smoke, machine non dédiée, N=1, non représentatif)

> **Attention : smoke, machine non dédiée, N=1, non représentatif.** Durees de 10 s, une seule repetition, machine partagee avec d'autres builds pendant les mesures. Ces chiffres valident seulement la chaine de mesure ; ils ne permettent aucune conclusion sur les frameworks.

Machine : Intel(R) Core(TM) i7-10510U CPU @ 1.80GHz, 8 threads logiques, 16135 Mo de RAM, Microsoft Windows 11 Pro 10.0.26300. Docker 29.2.0 (8 CPU et 7816 Mo visibles par la VM Docker).

Colonnes : latences en ms ; debit en requetes/s ; CPU en % de la limite de 0,5 CPU (100 % = limite atteinte) ; memoire en Mo ; valeurs = mediane des repetitions (N indique).

#### Scenario lecture (GET /api/products) (smoke, machine non dédiée, N=1, non représentatif)

| API | Users | N | Moy | Med | P90 | P95 | P99 | Debit | Err % | CPU moy | CPU max | Mem moy | Mem pic | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Spring | 10 | 1 | 914.8 | 840.0 | 1498.0 | 1613.6 | 2083.6 | 10.5 | 0.00 | 63.0 | 124.6 | 209.6 | 209.8 | ECHEC |
| Spring | 50 | 1 | 5663.5 | 5451.0 | 8728.8 | 10007.2 | 10744.8 | 7.3 | 0.00 | 62.0 | 122.5 | 216.1 | 216.6 | ECHEC |
| Spring | 100 | 1 | 16009.3 | 21002.0 | 26367.8 | 27393.4 | 29278.9 | 5.1 | 0.00 | 114.5 | 151.8 | 223.4 | 229.3 | ECHEC |
| Spring | 200 | 1 | 16275.3 | 16250.0 | 30004.0 | 30007.0 | 30015.4 | 7.2 | 15.47 | 81.2 | 124.9 | 234.7 | 244.5 | ECHEC |
| Express | 10 | 1 | 208.8 | 193.0 | 322.4 | 392.5 | 691.7 | 47.1 | 0.00 | 69.1 | 127.7 | 40.2 | 41.2 | ECHEC |
| Express | 50 | 1 | 1116.7 | 633.5 | 2246.5 | 4842.5 | 7648.1 | 40.6 | 0.00 | 68.5 | 137.0 | 31.0 | 31.1 | ECHEC |
| Express | 100 | 1 | 2586.6 | 927.0 | 8446.6 | 8877.8 | 9113.5 | 32.3 | 0.00 | 91.9 | 134.4 | 32.9 | 34.4 | ECHEC |
| Express | 200 | 1 | 3454.0 | 1509.0 | 8570.9 | 8804.5 | 8995.3 | 43.9 | 0.00 | 0.0 | 0.0 | 31.4 | 31.4 | ECHEC |
| Laravel | 10 | 1 | 699.8 | 689.0 | 1042.0 | 1122.2 | 1350.3 | 13.9 | 0.00 | 68.9 | 137.5 | 83.8 | 84.0 | ECHEC |
| Laravel | 50 | 1 | 2734.0 | 2865.0 | 3619.3 | 3794.7 | 4285.3 | 15.5 | 0.00 | 78.2 | 122.4 | 84.1 | 84.7 | ECHEC |
| Laravel | 100 | 1 | 4533.9 | 5309.0 | 5790.4 | 5885.2 | 5987.5 | 16.9 | 0.00 | 55.9 | 111.6 | 84.6 | 85.6 | ECHEC |
| Laravel | 200 | 1 | 7934.6 | 8574.0 | 12019.6 | 12633.5 | 13786.9 | 16.7 | 0.00 | 115.2 | 119.5 | 82.7 | 84.4 | ECHEC |
| Artisan* | 10 | 1 | 461.7 | 423.5 | 689.6 | 724.7 | 816.6 | 20.7 | 0.00 | 70.2 | 107.5 | 63.0 | 63.2 | ECHEC |
| Artisan* | 50 | 1 | 2251.2 | 2181.0 | 3216.7 | 3321.3 | 3454.2 | 19.9 | 0.00 | 104.0 | 125.2 | 63.3 | 63.7 | ECHEC |
| Artisan* | 100 | 1 | 4630.8 | 5579.0 | 6479.4 | 6604.6 | 6894.0 | 16.4 | 0.00 | 76.1 | 114.2 | 63.3 | 63.6 | ECHEC |
| Artisan* | 200 | 1 | 7903.9 | 8042.5 | 12015.5 | 13703.8 | 13921.5 | 18.1 | 0.00 | 71.9 | 104.2 | 63.2 | 63.3 | ECHEC |

Seuils du verdict : 10 utilisateurs, moy < 200 ms, aucun 5xx ; 50 utilisateurs, moy < 300 ms, erreurs < 1 % ; 100 utilisateurs, moy < 500 ms, erreurs < 2 % (indicatif) ; 200 utilisateurs, moy < 500 ms, erreurs < 2 %. CPU moy et max : docker stats. *Artisan = Laravel sur php artisan serve (serveur de dev).

#### Scenario ecriture (POST puis PUT puis DELETE) (smoke, machine non dédiée, N=1, non représentatif)

| API | Users | N | Moy | Med | P90 | P95 | P99 | Debit | Err % | CPU moy | CPU max | Mem moy | Mem pic | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Spring | 10 | 1 | 6488.4 | 6527.5 | 9164.5 | 9180.5 | 9219.3 | 1.5 | 0.00 | 62.5 | 124.4 | 239.6 | 239.9 | ECHEC |
| Spring | 50 | 1 | 7273.2 | 7002.0 | 11881.0 | 13126.0 | 16043.7 | 5.2 | 0.00 | 84.6 | 130.8 | 246.3 | 248.1 | ECHEC |
| Spring | 100 | 1 | 7958.2 | 7505.0 | 13078.8 | 13414.8 | 15252.1 | 9.0 | 0.00 | 95.4 | 143.2 | 249.6 | 254.3 | ECHEC |
| Spring | 200 | 1 | 14927.6 | 15400.0 | 23472.6 | 24516.0 | 25359.0 | 8.2 | 0.00 | 121.0 | 131.9 | 255.6 | 257.6 | ECHEC |
| Express | 10 | 1 | 379.1 | 325.5 | 659.9 | 842.8 | 1033.8 | 25.4 | 0.00 | 87.8 | 129.3 | 31.8 | 32.0 | ECHEC |
| Express | 50 | 1 | 1693.0 | 1699.0 | 2349.0 | 2560.0 | 2718.9 | 27.0 | 0.00 | 0.0 | 0.0 | 31.4 | 31.4 | ECHEC |
| Express | 100 | 1 | 2897.2 | 2536.0 | 4534.3 | 6805.7 | 7913.1 | 27.5 | 0.00 | 53.6 | 107.3 | 31.9 | 32.1 | ECHEC |
| Express | 200 | 1 | 4858.0 | 4406.5 | 9119.0 | 9189.0 | 9296.2 | 33.4 | 0.00 | 76.5 | 122.6 | 34.3 | 35.8 | ECHEC |
| Laravel | 10 | 1 | 636.9 | 583.0 | 1019.8 | 1208.8 | 1441.5 | 15.1 | 0.00 | 54.1 | 108.1 | 80.3 | 80.7 | ECHEC |
| Laravel | 50 | 1 | 3396.7 | 3426.5 | 4183.9 | 4345.6 | 4524.3 | 12.2 | 0.00 | 83.4 | 126.1 | 80.1 | 81.7 | ECHEC |
| Laravel | 100 | 1 | 6930.3 | 7992.0 | 9632.4 | 9901.9 | 10434.2 | 10.3 | 0.00 | 85.8 | 138.2 | 80.6 | 81.6 | ECHEC |
| Laravel | 200 | 1 | 11429.5 | 12851.5 | 16207.4 | 16520.6 | 16695.7 | 10.8 | 0.00 | 102.4 | 148.8 | 81.6 | 83.4 | ECHEC |
| Artisan* | 10 | 1 | 677.3 | 591.0 | 1259.0 | 1343.8 | 1430.5 | 13.9 | 0.00 | 65.4 | 102.0 | 64.9 | 65.4 | ECHEC |
| Artisan* | 50 | 1 | 3675.8 | 3659.5 | 5101.0 | 5484.2 | 5602.9 | 11.5 | 0.00 | 65.2 | 101.5 | 64.9 | 65.2 | ECHEC |
| Artisan* | 100 | 1 | 6268.6 | 6972.0 | 7753.2 | 8012.9 | 8138.7 | 11.5 | 0.00 | 73.4 | 105.8 | 65.2 | 65.4 | ECHEC |
| Artisan* | 200 | 1 | 7690.5 | 8390.0 | 14095.6 | 15099.3 | 15313.3 | 18.1 | 0.00 | 73.2 | 103.1 | 65.4 | 65.8 | ECHEC |

Seuils du verdict : 10 utilisateurs, moy < 200 ms, aucun 5xx ; 50 utilisateurs, moy < 300 ms, erreurs < 1 % ; 100 utilisateurs, moy < 500 ms, erreurs < 2 % (indicatif) ; 200 utilisateurs, moy < 500 ms, erreurs < 2 %. CPU moy et max : docker stats. *Artisan = Laravel sur php artisan serve (serveur de dev).

#### Detail par type de requete (scenario ecriture) (smoke, machine non dédiée, N=1, non représentatif)

| API | Users | Requete | Echantillons | Moy | P95 | P99 | Debit | Erreurs % | Verdict |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| Spring | 10 | POST | 10 | 3962.7 | 4381.4 | 4449.1 | 0.7 | 0.00 | ECHEC |
| Spring | 10 | PUT | 10 | 9014.2 | 9206.0 | 9224.4 | 0.7 | 0.00 | ECHEC |
| Spring | 50 | DELETE | 17 | 11212.5 | 13088.6 | 13132.1 | 0.8 | 0.00 | ECHEC |
| Spring | 50 | POST | 50 | 6170.6 | 11017.3 | 15324.8 | 2.4 | 0.00 | ECHEC |
| Spring | 50 | PUT | 39 | 6969.5 | 13498.7 | 15783.9 | 1.9 | 0.00 | ECHEC |
| Spring | 100 | DELETE | 3 | 6826.3 | 7404.1 | 7476.8 | 0.2 | 0.00 | ECHEC |
| Spring | 100 | POST | 100 | 8107.5 | 13512.4 | 15373.2 | 5.9 | 0.00 | ECHEC |
| Spring | 100 | PUT | 50 | 7727.4 | 10922.1 | 12493.9 | 2.9 | 0.00 | ECHEC |
| Spring | 200 | POST | 200 | 15596.0 | 24556.4 | 25415.9 | 7.3 | 0.00 | ECHEC |
| Spring | 200 | PUT | 25 | 9580.3 | 17541.2 | 17705.0 | 0.9 | 0.00 | ECHEC |
| Express | 10 | DELETE | 77 | 318.8 | 546.8 | 812.3 | 8.0 | 0.00 | ECHEC |
| Express | 10 | POST | 87 | 381.4 | 692.3 | 849.1 | 9.1 | 0.00 | ECHEC |
| Express | 10 | PUT | 80 | 434.6 | 1030.0 | 1187.7 | 8.3 | 0.00 | ECHEC |
| Express | 50 | DELETE | 50 | 1114.1 | 1404.2 | 1534.1 | 5.9 | 0.00 | ECHEC |
| Express | 50 | POST | 100 | 1924.3 | 2687.1 | 2739.6 | 11.7 | 0.00 | ECHEC |
| Express | 50 | PUT | 81 | 1765.0 | 2061.0 | 2142.6 | 9.5 | 0.00 | ECHEC |
| Express | 100 | DELETE | 72 | 1739.3 | 2320.2 | 2424.3 | 5.9 | 0.00 | ECHEC |
| Express | 100 | POST | 155 | 3532.2 | 7424.0 | 7974.4 | 12.7 | 0.00 | ECHEC |
| Express | 100 | PUT | 107 | 2756.3 | 3907.0 | 3998.1 | 8.8 | 0.00 | ECHEC |
| Express | 200 | DELETE | 51 | 1754.4 | 3012.5 | 3117.5 | 4.1 | 0.00 | ECHEC |
| Express | 200 | POST | 243 | 6254.9 | 9225.9 | 9318.0 | 19.5 | 0.00 | ECHEC |
| Express | 200 | PUT | 122 | 3372.9 | 4950.9 | 5009.9 | 9.8 | 0.00 | ECHEC |
| Laravel | 10 | DELETE | 49 | 535.7 | 963.8 | 1180.6 | 4.7 | 0.00 | ECHEC |
| Laravel | 10 | POST | 57 | 720.9 | 1292.0 | 1556.4 | 5.5 | 0.00 | ECHEC |
| Laravel | 10 | PUT | 51 | 640.4 | 1132.0 | 1369.0 | 4.9 | 0.00 | ECHEC |
| Laravel | 50 | DELETE | 48 | 3222.2 | 3812.5 | 3939.2 | 3.8 | 0.00 | ECHEC |
| Laravel | 50 | POST | 54 | 2961.4 | 3935.6 | 4430.3 | 4.3 | 0.00 | ECHEC |
| Laravel | 50 | PUT | 50 | 4034.2 | 4406.1 | 4576.8 | 4.0 | 0.00 | ECHEC |
| Laravel | 100 | DELETE | 10 | 9498.8 | 10012.2 | 10013.6 | 0.5 | 0.00 | ECHEC |
| Laravel | 100 | POST | 100 | 5249.3 | 8304.9 | 8628.6 | 5.3 | 0.00 | ECHEC |
| Laravel | 100 | PUT | 85 | 8605.7 | 10074.2 | 10722.4 | 4.5 | 0.00 | ECHEC |
| Laravel | 200 | DELETE | 5 | 16515.2 | 16704.2 | 16706.4 | 0.2 | 0.00 | ECHEC |
| Laravel | 200 | POST | 200 | 10078.9 | 15835.6 | 16140.7 | 7.7 | 0.00 | ECHEC |
| Laravel | 200 | PUT | 77 | 14607.4 | 16684.0 | 16822.0 | 3.0 | 0.00 | ECHEC |
| Artisan* | 10 | DELETE | 49 | 714.0 | 1347.6 | 1417.1 | 4.6 | 0.00 | ECHEC |
| Artisan* | 10 | POST | 50 | 654.9 | 1147.9 | 1300.2 | 4.7 | 0.00 | ECHEC |
| Artisan* | 10 | PUT | 50 | 663.7 | 1369.8 | 1437.6 | 4.7 | 0.00 | ECHEC |
| Artisan* | 50 | DELETE | 36 | 2397.1 | 3045.5 | 3239.1 | 3.0 | 0.00 | ECHEC |
| Artisan* | 50 | POST | 50 | 4236.6 | 5554.6 | 5606.9 | 4.2 | 0.00 | ECHEC |
| Artisan* | 50 | PUT | 50 | 4035.7 | 5233.1 | 5481.7 | 4.2 | 0.00 | ECHEC |
| Artisan* | 100 | DELETE | 10 | 7124.6 | 7664.0 | 7728.8 | 0.6 | 0.00 | ECHEC |
| Artisan* | 100 | POST | 100 | 5491.7 | 8051.5 | 8136.4 | 5.9 | 0.00 | ECHEC |
| Artisan* | 100 | PUT | 85 | 7081.8 | 7970.4 | 8134.9 | 5.0 | 0.00 | ECHEC |
| Artisan* | 200 | DELETE | 28 | 9262.4 | 11224.1 | 14200.7 | 1.5 | 0.00 | ECHEC |
| Artisan* | 200 | POST | 200 | 7116.6 | 15257.1 | 15332.4 | 10.7 | 0.00 | ECHEC |
| Artisan* | 200 | PUT | 110 | 8333.8 | 14605.1 | 14969.0 | 5.9 | 0.00 | ECHEC |

#### Controles : injecteur JMeter, MySQL, etat de la base, logs (smoke, machine non dédiée, N=1, non représentatif)

| API | Scen. | Users | JMeter moy (% hote) | JMeter max | Hote moy (%) | API cgroup (% limite) | MySQL (% coeur) | Lignes apres | Lignes attendues | ERROR | OOM |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Spring | crud | 10 | 2.5 | 11.8 | 100.0 | 99.0 | 2.7 | 13 | 13 | 0 | non |
| Spring | crud | 50 | 2.8 | 12.4 | 100.0 | 96.9 | 18.1 | 36 | 36 | 0 | non |
| Spring | crud | 100 | 3.6 | 14.4 | 100.0 | 99.2 | 30.5 | 100 | 100 | 0 | non |
| Spring | crud | 200 | 4.5 | 31.8 | 100.0 | 100.3 | 20.2 | 203 | 203 | 0 | non |
| Express | crud | 10 | 7.4 | 24.7 | 100.0 | 52.9 | 37.9 | 13 | 13 | 0 | non |
| Express | crud | 50 | 10.8 | 30.3 | 100.0 | 50.0 | 78.1 | 53 | 53 | 0 | non |
| Express | crud | 100 | 5.1 | 9.3 | 100.0 | 96.5 | 21.2 | 86 | 86 | 0 | non |
| Express | crud | 200 | 7.8 | 17.0 | 100.0 | 98.4 | 32.6 | 195 | 195 | 0 | non |
| Laravel | crud | 10 | 4.8 | 14.1 | 97.1 | 73.0 | 26.9 | 11 | 11 | 0 | non |
| Laravel | crud | 50 | 4.7 | 14.2 | 100.0 | 85.3 | 34.9 | 9 | 9 | 0 | non |
| Laravel | crud | 100 | 3.8 | 15.2 | 100.0 | 98.1 | 30.0 | 93 | 93 | 0 | non |
| Laravel | crud | 200 | 3.6 | 14.8 | 100.0 | 100.8 | 45.7 | 198 | 198 | 0 | non |
| Artisan* | crud | 10 | 5.6 | 16.9 | 92.5 | 94.9 | 33.8 | 4 | 4 | 0 | non |
| Artisan* | crud | 50 | 4.3 | 13.3 | 96.5 | 92.9 | 20.7 | 17 | 17 | 0 | non |
| Artisan* | crud | 100 | 3.5 | 12.3 | 97.2 | 82.2 | 30.8 | 93 | 93 | 0 | non |
| Artisan* | crud | 200 | 4.6 | 15.2 | 89.9 | 86.7 | 34.2 | 175 | 175 | 0 | non |
| Spring | read | 10 | 4.0 | 12.8 | 99.8 | 66.9 | 29.9 | 3 | 3 | 0 | non |
| Spring | read | 50 | 9.0 | 52.7 | 97.9 | 68.8 | 3.0 | 3 | 3 | 0 | non |
| Spring | read | 100 | 2.2 | 14.8 | 99.9 | 100.8 | 5.7 | 3 | 3 | 0 | non |
| Spring | read | 200 | 2.6 | 19.9 | 100.0 | 87.8 | 25.0 | 3 | 3 | 0 | non |
| Express | read | 10 | 4.9 | 10.1 | 100.0 | 79.6 | 4.8 | 3 | 3 | 0 | non |
| Express | read | 50 | 4.5 | 6.0 | 100.0 | 51.8 | 26.6 | 3 | 3 | 0 | non |
| Express | read | 100 | 6.0 | 15.2 | 100.0 | 90.7 | 7.2 | 3 | 3 | 0 | non |
| Express | read | 200 | 10.5 | 20.0 | 100.0 | 46.8 | 6.5 | 3 | 3 | 0 | non |
| Laravel | read | 10 | 4.4 | 10.2 | 100.0 | 79.0 | 26.7 | 3 | 3 | 0 | non |
| Laravel | read | 50 | 4.0 | 10.3 | 100.0 | 87.1 | 12.8 | 3 | 3 | 0 | non |
| Laravel | read | 100 | 4.7 | 19.5 | 99.7 | 98.6 | 30.6 | 3 | 3 | 0 | non |
| Laravel | read | 200 | 5.2 | 26.6 | 98.9 | 100.4 | 37.5 | 3 | 3 | 0 | non |
| Artisan* | read | 10 | 4.0 | 7.7 | 90.8 | 98.9 | 16.5 | 3 | 3 | 0 | non |
| Artisan* | read | 50 | 4.6 | 11.3 | 95.1 | 96.6 | 14.5 | 3 | 3 | 0 | non |
| Artisan* | read | 100 | 4.4 | 14.0 | 97.2 | 97.3 | 11.5 | 3 | 3 | 0 | non |
| Artisan* | read | 200 | 3.5 | 9.8 | 93.7 | 101.8 | 9.9 | 3 | 3 | 0 | non |

Lignes attendues = 3 + POST reussis - DELETE reussis : en fin de test le planificateur JMeter interrompt des chaines POST, PUT, DELETE en cours, il reste donc des lignes. Si les deux colonnes sont egales, aucune ligne n'a ete perdue ni dupliquee. La base est remise a 3 lignes apres chaque test. CPU API cgroup = compteur usage_usec du conteneur sur la fenetre du test (valeur exacte, contrairement a docker stats qui peut depasser 100 % de la limite) ; n/d si non releve.

#### Temps jusqu'a l'etat healthy apres demarrage du conteneur (smoke, machine non dédiée, N=1, non représentatif)

| Framework | Mesures | Mediane (s) | Min (s) | Max (s) |
|---|---:|---:|---:|---:|
| express | 1 | 12 | 12 | 12 |
| laravel | 1 | 20 | 20 | 20 |
| laravel_artisan | 1 | 12 | 12 | 12 |
| spring | 1 | 258 | 258 | 258 |

Resolution : 1 s (sondage de docker inspect), intervalle du healthcheck : 5 s, donc la valeur surestime le demarrage reel de 0 a 5 s.


![crud_cpu](charts/smoke/crud_cpu.png)
![crud_debit](charts/smoke/crud_debit.png)
![crud_erreurs](charts/smoke/crud_erreurs.png)
![crud_latence](charts/smoke/crud_latence.png)
![crud_memoire](charts/smoke/crud_memoire.png)
![read_cpu](charts/smoke/read_cpu.png)
![read_debit](charts/smoke/read_debit.png)
![read_erreurs](charts/smoke/read_erreurs.png)
![read_latence](charts/smoke/read_latence.png)
![read_memoire](charts/smoke/read_memoire.png)
<!-- RESULTATS_SMOKE:FIN -->

**Ce que ce passage smoke permet de dire (et ce qu'il ne permet pas).** Tous les verdicts sont « ECHEC », y
compris à 10 utilisateurs : pendant ces mesures le CPU de l'hôte relevé par JMeter était à 100 % presque tout le
temps, à cause des autres builds. Les latences absolues sont donc sans valeur. Ce qui est vérifié en revanche :

- la chaîne complète tourne pour les 4 séries (32 tests) et produit les `.jtl`, les relevés de ressources, les
  logs, les tableaux de bord et ce rapport ;
- aucune erreur applicative : 0 ligne ERROR dans les logs, aucun OOM, 0 % d'erreur partout sauf Spring en
  lecture à 200 utilisateurs (15,5 % d'erreurs, avec un P95 de 30 007 ms qui correspond exactement au délai de
  réponse de 30 s du plan : ce sont des expirations côté JMeter, pas des 5xx) ;
- l'intégrité des écritures : le nombre de lignes après chaque test vaut exactement 3 + POST réussis - DELETE
  réussis dans les 32 tests (y compris artisan serve dans ce passage, alors qu'au premier passage il avait
  exécuté 59 POST abandonnés par JMeter, voir annexe 7.3) ;
- l'injecteur n'était pas le goulot : CPU moyen de JMeter entre 2 et 11 % de l'hôte selon les tests ;
- la mémoire est stable et loin de la limite : environ 210 à 260 Mo pour Spring, 31 à 41 Mo pour Express,
  80 à 86 Mo pour Laravel FPM (10 workers) ;
- le démarrage de Spring sous 0,5 CPU est très long sur cette machine (258 s jusqu'à healthy, contre 12 s pour
  Express et 20 s pour Laravel) ; c'est l'écart le plus net du passage, mais il devra être remesuré à froid sur
  la machine calme.

Les écarts de latence et de débit entre frameworks visibles ci-dessus (par exemple Express devant les autres)
ne sont pas interprétables : N=1, 10 s par palier et une charge parasite qui varie d'un test à l'autre.

## 4.3 Protocole complet (non exécuté dans cette version)

Je n'ai pas lancé le protocole complet (environ 4 h, ou 1 h 30 avec `REPEATS=1`). Ma machine est utilisée
pour d'autres projets en même temps (une quinzaine de conteneurs Docker, CPU déjà autour de 75 % à vide) : un
run complet dans ces conditions aurait donné des chiffres aussi bruités que le smoke, pour beaucoup plus de
temps. Les conclusions de la partie 6 s'appuient donc uniquement sur le passage smoke, avec les précautions
indiquées.

Tout est prêt pour le refaire sur une machine calme :

1. Fermer les autres applications et conteneurs gourmands, brancher le portable sur secteur.
2. Lancer **`./scripts/run_all.sh`** depuis la racine du lab (`REPEATS=1` pour la version courte). Le script
   empêche la mise en veille pendant le run.
3. Le script termine par `python scripts/aggregate.py --mode full`, qui écrit `results/full/summary.csv`,
   `docs/results_full.md`, les graphiques de `docs/charts/full/` et **remplace automatiquement la section
   ci-dessous**. Ensuite `./scripts/maintainability.sh full` met à jour la section 5.3, et la commande pandoc de
   l'annexe régénère le PDF.

<!-- RESULTATS_FULL:DEBUT -->
*Section vide : le protocole complet n'a pas encore été exécuté.*
<!-- RESULTATS_FULL:FIN -->

# 5. Analyse critique

Cette section donne le cadre d'interprétation. Les explications ci-dessous sont des mécanismes connus des trois
plateformes. Je les compare aux tendances du passage smoke dans la partie 6, en gardant en tête que ces mesures
sont indicatives.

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
- **Valeurs de docker stats** : la mesure est instantanée et sur Docker Desktop elle dépasse parfois la limite
  (j'ai vu 107 % d'un cœur pour Spring pendant son démarrage alors que `cpu.max` vaut bien 0,5 CPU, et lors du
  premier passage smoke des moyennes jusqu'à 122 % de la limite). Comme une moyenne au-dessus de 100 % est
  physiquement impossible avec le quota CFS, j'ai ajouté une deuxième mesure : `collect_stats.sh` relève aussi
  le compteur `usage_usec` du cgroup de l'API, et `aggregate.py` en déduit le CPU réellement consommé sur la
  fenêtre du test (colonne « CPU API cgroup »). Sur un essai de validation à 20 utilisateurs sur Laravel, docker
  stats donnait 52 % de moyenne (max 105 %) et le compteur cgroup 76 % : les deux mesures divergent nettement
  sur des tests courts. Pour le rapport final je retiens le compteur cgroup, docker stats servant pour la
  mémoire et pour l'allure de la courbe. Limite : sur la machine chargée l'intervalle réel entre deux relevés
  monte à 4 ou 5 s (docker stats et docker exec sont lents), et le `docker exec` toutes les 2 s coûte un peu de
  CPU dans le conteneur de l'API (de l'ordre de quelques millisecondes par relevé).

## 5.3 Maintenabilité

<!-- MAINTENABILITE:DEBUT -->
<!-- fichier produit par scripts/maintainability.sh smoke le 2026-12-14 08:46 UTC -->
| Critere | Spring Boot | Express.js | Laravel |
|---|---:|---:|---:|
| Lignes de code applicatif (non vides) | 294 | 146 | 182 |
| Lignes Dockerfile et configuration serveur | 20 | 13 | 101 |
| Dependances embarquees (jars, paquets npm, paquets composer) | 58 | 74 | 77 |
| Taille de l'image, contenu compresse (Mo, docker image inspect) | 126 | 64 | 69 |
| Taille de l'image sur disque (docker image ls) | 400MB | 254MB | 284MB |
| Build sans cache (s) | non mesure | non mesure | non mesure |
| Demarrage jusqu'a healthy, mediane (s, mode smoke) | 258 | 12 | 20 |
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

## 6.1 Ce que le lab montre de manière solide

- La chaîne de mesure est complète et reproductible en une commande, avec des garde-fous : contrat vérifié
  (mêmes réponses JSON sur les trois API), base remise à zéro et contrôlée, une API à la fois, échauffement,
  rotation de l'ordre, CPU de l'injecteur relevé.
- Plusieurs pièges du sujet faussent complètement une comparaison s'ils ne sont pas corrigés : artisan serve,
  identifiants PUT et DELETE fixes, durée JMeter ignorée, stats prises une seule fois après le test.
- Aucune perte ni duplication d'écriture sur les 32 tests, aucune erreur applicative, aucun OOM.

## 6.2 Tendances observées (smoke, indicatif)

Les valeurs absolues du smoke ne valent rien (machine saturée, N=1, 10 s par palier), et tous les verdicts sont
en échec pour cette raison. Mais certaines tendances reviennent dans **tous** les paliers et dans les deux
scénarios, alors que la charge parasite variait d'un test à l'autre. Je les retiens comme indicatives :

| Observation | Valeurs smoke | Fiabilité |
|---|---|---|
| Express a le meilleur débit et la plus faible latence | lecture à 10 utilisateurs : 47,1 req/s et 209 ms, contre 13,9 req/s (Laravel) et 10,5 req/s (Spring) ; même ordre aux 8 paliers | moyenne : ordre constant, écarts exacts non fiables |
| Spring est le plus lent sous 0,5 CPU | lecture à 200 utilisateurs : 15,5 % d'expirations à 30 s ; écriture à 10 utilisateurs : 6,5 s en moyenne | faible : 10 s par palier ne laissent pas le JIT chauffer, la JVM est désavantagée |
| Mémoire : Express < Laravel < Spring | 31 à 41 Mo, 80 à 86 Mo, 210 à 260 Mo | bonne : la mémoire dépend peu de la charge CPU parasite |
| Démarrage : Spring beaucoup plus long | 258 s jusqu'à healthy, contre 12 s (Express) et 20 s (Laravel) | moyenne : N=1, mais écart d'un facteur 10 |
| artisan serve n'est pas plus lent que FPM dans ce passage | lecture à 10 utilisateurs : 20,7 req/s contre 13,9 req/s | faible ; le vrai problème d'artisan est ailleurs (voir ci-dessous) |

Ces tendances sont cohérentes avec la partie 5.1 : Node traite les entrées-sorties MySQL sans bloquer et a le
plus petit coût par requête ; la JVM paie son démarrage, sa mémoire fixe et son JIT, ce qui pèse lourd avec un
demi-CPU et des paliers courts ; PHP-FPM réamorce Laravel à chaque requête. Avec des paliers longs, la JVM
pourrait rattraper une partie de son retard une fois le code compilé : c'est le point que le protocole complet
devrait trancher en premier.

Le résultat artisan est contre-intuitif mais s'explique : avec 0,5 CPU, les 10 workers de FPM n'ont pas plus de
calcul disponible qu'un seul processus artisan, et FPM ajoute le passage par nginx. Le défaut d'artisan serve que j'ai réellement constaté n'est pas la vitesse mais la
fiabilité : au premier passage il a exécuté 59 POST après que JMeter les a abandonnés (annexe 7.3). Ma
recommandation reste donc de ne jamais l'utiliser hors développement.

## 6.3 Recommandations

- Pour une API légère orientée entrées-sorties avec peu de ressources : **Express**, le meilleur débit et la plus
  faible mémoire dans toutes mes mesures, et le plus simple à empaqueter.
- Pour une équipe Java et un service amené à grossir : **Spring Boot**, pour la robustesse et l'outillage, en
  prévoyant plus de mémoire, plus d'un demi-CPU et un démarrage long (healthchecks avec un `start_period`
  généreux).
- Pour une application métier complète développée vite par une équipe PHP : **Laravel**, servi avec FPM et
  OPcache, jamais avec artisan serve.
- Dans tous les cas, une fois la limite CPU d'une instance atteinte, la mise à l'échelle horizontale
  (plusieurs conteneurs derrière un répartiteur) compte plus que le choix du framework.

Le classement exact (écarts en pourcentage, P95 et P99 en régime établi) reste à confirmer avec le protocole
complet sur une machine dédiée (partie 4.3).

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
- Lors du premier passage smoke, le `reset_db.sh` qui suit le test « artisan serve, écriture, 200 utilisateurs »
  a trouvé 8 lignes au lieu de 3 et a arrêté le protocole. Le serveur de développement, mono-thread, avait
  encore une file de requêtes POST à traiter après l'arrêt de JMeter : elles ont été insérées après le
  TRUNCATE. J'ai ajouté une phase de vidange dans `run_scenario.sh` (attente que le nombre de lignes soit stable
  avant de compter et de remettre la base à zéro, durée notée dans `runs.csv`). Sur le test rejoué, la vidange a
  duré 18 s et la table contenait 203 lignes au lieu des 144 attendues d'après les réponses reçues par JMeter :
  59 POST abandonnés par JMeter ont quand même été exécutés par le serveur. C'est une illustration concrète du
  problème n° 1 du sujet. J'ai ensuite relancé tout le smoke avec les scripts corrigés : les résultats du dépôt
  viennent de ce second passage.
- Pendant ce second passage, le portable est entré en veille (Modern Standby, journal Windows Kernel-Power,
  événements 506 et 507) de 01:08:06 à 02:45:39, en plein milieu du test « Express, lecture, 10 utilisateurs ».
  JMeter a donc duré 1 h 37 pour un test de 10 s, avec une réponse à 5 845 794 ms : ce test est faux. Je l'ai
  sorti des résultats (fichiers conservés dans `results/smoke/standby/` comme trace) et je l'ai rejoué seul
  (échauffement puis test, Express seul démarré). Pour éviter que cela se reproduise, `run_all.sh` lance
  maintenant `scripts/keep_awake.ps1` sous Windows (demande à Windows de ne pas se mettre en veille tant que le
  protocole tourne, sans modifier aucun réglage) et `run_scenario.sh` signale dans `logs/<mode>/anomalies.txt`
  tout test dont la durée réelle de JMeter dépasse nettement la durée prévue (colonne `jmeter_wall_s` de
  `runs.csv`). Sous Linux il faut lancer `systemd-inhibit ./scripts/run_all.sh`.
- Après la veille, l'agrégation a planté dans matplotlib à cause de la valeur aberrante (axe impossible à
  graduer). Une fois le test rejoué elle passe ; j'ai aussi rendu les graphiques non bloquants pour que les
  tableaux soient toujours écrits.
- Autre preuve que `docker stats` n'est pas fiable ici : plusieurs relevés d'Express à pleine charge valent
  0,00 % alors que le compteur cgroup montre une consommation réelle sur la même fenêtre. Le graphique de CPU
  utilise donc le compteur cgroup quand il existe.
- `docker stats` donnait des CPU moyens supérieurs à la limite : ajout de la mesure par compteur cgroup (voir 5.2).
- Temps de build relevés pendant le lab (images de base en partie déjà en cache, machine très chargée, donc à
  titre indicatif seulement) : Spring 629 s, Express 103 s, Laravel 1128 s. Pour une mesure propre :
  `BUILD_NO_CACHE=1 ./scripts/maintainability.sh full` sur la machine dédiée.
