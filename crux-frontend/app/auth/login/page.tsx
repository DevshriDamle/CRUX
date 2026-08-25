"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { AuthDivider, GoogleButton } from "@/components/auth/GoogleButton";
import { AuthShell, FormError } from "@/components/auth/AuthShell";
import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Field";
import { LoadingState } from "@/components/ui/States";
import { useLogin } from "@/hooks/useCurrentUser";
import { authApi, errorMessage } from "@/lib/api";

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const next = searchParams.get("next") || "/dashboard";
  const justRegistered = searchParams.get("registered") === "1";
  const justReset = searchParams.get("reset") === "1";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);

  const login = useLogin();
  const { data: config } = useQuery({ queryKey: ["auth-config"], queryFn: authApi.config });

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      await login.mutateAsync({ email, password });
      router.push(next);
    } catch (err) {
      setError(errorMessage(err, "Sign in failed"));
    }
  }

  return (
    <AuthShell
      title="Welcome back"
      subtitle="Sign in to find your collaborators"
      footer={
        <>
          No account?{" "}
          <Link href="/auth/register" className="font-semibold text-primary hover:underline">
            Sign up free
          </Link>
        </>
      }
    >
      {justRegistered && (
        <div className="mb-4 rounded-lg border border-success/20 bg-success-light px-3.5 py-2.5 text-sm text-success">
          Account created. Sign in to continue.
        </div>
      )}
      {justReset && (
        <div className="mb-4 rounded-lg border border-success/20 bg-success-light px-3.5 py-2.5 text-sm text-success">
          Password updated. Sign in with your new password.
        </div>
      )}

      <FormError message={error} />

      <form onSubmit={handleSubmit} noValidate>
        <Field label="Email" htmlFor="email">
          <Input
            id="email"
            type="email"
            autoComplete="email"
            placeholder="you@example.com"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            required
          />
        </Field>

        <Field label="Password" htmlFor="password">
          <Input
            id="password"
            type="password"
            autoComplete="current-password"
            placeholder="Your password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
          />
        </Field>

        <div className="-mt-2 mb-4 text-right">
          <Link
            href="/auth/forgot-password"
            className="text-xs font-medium text-primary hover:underline"
          >
            Forgot your password?
          </Link>
        </div>

        <Button type="submit" fullWidth loading={login.isPending}>
          Sign in
        </Button>
      </form>

      {config?.google_enabled && (
        <>
          <AuthDivider />
          <GoogleButton next={next} />
        </>
      )}
    </AuthShell>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<LoadingState />}>
      <LoginForm />
    </Suspense>
  );
}
