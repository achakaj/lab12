package fr.fst.lab12.product;

import java.math.BigDecimal;
import java.time.Instant;

import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.annotation.JsonPropertyOrder;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

// Entite mappee sur la table creee par db/init.sql (ddl-auto=none)
@Entity
@Table(name = "products")
@JsonPropertyOrder({ "id", "name", "price", "created_at" })
public class Product {

	@Id
	@GeneratedValue(strategy = GenerationType.IDENTITY)
	private Integer id;

	@Column(nullable = false, length = 255)
	private String name;

	@Column(nullable = false, precision = 10, scale = 2)
	private BigDecimal price;

	// valeur par defaut fournie par MySQL (CURRENT_TIMESTAMP)
	@Column(name = "created_at", insertable = false, updatable = false)
	@JsonProperty("created_at")
	private Instant createdAt;

	public Integer getId() {
		return id;
	}

	public String getName() {
		return name;
	}

	public void setName(String name) {
		this.name = name;
	}

	public BigDecimal getPrice() {
		return price;
	}

	public void setPrice(BigDecimal price) {
		this.price = price;
	}

	public Instant getCreatedAt() {
		return createdAt;
	}
}
