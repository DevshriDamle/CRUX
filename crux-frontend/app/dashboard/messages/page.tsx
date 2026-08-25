"use client";

import { useQueries } from "@tanstack/react-query";
import Link from "next/link";

import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Card, CardHeader, CardTitle } from "@/components/ui/Card";
import { EmptyState, ListSkeleton } from "@/components/ui/States";
import { useMyTeams } from "@/hooks/useTeam";
import { teamsApi } from "@/lib/api";
import { timeAgo, truncate } from "@/lib/utils";

/**
 * CRUX keeps conversation attached to teams rather than running a separate DM
 * inbox — this page is the index across every team channel you belong to.
 */
export default function MessagesPage() {
  const { data: teams, isLoading } = useMyTeams();

  // One channel query per team; they run in parallel and cache independently.
  const channelQueries = useQueries({
    queries: (teams ?? []).map((team) => ({
      queryKey: ["channels", team.slug],
      queryFn: () => teamsApi.channels(team.slug),
      staleTime: 60_000,
    })),
  });

  if (isLoading) {
    return (
      <div className="mx-auto max-w-4xl p-5 sm:p-7">
        <Card><ListSkeleton rows={3} /></Card>
      </div>
    );
  }

  if (!teams?.length) {
    return (
      <div className="mx-auto max-w-4xl p-5 sm:p-7">
        <div className="mb-6">
          <h1 className="mb-1 font-display text-xl font-bold text-secondary">Messages</h1>
          <p className="text-sm text-secondary/55">
            Conversations live inside team workspaces, attached to the problem being solved.
          </p>
        </div>
        <Card>
          <EmptyState
            icon="💬"
            title="No conversations yet"
            description="Join or form a team and its channels will appear here."
            action={{ label: "Browse problems", href: "/dashboard/problems" }}
            className="py-14"
          />
        </Card>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl p-5 sm:p-7">
      <div className="mb-6">
        <h1 className="mb-1 font-display text-xl font-bold text-secondary">Messages</h1>
        <p className="text-sm text-secondary/55">
          Every channel across your teams. Conversation stays with the problem it belongs to.
        </p>
      </div>

      <div className="flex flex-col gap-4">
        {teams.map((team, index) => {
          const channels = channelQueries[index]?.data ?? [];
          const loading = channelQueries[index]?.isLoading;

          return (
            <Card key={team.id}>
              <CardHeader>
                <CardTitle>{team.name}</CardTitle>
                <div className="flex -space-x-1.5">
                  {team.members.slice(0, 4).map((member) => (
                    <Avatar
                      key={member.user.id}
                      name={member.user.full_name}
                      src={member.user.avatar_url}
                      size="xs"
                      className="ring-2 ring-white"
                    />
                  ))}
                </div>
                <Link
                  href={`/dashboard/teams/${team.slug}/chat`}
                  className="text-xs font-semibold text-primary"
                >
                  Open chat →
                </Link>
              </CardHeader>

              {loading && <ListSkeleton rows={2} />}

              {!loading && channels.length === 0 && (
                <div className="px-5 py-6 text-center text-sm text-secondary/40">
                  No channels in this team yet.
                </div>
              )}

              {!loading &&
                channels.map((channel) => (
                  <Link
                    key={channel.id}
                    href={`/dashboard/teams/${team.slug}/chat`}
                    className="flex items-center gap-3 border-b border-secondary/10 px-5 py-3 transition-colors last:border-0 hover:bg-background"
                  >
                    <span className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-lg bg-primary-light text-sm font-bold text-primary">
                      #
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <span className="truncate text-sm font-semibold text-secondary">
                          {channel.name}
                        </span>
                        {channel.is_default && (
                          <Badge variant="neutral" size="xs">default</Badge>
                        )}
                      </div>
                      {channel.description && (
                        <div className="truncate text-xs text-secondary/50">
                          {truncate(channel.description, 80)}
                        </div>
                      )}
                    </div>
                    <span className="flex-shrink-0 text-xs text-secondary/35">
                      {timeAgo(channel.created_at)}
                    </span>
                  </Link>
                ))}
            </Card>
          );
        })}
      </div>
    </div>
  );
}
