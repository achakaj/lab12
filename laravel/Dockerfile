# Laravel servi par php-fpm + nginx dans UNE image (supervisord), pour que la limite
# 0.5 CPU / 512M s'applique a toute la pile PHP comme aux deux autres API.
FROM composer:2 AS composer

FROM php:8.4-fpm-alpine
RUN apk add --no-cache nginx supervisor \
 && docker-php-ext-install pdo_mysql opcache \
 && sed -i 's/^worker_processes.*/worker_processes 1;/' /etc/nginx/nginx.conf

# composer copie depuis l'image officielle (absent de l'image php)
COPY --from=composer /usr/bin/composer /usr/bin/composer

WORKDIR /var/www/html
# dependances d'abord (cache Docker), sans scripts car le code n'est pas encore copie
COPY composer.json composer.lock ./
RUN composer install --no-dev --no-scripts --no-autoloader --prefer-dist --no-interaction --no-progress

COPY . .
RUN composer dump-autoload --no-dev --optimize --classmap-authoritative \
 && php artisan package:discover --ansi \
 && php artisan route:cache \
 && chown -R www-data:www-data storage bootstrap/cache

COPY docker/php.ini /usr/local/etc/php/conf.d/zz-lab12.ini
COPY docker/www.conf /usr/local/etc/php-fpm.d/zz-lab12.conf
COPY docker/nginx.conf /etc/nginx/http.d/default.conf
COPY docker/supervisord.conf /etc/supervisord.conf
COPY docker/entrypoint.sh /usr/local/bin/lab12-entrypoint
RUN chmod +x /usr/local/bin/lab12-entrypoint

# pas de session ni de cache en base : seule la table products existe
ENV APP_ENV=production \
    APP_DEBUG=false \
    LOG_CHANNEL=stderr \
    LOG_LEVEL=info \
    DB_CONNECTION=mysql \
    CACHE_STORE=array \
    SESSION_DRIVER=array \
    QUEUE_CONNECTION=sync

EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=3s --start-period=30s --retries=10 \
  CMD wget -qO- http://127.0.0.1:8000/health > /dev/null || exit 1
ENTRYPOINT ["lab12-entrypoint"]
CMD ["supervisord", "-c", "/etc/supervisord.conf"]
