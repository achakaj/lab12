#!/bin/sh
# config:cache au demarrage (et non au build) pour prendre les variables d'environnement reelles
set -e
php artisan config:cache --no-ansi
if [ "$(id -u)" = "0" ]; then chown -R www-data:www-data bootstrap/cache storage; fi
exec "$@"
