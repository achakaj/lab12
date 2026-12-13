package fr.fst.lab12.product;

public class ProductNotFoundException extends RuntimeException {

	public ProductNotFoundException() {
		super("Product not found");
	}
}
