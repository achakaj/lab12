package fr.fst.lab12.web;

import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.servlet.resource.NoResourceFoundException;

import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.exc.MismatchedInputException;

import fr.fst.lab12.product.ProductNotFoundException;

// Format d'erreur commun aux trois API :
// {"error":"VALIDATION_ERROR","message":"Validation failed","fields":{...}}
// {"error":"NOT_FOUND","message":"..."}  {"error":"BAD_REQUEST","message":"Malformed JSON body"}
@RestControllerAdvice
public class ApiExceptionHandler {

	@ExceptionHandler(MethodArgumentNotValidException.class)
	public ResponseEntity<Map<String, Object>> validation(MethodArgumentNotValidException ex) {
		Map<String, String> fields = new LinkedHashMap<>();
		ex.getBindingResult().getFieldErrors()
				.forEach(err -> fields.putIfAbsent(err.getField(), err.getDefaultMessage()));
		return validationResponse(fields);
	}

	@ExceptionHandler(HttpMessageNotReadableException.class)
	public ResponseEntity<Map<String, Object>> unreadable(HttpMessageNotReadableException ex) {
		// type incorrect (ex : price en chaine) : on le traite comme une erreur de validation du champ
		if (ex.getCause() instanceof MismatchedInputException mie && !mie.getPath().isEmpty()) {
			JsonMappingException.Reference ref = mie.getPath().get(0);
			String field = ref.getFieldName();
			if ("price".equals(field)) {
				return validationResponse(Map.of("price", "price must be a number"));
			}
			if ("name".equals(field)) {
				return validationResponse(Map.of("name", "name must be a string"));
			}
		}
		return error(HttpStatus.BAD_REQUEST, "BAD_REQUEST", "Malformed JSON body");
	}

	@ExceptionHandler(ProductNotFoundException.class)
	public ResponseEntity<Map<String, Object>> notFound(ProductNotFoundException ex) {
		return error(HttpStatus.NOT_FOUND, "NOT_FOUND", "Product not found");
	}

	// id non numerique : meme reponse 404 que les autres API
	@ExceptionHandler(MethodArgumentTypeMismatchException.class)
	public ResponseEntity<Map<String, Object>> badId(MethodArgumentTypeMismatchException ex) {
		return error(HttpStatus.NOT_FOUND, "NOT_FOUND", "Product not found");
	}

	@ExceptionHandler(NoResourceFoundException.class)
	public ResponseEntity<Map<String, Object>> noRoute(NoResourceFoundException ex) {
		return error(HttpStatus.NOT_FOUND, "NOT_FOUND", "Route not found");
	}

	@ExceptionHandler(HttpRequestMethodNotSupportedException.class)
	public ResponseEntity<Map<String, Object>> method(HttpRequestMethodNotSupportedException ex) {
		return error(HttpStatus.METHOD_NOT_ALLOWED, "METHOD_NOT_ALLOWED", "Method not allowed");
	}

	private ResponseEntity<Map<String, Object>> validationResponse(Map<String, String> fields) {
		Map<String, Object> body = new LinkedHashMap<>();
		body.put("error", "VALIDATION_ERROR");
		body.put("message", "Validation failed");
		body.put("fields", fields);
		return ResponseEntity.badRequest().body(body);
	}

	private ResponseEntity<Map<String, Object>> error(HttpStatus status, String code, String message) {
		Map<String, Object> body = new LinkedHashMap<>();
		body.put("error", code);
		body.put("message", message);
		return ResponseEntity.status(status).body(body);
	}
}
