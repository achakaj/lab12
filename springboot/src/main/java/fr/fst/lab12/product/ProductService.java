package fr.fst.lab12.product;

import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import jakarta.persistence.EntityManager;

@Service
public class ProductService {

	private final ProductRepository repository;
	private final EntityManager entityManager;

	public ProductService(ProductRepository repository, EntityManager entityManager) {
		this.repository = repository;
		this.entityManager = entityManager;
	}

	@Transactional(readOnly = true)
	public List<Product> findAll() {
		return repository.findAllByOrderByIdAsc();
	}

	@Transactional(readOnly = true)
	public Product findById(Integer id) {
		return repository.findById(id).orElseThrow(ProductNotFoundException::new);
	}

	@Transactional
	public Product create(ProductRequest request) {
		Product product = new Product();
		product.setName(request.name());
		product.setPrice(request.price());
		repository.saveAndFlush(product);
		// relecture pour recuperer created_at calcule par MySQL (INSERT + SELECT comme les autres)
		entityManager.refresh(product);
		return product;
	}

	@Transactional
	public Product update(Integer id, ProductRequest request) {
		Product product = findById(id);
		product.setName(request.name());
		product.setPrice(request.price());
		return product;
	}

	@Transactional
	public void delete(Integer id) {
		if (repository.deleteOne(id) == 0) {
			throw new ProductNotFoundException();
		}
	}
}
