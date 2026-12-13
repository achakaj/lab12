'use strict';

const express = require('express');
const { validateProduct } = require('./validation');

// created_at au format ISO 8601 sans millisecondes (identique a Spring et Laravel)
function toJson(row) {
  return {
    id: row.id,
    name: row.name,
    price: row.price,
    created_at: row.created_at instanceof Date
      ? row.created_at.toISOString().replace(/\.\d{3}Z$/, 'Z')
      : row.created_at,
  };
}

function notFound(res, message = 'Product not found') {
  return res.status(404).json({ error: 'NOT_FOUND', message });
}

function validationError(res, fields) {
  return res.status(400).json({ error: 'VALIDATION_ERROR', message: 'Validation failed', fields });
}

// id entier strictement positif, sinon 404 comme les autres API
function parseId(raw) {
  return /^[0-9]+$/.test(raw) && Number(raw) <= 2147483647 ? Number(raw) : null;
}

function createApp(pool) {
  const app = express();
  app.disable('x-powered-by');
  app.disable('etag');
  app.use(express.json());

  app.get('/health', async (req, res) => {
    try {
      await pool.query('SELECT 1');
      res.json({ status: 'UP' });
    } catch (err) {
      res.status(503).json({ status: 'DOWN' });
    }
  });

  app.get('/api/products', async (req, res) => {
    const [rows] = await pool.query('SELECT id, name, price, created_at FROM products ORDER BY id');
    res.json(rows.map(toJson));
  });

  app.get('/api/products/:id', async (req, res) => {
    const id = parseId(req.params.id);
    if (id === null) return notFound(res);
    const [rows] = await pool.execute('SELECT id, name, price, created_at FROM products WHERE id = ?', [id]);
    if (rows.length === 0) return notFound(res);
    return res.json(toJson(rows[0]));
  });

  app.post('/api/products', async (req, res) => {
    const fields = validateProduct(req.body);
    if (fields) return validationError(res, fields);
    const [result] = await pool.execute('INSERT INTO products (name, price) VALUES (?, ?)', [req.body.name, req.body.price]);
    // relecture pour obtenir created_at (INSERT + SELECT, comme Spring et Laravel)
    const [rows] = await pool.execute('SELECT id, name, price, created_at FROM products WHERE id = ?', [result.insertId]);
    return res.status(201).json(toJson(rows[0]));
  });

  app.put('/api/products/:id', async (req, res) => {
    const id = parseId(req.params.id);
    if (id === null) return notFound(res);
    const fields = validateProduct(req.body);
    if (fields) return validationError(res, fields);
    const [rows] = await pool.execute('SELECT id, name, price, created_at FROM products WHERE id = ?', [id]);
    if (rows.length === 0) return notFound(res);
    await pool.execute('UPDATE products SET name = ?, price = ? WHERE id = ?', [req.body.name, req.body.price, id]);
    return res.json(toJson({ ...rows[0], name: req.body.name, price: req.body.price }));
  });

  app.delete('/api/products/:id', async (req, res) => {
    const id = parseId(req.params.id);
    if (id === null) return notFound(res);
    const [result] = await pool.execute('DELETE FROM products WHERE id = ?', [id]);
    if (result.affectedRows === 0) return notFound(res);
    return res.status(204).end();
  });

  app.use((req, res) => notFound(res, 'Route not found'));

  // eslint-disable-next-line no-unused-vars
  app.use((err, req, res, next) => {
    if (err.type === 'entity.parse.failed') {
      return res.status(400).json({ error: 'BAD_REQUEST', message: 'Malformed JSON body' });
    }
    console.error(err);
    return res.status(500).json({ error: 'INTERNAL_ERROR', message: 'Internal server error' });
  });

  return app;
}

module.exports = { createApp, toJson };
