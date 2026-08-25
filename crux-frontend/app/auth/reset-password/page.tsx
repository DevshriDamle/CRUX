"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useMemo, useState } from "react";

import { AuthShell, FormError } from "@/components/auth/AuthShell";
import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Field";
import { LoadingState } from "@/components/ui/States";
import { authApi, errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";

function ResetForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const token = searchParams.get("token") ?? "";

  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const rules = useMemo(
    () => [
      { label: "At least 8 characters", ok: password.length >= 8 },
      { label: "Contains a letter", ok: /[A-Za-z]/.test(password) },
      { label: "Contains a number", ok: /\d/.test(password) },
    ],
    [password]
  );
  const valid = rules.every((rule) => rule.ok);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);

    if (!valid) {
      setError("Please meet all the password requirements.");
      return;
    }
    if (password !== confirm) {
      setError("The two passwords do not match.");
      return;
    }

    setLoading(true);
    try {
      await authApi.resetPassword(token, password);
      router.push("/auth/login?reset=1");
    } catch (err) {
      setError(errorMessage(err, "Could not reset your password"));
    } finally {
      setLoading(false);
    }
  }

  if (!token) {
    return (
      <AuthShell title="Link not valid">
        <FormError message="This reset link is missing its token. Request a new one." />
        <Link href="/auth/forgot-password">
          <Button fullWidth variant="outline">
            Request a new link
          </Button>
        </Link>
      </AuthShell>
    );
  }

  return (
    <AuthShell
      title="Choose a new password"
      subtitle="Make it something you have not used before."
      footer={
        <Link href="/auth/login" className="font-semibold text-primary hover:underline">
          Back to sign in
        </Link>
      }
    >
      <FormError message={error} />
      <form onSubmit={handleSubmit} noValidate>
        <Field label="New password" htmlFor="password">
          <Input
            id="password"
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
          />
          {password && (
            <ul className="mt-2 space-y-1">
              {rules.map((rule) => (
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

        <Field
          label="Confirm password"
          htmlFor="confirm"
          error={confirm && confirm !== password ? "Passwords do not match" : undefined}
        >
          <Input
            id="confirm"
            type="password"
            autoComplete="new-password"
            value={confirm}
            invalid={Boolean(confirm) && confirm !== password}
            onChange={(event) => setConfirm(event.target.value)}
            required
          />
        </Field>

        <Button type="submit" fullWidth loading={loading}>
          Update password
        </Button>
      </form>
    </AuthShell>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<LoadingState />}>
      <ResetForm />
    </Suspense>
  );
}
