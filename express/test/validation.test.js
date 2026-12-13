'use strict';

const test = require('node:test');
const assert = require('node:assert');
const { validateProduct } = require('../src/validation');

test('produit valide accepte', () => {
  assert.strictEqual(validateProduct({ name: 'A', price: 0 }), null);
});

test('nom vide et prix negatif refuses', () => {
  assert.deepStrictEqual(validateProduct({ name: '  ', price: -1 }), {
    name: 'name is required',
    price: 'price must be >= 0',
  });
});

test('prix en chaine refuse', () => {
  assert.deepStrictEqual(validateProduct({ name: 'A', price: '12' }), { price: 'price must be a number' });
});

test('champs manquants', () => {
  assert.deepStrictEqual(validateProduct({}), { name: 'name is required', price: 'price is required' });
});
