<?php

namespace Tests\Feature;

use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use Tests\TestCase;

/**
 * Tests du contrat sur SQLite en memoire. En production le schema vient de db/init.sql :
 * la table est recreee ici uniquement pour les tests (aucune migration dans l'application).
 */
class ProductApiTest extends TestCase
{
    protected function setUp(): void
    {
        parent::setUp();
        Schema::create('products', function (Blueprint $table) {
            $table->increments('id');
            $table->string('name');
            $table->decimal('price', 10, 2);
            $table->timestamp('created_at')->useCurrent();
        });
        DB::table('products')->insert([
            ['name' => 'Produit A', 'price' => 10.99],
            ['name' => 'Produit B', 'price' => 15.49],
            ['name' => 'Produit C', 'price' => 7.25],
        ]);
    }

    public function test_liste_avec_prix_numerique(): void
    {
        $response = $this->getJson('/api/products')->assertOk()->assertJsonCount(3);
        $first = $response->json(0);
        $this->assertSame(['id', 'name', 'price', 'created_at'], array_keys($first));
        $this->assertIsFloat($first['price']);
        $this->assertMatchesRegularExpression('/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/', $first['created_at']);
    }

    public function test_crud_complet(): void
    {
        $id = $this->postJson('/api/products', ['name' => 'Test Prod', 'price' => 12.34])
            ->assertCreated()->json('id');
        $this->putJson("/api/products/{$id}", ['name' => 'Updated Prod', 'price' => 20.00])
            ->assertOk()->assertJsonPath('name', 'Updated Prod');
        $this->deleteJson("/api/products/{$id}")->assertNoContent();
        $this->getJson("/api/products/{$id}")->assertNotFound()->assertExactJson([
            'error' => 'NOT_FOUND', 'message' => 'Product not found',
        ]);
    }

    public function test_validation_meme_format_que_les_autres_api(): void
    {
        $this->postJson('/api/products', ['name' => '  ', 'price' => -1])
            ->assertStatus(400)
            ->assertExactJson([
                'error' => 'VALIDATION_ERROR',
                'message' => 'Validation failed',
                'fields' => ['name' => 'name is required', 'price' => 'price must be >= 0'],
            ]);
        $this->postJson('/api/products', ['name' => 'A', 'price' => '12'])
            ->assertStatus(400)->assertJsonPath('fields.price', 'price must be a number');
    }

    public function test_health(): void
    {
        $this->getJson('/health')->assertOk()->assertExactJson(['status' => 'UP']);
    }
}
