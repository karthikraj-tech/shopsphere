import apiClient from "./client";

export async function fetchCart() {
  const { data } = await apiClient.get("/cart");
  return data.cart;
}

export async function addCartItem(productId, quantity = 1) {
  const { data } = await apiClient.post("/cart/items", {
    product_id: productId,
    quantity,
  });
  return data.cart;
}

export async function updateCartItem(productId, quantity) {
  const { data } = await apiClient.patch(`/cart/items/${productId}`, {
    quantity,
  });
  return data.cart;
}

export async function removeCartItem(productId) {
  const { data } = await apiClient.delete(`/cart/items/${productId}`);
  return data.cart;
}

export async function mergeCart(mergeKey, items) {
  const { data } = await apiClient.post(
    "/cart/merge",
    { merge_key: mergeKey, items },
    { headers: { "Idempotency-Key": mergeKey } }
  );
  return data;
}
