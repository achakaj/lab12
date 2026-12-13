# API produits, version Laravel (Lab 12)

API Laravel 12 servie par php-fpm et nginx (voir `Dockerfile` et `docker/`). Le schéma vient de `../db/init.sql` :
l'application ne contient aucune migration. Seules les routes API sont chargées (pas de session, pas de cookie).

```bash
composer install
php artisan test     # tests sur SQLite en mémoire
```

Le reste de la documentation est dans le README à la racine du lab.
