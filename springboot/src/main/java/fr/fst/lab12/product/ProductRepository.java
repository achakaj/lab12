package fr.fst.lab12.product;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository extends JpaRepository<Product, Integer> {

	List<Product> findAllByOrderByIdAsc();

	// une seule requete DELETE, comme en Express et en Laravel
	@Modifying
	@Query("delete from Product p where p.id = :id")
	int deleteOne(@Param("id") Integer id);
}
