"use client";

import { useMutation } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import {
  CollaboratorMatchCard, MatchReasonChips, MatchScore, ProblemMatchRow,
} from "@/components/ai/MatchCard";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Field";
import { CardSkeleton, EmptyState } from "@/components/ui/States";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import {
  useMatchEngine, useProblemMatches, useRefreshMatches, useTeamRecommendations,
  useUserMatches,
} from "@/hooks/useMatches";
import { errorMessage, teamsApi, usersApi } from "@/lib/api";
import { toast } from "@/lib/store";
import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { cn, pluralise } from "@/lib/utils";

type Tab = "problems" | "collaborators" | "teams";

export default function MatchesPage() {
  const { user } = useCurrentUser();
  const [tab, setTab] = useState<Tab>("problems");
  const [topK, setTopK] = useState(10);

  const problemMatches = useProblemMatches(topK);
  const userMatches = useUserMatches(topK);
  const teamMatches = useTeamRecommendations(topK);
  const { data: engine } = useMatchEngine();
  const refresh = useRefreshMatches();

  const connect = useMutation({
    mutationFn: (userId: string) => usersApi.connect(userId),
    onSuccess: (result) => toast.success(result.message),
    onError: (error) => toast.error(errorMessage(error, "Could not send the request")),
  });

  const active =
    tab === "problems" ? problemMatches : tab === "teams" ? teamMatches : userMatches;
  const matches = (tab === "teams" ? [] : (active.data as typeof problemMatches.data)) ?? [];
  const teamRecommendations = teamMatches.data ?? [];

  const profileThin =
    user && (user.skills.length === 0 || user.interests.length === 0);

  return (
    <div className="mx-auto max-w-4xl p-5 sm:p-7">
      {/* HEADER */}
      <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="mb-1 font-display text-xl font-bold text-secondary">✨ AI Matches</h1>
          <p className="text-sm text-secondary/55">
            Ranked by similarity between your profile and every open problem and member.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <Select
            aria-label="Number of matches"
            value={topK}
            onChange={(event) => setTopK(Number(event.target.value))}
            className="w-auto py-1.5 text-xs"
          >
            <option value={5}>Top 5</option>
            <option value={10}>Top 10</option>
            <option value={20}>Top 20</option>
          </Select>
          <Button
            variant="outline"
            size="sm"
            onClick={() => refresh.mutate()}
            loading={refresh.isPending}
          >
            🔄 Refresh
          </Button>
        </div>
      </div>

      {/* HOW IT WORKS */}
      {engine && (
        <div className="mb-6 flex gap-4 rounded-xl border border-secondary/10 bg-secondary/[0.03] p-4">
          <span className="flex-shrink-0 text-2xl" aria-hidden>🤖</span>
          <div>
            <div className="mb-1 text-sm font-semibold text-secondary">
              How matching works
            </div>
            <p className="text-xs leading-relaxed text-secondary/60">
              Your profile — skills, interests and mission statement — is encoded into a{" "}
              <strong>{engine.dimensions}-dimensional vector</strong>
              {engine.semantic ? (
                <> using <strong>{engine.encoder}</strong></>
              ) : (
                <> using a deterministic hashing encoder</>
              )}
              . We search for nearest neighbours with{" "}
              <strong>{engine.index}</strong> under {engine.similarity} similarity, then blend
              that score ({Math.round(engine.vector_weight * 100)}%) with explicit skill and
              interest overlap ({Math.round(engine.overlap_weight * 100)}%) so every match can
              explain itself. Results refresh nightly and whenever you edit your profile.
            </p>
          </div>
        </div>
      )}

      {profileThin && (
        <div className="mb-6 flex flex-wrap items-center gap-3 rounded-xl border border-warning/25 bg-warning-light px-4 py-3">
          <span className="text-lg" aria-hidden>⚠️</span>
          <span className="min-w-0 flex-1 text-sm text-warning">
            Your matches will be weak until you add skills and interests.
          </span>
          <Link href="/dashboard/profile/settings">
            <Button size="sm" variant="outline">Complete profile</Button>
          </Link>
        </div>
      )}

      {/* TABS */}
      <div className="mb-5 flex border-b border-secondary/10">
        {(["problems", "teams", "collaborators"] as Tab[]).map((value) => (
          <button
            key={value}
            onClick={() => setTab(value)}
            className={cn(
              "-mb-px border-b-2 px-5 py-2.5 text-sm font-medium capitalize transition-colors",
              tab === value
                ? "border-primary font-semibold text-primary"
                : "border-transparent text-secondary/50 hover:text-secondary"
            )}
          >
            {value === "problems"
              ? "🔍 Problem matches"
              : value === "teams"
                ? "👥 Teams recruiting"
                : "🤝 Collaborator matches"}
            <span className="ml-2 rounded-full bg-primary-light px-2 py-0.5 text-xs font-semibold text-primary">
              {value === "problems"
                ? problemMatches.data?.length ?? 0
                : value === "teams"
                  ? teamMatches.data?.length ?? 0
                  : userMatches.data?.length ?? 0}
            </span>
          </button>
        ))}
      </div>

      {/* RESULTS */}
      {active.isLoading && (
        <div className="flex flex-col gap-3">
          <CardSkeleton />
          <CardSkeleton />
          <CardSkeleton />
        </div>
      )}

      {!active.isLoading && tab === "teams" && teamRecommendations.length === 0 && (
        <EmptyState
          icon="👥"
          title="No teams recruiting on your matches"
          description="Teams appear here when they are recruiting on a problem that matches your profile."
          action={{ label: "Browse problems", href: "/dashboard/problems" }}
        />
      )}

      {!active.isLoading && tab === "teams" && teamRecommendations.length > 0 && (
        <div className="flex flex-col gap-3">
          {teamRecommendations.map((recommendation) => (
            <TeamRecommendationRow
              key={recommendation.team.id}
              recommendation={recommendation}
            />
          ))}
        </div>
      )}

      {!active.isLoading && tab !== "teams" && matches.length === 0 && (
        <EmptyState
          icon="🤖"
          title="No matches yet"
          description={
            tab === "problems"
              ? "Add skills and interests so the engine can find relevant problems for you."
              : "Complete your profile to discover collaborators working on what you care about."
          }
          action={{ label: "Complete your profile", href: "/dashboard/profile/settings" }}
        />
      )}

      {!active.isLoading && matches.length > 0 && tab === "problems" && (
        <div className="flex flex-col gap-3">
          {matches.map((match, index) => (
            <ProblemMatchRow
              key={match.problem?.id ?? index}
              match={match}
              rank={index + 1}
            />
          ))}
        </div>
      )}

      {!active.isLoading && matches.length > 0 && tab === "collaborators" && (
        <div className="grid gap-3 sm:grid-cols-2">
          {matches.map((match, index) => (
            <CollaboratorMatchCard
              key={match.user?.id ?? index}
              match={match}
              onConnect={(userId) => connect.mutate(userId)}
              connecting={connect.isPending}
            />
          ))}
        </div>
      )}
    </div>
  );
}

