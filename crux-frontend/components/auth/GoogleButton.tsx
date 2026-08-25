"use client";

import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { authApi, errorMessage } from "@/lib/api";
import { toast } from "@/lib/store";

const OAUTH_STATE_KEY = "crux_oauth_state";
const OAUTH_NEXT_KEY = "crux_oauth_next";

export function storeOAuthReturnPath(next: string) {
  if (typeof window !== "undefined") sessionStorage.setItem(OAUTH_NEXT_KEY, next);
}

export function readOAuthReturnPath(): string {
  if (typeof window === "undefined") return "/dashboard";
  return sessionStorage.getItem(OAUTH_NEXT_KEY) || "/dashboard";
}

export function readStoredOAuthState(): string | null {
  if (typeof window === "undefined") return null;
  return sessionStorage.getItem(OAUTH_STATE_KEY);
}

export function clearOAuthSession() {
  if (typeof window === "undefined") return;
  sessionStorage.removeItem(OAUTH_STATE_KEY);
  sessionStorage.removeItem(OAUTH_NEXT_KEY);
}

export function GoogleButton({ label = "Continue with Google", next = "/dashboard" }) {
  const [loading, setLoading] = useState(false);

  async function start() {
    setLoading(true);
    try {
      const { auth_url, state } = await authApi.googleUrl();
      // Keep the CSRF state so the callback page can verify the round trip.
      sessionStorage.setItem(OAUTH_STATE_KEY, state);
      storeOAuthReturnPath(next);
      window.location.href = auth_url;
    } catch (error) {
      setLoading(false);
      toast.error(errorMessage(error, "Google sign-in is unavailable right now"));
    }
  }

  return (
    <Button variant="outline" fullWidth loading={loading} onClick={start} type="button">
      {!loading && <GoogleIcon />}
      {label}
    </Button>
  );
}

function GoogleIcon() {
  return (
    <svg viewBox="0 0 18 18" className="h-4 w-4" aria-hidden>
      <path
        fill="#4285F4"
        d="M17.64 9.2c0-.64-.06-1.25-.16-1.84H9v3.48h4.84a4.14 4.14 0 01-1.8 2.72v2.26h2.92c1.7-1.57 2.68-3.88 2.68-6.62z"
      />
      <path
        fill="#34A853"
        d="M9 18c2.43 0 4.47-.8 5.96-2.18l-2.92-2.26c-.8.54-1.84.86-3.04.86-2.34 0-4.32-1.58-5.03-3.7H.96v2.33A9 9 0 009 18z"
      />
      <path
        fill="#FBBC05"
        d="M3.97 10.72a5.4 5.4 0 010-3.44V4.95H.96a9 9 0 000 8.1l3.01-2.33z"
      />
      <path
        fill="#EA4335"
        d="M9 3.58c1.32 0 2.5.45 3.44 1.35l2.58-2.58C13.46.9 11.43 0 9 0A9 9 0 00.96 4.95l3.01 2.33C4.68 5.16 6.66 3.58 9 3.58z"
      />
    </svg>
  );
}

export function AuthDivider({ label = "or" }: { label?: string }) {
  return (
    <div className="my-5 flex items-center gap-3">
      <span className="h-px flex-1 bg-secondary/10" />
      <span className="text-xs font-medium uppercase tracking-wide text-secondary/35">
        {label}
      </span>
      <span className="h-px flex-1 bg-secondary/10" />
    </div>
  );
}
