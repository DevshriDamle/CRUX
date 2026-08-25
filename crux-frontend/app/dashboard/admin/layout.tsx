"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { EmptyState, LoadingState } from "@/components/ui/States";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { cn } from "@/lib/utils";

const TABS = [
  { href: "/dashboard/admin", label: "Analytics" },
  { href: "/dashboard/admin/reports", label: "Reports" },
  { href: "/dashboard/admin/users", label: "Users" },
  { href: "/dashboard/admin/audit", label: "Audit log" },
];

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useCurrentUser();
  const pathname = usePathname();

  if (isLoading) return <LoadingState label="Checking permissions…" />;

  // The API enforces this too; the guard here just avoids a wall of 403s.
  if (!user || (user.role !== "admin" && user.role !== "moderator")) {
    return (
      <EmptyState
        icon="🛡️"
        title="Moderator access required"
        description="This area is limited to administrators and moderators."
        action={{ label: "Back to dashboard", href: "/dashboard" }}
      />
    );
  }

  return (
    <div className="mx-auto w-full max-w-5xl">
      <div className="flex h-[52px] items-center gap-3 border-b border-secondary/10 bg-white px-6">
        <span className="font-display text-[15px] font-semibold text-secondary">
          🛡️ Admin
        </span>
        <span className="rounded-full bg-primary-light px-2 py-0.5 text-[11px] font-semibold uppercase text-primary">
          {user.role}
        </span>
      </div>

      <div className="flex overflow-x-auto border-b border-secondary/10 bg-white px-6">
        {TABS.map((tab) => {
          const active = pathname === tab.href;
          return (
            <Link
              key={tab.href}
              href={tab.href}
              className={cn(
                "-mb-px whitespace-nowrap border-b-2 px-4 py-2.5 text-sm font-medium transition-colors",
                active
                  ? "border-primary font-semibold text-primary"
                  : "border-transparent text-secondary/50 hover:text-secondary"
              )}
            >
              {tab.label}
            </Link>
          );
        })}
      </div>

      <div className="p-5 sm:p-6">{children}</div>
    </div>
  );
}
