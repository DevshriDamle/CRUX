"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { ReviewTeammateModal } from "@/components/workspace/ReviewTeammateModal";
import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { Field, Input, Textarea } from "@/components/ui/Field";
import { ConfirmDialog, Modal } from "@/components/ui/Modal";
import { EmptyState, ProgressBar } from "@/components/ui/States";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { useBoard, useJoinRequests, useMilestones, useTeam } from "@/hooks/useTeam";
import { errorMessage, teamsApi } from "@/lib/api";
import { toast } from "@/lib/store";
import { formatDate, formatRepLevel, isOverdue, timeAgo, titleCase } from "@/lib/utils";

export default function WorkspaceOverviewPage() {
  const params = useParams<{ slug: string }>();
  const slug = params?.slug;
  const queryClient = useQueryClient();
  const { user } = useCurrentUser();

  const { data: team } = useTeam(slug);
  const { data: board } = useBoard(slug);
  const isLeader = team?.my_role === "leader";

  const { milestones, createMilestone, toggleMilestone } = useMilestones(slug);
  const { requests, review } = useJoinRequests(slug, isLeader);

  const [milestoneOpen, setMilestoneOpen] = useState(false);
  const [milestoneTitle, setMilestoneTitle] = useState("");
  const [milestoneDue, setMilestoneDue] = useState("");
  const [reviewTarget, setReviewTarget] = useState<{ id: string; name: string } | null>(null);
  const [leaveOpen, setLeaveOpen] = useState(false);

  const removeMember = useMutation({
    mutationFn: (userId: string) => teamsApi.removeMember(slug as string, userId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["team", slug] });
      toast.success("Member removed");
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  const leaveTeam = useMutation({
    mutationFn: () => teamsApi.removeMember(slug as string, user!.id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["teams"] });
      toast.success("You left the team");
      window.location.href = "/dashboard/teams";
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  const totalTasks = board ? Object.values(board).flat().length : team?.total_tasks ?? 0;
  const doneTasks = board?.done.length ?? team?.done_tasks ?? 0;
  const progress = totalTasks ? Math.round((doneTasks / totalTasks) * 100) : 0;
  const milestoneList = milestones.data ?? [];

  function submitMilestone(event: React.FormEvent) {
    event.preventDefault();
    if (!milestoneTitle.trim()) return;
    createMilestone.mutate(
      {
        title: milestoneTitle.trim(),
        due_date: milestoneDue ? new Date(milestoneDue).toISOString() : null,
      },
      {
        onSuccess: () => {
          setMilestoneTitle("");
          setMilestoneDue("");
          setMilestoneOpen(false);
        },
      }
    );
  }

  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto max-w-4xl p-5 sm:p-6">
        {/* STATS */}
        <div className="mb-6 grid grid-cols-2 gap-3.5 sm:grid-cols-4">
          <Card className="p-4">
            <div className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-secondary/50">
              Progress
            </div>
            <div className="font-display text-2xl font-bold text-secondary">{progress}%</div>
            <ProgressBar value={progress} className="mt-2" />
          </Card>
          <Card className="p-4">
            <div className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-secondary/50">
              Tasks
            </div>
            <div className="font-display text-2xl font-bold text-secondary">{totalTasks}</div>
            <div className="mt-1 text-xs text-secondary/50">
              {board?.in_progress.length ?? 0} active · {doneTasks} done
            </div>
          </Card>
          <Card className="p-4">
            <div className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-secondary/50">
              Members
            </div>
            <div className="font-display text-2xl font-bold text-secondary">
              {team?.member_count ?? 0}
            </div>
            <div className="mt-1 text-xs text-secondary/50">of {team?.max_size ?? "—"} max</div>
          </Card>
          <Card className="p-4">
            <div className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-secondary/50">
              Status
            </div>
            <div className="font-display text-2xl font-bold text-secondary">
              {team?.is_recruiting ? "Open" : "Closed"}
            </div>
            <div className="mt-1 text-xs text-secondary/50">
              {team?.is_recruiting ? "Recruiting" : "Not recruiting"}
            </div>
          </Card>
        </div>

        {team?.mission && (
          <Card className="mb-6 p-5">
            <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-secondary/50">
              Mission
            </div>
            <p className="text-sm leading-relaxed text-secondary">{team.mission}</p>
          </Card>
        )}

        {/* JOIN REQUESTS */}
        {isLeader && (requests.data?.length ?? 0) > 0 && (
          <Card className="mb-6 border-accent/25">
            <CardHeader>
              <CardTitle>📨 Join requests</CardTitle>
              <Badge variant="accent" size="xs">{requests.data?.length}</Badge>
            </CardHeader>
            {requests.data?.map((request) => (
              <div
                key={request.id}
                className="flex flex-wrap items-start gap-3 border-b border-secondary/10 px-5 py-4 last:border-0"
              >
                {request.user && (
                  <Avatar
                    name={request.user.full_name}
                    src={request.user.avatar_url}
                    size="md"
                  />
                )}
                <div className="min-w-0 flex-1">
                  <Link
                    href={`/dashboard/people/${request.user?.username}`}
                    className="text-sm font-semibold text-secondary hover:text-primary"
                  >
                    {request.user?.full_name}
                  </Link>
                  <div className="mb-1.5 text-xs text-secondary/50">
                    {request.user && formatRepLevel(request.user.reputation_level)} ·{" "}
                    {timeAgo(request.created_at)}
                  </div>
                  {request.message && (
                    <p className="rounded-lg bg-background px-3 py-2 text-xs italic leading-relaxed text-secondary/70">
                      “{request.message}”
                    </p>
                  )}
                </div>
                <div className="flex gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => review.mutate({ id: request.id, status: "rejected" })}
                    disabled={review.isPending}
                  >
                    Decline
                  </Button>
                  <Button
                    size="sm"
                    onClick={() => review.mutate({ id: request.id, status: "accepted" })}
                    loading={review.isPending}
                  >
                    Accept
                  </Button>
                </div>
              </div>
            ))}
          </Card>
        )}

        {/* MILESTONES */}
        <Card className="mb-6">
          <CardHeader>
            <CardTitle>🏁 Milestones</CardTitle>
            <Button size="sm" variant="outline" onClick={() => setMilestoneOpen(true)}>
              + Add
            </Button>
          </CardHeader>

          {milestoneList.length === 0 ? (
            <EmptyState
              icon="🏁"
              title="No milestones yet"
              description="Break the work into checkpoints the whole team can see."
              action={{ label: "Add a milestone", onClick: () => setMilestoneOpen(true) }}
              className="py-10"
            />
          ) : (
            <div>
              {milestoneList.map((milestone) => (
                <div
                  key={milestone.id}
                  className="flex items-center gap-3 border-b border-secondary/10 px-5 py-3 last:border-0"
                >
                  <button
                    onClick={() => toggleMilestone.mutate(milestone.id)}
                    aria-label={
                      milestone.is_complete ? "Mark as incomplete" : "Mark as complete"
                    }
                    className={`flex h-5 w-5 flex-shrink-0 items-center justify-center rounded-full border-2 text-[10px] transition-colors ${
                      milestone.is_complete
                        ? "border-success bg-success text-white"
                        : "border-secondary/25 hover:border-primary"
                    }`}
                  >
                    {milestone.is_complete ? "✓" : ""}
                  </button>
                  <div className="min-w-0 flex-1">
                    <div
                      className={`text-sm font-semibold ${
                        milestone.is_complete
                          ? "text-secondary/40 line-through"
                          : "text-secondary"
                      }`}
                    >
                      {milestone.title}
                    </div>
                    {milestone.due_date && (
                      <div
                        className={`text-xs ${
                          !milestone.is_complete && isOverdue(milestone.due_date)
                            ? "font-semibold text-danger"
                            : "text-secondary/40"
                        }`}
                      >
                        Due {formatDate(milestone.due_date)}
                        {!milestone.is_complete && isOverdue(milestone.due_date) && " · overdue"}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* MEMBERS */}
        <Card className="mb-6">
          <CardHeader>
            <CardTitle>👥 Team members</CardTitle>
          </CardHeader>
          <div>
            {team?.members.map((member) => {
              const isSelf = member.user.id === user?.id;
              return (
                <div
                  key={member.user.id}
                  className="flex items-center gap-3 border-b border-secondary/10 px-5 py-3 last:border-0"
                >
                  <Avatar
                    name={member.user.full_name}
                    src={member.user.avatar_url}
                    size="sm"
                  />
                  <div className="min-w-0 flex-1">
                    <Link
                      href={`/dashboard/people/${member.user.username}`}
                      className="text-sm font-semibold text-secondary hover:text-primary"
                    >
                      {member.user.full_name}
                      {isSelf && <span className="ml-1.5 text-xs text-secondary/40">(you)</span>}
                    </Link>
                    <div className="text-xs text-secondary/50">
                      {formatRepLevel(member.user.reputation_level)} ·{" "}
                      {member.user.reputation_score} rep
                    </div>
                  </div>
                  <Badge
                    variant={
                      member.role === "leader"
                        ? "primary"
                        : member.role === "mentor"
                          ? "purple"
                          : "neutral"
                    }
                    size="xs"
                  >
                    {titleCase(member.role)}
                  </Badge>
                  {!isSelf && (
                    <div className="flex gap-1.5">
                      <Button
                        variant="ghost"
                        size="xs"
                        onClick={() =>
                          setReviewTarget({
                            id: member.user.id,
                            name: member.user.full_name,
                          })
                        }
                      >
                        ⭐ Review
                      </Button>
                      {isLeader && (
                        <Button
                          variant="ghost"
                          size="xs"
                          className="!text-danger"
                          onClick={() => removeMember.mutate(member.user.id)}
                          disabled={removeMember.isPending}
                        >
                          Remove
                        </Button>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
          <div className="border-t border-secondary/10 px-5 py-3">
            <Button variant="ghost" size="sm" onClick={() => setLeaveOpen(true)}>
              Leave this team
            </Button>
          </div>
        </Card>

        {/* PROBLEM CONTEXT */}
        {team?.problem && (
          <Card>
            <CardHeader>
              <CardTitle>🔍 The problem</CardTitle>
              <Link
                href={`/dashboard/problems/${team.problem.slug}`}
                className="text-xs font-semibold text-primary"
              >
                Open →
              </Link>
            </CardHeader>
            <CardBody>
              <div className="mb-1.5 font-semibold text-secondary">{team.problem.title}</div>
              {team.problem.description && (
                <p className="text-sm leading-relaxed text-secondary/60 line-clamp-4">
                  {team.problem.description}
                </p>
              )}
            </CardBody>
          </Card>
        )}
      </div>

      {/* ADD MILESTONE */}
      <Modal
        open={milestoneOpen}
        onClose={() => setMilestoneOpen(false)}
        title="Add a milestone"
        footer={
          <>
            <Button variant="outline" onClick={() => setMilestoneOpen(false)}>
              Cancel
            </Button>
            <Button onClick={submitMilestone} loading={createMilestone.isPending}>
              Add milestone
            </Button>
          </>
        }
      >
        <form onSubmit={submitMilestone}>
          <Field label="Title" htmlFor="milestone_title" required>
            <Input
              id="milestone_title"
              value={milestoneTitle}
              onChange={(event) => setMilestoneTitle(event.target.value)}
              placeholder="Ship the v1 model"
              autoFocus
              required
            />
          </Field>
          <Field label="Due date" htmlFor="milestone_due">
            <Input
              id="milestone_due"
              type="date"
              value={milestoneDue}
              onChange={(event) => setMilestoneDue(event.target.value)}
            />
          </Field>
        </form>
      </Modal>

      <ReviewTeammateModal
        open={Boolean(reviewTarget)}
        onClose={() => setReviewTarget(null)}
        teamSlug={slug as string}
        teammate={reviewTarget}
      />

      <ConfirmDialog
        open={leaveOpen}
        onClose={() => setLeaveOpen(false)}
        onConfirm={() => leaveTeam.mutate()}
        title="Leave this team?"
        description="You will lose access to the workspace. A leader must hand over the role before leaving."
        confirmLabel="Leave team"
        destructive
        loading={leaveTeam.isPending}
      />
    </div>
  );
}
