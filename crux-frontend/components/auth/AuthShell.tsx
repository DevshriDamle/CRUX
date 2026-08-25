import Link from "next/link";

import { Logo } from "@/components/brand/Logo";

interface AuthShellProps {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
}

export function AuthShell({ title, subtitle, children, footer }: AuthShellProps) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-background px-4 py-12">
      <div className="w-full max-w-md">
        <div className="mb-8 text-center">
          <div className="inline-block">
            <Logo href="/" size="lg" />
          </div>
          <h1 className="mt-5 font-display text-xl font-bold text-secondary">{title}</h1>
          {subtitle && <p className="mt-1.5 text-sm text-secondary/55">{subtitle}</p>}
        </div>

        <div className="rounded-xl border border-secondary/10 bg-white p-7 shadow-sm">
          {children}
        </div>

        {footer && <div className="mt-4 text-center text-sm text-secondary/55">{footer}</div>}

        <p className="mt-6 text-center text-xs text-secondary/40">
          <Link href="/" className="hover:text-secondary/60">
            ← Back to home
          </Link>
        </p>
      </div>
    </div>
  );
}

export function FormError({ message }: { message?: string | null }) {
  if (!message) return null;
  return (
    <div
      role="alert"
      className="mb-4 rounded-lg border border-danger/20 bg-danger-light px-3.5 py-2.5 text-sm text-danger"
    >
      {message}
    </div>
  );
}

export function FormSuccess({ message }: { message?: string | null }) {
  if (!message) return null;
  return (
    <div
      role="status"
      className="mb-4 rounded-lg border border-success/20 bg-success-light px-3.5 py-2.5 text-sm text-success"
    >
      {message}
    </div>
  );
}
