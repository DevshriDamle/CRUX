"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { DiscussionList } from "@/components/discussions/DiscussionList";
import { CreateTeamModal } from "@/components/problems/CreateTeamModal";
import { ShareButton } from "@/components/problems/ShareButton";
import { ReportButton } from "@/components/moderation/ReportButton";
import { Avatar } from "@/components/ui/Avatar";
import { Badge, PROBLEM_STATUS_VARIANT } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { Field, Textarea } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { useProblem, useProblemTeams, useToggleSaveProblem } from "@/hooks/useProblems";
import { errorMessage, problemsApi, teamsApi } from "@/lib/api";
import { toast } from "@/lib/store";
import {
  DURATION_LABELS, IMPACT_ICONS, IMPACT_LABELS, STATUS_LABELS, formatCount, timeAgo,
} from "@/lib/utils";

export default function ProblemDetailPage() {
  const params = useParams<{ slug: string }>();
  const slug = params?.slug;
  const { user } = useCurrentUser();
  const queryClient = useQueryClient();

  const [joinTeam, setJoinTeam] = useState<{ id: string; name: string } | null>(null);
  const [joinMessage, setJoinMessage] = useState("");
  const [createTeamOpen, setCreateTeamOpen] = useState(false);

  const { data: problem, isLoading, isError, error, refetch } = useProblem(slug);
  const { data: teamsPage } = useProblemTeams(problem?.id);
  const toggleSave = useToggleSaveProblem();

  const { data: suggested } = useQuery({
    queryKey: ["problem-suggested", problem?.id],
    queryFn: () => problemsApi.suggestedPeople(problem!.id, 6),
    enabled: Boolean(problem?.id) && problem?.created_by?.id === user?.id,
  });

  const requestJoin = useMutation({
    mutationFn: () => teamsApi.requestJoin(joinTeam!.id, joinMessage.trim() || undefined),
    onSuccess: () => {
      setJoinTeam(null);
      setJoinMessage("");
      queryClient.invalidateQueries({ queryKey: ["problem-teams", problem?.id] });
      toast.success("Request sent — the team leader will review it");
    },
    onError: (err) => toast.error(errorMessage(err, "Could not send the request")),
  });

  if (isLoading) return <LoadingState label="Loading problem…" />;
  if (isError) return <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />;
  if (!problem) return <EmptyState icon="🔍" title="Problem not found" />;

  const teams = teamsPage?.items ?? [];
  const isAuthor = problem.created_by?.id === user?.id;
  const myTeamIds = new Set(
    teams.filter((team) => team.members.some((m) => m.user.id === user?.id)).map((t) => t.id)
  );

  return (
    <div className="mx-auto max-w-5xl p-5 sm:p-7">
      <Link
        href="/dashboard/problems"
        className="mb-4 inline-block text-sm text-secondary/50 transition-colors hover:text-secondary"
      >
        ← Back to problems
      </Link>

      {/* HEADER */}
      <Card className="mb-5 p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0 flex-1">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold uppercase tracking-wide text-primary">
                {problem.domain?.icon} {problem.domain?.name ?? "General"}
              </span>
              <span className="text-secondary/20">·</span>
              <Badge variant={PROBLEM_STATUS_VARIANT[problem.status]}>
                {STATUS_LABELS[problem.status]}
              </Badge>
              {problem.is_saved && <Badge variant="accent">🔖 Saved</Badge>}
            </div>

            <h1 className="mb-3 font-display text-2xl font-bold leading-snug text-secondary">
              {problem.title}
            </h1>

            <div className="flex flex-wrap gap-3 text-xs text-secondary/50">
              {problem.expected_team_size && <span>👥 Team of {problem.expected_team_size}</span>}
              {problem.duration && <span>⏱ {DURATION_LABELS[problem.duration]}</span>}
              {problem.is_remote ? (
                <span>🌐 Remote</span>
              ) : (
                problem.location && <span>📍 {problem.location}</span>
              )}
              <span>👁 {formatCount(problem.view_count)} views</span>
              <span>🔖 {problem.save_count} saves</span>
              <span>🕒 {timeAgo(problem.created_at)}</span>
            </div>
          </div>

          <div className="flex flex-shrink-0 flex-wrap gap-2">
            <Button
              variant={problem.is_saved ? "subtle" : "outline"}
              size="sm"
              onClick={() => toggleSave.mutate(problem.id)}
              loading={toggleSave.isPending}
            >
              {problem.is_saved ? "🔖 Saved" : "🔖 Save"}
            </Button>
            {isAuthor && (
              <Link href={`/dashboard/problems/${problem.slug}/edit`}>
                <Button variant="outline" size="sm">Edit</Button>
              </Link>
            )}
            <ShareButton
              path={`/dashboard/problems/${problem.slug}`}
              title={problem.title}
              text="A problem worth solving on CRUX"
            />
            <ReportButton targetType="problem" targetId={problem.id} />
            <Button size="sm" onClick={() => setCreateTeamOpen(true)}>
              + Form a team
            </Button>
          </div>
        </div>
      </Card>

      <div className="grid gap-5 lg:grid-cols-[1fr_290px]">
        {/* MAIN */}
        <div className="flex flex-col gap-5">
          <Card>
            <CardHeader>
              <CardTitle>About this problem</CardTitle>
            </CardHeader>
            <CardBody>
              <p className="prose-crux">{problem.description}</p>
            </CardBody>
          </Card>

          {/* TEAMS */}
          <Card>
            <CardHeader>
              <CardTitle>🏗 Teams working on this</CardTitle>
              <span className="text-xs text-secondary/50">
                {teams.length === 1 ? "1 team" : `${teams.length} teams`}
              </span>
            </CardHeader>

            {teams.length === 0 ? (
              <EmptyState
                icon="🏗"
                title="No teams yet"
                description="Be the first to form a team around this problem."
                action={{ label: "Form a team", onClick: () => setCreateTeamOpen(true) }}
                className="py-12"
              />
            ) : (
              <div>
                {teams.map((team) => {
                  const isMember = myTeamIds.has(team.id);
                  const isFull = team.member_count >= team.max_size;
                  return (
                    <div
                      key={team.id}
                      className="border-b border-secondary/10 px-5 py-4 last:border-0"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0 flex-1">
                          <div className="mb-1 text-sm font-semibold text-secondary">
                            {team.name}
                          </div>
                          {team.mission && (
                            <p className="mb-2 text-xs leading-relaxed text-secondary/55 line-clamp-2">
                              {team.mission}
                            </p>
                          )}
                          <div className="flex flex-wrap items-center gap-3">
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
                            {team.is_recruiting && !isFull && (
                              <Badge variant="success" size="xs">Recruiting</Badge>
                            )}
                          </div>
                        </div>

                        <div className="flex-shrink-0">
                          {isMember ? (
                            <Link href={`/dashboard/teams/${team.slug}`}>
                              <Button variant="outline" size="sm">Open workspace</Button>
                            </Link>
                          ) : isFull ? (
                            <Button variant="outline" size="sm" disabled>Full</Button>
                          ) : team.is_recruiting ? (
                            <Button
                              size="sm"
                              onClick={() => setJoinTeam({ id: team.slug, name: team.name })}
                            >
                              Request to join
                            </Button>
                          ) : (
                            <Button variant="outline" size="sm" disabled>Not recruiting</Button>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </Card>

          {/* DISCUSSIONS */}
          <DiscussionList problemSlug={problem.slug} canPost={Boolean(user)} />
        </div>

        {/* SIDEBAR */}
        <div className="flex flex-col gap-4">
          <Card>
            <CardHeader>
              <CardTitle>Skills needed</CardTitle>
            </CardHeader>
            <CardBody className="flex flex-wrap gap-1.5">
              {problem.required_skills.length ? (
                problem.required_skills.map((entry) => (
                  <Badge
                    key={entry.skill.id}
                    variant={entry.is_required ? "primary" : "neutral"}
                  >
                    {entry.skill.name}
                  </Badge>
                ))
              ) : (
                <span className="text-xs text-secondary/40">No specific skills listed.</span>
              )}
            </CardBody>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Impact</CardTitle>
            </CardHeader>
            <CardBody>
              <div className="flex items-center gap-2 text-sm text-secondary">
                <span className="text-xl" aria-hidden>
                  {IMPACT_ICONS[problem.impact_category]}
                </span>
                {IMPACT_LABELS[problem.impact_category]}
              </div>
            </CardBody>
          </Card>

          {problem.created_by && (
            <Card>
              <CardHeader>
                <CardTitle>Posted by</CardTitle>
              </CardHeader>
              <CardBody>
                <Link
                  href={`/dashboard/people/${problem.created_by.username}`}
                  className="flex items-center gap-2.5"
                >
                  <Avatar
                    name={problem.created_by.full_name}
                    src={problem.created_by.avatar_url}
                    size="sm"
                  />
                  <div className="min-w-0">
                    <div className="truncate text-sm font-semibold text-secondary">
                      {problem.created_by.full_name}
                    </div>
                    <div className="text-xs text-secondary/45">
                      @{problem.created_by.username}
                    </div>
                  </div>
                </Link>
              </CardBody>
            </Card>
          )}

          {/* Problem → People matches, for the author only. */}
          {isAuthor && suggested && suggested.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>✨ Suggested collaborators</CardTitle>
              </CardHeader>
              <div>
                {suggested.slice(0, 5).map((match) =>
                  match.user ? (
                    <Link
                      key={match.user.id}
                      href={`/dashboard/people/${match.user.username}`}
                      className="flex items-center gap-2.5 border-b border-secondary/10 px-5 py-3 transition-colors last:border-0 hover:bg-background"
                    >
                      <Avatar
                        name={match.user.full_name}
                        src={match.user.avatar_url}
                        size="sm"
                      />
                      <div className="min-w-0 flex-1">
                        <div className="truncate text-sm font-medium text-secondary">
                          {match.user.full_name}
                        </div>
                        {match.match_reasons?.skills_you_have?.length ? (
                          <div className="truncate text-xs text-secondary/45">
                            {match.match_reasons.skills_you_have.slice(0, 2).join(", ")}
                          </div>
                        ) : null}
                      </div>
                      <Badge variant="accent" size="xs">
                        {Math.round(match.match_score * 100)}%
                      </Badge>
                    </Link>
                  ) : null
                )}
              </div>
            </Card>
          )}
        </div>
      </div>

      {/* JOIN MODAL */}
      <Modal
        open={Boolean(joinTeam)}
        onClose={() => setJoinTeam(null)}
        title={`Request to join ${joinTeam?.name ?? ""}`}
        description="Tell the team why you would be a good fit."
        footer={
          <>
            <Button variant="outline" onClick={() => setJoinTeam(null)}>
              Cancel
            </Button>
            <Button onClick={() => requestJoin.mutate()} loading={requestJoin.isPending}>
              Send request
            </Button>
          </>
        }
      >
        <Field label="Message" htmlFor="join_message" hint="Optional, but it helps a lot.">
          <Textarea
            id="join_message"
            value={joinMessage}
            onChange={(event) => setJoinMessage(event.target.value)}
            rows={4}
            maxLength={500}
            placeholder="I have shipped a similar offline-first app and can take the sync layer…"
          />
        </Field>
      </Modal>

      <CreateTeamModal
        open={createTeamOpen}
        onClose={() => setCreateTeamOpen(false)}
        problemId={problem.id}
        problemTitle={problem.title}
      />
    </div>
  );
}
