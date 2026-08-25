"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";

import { Logo } from "@/components/brand/Logo";
import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { useCurrentUser, useLogout } from "@/hooks/useCurrentUser";
import { teamsApi } from "@/lib/api";
import { cn, formatRepLevel } from "@/lib/utils";

interface NavItem {
  href: string;
  icon: string;
  label: string;
  /** Also highlight when the path starts with this prefix. */
  match?: string;
  badgeKey?: "invites";
}

const SECTIONS: { label: string; items: NavItem[] }[] = [
  {
    label: "Main",
    items: [
      { href: "/dashboard", icon: "🏠", label: "Home" },
      { href: "/dashboard/problems", icon: "🔍", label: "Problems", match: "/dashboard/problems" },
      { href: "/dashboard/teams", icon: "👥", label: "My Teams", match: "/dashboard/teams", badgeKey: "invites" },
      { href: "/dashboard/messages", icon: "💬", label: "Messages" },
    ],
  },
  {
    label: "Discover",
    items: [
      { href: "/dashboard/matches", icon: "✨", label: "AI Matches" },
      { href: "/dashboard/people", icon: "🤝", label: "People", match: "/dashboard/people" },
      { href: "/dashboard/showcase", icon: "🚀", label: "Showcase", match: "/dashboard/showcase" },
    ],
  },
  {
    label: "Account",
    items: [
      { href: "/dashboard/profile", icon: "👤", label: "Profile", match: "/dashboard/profile" },
      { href: "/dashboard/settings", icon: "⚙️", label: "Settings" },
    ],
  },
];

export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user } = useCurrentUser();
  const logout = useLogout();

  const { data: invites } = useQuery({
    queryKey: ["teams", "invites"],
    queryFn: teamsApi.myInvites,
    enabled: Boolean(user),
    refetchInterval: 60_000,
  });

  const counts = { invites: invites?.length ?? 0 };
  const isAdmin = user?.role === "admin" || user?.role === "moderator";

  function isActive(item: NavItem) {
    if (item.match) return pathname === item.match || pathname.startsWith(`${item.match}/`);
    return pathname === item.href;
  }

  return (
    <aside className="flex h-full w-[220px] flex-col border-r border-secondary/10 bg-white">
      <div className="border-b border-secondary/10 px-4 py-4">
        <Logo href="/dashboard" size="sm" />
      </div>

      <nav className="flex-1 overflow-y-auto px-2 py-3">
        {SECTIONS.map((section) => (
          <div key={section.label}>
            <div className="px-2 pb-1 pt-3 text-[10px] font-bold uppercase tracking-wider text-secondary/35">
              {section.label}
            </div>
            {section.items.map((item) => {
              const active = isActive(item);
              const count = item.badgeKey ? counts[item.badgeKey] : 0;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={onNavigate}
                  className={cn(
                    "mb-0.5 flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm font-medium transition-colors",
                    active
                      ? "bg-primary-light font-semibold text-primary"
                      : "text-secondary/60 hover:bg-background hover:text-secondary"
                  )}
                >
                  <span className="w-5 text-center" aria-hidden>{item.icon}</span>
                  <span className="flex-1">{item.label}</span>
                  {count > 0 && (
                    <span className="flex h-4 min-w-4 items-center justify-center rounded-full bg-accent px-1 text-[10px] font-bold text-white">
                      {count}
                    </span>
                  )}
                </Link>
              );
            })}
          </div>
        ))}

        {isAdmin && (
          <div>
            <div className="px-2 pb-1 pt-3 text-[10px] font-bold uppercase tracking-wider text-secondary/35">
              Moderation
            </div>
            <Link
              href="/dashboard/admin"
              onClick={onNavigate}
              className={cn(
                "mb-0.5 flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm font-medium transition-colors",
                pathname.startsWith("/dashboard/admin")
                  ? "bg-primary-light font-semibold text-primary"
                  : "text-secondary/60 hover:bg-background hover:text-secondary"
              )}
            >
              <span className="w-5 text-center" aria-hidden>🛡️</span>
              <span className="flex-1">Admin</span>
            </Link>
          </div>
        )}

        <button
          onClick={() => {
            logout();
            router.push("/");
          }}
          className="mt-3 flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-sm font-medium text-secondary/40 transition-colors hover:bg-background hover:text-secondary/70"
        >
          <span className="w-5 text-center" aria-hidden>←</span> Sign out
        </button>
      </nav>

      {user && (
        <Link
          href="/dashboard/profile"
          onClick={onNavigate}
          className="flex items-center gap-2.5 border-t border-secondary/10 px-3.5 py-3 transition-colors hover:bg-background"
        >
          <Avatar name={user.full_name} src={user.avatar_url} size="sm" />
          <div className="min-w-0 flex-1">
            <div className="truncate text-sm font-semibold text-secondary">{user.full_name}</div>
            <div className="truncate text-xs text-secondary/50">
              {formatRepLevel(user.reputation_level)} · {user.reputation_score} rep
            </div>
          </div>
        </Link>
      )}

      {user && !user.email_verified && (
        <Link
          href="/dashboard/settings"
          onClick={onNavigate}
          className="border-t border-warning/20 bg-warning-light px-3.5 py-2.5 text-xs text-warning hover:bg-warning/10"
        >
          <Badge variant="warning" size="xs" className="mb-1">Unverified</Badge>
          <div className="leading-snug">Verify your email to unlock everything.</div>
        </Link>
      )}
    </aside>
  );
}
