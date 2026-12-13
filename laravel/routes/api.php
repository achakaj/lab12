<?php

use App\Http\Controllers\ProductController;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Route;

// Groupe "api" : pas de session, pas de cookie, pas de CSRF
Route::get('/health', function () {
    try {
        DB::select('SELECT 1');

        return response()->json(['status' => 'UP']);
    } catch (\Throwable $e) {
        return response()->json(['status' => 'DOWN'], 503);
    }
});

Route::prefix('api/products')->controller(ProductController::class)->group(function () {
    Route::get('/', 'index');
    Route::post('/', 'store');
    Route::get('/{id}', 'show');
    Route::put('/{id}', 'update');
    Route::delete('/{id}', 'destroy');
});
