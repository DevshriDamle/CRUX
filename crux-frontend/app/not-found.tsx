import Link from "next/link";

import { Logo } from "@/components/brand/Logo";
import { Button } from "@/components/ui/Button";

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-background px-4 text-center">
      <Logo href="/" size="lg" showTagline />
      <div className="mt-10 text-5xl" aria-hidden>
        🧭
      </div>
      <h1 className="mt-5 font-display text-2xl font-bold text-secondary">
        This page does not exist
      </h1>
      <p className="mt-2 max-w-sm text-sm leading-relaxed text-secondary/55">
        The link may be broken, or the problem, team or project may have been removed.
      </p>
      <div className="mt-7 flex flex-wrap justify-center gap-3">
        <Link href="/dashboard">
          <Button>Go to dashboard</Button>
        </Link>
        <Link href="/dashboard/problems">
          <Button variant="outline">Browse problems</Button>
        </Link>
      </div>
    </div>
  );
}
