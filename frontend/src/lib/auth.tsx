import { createContext, useCallback, useContext, useEffect, useState } from "react";
import type { ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";

import * as api from "./api";
import { ApiError } from "./api";

type AuthStatus = "checking" | "authenticated" | "unauthenticated" | "error";
type AuthUser = { id: string; email: string };

interface AuthContextValue {
  status: AuthStatus;
  authenticated: boolean;
  user: AuthUser | null;
  error: string;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  retrySession: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<AuthStatus>("checking");
  const [user, setUser] = useState<AuthUser | null>(null);
  const [error, setError] = useState("");

  const restoreSession = useCallback(async () => {
    setStatus("checking");
    setError("");
    try {
      const session = await api.getSession();
      api.setCsrfToken(session.csrf_token);
      setUser(session.user);
      setStatus("authenticated");
    } catch (sessionError) {
      api.setCsrfToken(null);
      queryClient.clear();
      setUser(null);
      if (sessionError instanceof ApiError && sessionError.status === 401) {
        setStatus("unauthenticated");
        return;
      }
      setError(
        sessionError instanceof Error
          ? sessionError.message
          : "Could not verify the current session",
      );
      setStatus("error");
    }
  }, [queryClient]);

  useEffect(() => {
    void restoreSession();
    function handleUnauthorized() {
      api.setCsrfToken(null);
      queryClient.clear();
      setUser(null);
      setStatus("unauthenticated");
    }
    window.addEventListener(api.AUTH_UNAUTHORIZED_EVENT, handleUnauthorized);
    return () =>
      window.removeEventListener(api.AUTH_UNAUTHORIZED_EVENT, handleUnauthorized);
  }, [queryClient, restoreSession]);

  async function authenticate(
    action: (email: string, password: string) => Promise<api.AuthSession>,
    email: string,
    password: string,
  ) {
    const session = await action(email, password);
    queryClient.clear();
    api.setCsrfToken(session.csrf_token);
    setUser(session.user);
    setError("");
    setStatus("authenticated");
  }

  async function logout() {
    setError("");
    try {
      await api.logout();
      api.setCsrfToken(null);
      queryClient.clear();
      setUser(null);
      setStatus("unauthenticated");
    } catch (logoutError) {
      setError(
        logoutError instanceof Error ? logoutError.message : "Could not log out",
      );
    }
  }

  const value: AuthContextValue = {
    status,
    authenticated: status === "authenticated",
    user,
    error,
    login: (email, password) => authenticate(api.login, email, password),
    register: (email, password) => authenticate(api.register, email, password),
    logout,
    retrySession: restoreSession,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider");
  return context;
}
