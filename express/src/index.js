'use strict';

const { createPool } = require('./db');
const { createApp } = require('./app');

// Un seul processus (pas de cluster) : avec 0.5 CPU c'est la configuration equitable
const port = Number(process.env.PORT || 3000);
const pool = createPool();
const app = createApp(pool);

const server = app.listen(port, () => {
  console.log(`express-app demarree sur le port ${port}`);
});

function shutdown() {
  server.close(() => pool.end().finally(() => process.exit(0)));
}
process.on('SIGTERM', shutdown);
process.on('SIGINT', shutdown);
