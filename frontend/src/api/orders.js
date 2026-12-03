import apiClient from "./client";

export async function checkoutOrder({
  addressId,
  paymentMethod = "cod",
  idempotencyKey,
  expectedTotalPaise,
  expectedSubtotalPaise,
  expectedItemPrices,
}) {
  const payload = {
    address_id: addressId,
    payment_method: paymentMethod,
  };
  if (expectedTotalPaise !== undefined) {
    payload.expected_total_paise = expectedTotalPaise;
  }
  if (expectedSubtotalPaise !== undefined) {
    payload.expected_subtotal_paise = expectedSubtotalPaise;
  }
  if (expectedItemPrices !== undefined) {
    payload.expected_item_prices = expectedItemPrices;
  }

  const { data } = await apiClient.post("/orders/checkout", payload, {
    headers: { "Idempotency-Key": idempotencyKey },
  });
  return data;
}

export async function fetchMyOrders(params = {}) {
  const { data } = await apiClient.get("/orders", { params });
  return data;
}

export async function fetchMyOrderDetail(orderNumber) {
  const { data } = await apiClient.get(
    `/orders/${encodeURIComponent(orderNumber)}`
  );
  return data;
}

export async function cancelMyOrder(orderNumber, note = "") {
  const { data } = await apiClient.post(
    `/orders/${encodeURIComponent(orderNumber)}/cancel`,
    note ? { note } : {}
  );
  return data;
}
