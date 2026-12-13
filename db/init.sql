-- Schema unique partage par les trois API (aucune API ne cree ni ne modifie la table)
-- Execute automatiquement au premier demarrage via /docker-entrypoint-initdb.d,
-- dans la base definie par MYSQL_DATABASE (products_db par defaut).
CREATE TABLE IF NOT EXISTS products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    price DECIMAL(10,2) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT INTO products (name, price) VALUES
    ('Produit A', 10.99),
    ('Produit B', 15.49),
    ('Produit C', 7.25);
