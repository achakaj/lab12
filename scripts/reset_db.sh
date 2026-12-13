#!/usr/bin/env bash
# Remet la table products dans son etat initial (3 lignes, AUTO_INCREMENT a 4).
# TRUNCATE remet aussi le compteur AUTO_INCREMENT a zero.
set -euo pipefail
source "$(dirname "$0")/lib.sh"

SQL="TRUNCATE TABLE products;
INSERT INTO products (name, price) VALUES ('Produit A', 10.99), ('Produit B', 15.49), ('Produit C', 7.25);"

# root est utilise ici car le compte applicatif n'a pas le droit DROP necessaire a TRUNCATE
docker exec -e MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql_lab \
  mysql -uroot "${MYSQL_DATABASE:-products_db}" -e "$SQL"

count="$(docker exec -e MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql_lab \
  mysql -uroot -N -B "${MYSQL_DATABASE:-products_db}" -e 'SELECT COUNT(*) FROM products' | tr -d '\r')"

if [ "$count" != "3" ]; then
  echo "reset_db : $count lignes au lieu de 3" >&2
  exit 1
fi
echo "reset_db : OK (3 lignes)"
