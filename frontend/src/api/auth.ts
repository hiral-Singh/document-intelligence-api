import { apiClient } from "./client";
import type {
  LoginRequest,
  RegisterRequest,
  RegisterResponse,
  TokenResponse,
} from "../types/api";

export async function loginUser(credentials: LoginRequest): Promise<TokenResponse> {
  const response = await apiClient.post<TokenResponse>("/auth/login", credentials);
  return response.data;
}

export async function registerUser(
  registration: RegisterRequest,
): Promise<RegisterResponse> {
  const response = await apiClient.post<RegisterResponse>(
    "/auth/register",
    registration,
  );
  return response.data;
}