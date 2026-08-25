"use client";

import { create } from "zustand";

import { tokenStore } from "@/lib/api";
import type { PrivateUserProfile } from "@/types";

interface AuthState {
  user: PrivateUserProfile | null;
  /** Null until the first `/users/me` attempt resolves. */
  status: "loading" | "authenticated" | "anonymous";
  setUser: (user: PrivateUserProfile | null) => void;
  setAnonymous: () => void;
  logout: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  status: "loading",
  setUser: (user) =>
    set({ user, status: user ? "authenticated" : "anonymous" }),
  setAnonymous: () => set({ user: null, status: "anonymous" }),
  logout: () => {
    tokenStore.clear();
    set({ user: null, status: "anonymous" });
  },
}));

// ── TOASTS ────────────────────────────────────────────────────
export type ToastVariant = "success" | "error" | "info";

export interface Toast {
  id: number;
  message: string;
  variant: ToastVariant;
}

interface ToastState {
  toasts: Toast[];
  push: (message: string, variant?: ToastVariant) => void;
  dismiss: (id: number) => void;
}

let toastId = 0;

export const useToastStore = create<ToastState>((set) => ({
  toasts: [],
  push: (message, variant = "info") => {
    const id = ++toastId;
    set((state) => ({ toasts: [...state.toasts, { id, message, variant }] }));
    if (typeof window !== "undefined") {
      window.setTimeout(
        () => set((state) => ({ toasts: state.toasts.filter((t) => t.id !== id) })),
        variant === "error" ? 6000 : 3500
      );
    }
  },
  dismiss: (id) =>
    set((state) => ({ toasts: state.toasts.filter((t) => t.id !== id) })),
}));

/** Convenience helpers usable outside React components. */
export const toast = {
  success: (message: string) => useToastStore.getState().push(message, "success"),
  error: (message: string) => useToastStore.getState().push(message, "error"),
  info: (message: string) => useToastStore.getState().push(message, "info"),
};
