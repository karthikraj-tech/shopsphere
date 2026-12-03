import apiClient from "./client";

export async function fetchPublicCategories() {
  const { data } = await apiClient.get("/categories");
  return data.categories;
}

export async function fetchPublicProducts(params = {}) {
  const { data } = await apiClient.get("/products", { params });
  return data;
}

export async function fetchPublicProduct(slug) {
  const { data } = await apiClient.get(`/products/${encodeURIComponent(slug)}`);
  return data.product;
}
