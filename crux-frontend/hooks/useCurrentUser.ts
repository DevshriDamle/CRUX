"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { authApi, errorMessage, tokenStore, usersApi } from "@/lib/api";
import { toast, useAuthStore } from "@/lib/store";
import type { PrivateUserProfile } from "@/types";

export const ME_QUERY_KEY = ["me"] as const;

/**
 * Fetches the signed-in user and mirrors it into the auth store so non-React
 * code (and components that only need identity) can read it synchronously.
 */
export function useCurrentUser() {
  const { user, status, setUser, setAnonymous } = useAuthStore();
  const hasToken = typeof window !== "undefined" && Boolean(tokenStore.access);

  const query = useQuery({
    queryKey: ME_QUERY_KEY,
    queryFn: usersApi.me,
    enabled: hasToken,
    retry: false,
    staleTime: 60_000,
  });

  useEffect(() => {
    if (!hasToken) {
      setAnonymous();
      return;
    }
    if (query.isSuccess) setUser(query.data);
    if (query.isError) setAnonymous();
  }, [hasToken, query.isSuccess, query.isError, query.data, setUser, setAnonymous]);

  return {
    user: (query.data ?? user) as PrivateUserProfile | null,
    isLoading: hasToken && query.isLoading,
    isAuthenticated: status === "authenticated",
    status,
    refetch: query.refetch,
  };
}

export function useLogin() {
  const queryClient = useQueryClient();
  const setUser = useAuthStore((state) => state.setUser);

  return useMutation({
    mutationFn: async ({ email, password }: { email: string; password: string }) => {
      const tokens = await authApi.login(email, password);
      tokenStore.set(tokens);
      return usersApi.me();
    },
    onSuccess: (user) => {
      setUser(user);
      queryClient.setQueryData(ME_QUERY_KEY, user);
    },
  });
}

export function useRegister() {
  const queryClient = useQueryClient();
  const setUser = useAuthStore((state) => state.setUser);

  return useMutation({
    mutationFn: async (payload: {
      email: string; username: string; full_name: string; password: string;
    }) => {
      const tokens = await authApi.register(payload);
      tokenStore.set(tokens);
      return usersApi.me();
    },
    onSuccess: (user) => {
      setUser(user);
      queryClient.setQueryData(ME_QUERY_KEY, user);
    },
  });
}

export function useLogout() {
  const queryClient = useQueryClient();
  const logout = useAuthStore((state) => state.logout);

  return () => {
    // Best-effort server call; the session is client-side either way.
    authApi.logout().catch(() => undefined);
    logout();
    queryClient.clear();
  };
}

export function useUpdateProfile() {
  const queryClient = useQueryClient();
  const setUser = useAuthStore((state) => state.setUser);

  return useMutation({
    mutationFn: (body: Record<string, unknown>) => usersApi.updateMe(body),
    onSuccess: (user) => {
      setUser(user);
      queryClient.setQueryData(ME_QUERY_KEY, user);
      queryClient.invalidateQueries({ queryKey: ["matches"] });
      toast.success("Profile updated");
    },
    onError: (error) => toast.error(errorMessage(error, "Could not update your profile")),
  });
}
