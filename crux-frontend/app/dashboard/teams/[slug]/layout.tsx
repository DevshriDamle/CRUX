"use client";

import Link from "next/link";
import { useParams, usePathname } from "next/navigation";
import { useState } from "react";

import { InviteMemberModal } from "@/components/workspace/InviteMemberModal";
import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { EmptyState, LoadingState } from "@/components/ui/States";
import { useTeam } from "@/hooks/useTeam";
import { cn } from "@/lib/utils";

const TABS = [
  { segment: "", icon: "🏠", label: "Overview" },
  { segment: "board", icon: "📋", label: "Tasks" },
  { segment: "notes", icon: "📝", label: "Notes" },
  { segment: "chat", icon: "💬", label: "Chat" },
  { segment: "files", icon: "📁", label: "Files" },
  { segment: "showcase", icon: "🚀", label: "Showcase" },
];

export default function TeamWorkspaceLayout({ children }: { children: React.ReactNode }) {
  const params = useParams<{ slug: string }>();
  const slug = params?.slug;
  const pathname = usePathname();
  const [inviteOpen, setInviteOpen] = useState(false);

  const { data: team, isLoading, isError } = useTeam(slug);

  const base = `/dashboard/teams/${slug}`;
  const activeSegment = pathname.replace(base, "").replace(/^\//, "").split("/")[0];
  const isLeader = team?.my_role === "leader";

  if (isLoading) return <LoadingState label="Opening workspace…" />;

  if (isError || !team) {
    return (
      <EmptyState
        icon="🔒"
        title="Workspace unavailable"
        description="This team does not exist, or you are not a member of it."
        action={{ label: "Back to my teams", href: "/dashboard/teams" }}
      />
    );
  }

  return (
    <div className="flex h-[calc(100vh-52px)] flex-col">
      {/* TOP BAR */}
      <div className="flex h-[52px] flex-shrink-0 items-center gap-3 border-b border-secondary/10 bg-white px-4 sm:px-5">
        <Link
          href="/dashboard/teams"
          className="hidden text-sm text-secondary/40 transition-colors hover:text-secondary sm:block"
        >
          ← Teams
        </Link>
        <span className="hidden text-secondary/25 sm:block">/</span>
        <span className="min-w-0 truncate font-display text-sm font-bold text-secondary">
          {team.name}
        </span>
        {team.my_role && (
          <Badge variant={isLeader ? "primary" : "neutral"} size="xs">
            {team.my_role}
          </Badge>
        )}

        <div className="flex-1" />

        <div className="hidden -space-x-2 sm:flex">
          {team.members.slice(0, 5).map((member) => (
            <Avatar
              key={member.user.id}
              name={member.user.full_name}
              src={member.user.avatar_url}
              size="sm"
              className="ring-2 ring-white"
            />
          ))}
          {team.member_count > 5 && (
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-background text-[10px] font-bold text-secondary/50 ring-2 ring-white">
              +{team.member_count - 5}
            </span>
          )}
        </div>

        {isLeader && (
          <Button size="sm" variant="outline" onClick={() => setInviteOpen(true)}>
            👤+ Invite
          </Button>
        )}
      </div>

      {/* TABS */}
      <div className="flex h-12 flex-shrink-0 items-end overflow-x-auto border-b border-secondary/10 bg-white px-4 sm:px-5">
        {TABS.map((tab) => {
          const href = tab.segment ? `${base}/${tab.segment}` : base;
          const active = activeSegment === tab.segment;
          return (
            <Link
              key={tab.segment || "overview"}
              href={href}
              className={cn(
                "-mb-px flex items-center gap-1.5 whitespace-nowrap border-b-2 px-4 py-2.5 text-sm font-medium transition-colors",
                active
                  ? "border-primary font-semibold text-primary"
                  : "border-transparent text-secondary/50 hover:text-secondary"
              )}
            >
              <span aria-hidden>{tab.icon}</span>
              {tab.label}
              {tab.segment === "" && team.open_requests > 0 && isLeader && (
                <span className="ml-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-accent px-1 text-[10px] font-bold text-white">
                  {team.open_requests}
                </span>
              )}
            </Link>
          );
        })}
      </div>

      <div className="flex-1 overflow-hidden">{children}</div>

      <InviteMemberModal
        open={inviteOpen}
        onClose={() => setInviteOpen(false)}
        teamSlug={team.slug}
        teamName={team.name}
      />
    </div>
  );
}
