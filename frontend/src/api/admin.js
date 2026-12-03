import apiClient from "./client";

export async function fetchAdminCategories() {
  const { data } = await apiClient.get("/admin/categories");
  return data.categories;
}

export async function createAdminCategory(payload) {
  const { data } = await apiClient.post("/admin/categories", payload);
  return data.category;
}

export async function updateAdminCategory(categoryId, payload) {
  const { data } = await apiClient.patch(`/admin/categories/${categoryId}`, payload);
  return data.category;
}

export async function fetchAdminProducts(params = {}) {
  const { data } = await apiClient.get("/admin/products", { params });
  return data;
}

export async function createAdminProduct(payload) {
  const { data } = await apiClient.post("/admin/products", payload);
  return data.product;
}

export async function updateAdminProduct(productId, payload) {
  const { data } = await apiClient.patch(`/admin/products/${productId}`, payload);
  return data.product;
}

export async function adjustAdminProductStock(productId, { delta, reason }) {
  const { data } = await apiClient.post(`/admin/products/${productId}/stock`, {
    delta,
    reason,
  });
  return data.product;
}

export async function fetchAdminLowStock(threshold = 5) {
  const { data } = await apiClient.get("/admin/products/low-stock", {
    params: { threshold },
  });
  return data;
}

export async function fetchAdminOrders(params = {}) {
  const { data } = await apiClient.get("/admin/orders", { params });
  return data;
}

export async function fetchAdminOrderDetail(orderNumber) {
  const { data } = await apiClient.get(
    `/admin/orders/${encodeURIComponent(orderNumber)}`
  );
  return data;
}

export async function updateAdminOrderStatus(orderNumber, payload) {
  const { data } = await apiClient.patch(
    `/admin/orders/${encodeURIComponent(orderNumber)}/status`,
    payload
  );
  return data;
}

export async function fetchAdminAuditLogs(params = {}) {
  const { data } = await apiClient.get("/admin/audit-logs", { params });
  return data;
}
