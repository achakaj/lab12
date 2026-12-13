package fr.fst.lab12;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import fr.fst.lab12.product.ProductController;
import fr.fst.lab12.product.ProductNotFoundException;
import fr.fst.lab12.product.ProductService;

// Tests du contrat d'erreur sans base de donnees
@WebMvcTest(ProductController.class)
class ProductControllerTest {

	@Autowired
	private MockMvc mvc;

	@MockitoBean
	private ProductService service;

	@Test
	void produitInconnuRenvoie404Json() throws Exception {
		when(service.findById(any())).thenThrow(new ProductNotFoundException());
		mvc.perform(get("/api/products/999"))
				.andExpect(status().isNotFound())
				.andExpect(jsonPath("$.error").value("NOT_FOUND"));
	}

	@Test
	void nomVideEtPrixNegatifRefuses() throws Exception {
		mvc.perform(post("/api/products").contentType(MediaType.APPLICATION_JSON)
				.content("{\"name\":\"  \",\"price\":-1}"))
				.andExpect(status().isBadRequest())
				.andExpect(jsonPath("$.error").value("VALIDATION_ERROR"))
				.andExpect(jsonPath("$.fields.name").value("name is required"))
				.andExpect(jsonPath("$.fields.price").value("price must be >= 0"));
	}

	@Test
	void prixEnChaineRefuse() throws Exception {
		mvc.perform(post("/api/products").contentType(MediaType.APPLICATION_JSON)
				.content("{\"name\":\"A\",\"price\":\"12\"}"))
				.andExpect(status().isBadRequest())
				.andExpect(jsonPath("$.fields.price").value("price must be a number"));
	}

	@Test
	void jsonInvalideRefuse() throws Exception {
		mvc.perform(post("/api/products").contentType(MediaType.APPLICATION_JSON).content("{\"name\":"))
				.andExpect(status().isBadRequest())
				.andExpect(jsonPath("$.error").value("BAD_REQUEST"));
	}
}
