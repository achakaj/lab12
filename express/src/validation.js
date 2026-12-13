'use strict';

const MAX_PRICE = 99999999.99;

// Memes regles et memes messages que Spring (Bean Validation) et Laravel
function validateProduct(body) {
  const fields = {};
  const data = body && typeof body === 'object' && !Array.isArray(body) ? body : {};
  const { name, price } = data;

  if (name === undefined || name === null) {
    fields.name = 'name is required';
  } else if (typeof name !== 'string') {
    fields.name = 'name must be a string';
  } else if (name.trim() === '') {
    fields.name = 'name is required';
  } else if (name.length > 255) {
    fields.name = 'name must be at most 255 characters';
  }

  if (price === undefined || price === null) {
    fields.price = 'price is required';
  } else if (typeof price !== 'number' || !Number.isFinite(price)) {
    fields.price = 'price must be a number';
  } else if (price < 0) {
    fields.price = 'price must be >= 0';
  } else if (price > MAX_PRICE) {
    fields.price = 'price must be <= 99999999.99';
  }

  return Object.keys(fields).length === 0 ? null : fields;
}

module.exports = { validateProduct };
