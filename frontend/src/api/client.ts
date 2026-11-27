import axios from "axios";

import { getAccessToken, removeAccessToken } from "../auth/tokenStorage";

export const AUTH_SESSION_EXPIRED_EVENT = "auth:session-expired";

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "/api",
  timeout: 60_000,
});

apiClient.interceptors.request.use((config) => {
  const token = getAccessToken();

  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }

  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (axios.isAxiosError(error) && error.response?.status === 401) {
      const authorization = error.config?.headers?.get?.("Authorization");

      if (authorization) {
        removeAccessToken();
        window.dispatchEvent(new Event(AUTH_SESSION_EXPIRED_EVENT));
      }
    }

    return Promise.reject(error);
  },
);