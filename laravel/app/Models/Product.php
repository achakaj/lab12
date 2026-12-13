<?php

namespace App\Models;

use DateTimeInterface;
use Illuminate\Database\Eloquent\Model;

/**
 * Produit mappe sur la table creee par db/init.sql (aucune migration Laravel).
 */
class Product extends Model
{
    protected $table = 'products';

    // pas de colonne updated_at, created_at est rempli par MySQL
    public $timestamps = false;

    protected $fillable = ['name', 'price'];

    protected $visible = ['id', 'name', 'price', 'created_at'];

    protected function casts(): array
    {
        return [
            'id' => 'integer',
            // le cast decimal renvoie une chaine : float pour avoir un nombre JSON comme Spring et Express
            'price' => 'float',
            'created_at' => 'datetime',
        ];
    }

    // meme format que les deux autres API : 2026-01-01T10:00:00Z
    protected function serializeDate(DateTimeInterface $date): string
    {
        return $date->format('Y-m-d\TH:i:s\Z');
    }
}
