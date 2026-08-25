"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { LoadingState, ProgressBar } from "@/components/ui/States";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { cn, formatRepLevel } from "@/lib/utils";

const TABS = [
  { href: "/dashboard/profile", label: "Overview" },
  { href: "/dashboard/profile/projects", label: "Projects" },
  { href: "/dashboard/profile/reputation", label: "Reputation" },
  { href: "/dashboard/profile/activity", label: "Activity" },
  { href: "/dashboard/profile/settings", label: "Settings" },
];

/** Score at which each level ends — drives the progress bar. */
const LEVEL_CEILING: Record<string, number> = {
  explorer: 250,
  collaborator: 750,
  builder: 2000,
  innovator: 5000,
  impact_leader: Number.POSITIVE_INFINITY,
};

export default function ProfileLayout({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useCurrentUser();
  const pathname = usePathname();

  if (isLoading || !user) return <LoadingState label="Loading your profile…" />;

  const ceiling = LEVEL_CEILING[user.reputation_level] ?? 250;
  const progress = Number.isFinite(ceiling)
    ? Math.min(100, Math.round((user.reputation_score / ceiling) * 100))
    : 100;

  return (
    <div className="mx-auto w-full max-w-4xl">
      <div className="flex h-[52px] items-center gap-3 border-b border-secondary/10 bg-white px-6">
        <span className="font-display text-[15px] font-semibold text-secondary">My Profile</span>
        <div className="flex-1" />
        <Link href={`/dashboard/people/${user.username}`}>
          <Button variant="ghost" size="sm">View as others see it</Button>
        </Link>
        <Link href="/dashboard/profile/settings">
          <Button variant="outline" size="sm">⚙ Edit profile</Button>
        </Link>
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

      <div className="px-5 py-6 sm:px-6 sm:py-7">
        {/* HEADER CARD */}
        <div className="mb-5 overflow-hidden rounded-xl border border-secondary/10 bg-white">
          <div className="relative h-[110px] bg-gradient-to-br from-secondary via-primary to-[#1a9dbf]">
            <svg
              className="absolute right-10 top-4 opacity-10"
              width="100"
              height="80"
              viewBox="0 0 120 100"
              aria-hidden
            >
              <polygon points="60,5 115,95 5,95" fill="none" stroke="white" strokeWidth="2" />
            </svg>
          </div>

          <div className="px-6 pb-6">
            {/*
              `relative` is load-bearing: the banner above is positioned (it
              hosts the absolute SVG), and positioned elements paint above
              in-flow ones regardless of DOM order. Without it the banner
              covers the half of the avatar that overlaps it.
            */}
            <div className="relative -mt-10 mb-3">
              <Avatar
                name={user.full_name}
                src={user.avatar_url}
                size="xl"
                className="ring-4 ring-white"
              />
            </div>

            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="min-w-0">
                <div className="font-display text-xl font-bold text-secondary">
                  {user.full_name}
                </div>
                <div className="mb-2 text-sm text-secondary/50">
                  @{user.username}
                  {user.location ? ` · ${user.location}` : ""}
                </div>

                <div className="mb-2.5 flex flex-wrap items-center gap-2">
                  <Badge variant="primary">⭐ {formatRepLevel(user.reputation_level)}</Badge>
                  <span className="text-xs text-secondary/50">
                    {user.reputation_score} reputation points
                  </span>
                  {!user.email_verified && (
                    <Badge variant="warning" size="xs">Email unverified</Badge>
                  )}
                </div>

                <div className="mb-3 flex max-w-xs items-center gap-2.5">
                  <ProgressBar value={progress} className="flex-1" />
                  <span className="whitespace-nowrap text-[11px] text-secondary/40">
                    {progress}%
                  </span>
                </div>

                {user.mission_statement && (
                  <blockquote className="max-w-lg rounded-r-lg border-l-[3px] border-primary bg-background px-3.5 py-2.5 text-sm italic leading-relaxed text-secondary">
                    “{user.mission_statement}”
                  </blockquote>
                )}
              </div>
            </div>
          </div>
        </div>

        {children}
      </div>
    </div>
  );
}
