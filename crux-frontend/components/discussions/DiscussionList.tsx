"use client";

import Link from "next/link";
import { useState } from "react";

import { FormError } from "@/components/auth/AuthShell";
import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader, CardTitle } from "@/components/ui/Card";
import { Field, Input, Select, Textarea } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { EmptyState, ListSkeleton } from "@/components/ui/States";
import { useCreateDiscussion, useDiscussions } from "@/hooks/useProblems";
import { errorMessage } from "@/lib/api";
import {
  DISCUSSION_CATEGORY_ICONS, DISCUSSION_CATEGORY_LABELS, cn, timeAgo,
} from "@/lib/utils";

const CATEGORIES = ["general", "idea", "feedback", "resource", "question"] as const;

interface DiscussionListProps {
  problemSlug: string;
  canPost: boolean;
}

export function DiscussionList({ problemSlug, canPost }: DiscussionListProps) {
  const [category, setCategory] = useState<string | undefined>();
  const [composerOpen, setComposerOpen] = useState(false);

  const { data, isLoading } = useDiscussions(problemSlug, category);
  const discussions = data?.items ?? [];

  return (
    <Card>
      <CardHeader>
        <CardTitle>💬 Discussions</CardTitle>
        <div className="flex items-center gap-2">
          <Select
            aria-label="Filter by category"
            value={category ?? ""}
            onChange={(event) => setCategory(event.target.value || undefined)}
            className="w-auto py-1 text-xs"
          >
            <option value="">All</option>
            {CATEGORIES.map((value) => (
              <option key={value} value={value}>
                {DISCUSSION_CATEGORY_LABELS[value]}
              </option>
            ))}
          </Select>
          {canPost && (
            <Button size="sm" onClick={() => setComposerOpen(true)}>
              + New
            </Button>
          )}
        </div>
      </CardHeader>

      {isLoading && <ListSkeleton rows={2} />}

      {!isLoading && discussions.length === 0 && (
        <EmptyState
          icon="💬"
          title="No discussions yet"
          description={
            canPost
              ? "Ask a question, float an idea, or share a resource to get things moving."
              : "Sign in to start the conversation."
          }
          action={canPost ? { label: "Start a discussion", onClick: () => setComposerOpen(true) } : undefined}
          className="py-12"
        />
      )}

      {!isLoading && discussions.length > 0 && (
        <div>
          {discussions.map((discussion) => (
            <Link
              key={discussion.id}
              href={`/dashboard/problems/${problemSlug}/discussions/${discussion.id}`}
              className="flex gap-3 border-b border-secondary/10 px-5 py-3.5 transition-colors last:border-0 hover:bg-background"
            >
              <span className="mt-0.5 text-base" aria-hidden>
                {DISCUSSION_CATEGORY_ICONS[discussion.category] ?? "💬"}
              </span>
              <div className="min-w-0 flex-1">
                <div className="mb-1 flex items-center gap-2">
                  {discussion.is_pinned && (
                    <Badge variant="warning" size="xs">📌 Pinned</Badge>
                  )}
                  {discussion.is_locked && (
                    <Badge variant="neutral" size="xs">🔒 Locked</Badge>
                  )}
                  <span className="truncate text-sm font-semibold text-secondary">
                    {discussion.title}
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-2 text-xs text-secondary/45">
                  {discussion.author && (
                    <span className="flex items-center gap-1.5">
                      <Avatar
                        name={discussion.author.full_name}
                        src={discussion.author.avatar_url}
                        size="xs"
                      />
                      {discussion.author.full_name}
                    </span>
                  )}
                  <span>·</span>
                  <span>{DISCUSSION_CATEGORY_LABELS[discussion.category]}</span>
                  <span>·</span>
                  <span>
                    {discussion.comment_count === 1
                      ? "1 comment"
                      : `${discussion.comment_count} comments`}
                  </span>
                  <span>·</span>
                  <span>{timeAgo(discussion.last_activity_at ?? discussion.created_at)}</span>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}

      <NewDiscussionModal
        open={composerOpen}
        onClose={() => setComposerOpen(false)}
        problemSlug={problemSlug}
      />
    </Card>
  );
}

function NewDiscussionModal({
  open, onClose, problemSlug,
}: { open: boolean; onClose: () => void; problemSlug: string }) {
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState<string>("general");
  const [body, setBody] = useState("");
  const [error, setError] = useState<string | null>(null);

  const createDiscussion = useCreateDiscussion(problemSlug);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    if (title.trim().length < 5) {
      setError("Give the discussion a title of at least 5 characters.");
      return;
    }
    try {
      await createDiscussion.mutateAsync({
        title: title.trim(),
        category,
        body: body.trim() || undefined,
      });
      setTitle("");
      setBody("");
      setCategory("general");
      onClose();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Start a discussion"
      description="Discussions stay attached to this problem, so context never gets lost."
      footer={
        <>
          <Button variant="outline" onClick={onClose} type="button">
            Cancel
          </Button>
          <Button onClick={submit} loading={createDiscussion.isPending}>
            Post discussion
          </Button>
        </>
      }
    >
      <form onSubmit={submit}>
        <FormError message={error} />

        <Field label="Category" htmlFor="discussion_category">
          <div className="flex flex-wrap gap-1.5">
            {CATEGORIES.map((value) => (
              <button
                key={value}
                type="button"
                onClick={() => setCategory(value)}
                aria-pressed={category === value}
                className={cn(
                  "rounded-full border px-3 py-1.5 text-xs font-semibold transition-colors",
                  category === value
                    ? "border-primary bg-primary text-white"
                    : "border-secondary/15 bg-white text-secondary/60 hover:border-primary/40"
                )}
              >
                {DISCUSSION_CATEGORY_ICONS[value]} {DISCUSSION_CATEGORY_LABELS[value]}
              </button>
            ))}
          </div>
        </Field>

        <Field label="Title" htmlFor="discussion_title" required>
          <Input
            id="discussion_title"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="Which model architecture should we start with?"
            maxLength={200}
            autoFocus
            required
          />
        </Field>

        <Field label="Opening post" htmlFor="discussion_body" hint="Optional, but it helps people reply.">
          <Textarea
            id="discussion_body"
            value={body}
            onChange={(event) => setBody(event.target.value)}
            rows={5}
            maxLength={5000}
            placeholder="Share your thinking so far…"
          />
        </Field>
      </form>
    </Modal>
  );
}
