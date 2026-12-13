package fr.fst.lab12.product;

import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

// Corps attendu pour POST et PUT (memes regles et messages que Express et Laravel)
public record ProductRequest(
		@NotBlank(message = "name is required")
		@Size(max = 255, message = "name must be at most 255 characters")
		String name,

		@NotNull(message = "price is required")
		@DecimalMin(value = "0", message = "price must be >= 0")
		@DecimalMax(value = "99999999.99", message = "price must be <= 99999999.99")
		BigDecimal price) {
}
