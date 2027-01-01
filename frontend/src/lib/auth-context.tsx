"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  apiRequest,
  getStoredRefreshToken,
  getStoredToken,
  setStoredTokens,
} from "./api";

export interface AuthUser {
  id: number;
  organization_id: number;
  full_name: string;
  email: string;
  role: string;
  department: string;
  is_active: boolean;
  mfa_enabled: boolean;
  permissions: string[];
  last_login?: string | null;
  created_at: string;
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  hasPermission: (code: string) => boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    full_name: string;
    email: string;
    password: string;
    role: string;
    department: string;
    organization_name?: string;
  }) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await apiRequest<AuthUser>("/auth/me");
      setUser(me);
    } catch {
      setStoredTokens(null, null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const hasPermission = useCallback(
    (code: string) => {
      if (!user) return false;
      const perms = user.permissions || [];
      return perms.includes("*") || perms.includes(code);
    },
    [user]
  );

  const login = useCallback(async (email: string, password: string) => {
    const data = await apiRequest<{
      access_token: string;
      refresh_token: string;
      user: AuthUser;
    }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setStoredTokens(data.access_token, data.refresh_token);
    setUser(data.user);
  }, []);

  const register = useCallback(
    async (payload: {
      full_name: string;
      email: string;
      password: string;
      role: string;
      department: string;
      organization_name?: string;
    }) => {
      const data = await apiRequest<{
        access_token: string;
        refresh_token: string;
        user: AuthUser;
      }>("/auth/register", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setStoredTokens(data.access_token, data.refresh_token);
      setUser(data.user);
    },
    []
  );

  const logout = useCallback(async () => {
    const refreshToken = getStoredRefreshToken();
    try {
      if (getStoredToken()) {
        await apiRequest("/auth/logout", {
          method: "POST",
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
      }
    } catch {
      // clear local session even if backend token already expired
    } finally {
      setStoredTokens(null, null);
      setUser(null);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, loading, hasPermission, login, register, logout, refreshUser }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
