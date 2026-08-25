"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useMemo, useState } from "react";

import { AuthDivider, GoogleButton } from "@/components/auth/GoogleButton";
import { AuthShell, FormError } from "@/components/auth/AuthShell";
import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Field";
import { LoadingState } from "@/components/ui/States";
import { useRegister } from "@/hooks/useCurrentUser";
import { authApi, errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";

/** Mirrors the backend's password rules so users see problems before submitting. */
function passwordProblems(password: string): string[] {
  const problems: string[] = [];
  if (password.length < 8) problems.push("at least 8 characters");
  if (!/[A-Za-z]/.test(password)) problems.push("a letter");
  if (!/\d/.test(password)) problems.push("a number");
  return problems;
}

function suggestUsername(fullName: string): string {
  return fullName
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[^a-z0-9]/g, "")
    .slice(0, 20);
}

function RegisterForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const next = searchParams.get("next") || "/dashboard";

  const [form, setForm] = useState({
    full_name: "", username: "", email: "", password: "",
  });
  const [usernameTouched, setUsernameTouched] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const register = useRegister();
  const { data: config } = useQuery({ queryKey: ["auth-config"], queryFn: authApi.config });

  const problems = useMemo(
    () => (form.password ? passwordProblems(form.password) : []),
    [form.password]
  );
  const usernameValid = /^[a-z0-9_]{3,30}$/.test(form.username);

  function update(field: keyof typeof form, value: string) {
    setForm((current) => {
      const next = { ...current, [field]: value };
      // Keep the username in step with the name until the user edits it.
      if (field === "full_name" && !usernameTouched) {
        next.username = suggestUsername(value);
      }
      return next;
    });
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);

    if (problems.length) {
      setError(`Your password needs ${problems.join(", ")}.`);
      return;
    }
    if (!usernameValid) {
      setError("Usernames use 3–30 lowercase letters, numbers or underscores.");
      return;
    }

    try {
      await register.mutateAsync(form);
      router.push(next);
    } catch (err) {
      setError(errorMessage(err, "Registration failed"));
    }
  }

  return (
    <AuthShell
      title="Create your account"
      subtitle="Turning Problems into Teams"
      footer={
        <>
          Already have an account?{" "}
          <Link href="/auth/login" className="font-semibold text-primary hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <FormError message={error} />

      <form onSubmit={handleSubmit} noValidate>
        <Field label="Full name" htmlFor="full_name" required>
          <Input
            id="full_name"
            autoComplete="name"
            placeholder="Aarav Kumar"
            value={form.full_name}
            onChange={(event) => update("full_name", event.target.value)}
            required
            minLength={2}
          />
        </Field>

        <Field
          label="Username"
          htmlFor="username"
          required
          hint="Lowercase letters, numbers and underscores."
          error={
            form.username && !usernameValid
              ? "3–30 lowercase letters, numbers or underscores"
              : undefined
          }
        >
          <Input
            id="username"
            autoComplete="username"
            placeholder="aaravkumar"
            value={form.username}
            invalid={Boolean(form.username) && !usernameValid}
            onChange={(event) => {
              setUsernameTouched(true);
              update("username", event.target.value.toLowerCase());
            }}
            required
          />
        </Field>

        <Field label="Email" htmlFor="email" required>
          <Input
            id="email"
            type="email"
            autoComplete="email"
            placeholder="you@example.com"
            value={form.email}
            onChange={(event) => update("email", event.target.value)}
            required
          />
        </Field>

        <Field label="Password" htmlFor="password" required>
          <Input
            id="password"
            type="password"
            autoComplete="new-password"
            placeholder="At least 8 characters"
            value={form.password}
            invalid={Boolean(form.password) && problems.length > 0}
            onChange={(event) => update("password", event.target.value)}
            required
          />
          {form.password && (
            <ul className="mt-2 space-y-1">
              {[
                { label: "At least 8 characters", ok: form.password.length >= 8 },
                { label: "Contains a letter", ok: /[A-Za-z]/.test(form.password) },
                { label: "Contains a number", ok: /\d/.test(form.password) },
              ].map((rule) => (
                <li
                  key={rule.label}
                  className={cn(
                    "flex items-center gap-1.5 text-xs",
                    rule.ok ? "text-success" : "text-secondary/45"
                  )}
                >
                  <span aria-hidden>{rule.ok ? "✓" : "○"}</span>
                  {rule.label}
                </li>
              ))}
            </ul>
          )}
        </Field>

        <Button type="submit" fullWidth loading={register.isPending} className="mt-2">
          Create account
        </Button>
      </form>

      {config?.google_enabled && (
        <>
          <AuthDivider />
          <GoogleButton label="Sign up with Google" next={next} />
        </>
      )}
    </AuthShell>
  );
}

export default function RegisterPage() {
  return (
    <Suspense fallback={<LoadingState />}>
      <RegisterForm />
    </Suspense>
  );
}
