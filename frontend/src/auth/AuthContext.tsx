import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { useNavigate } from "react-router-dom";

import { loginUser, registerUser } from "../api/auth";
import { AUTH_SESSION_EXPIRED_EVENT } from "../api/client";
import type { LoginRequest, RegisterRequest, RegisterResponse } from "../types/api";
import { getAccessToken, removeAccessToken, saveAccessToken } from "./tokenStorage";

type AuthenticationStatus = "initializing" | "authenticated" | "unauthenticated";

interface AuthContextValue {
  status: AuthenticationStatus;
  isAuthenticated: boolean;
  sessionMessage: string | null;
  login: (credentials: LoginRequest) => Promise<void>;
  register: (registration: RegisterRequest) => Promise<RegisterResponse>;
  logout: () => void;
  clearSessionMessage: () => void;
}

interface JwtPayload {
  exp?: number;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

function tokenIsExpired(token: string): boolean {
  try {
    const payloadPart = token.split(".")[1];

    if (!payloadPart) {
      return true;
    }

    const base64 = payloadPart.replace(/-/g, "+").replace(/_/g, "/");
    const padded = base64.padEnd(Math.ceil(base64.length / 4) * 4, "=");
    const payload = JSON.parse(atob(padded)) as JwtPayload;

    return typeof payload.exp !== "number" || payload.exp * 1000 <= Date.now();
  } catch {
    return true;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  const [status, setStatus] = useState<AuthenticationStatus>("initializing");
  const [sessionMessage, setSessionMessage] = useState<string | null>(null);

  useEffect(() => {
    const token = getAccessToken();

    if (!token) {
      setStatus("unauthenticated");
      return;
    }

    if (tokenIsExpired(token)) {
      removeAccessToken();
      setSessionMessage("Your session has expired. Please sign in again.");
      setStatus("unauthenticated");
      return;
    }

    // The API remains authoritative; a protected request returning 401 clears
    // this provisional session through the expiration event below.
    setStatus("authenticated");
  }, []);

  const handleSessionExpiration = useCallback(() => {
    removeAccessToken();
    setStatus("unauthenticated");
    setSessionMessage("Your session has expired. Please sign in again.");
    navigate("/login", { replace: true });
  }, [navigate]);

  useEffect(() => {
    window.addEventListener(AUTH_SESSION_EXPIRED_EVENT, handleSessionExpiration);
    return () => {
      window.removeEventListener(AUTH_SESSION_EXPIRED_EVENT, handleSessionExpiration);
    };
  }, [handleSessionExpiration]);

  const login = useCallback(async (credentials: LoginRequest) => {
    const response = await loginUser(credentials);
    saveAccessToken(response.access_token);
    setSessionMessage(null);
    setStatus("authenticated");
  }, []);

  const register = useCallback(
    (registration: RegisterRequest) => registerUser(registration),
    [],
  );

  const logout = useCallback(() => {
    removeAccessToken();
    setSessionMessage(null);
    setStatus("unauthenticated");
    navigate("/login", { replace: true });
  }, [navigate]);

  const clearSessionMessage = useCallback(() => {
    setSessionMessage(null);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      isAuthenticated: status === "authenticated",
      sessionMessage,
      login,
      register,
      logout,
      clearSessionMessage,
    }),
    [status, sessionMessage, login, register, logout, clearSessionMessage],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }

  return context;
}