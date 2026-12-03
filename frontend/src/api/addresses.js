import apiClient from "./client";

export async function fetchAddresses() {
  const { data } = await apiClient.get("/addresses");
  return data.addresses;
}

export async function createAddress(payload) {
  const { data } = await apiClient.post("/addresses", payload);
  return data.address;
}

export async function updateAddress(addressId, payload) {
  const { data } = await apiClient.patch(`/addresses/${addressId}`, payload);
  return data.address;
}

export async function deleteAddress(addressId) {
  const { data } = await apiClient.delete(`/addresses/${addressId}`);
  return data;
}
