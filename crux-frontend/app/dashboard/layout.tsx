"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { GlobalSearch } from "@/components/layout/GlobalSearch";
import { NotificationBell } from "@/components/layout/NotificationBell";
import { Sidebar } from "@/components/layout/Sidebar";
import { Button } from "@/components/ui/Button";
import { LoadingState } from "@/components/ui/States";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { tokenStore } from "@/lib/api";
import { cn } from "@/lib/utils";

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const { user, isLoading, status } = useCurrentUser();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  // Auth guard: bounce anonymous visitors to sign-in, remembering where they were going.
  useEffect(() => {
    if (typeof window === "undefined") return;
    const hasToken = Boolean(tokenStore.access);
    if (!hasToken || status === "anonymous") {
      const next = encodeURIComponent(pathname);
      router.replace(`/auth/login?next=${next}`);
    }
  }, [status, pathname, router]);

  useEffect(() => {
    setMobileNavOpen(false);
  }, [pathname]);

  if (isLoading || (!user && status === "loading")) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background">
        <LoadingState label="Loading your workspace…" />
      </div>
    );
  }

  if (!user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background">
        <LoadingState label="Redirecting to sign in…" />
      </div>
    );
  }

  // The team workspace manages its own full-height chrome.
  const isWorkspace = /^\/dashboard\/teams\/[^/]+/.test(pathname);

  return (
    <div className="flex min-h-screen bg-background">
      {/* Desktop sidebar */}
      <div className="fixed inset-y-0 left-0 z-40 hidden lg:block">
        <Sidebar />
      </div>

      {/* Mobile sidebar */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="absolute inset-0 bg-secondary/40"
            onClick={() => setMobileNavOpen(false)}
          />
          <div className="absolute inset-y-0 left-0">
            <Sidebar onNavigate={() => setMobileNavOpen(false)} />
          </div>
        </div>
      )}

      <div className="flex min-h-screen flex-1 flex-col lg:ml-[220px]">
        <header className="sticky top-0 z-30 flex h-[52px] flex-shrink-0 items-center gap-3 border-b border-secondary/10 bg-white px-4 sm:px-5">
          <button
            onClick={() => setMobileNavOpen(true)}
            aria-label="Open navigation"
            className="flex h-8 w-8 items-center justify-center rounded-lg border border-secondary/15 text-secondary/60 lg:hidden"
          >
            ☰
          </button>

          <div className="min-w-0 flex-1">
            <GlobalSearch />
          </div>

          <NotificationBell />

          <Link href="/dashboard/problems/new" className="hidden sm:block">
            <Button size="sm">+ Post problem</Button>
          </Link>
          <Link href="/dashboard/problems/new" className="sm:hidden">
            <Button size="sm" aria-label="Post a problem">+</Button>
          </Link>
        </header>

        <main className={cn("flex-1", isWorkspace && "overflow-hidden")}>{children}</main>
      </div>
    </div>
  );
}
