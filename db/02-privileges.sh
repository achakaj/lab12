#!/bin/sh
# Le compte applicatif cree par l'image mysql recoit ALL PRIVILEGES sur la base.
# On le limite au CRUD : les API ne peuvent pas modifier le schema, meme par erreur.
# (l'image accorde les droits sur `products\_db`, d'ou le REVOKE global)
set -e
MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot <<SQL
REVOKE ALL PRIVILEGES, GRANT OPTION FROM '$MYSQL_USER'@'%';
GRANT SELECT, INSERT, UPDATE, DELETE ON \`$MYSQL_DATABASE\`.* TO '$MYSQL_USER'@'%';
FLUSH PRIVILEGES;
SQL
