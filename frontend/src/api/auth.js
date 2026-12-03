import apiClient from "./client";

export async function registerUser({ name, email, password }) {
  const { data } = await apiClient.post("/auth/register", {
    name,
    email,
    password,
  });
  return data.user;
}

export async function loginUser({ email, password }) {
  const { data } = await apiClient.post("/auth/login", { email, password });
  return data.user;
}

export async function logoutUser() {
  const { data } = await apiClient.post("/auth/logout");
  return data;
}

export async function fetchCurrentUser() {
  const { data } = await apiClient.get("/auth/me");
  return data.user;
}

export async function fetchAdminPing() {
  const { data } = await apiClient.get("/admin/ping");
  return data;
}
