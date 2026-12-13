#!/bin/sh
# Le compte applicatif cree par l'image mysql recoit ALL PRIVILEGES sur la base.
# On le limite au CRUD : les API ne peuvent pas modifier le schema, meme par erreur.
set -e
mysql -uroot -p"$MYSQL_ROOT_PASSWORD" <<SQL
REVOKE ALL PRIVILEGES ON \`$MYSQL_DATABASE\`.* FROM '$MYSQL_USER'@'%';
GRANT SELECT, INSERT, UPDATE, DELETE ON \`$MYSQL_DATABASE\`.* TO '$MYSQL_USER'@'%';
FLUSH PRIVILEGES;
SQL