/** A recruiting team on a problem that matches you. */
function TeamRecommendationRow({
  recommendation,
}: {
  recommendation: import("@/types").TeamRecommendation;
}) {
  const { team, problem, match_score, open_seats } = recommendation;
  const [requested, setRequested] = useState(false);

  const requestJoin = useMutation({
    mutationFn: () => teamsApi.requestJoin(team.slug),
    onSuccess: () => {
      setRequested(true);
      toast.success(`Request sent to ${team.name}`);
    },
    onError: (error) => toast.error(errorMessage(error, "Could not send the request")),
  });

  return (
    <div className="flex gap-4 rounded-xl border border-secondary/10 bg-white p-5 transition-colors hover:border-primary">
      <div className="flex h-11 w-11 flex-shrink-0 items-center justify-center rounded-xl bg-primary-light text-xl">
        {problem?.domain?.icon ?? "👥"}
      </div>

      <div className="min-w-0 flex-1">
        <div className="mb-1.5 flex items-start justify-between gap-3">
          <Link
            href={`/dashboard/teams/${team.slug}`}
            className="text-[15px] font-semibold leading-snug text-secondary hover:text-primary"
          >
            {team.name}
          </Link>
          <MatchScore score={match_score} />
        </div>

        {problem && (
          <div className="mb-2 text-xs text-secondary/50">
            Working on{" "}
            <Link
              href={`/dashboard/problems/${problem.slug}`}
              className="font-medium text-secondary/70 hover:text-primary"
            >
              {problem.title}
            </Link>
          </div>
        )}

        {team.mission && (
          <p className="mb-2.5 text-xs leading-relaxed text-secondary/60 line-clamp-2">
            {team.mission}
          </p>
        )}

        <div className="mb-3 flex flex-wrap items-center gap-3">
          <div className="flex -space-x-1.5">
            {team.members.slice(0, 5).map((member) => (
              <Avatar
                key={member.user.id}
                name={member.user.full_name}
                src={member.user.avatar_url}
                size="xs"
                className="ring-2 ring-white"
              />
            ))}
          </div>
          <span className="text-xs text-secondary/45">
            {team.member_count} / {team.max_size} members
          </span>
          <Badge variant="success" size="xs">
            {pluralise(open_seats, "seat")} open
          </Badge>
        </div>

        <MatchReasonChips reasons={recommendation.match_reasons} limit={4} />
      </div>

      <div className="flex flex-shrink-0 flex-col gap-1.5">
        <Button
          size="sm"
          disabled={requested}
          loading={requestJoin.isPending}
          onClick={() => requestJoin.mutate()}
        >
          {requested ? "Requested" : "Request to join"}
        </Button>
        <Link href={`/dashboard/teams/${team.slug}`}>
          <Button variant="outline" size="sm" fullWidth>
            View
          </Button>
        </Link>
      </div>
    </div>
  );
}
