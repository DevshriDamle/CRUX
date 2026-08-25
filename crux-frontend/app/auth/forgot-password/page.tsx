"use client";

import Link from "next/link";
import { useState } from "react";

import { AuthShell, FormError, FormSuccess } from "@/components/auth/AuthShell";
import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Field";
import { authApi, errorMessage } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await authApi.forgotPassword(email);
      setSent(true);
    } catch (err) {
      setError(errorMessage(err, "Could not send the reset link"));
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthShell
      title="Reset your password"
      subtitle={
        sent ? undefined : "We'll email you a link to choose a new one."
      }
      footer={
        <Link href="/auth/login" className="font-semibold text-primary hover:underline">
          Back to sign in
        </Link>
      }
    >
      {sent ? (
        <>
          <FormSuccess message="If that email is registered, a reset link is on its way." />
          <p className="text-sm leading-relaxed text-secondary/55">
            The link expires in two hours. Check your spam folder if it does not arrive within
            a few minutes.
          </p>
          <Button
            variant="outline"
            fullWidth
            className="mt-5"
            onClick={() => {
              setSent(false);
              setEmail("");
            }}
          >
            Send to a different address
          </Button>
        </>
      ) : (
        <form onSubmit={handleSubmit} noValidate>
          <FormError message={error} />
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
          <Button type="submit" fullWidth loading={loading}>
            Send reset link
          </Button>
        </form>
      )}
    </AuthShell>
  );
}
