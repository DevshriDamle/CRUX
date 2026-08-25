"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { CardSkeleton, EmptyState, ProgressBar } from "@/components/ui/States";
import { useMyTeams } from "@/hooks/useTeam";
import { showcaseApi } from "@/lib/api";
import { formatCount, pluralise } from "@/lib/utils";

export default function ProfileProjectsPage() {
  const { data: teams, isLoading } = useMyTeams();
  const { data: showcases } = useQuery({
    queryKey: ["showcases", "mine"],
    queryFn: showcaseApi.mine,
  });

  const published = (showcases ?? []).filter((showcase) => showcase.is_published);

  return (
    <div className="flex flex-col gap-6">
      {/* SHIPPED PROJECTS */}
      <div>
        <div className="mb-4">
          <h2 className="mb-1 font-display text-lg font-bold text-secondary">
            Shipped projects
          </h2>
          <p className="text-sm text-secondary/55">
            Outcomes your teams published to the Showcase.
          </p>
        </div>

        {published.length === 0 ? (
          <Card>
            <EmptyState
              icon="🚀"
              title="Nothing shipped yet"
              description="When a team you are on publishes its outcome, it shows up here."
              className="py-12"
            />
          </Card>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2">
            {published.map((showcase) => (
              <Link key={showcase.id} href={`/dashboard/showcase/${showcase.id}`}>
                <Card className="h-full overflow-hidden transition-all hover:-translate-y-0.5 hover:border-primary hover:shadow-md">
                  <div className="h-1.5 bg-gradient-to-r from-primary to-accent" />
                  <div className="p-5">
                    <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-primary">
                      {showcase.problem?.domain?.icon} {showcase.problem?.domain?.name ?? "Project"}
                    </div>
                    <div className="mb-2 font-display text-base font-bold leading-snug text-secondary">
                      {showcase.title}
                    </div>
                    <p className="mb-3 text-sm leading-relaxed text-secondary/55 line-clamp-2">
                      {showcase.description}
                    </p>
                    <div className="flex items-center justify-between border-t border-secondary/10 pt-3 text-xs text-secondary/45">
                      <span>{showcase.team?.name}</span>
                      <span>👁 {formatCount(showcase.view_count)}</span>
                    </div>
                  </div>
                </Card>
              </Link>
            ))}
          </div>
        )}
      </div>

      {/* ACTIVE TEAMS */}
      <div>
        <div className="mb-4">
          <h2 className="mb-1 font-display text-lg font-bold text-secondary">
            Problems you are working on
          </h2>
          <p className="text-sm text-secondary/55">Teams you currently belong to.</p>
        </div>

        {isLoading && (
          <div className="grid gap-4 sm:grid-cols-2">
            <CardSkeleton />
            <CardSkeleton />
          </div>
        )}

        {!isLoading && !teams?.length && (
          <Card>
            <EmptyState
              icon="👥"
              title="No teams yet"
              description="Join a problem to start building."
              action={{ label: "Browse problems", href: "/dashboard/problems" }}
              className="py-12"
            />
          </Card>
        )}

        {!isLoading && teams && teams.length > 0 && (
          <div className="grid gap-4 sm:grid-cols-2">
            {teams.map((team) => (
              <Card key={team.id} className="overflow-hidden">
                <div className="h-[5px] bg-primary" />
                <div className="p-5">
                  <div className="mb-2.5 flex items-center gap-2.5">
                    <span className="text-xl" aria-hidden>
                      {team.problem?.domain?.icon ?? "🔍"}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="truncate font-display text-sm font-bold text-secondary">
                        {team.name}
                      </div>
                      <div className="truncate text-xs text-secondary/45">
                        {team.problem?.domain?.name ?? "General"}
                      </div>
                    </div>
                    <Badge
                      variant={team.progress_pct === 100 ? "success" : "primary"}
                      size="xs"
                    >
                      {team.progress_pct === 100 ? "Complete" : "Active"}
                    </Badge>
                  </div>

                  {team.mission && (
                    <p className="mb-3 text-sm leading-relaxed text-secondary/55 line-clamp-2">
                      {team.mission}
                    </p>
                  )}

                  <ProgressBar value={team.progress_pct} className="mb-3" />

                  <div className="flex items-center justify-between border-t border-secondary/10 pt-3">
                    <span className="text-xs text-secondary/50">
                      👥 {pluralise(team.member_count, "member")} · {team.progress_pct}% done
                    </span>
                    <Link href={`/dashboard/teams/${team.slug}`}>
                      <Button variant="outline" size="xs">Open workspace</Button>
                    </Link>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
