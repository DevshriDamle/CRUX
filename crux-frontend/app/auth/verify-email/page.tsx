"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";

import { AuthShell, FormError, FormSuccess } from "@/components/auth/AuthShell";
import { Button } from "@/components/ui/Button";
import { LoadingState } from "@/components/ui/States";
import { authApi, errorMessage } from "@/lib/api";

function VerifyHandler() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token") ?? "";

  const [state, setState] = useState<"verifying" | "done" | "error">("verifying");
  const [error, setError] = useState<string | null>(null);
  const attempted = useRef(false);

  useEffect(() => {
    if (attempted.current) return;
    attempted.current = true;

    if (!token) {
      setState("error");
      setError("This verification link is missing its token.");
      return;
    }

    authApi
      .verifyEmail(token)
      .then(() => setState("done"))
      .catch((err) => {
        setState("error");
        setError(errorMessage(err, "Could not verify your email"));
      });
  }, [token]);

  if (state === "verifying") {
    return (
      <AuthShell title="Verifying your email…">
        <LoadingState label="One moment" className="py-6" />
      </AuthShell>
    );
  }

  if (state === "error") {
    return (
      <AuthShell
        title="Verification failed"
        subtitle="The link may have expired or already been used."
      >
        <FormError message={error} />
        <Link href="/dashboard/settings">
          <Button fullWidth variant="outline">
            Send a new link from Settings
          </Button>
        </Link>
      </AuthShell>
    );
  }

  return (
    <AuthShell title="Email verified" subtitle="Your account is fully unlocked.">
      <FormSuccess message="Thanks — your email address is confirmed." />
      <Link href="/dashboard">
        <Button fullWidth>Go to your dashboard →</Button>
      </Link>
    </AuthShell>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={<LoadingState />}>
      <VerifyHandler />
    </Suspense>
  );
}
