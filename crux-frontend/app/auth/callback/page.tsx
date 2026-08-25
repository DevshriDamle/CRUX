"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";

import {
  clearOAuthSession, readOAuthReturnPath, readStoredOAuthState,
} from "@/components/auth/GoogleButton";
import { AuthShell, FormError } from "@/components/auth/AuthShell";
import { Button } from "@/components/ui/Button";
import { LoadingState } from "@/components/ui/States";
import { ME_QUERY_KEY } from "@/hooks/useCurrentUser";
import { authApi, errorMessage, tokenStore, usersApi } from "@/lib/api";
import { useAuthStore } from "@/lib/store";

function CallbackHandler() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const queryClient = useQueryClient();
  const setUser = useAuthStore((state) => state.setUser);

  const [error, setError] = useState<string | null>(null);
  // React 18 StrictMode double-invokes effects in dev; the code is single-use.
  const exchanged = useRef(false);

  useEffect(() => {
    if (exchanged.current) return;
    exchanged.current = true;

    const code = searchParams.get("code");
    const state = searchParams.get("state");
    const oauthError = searchParams.get("error");

    if (oauthError) {
      setError(
        oauthError === "access_denied"
          ? "You cancelled the Google sign-in."
          : `Google returned an error: ${oauthError}`
      );
      return;
    }
    if (!code) {
      setError("Google did not return an authorization code.");
      return;
    }

    const storedState = readStoredOAuthState();
    if (storedState && state && storedState !== state) {
      setError("This sign-in link does not match the request that started it.");
      return;
    }

    (async () => {
      try {
        const tokens = await authApi.googleCallback(code, state ?? undefined);
        tokenStore.set(tokens);

        const user = await usersApi.me();
        setUser(user);
        queryClient.setQueryData(ME_QUERY_KEY, user);

        const destination = readOAuthReturnPath();
        clearOAuthSession();
        router.replace(destination);
      } catch (err) {
        clearOAuthSession();
        setError(errorMessage(err, "Google sign-in failed"));
      }
    })();
  }, [searchParams, router, queryClient, setUser]);

  if (error) {
    return (
      <AuthShell title="Sign-in problem">
        <FormError message={error} />
        <Link href="/auth/login">
          <Button fullWidth variant="outline">
            Back to sign in
          </Button>
        </Link>
      </AuthShell>
    );
  }

  return (
    <AuthShell title="Signing you in…" subtitle="Finishing up with Google">
      <LoadingState label="One moment" className="py-6" />
    </AuthShell>
  );
}

export default function GoogleCallbackPage() {
  return (
    <Suspense fallback={<LoadingState />}>
      <CallbackHandler />
    </Suspense>
  );
}
