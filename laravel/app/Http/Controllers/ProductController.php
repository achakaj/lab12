<?php

namespace App\Http\Controllers;

use App\Models\Product;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Http\Response;
use Illuminate\Support\Facades\Validator;

class ProductController extends Controller
{
    public function index(): JsonResponse
    {
        return response()->json(Product::query()->orderBy('id')->get());
    }

    public function show(string $id): JsonResponse
    {
        $product = $this->find($id);

        return $product ? response()->json($product) : $this->notFound();
    }

    public function store(Request $request): JsonResponse
    {
        if ($error = $this->validatePayload($request)) {
            return $error;
        }
        $product = Product::create($request->only(['name', 'price']));
        // relecture pour obtenir created_at calcule par MySQL (INSERT + SELECT comme les autres)
        $product->refresh();

        return response()->json($product, 201);
    }

    public function update(Request $request, string $id): JsonResponse
    {
        if (! ctype_digit($id)) {
            return $this->notFound();
        }
        if ($error = $this->validatePayload($request)) {
            return $error;
        }
        $product = $this->find($id);
        if (! $product) {
            return $this->notFound();
        }
        $product->fill($request->only(['name', 'price']))->save();

        return response()->json($product);
    }

    public function destroy(string $id): JsonResponse|Response
    {
        // une seule requete DELETE, comme Spring et Express
        $deleted = ctype_digit($id) ? Product::query()->whereKey((int) $id)->delete() : 0;

        return $deleted > 0 ? response()->noContent() : $this->notFound();
    }

    private function find(string $id): ?Product
    {
        return ctype_digit($id) ? Product::find((int) $id) : null;
    }

    private function notFound(): JsonResponse
    {
        return response()->json(['error' => 'NOT_FOUND', 'message' => 'Product not found'], 404);
    }

    /**
     * Memes regles et memes messages que Spring et Express. Renvoie null si le corps est valide.
     */
    private function validatePayload(Request $request): ?JsonResponse
    {
        $raw = $request->getContent();
        if ($raw !== '' && $request->isJson()) {
            json_decode($raw);
            if (json_last_error() !== JSON_ERROR_NONE) {
                return response()->json(['error' => 'BAD_REQUEST', 'message' => 'Malformed JSON body'], 400);
            }
        }

        $validator = Validator::make($request->all(), [
            'name' => ['bail', 'required', 'string', 'max:255'],
            'price' => ['bail', 'required', function (string $attribute, mixed $value, \Closure $fail) {
                // nombre JSON obligatoire : "12" (chaine) est refuse comme dans les autres API
                if (! is_int($value) && ! is_float($value)) {
                    $fail('price must be a number');
                }
            }, 'numeric', 'min:0', 'max:99999999.99'],
        ], [
            'name.required' => 'name is required',
            'name.string' => 'name must be a string',
            'name.max' => 'name must be at most 255 characters',
            'price.required' => 'price is required',
            'price.numeric' => 'price must be a number',
            'price.min' => 'price must be >= 0',
            'price.max' => 'price must be <= 99999999.99',
        ]);

        if ($validator->fails()) {
            $fields = [];
            foreach ($validator->errors()->messages() as $field => $messages) {
                $fields[$field] = $messages[0];
            }

            return response()->json([
                'error' => 'VALIDATION_ERROR',
                'message' => 'Validation failed',
                'fields' => $fields,
            ], 400);
        }

        return null;
    }
}
