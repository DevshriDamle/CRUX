"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";

import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader, CardTitle } from "@/components/ui/Card";
import { CardSkeleton, EmptyState, ProgressBar } from "@/components/ui/States";
import { useMyInvites, useMyTeams } from "@/hooks/useTeam";
import { errorMessage, teamsApi } from "@/lib/api";
import { toast } from "@/lib/store";
import { pluralise, timeAgo, titleCase } from "@/lib/utils";

export default function MyTeamsPage() {
  const queryClient = useQueryClient();
  const { data: teams, isLoading } = useMyTeams();
  const { data: invites } = useMyInvites();

  const { data: myRequests } = useQuery({
    queryKey: ["teams", "my-requests"],
    queryFn: teamsApi.myJoinRequests,
  });

  const respondInvite = useMutation({
    mutationFn: ({ id, action }: { id: string; action: "accept" | "decline" }) =>
      teamsApi.respondInvite(id, action),
    onSuccess: (_invite, variables) => {
      queryClient.invalidateQueries({ queryKey: ["teams"] });
      toast.success(
        variables.action === "accept" ? "You joined the team" : "Invite declined"
      );
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  const withdrawRequest = useMutation({
    mutationFn: (id: string) => teamsApi.withdrawRequest(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["teams", "my-requests"] });
      toast.success("Request withdrawn");
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  const pendingRequests = (myRequests ?? []).filter((request) => request.status === "pending");

  return (
    <div className="mx-auto max-w-5xl p-5 sm:p-7">
      <div className="mb-6">
        <h1 className="mb-1 font-display text-xl font-bold text-secondary">My Teams</h1>
        <p className="text-sm text-secondary/55">Your active collaborations</p>
      </div>

      {/* INVITES */}
      {invites && invites.length > 0 && (
        <Card className="mb-5 border-accent/25">
          <CardHeader>
            <CardTitle>🤝 Team invitations</CardTitle>
            <Badge variant="accent" size="xs">{invites.length}</Badge>
          </CardHeader>
          {invites.map((invite) => (
            <div
              key={invite.id}
              className="flex flex-wrap items-center gap-3 border-b border-secondary/10 px-5 py-4 last:border-0"
            >
              <div className="min-w-0 flex-1">
                <div className="mb-0.5 text-sm font-semibold text-secondary">
                  {invite.team?.name ?? "A team"}
                  {invite.role !== "member" && (
                    <Badge variant="purple" size="xs" className="ml-2">
                      as {titleCase(invite.role)}
                    </Badge>
                  )}
                </div>
                <div className="text-xs text-secondary/55">
                  {invite.inviter ? `Invited by ${invite.inviter.full_name}` : "You were invited"}
                  {" · "}
                  {timeAgo(invite.created_at)}
                </div>
                {invite.message && (
                  <p className="mt-1.5 text-xs italic text-secondary/60">
                    “{invite.message}”
                  </p>
                )}
              </div>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => respondInvite.mutate({ id: invite.id, action: "decline" })}
                  disabled={respondInvite.isPending}
                >
                  Decline
                </Button>
                <Button
                  size="sm"
                  onClick={() => respondInvite.mutate({ id: invite.id, action: "accept" })}
                  loading={respondInvite.isPending}
                >
                  Accept
                </Button>
              </div>
            </div>
          ))}
        </Card>
      )}

      {/* PENDING REQUESTS */}
      {pendingRequests.length > 0 && (
        <Card className="mb-5">
          <CardHeader>
            <CardTitle>⏳ Your pending requests</CardTitle>
          </CardHeader>
          {pendingRequests.map((request) => (
            <div
              key={request.id}
              className="flex items-center gap-3 border-b border-secondary/10 px-5 py-3.5 last:border-0"
            >
              <div className="min-w-0 flex-1">
                <div className="text-sm font-medium text-secondary">
                  {request.team?.name ?? "A team"}
                </div>
                <div className="text-xs text-secondary/50">
                  Sent {timeAgo(request.created_at)}
                </div>
              </div>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => withdrawRequest.mutate(request.id)}
                disabled={withdrawRequest.isPending}
              >
                Withdraw
              </Button>
            </div>
          ))}
        </Card>
      )}

      {/* TEAMS */}
      {isLoading && (
        <div className="grid gap-4 sm:grid-cols-2">
          <CardSkeleton />
          <CardSkeleton />
        </div>
      )}

      {!isLoading && (
        <div className="grid gap-4 sm:grid-cols-2">
          {(teams ?? []).map((team) => (
            <Link key={team.id} href={`/dashboard/teams/${team.slug}`} className="block">
              <Card className="overflow-hidden transition-all hover:-translate-y-0.5 hover:border-primary hover:shadow-md">
                <div className="h-1.5 bg-primary" />
                <div className="p-5">
                  <div className="mb-3 flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="font-display text-base font-bold text-secondary">
                        {team.name}
                      </div>
                      {team.problem && (
                        <div className="mt-0.5 truncate text-xs text-secondary/45">
                          {team.problem.domain?.icon} {team.problem.title}
                        </div>
                      )}
                    </div>
                    {team.my_role && (
                      <Badge
                        variant={team.my_role === "leader" ? "primary" : "neutral"}
                        size="xs"
                      >
                        {titleCase(team.my_role)}
                      </Badge>
                    )}
                  </div>

                  {team.mission && (
                    <p className="mb-4 text-sm leading-relaxed text-secondary/55 line-clamp-2">
                      {team.mission}
                    </p>
                  )}

                  <div className="mb-4 flex items-center gap-3">
                    <div className="flex -space-x-2">
                      {team.members.slice(0, 5).map((member) => (
                        <Avatar
                          key={member.user.id}
                          name={member.user.full_name}
                          src={member.user.avatar_url}
                          size="sm"
                          className="ring-2 ring-white"
                        />
                      ))}
                    </div>
                    <span className="text-xs text-secondary/50">
                      {team.member_count} / {team.max_size} members
                    </span>
                    {team.open_requests > 0 && team.my_role === "leader" && (
                      <Badge variant="accent" size="xs">
                        {team.open_requests} pending
                      </Badge>
                    )}
                  </div>

                  <div>
                    <div className="mb-1.5 flex justify-between text-xs text-secondary/50">
                      <span>
                        {team.done_tasks} / {team.total_tasks} tasks done
                      </span>
                      <span className="font-semibold text-primary">{team.progress_pct}%</span>
                    </div>
                    <ProgressBar value={team.progress_pct} />
                  </div>
                </div>
              </Card>
            </Link>
          ))}

          <Link
            href="/dashboard/problems"
            className="flex min-h-[200px] flex-col items-center justify-center rounded-xl border-2 border-dashed border-secondary/15 transition-colors hover:border-primary hover:bg-primary-light/30"
          >
            <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-primary-light text-xl">
              +
            </div>
            <div className="mb-1 text-sm font-semibold text-secondary">Join a new team</div>
            <div className="text-xs text-secondary/50">Browse open problems</div>
          </Link>
        </div>
      )}

      {!isLoading && !teams?.length && !invites?.length && (
        <EmptyState
          icon="👥"
          title="You are not on a team yet"
          description="Find a problem you care about, then join a team or form your own."
          action={{ label: "Browse problems", href: "/dashboard/problems" }}
        />
      )}
    </div>
  );
}
