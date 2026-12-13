'use strict';

const mysql = require('mysql2/promise');

// Pool de 10 connexions, comme Hikari cote Spring
function createPool() {
  return mysql.createPool({
    host: process.env.DB_HOST || 'localhost',
    port: Number(process.env.DB_PORT || 3306),
    user: process.env.DB_USERNAME || 'lab12',
    password: process.env.DB_PASSWORD || '',
    database: process.env.DB_DATABASE || 'products_db',
    connectionLimit: 10,
    waitForConnections: true,
    // DECIMAL renvoye en nombre JSON et non en chaine
    decimalNumbers: true,
    timezone: 'Z',
  });
}

module.exports = { createPool };
