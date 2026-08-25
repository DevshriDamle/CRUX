"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";

import { MatchCard } from "@/components/ai/MatchCard";
import { ProblemRow } from "@/components/problems/ProblemCard";
import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader, CardTitle } from "@/components/ui/Card";
import { EmptyState, ListSkeleton, ProgressBar, Skeleton } from "@/components/ui/States";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { useProblemMatches } from "@/hooks/useMatches";
import { useMyInvites, useMyTeams } from "@/hooks/useTeam";
import { problemsApi, usersApi } from "@/lib/api";
import { formatRepLevel, pluralise, timeAgo } from "@/lib/utils";

function greeting(): string {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

export default function DashboardHome() {
  const { user } = useCurrentUser();

  const { data: matches, isLoading: matchesLoading } = useProblemMatches(5);
  const { data: teams, isLoading: teamsLoading } = useMyTeams();
  const { data: invites } = useMyInvites();

  const { data: recent, isLoading: recentLoading } = useQuery({
    queryKey: ["problems", "dashboard-recent"],
    queryFn: () => problemsApi.list({ page_size: 4, sort: "recent" }),
  });

  const { data: saved } = useQuery({
    queryKey: ["problems", "saved-count"],
    queryFn: () => problemsApi.list({ saved: true, page_size: 1 }),
  });

  const { data: reputation } = useQuery({
    queryKey: ["reputation", "me"],
    queryFn: usersApi.myReputation,
  });

  const topMatch = matches?.[0];
  const firstName = user?.full_name?.split(" ")[0] ?? "there";

  const stats = [
    { label: "Problems saved", value: saved?.total ?? 0, href: "/dashboard/problems?saved=1" },
    { label: "Teams joined", value: teams?.length ?? 0, href: "/dashboard/teams" },
    { label: "Reputation", value: reputation?.score ?? user?.reputation_score ?? 0, href: "/dashboard/profile/reputation" },
    { label: "AI matches", value: matches?.length ?? 0, href: "/dashboard/matches" },
  ];

  return (
    <div className="mx-auto max-w-5xl p-5 sm:p-7">
      <div className="mb-7">
        <h1 className="mb-1 font-display text-2xl font-bold text-secondary">
          {greeting()}, {firstName} 👋
        </h1>
        <p className="text-sm text-secondary/55">
          {matches?.length
            ? `${pluralise(matches.length, "problem")} matched to your profile today.`
            : "Add skills and interests to your profile so the matching engine can work."}
        </p>
      </div>

      {/* PENDING INVITES */}
      {invites && invites.length > 0 && (
        <Card className="mb-5 border-accent/25 bg-accent-light/50">
          <div className="flex flex-wrap items-center gap-3 px-5 py-4">
            <span className="text-xl" aria-hidden>🤝</span>
            <div className="min-w-0 flex-1">
              <div className="text-sm font-semibold text-secondary">
                You have {pluralise(invites.length, "team invite")}
              </div>
              <div className="truncate text-xs text-secondary/55">
                {invites
                  .map((invite) => invite.team?.name)
                  .filter(Boolean)
                  .join(", ")}
              </div>
            </div>
            <Link href="/dashboard/teams">
              <Button size="sm" variant="accent">Review</Button>
            </Link>
          </div>
        </Card>
      )}

      {/* STATS */}
      <div className="mb-7 grid grid-cols-2 gap-3.5 sm:grid-cols-4">
        {stats.map((stat) => (
          <Link key={stat.label} href={stat.href}>
            <Card className="p-5 transition-colors hover:border-primary">
              <div className="mb-1.5 text-xs font-medium text-secondary/50">{stat.label}</div>
              <div className="font-display text-2xl font-bold text-secondary">{stat.value}</div>
            </Card>
          </Link>
        ))}
      </div>

      {/* TOP MATCH */}
      {matchesLoading && <Skeleton className="mb-7 h-44 w-full rounded-2xl" />}
      {!matchesLoading && topMatch && (
        <div className="mb-7">
          <MatchCard match={topMatch} />
        </div>
      )}
      {!matchesLoading && !topMatch && (
        <Card className="mb-7">
          <EmptyState
            icon="🤖"
            title="No matches yet"
            description="Add your skills, interests and a mission statement — the engine matches on all three."
            action={{ label: "Complete your profile", href: "/dashboard/profile/settings" }}
            className="py-12"
          />
        </Card>
      )}

      <div className="grid gap-3.5 md:grid-cols-3">
        {/* RECOMMENDED PROBLEMS */}
        <Card className="md:col-span-2">
          <CardHeader>
            <CardTitle>Latest problems</CardTitle>
            <Link href="/dashboard/problems" className="text-xs font-semibold text-primary">
              View all →
            </Link>
          </CardHeader>

          {recentLoading && <ListSkeleton rows={3} />}

          {!recentLoading && (recent?.items.length ?? 0) === 0 && (
            <EmptyState
              icon="🔍"
              title="No problems yet"
              description="Be the first to post one."
              action={{ label: "Post a problem", href: "/dashboard/problems/new" }}
              className="py-10"
            />
          )}

          {!recentLoading &&
            recent?.items.map((problem) => (
              <ProblemRow key={problem.id} problem={problem} />
            ))}
        </Card>

        {/* MY TEAMS */}
        <Card>
          <CardHeader>
            <CardTitle>My active teams</CardTitle>
          </CardHeader>

          {teamsLoading && <ListSkeleton rows={2} />}

          {!teamsLoading &&
            teams?.map((team) => (
              <Link
                key={team.id}
                href={`/dashboard/teams/${team.slug}`}
                className="flex items-center gap-3 border-b border-secondary/10 px-5 py-3.5 transition-colors last:border-0 hover:bg-background"
              >
                <span
                  className="h-2 w-2 flex-shrink-0 rounded-full bg-success"
                  aria-hidden
                />
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-semibold text-secondary">
                    {team.name}
                  </div>
                  <div className="mb-1.5 text-xs text-secondary/50">
                    {pluralise(team.member_count, "member")}
                    {team.open_requests > 0 && (
                      <span className="ml-1.5 text-accent">
                        · {team.open_requests} pending
                      </span>
                    )}
                  </div>
                  <ProgressBar value={team.progress_pct} className="h-1" />
                </div>
                <span className="text-xs font-semibold text-secondary/50">
                  {team.progress_pct}%
                </span>
              </Link>
            ))}

          {!teamsLoading && !teams?.length && (
            <EmptyState
              icon="👥"
              title="No teams yet"
              description="Join a problem to get started."
              action={{ label: "Browse problems", href: "/dashboard/problems" }}
              className="py-10"
            />
          )}
        </Card>
      </div>

      {/* REPUTATION SNAPSHOT */}
      {reputation && (
        <Card className="mt-3.5">
          <CardHeader>
            <CardTitle>Your reputation</CardTitle>
            <Link
              href="/dashboard/profile/reputation"
              className="text-xs font-semibold text-primary"
            >
              Details →
            </Link>
          </CardHeader>
          <div className="px-5 py-4">
            <div className="mb-3 flex flex-wrap items-center gap-3">
              <Badge variant="primary">⭐ {formatRepLevel(reputation.level)}</Badge>
              <span className="text-sm text-secondary/60">
                {reputation.score} points
              </span>
              {reputation.next_level && (
                <span className="text-xs text-secondary/45">
                  {reputation.points_to_next_level} to {formatRepLevel(reputation.next_level)}
                </span>
              )}
            </div>
            <ProgressBar value={reputation.progress_pct} />

            {reputation.badges.length > 0 && (
              <div className="mt-4 flex flex-wrap gap-2">
                {reputation.badges.slice(0, 6).map((badge) => (
                  <span
                    key={badge.slug}
                    title={badge.description}
                    className="flex items-center gap-1.5 rounded-full border border-secondary/10 bg-background px-2.5 py-1 text-xs font-medium text-secondary/70"
                  >
                    <span aria-hidden>{badge.icon}</span>
                    {badge.name}
                  </span>
                ))}
              </div>
            )}

            {reputation.recent_events.length > 0 && (
              <div className="mt-4 border-t border-secondary/10 pt-3">
                {reputation.recent_events.slice(0, 3).map((event) => (
                  <div
                    key={event.id}
                    className="flex items-center gap-2 py-1 text-xs text-secondary/55"
                  >
                    <span className="font-semibold text-success">+{event.points}</span>
                    <span className="flex-1 truncate">{event.description}</span>
                    <span className="text-secondary/35">{timeAgo(event.created_at)}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </Card>
      )}
    </div>
  );
}
