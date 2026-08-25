"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { ReportButton } from "@/components/moderation/ReportButton";
import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody } from "@/components/ui/Card";
import { Textarea } from "@/components/ui/Field";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { useCommentMutations, useDiscussion } from "@/hooks/useProblems";
import { errorMessage } from "@/lib/api";
import {
  DISCUSSION_CATEGORY_ICONS, DISCUSSION_CATEGORY_LABELS, cn, timeAgo,
} from "@/lib/utils";
import type { Comment } from "@/types";

export default function DiscussionThreadPage() {
  const params = useParams<{ slug: string; id: string }>();
  const slug = params?.slug;
  const discussionId = params?.id;

  const { user } = useCurrentUser();
  const { data: discussion, isLoading, isError, error, refetch } = useDiscussion(discussionId);
  const mutations = useCommentMutations(discussionId);

  const [reply, setReply] = useState("");

  if (isLoading) return <LoadingState label="Loading discussion…" />;
  if (isError) return <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />;
  if (!discussion) return <EmptyState icon="💬" title="Discussion not found" />;

  async function postComment(event: React.FormEvent) {
    event.preventDefault();
    if (!reply.trim()) return;
    await mutations.addComment.mutateAsync({ body: reply.trim() });
    setReply("");
  }

  const commentCount = countComments(discussion.comments);

  return (
    <div className="mx-auto max-w-3xl p-5 sm:p-7">
      <Link
        href={`/dashboard/problems/${slug}`}
        className="mb-4 inline-block text-sm text-secondary/50 transition-colors hover:text-secondary"
      >
        ← Back to the problem
      </Link>

      <Card className="mb-5">
        <CardBody>
          <div className="mb-2.5 flex flex-wrap items-center gap-2">
            <Badge variant="primary" size="xs">
              {DISCUSSION_CATEGORY_ICONS[discussion.category]}{" "}
              {DISCUSSION_CATEGORY_LABELS[discussion.category]}
            </Badge>
            {discussion.is_pinned && <Badge variant="warning" size="xs">📌 Pinned</Badge>}
            {discussion.is_locked && <Badge variant="neutral" size="xs">🔒 Locked</Badge>}
          </div>

          <h1 className="mb-3 font-display text-xl font-bold leading-snug text-secondary">
            {discussion.title}
          </h1>

          <div className="flex flex-wrap items-center gap-2 text-xs text-secondary/45">
            {discussion.author && (
              <Link
                href={`/dashboard/people/${discussion.author.username}`}
                className="flex items-center gap-1.5 hover:text-secondary"
              >
                <Avatar
                  name={discussion.author.full_name}
                  src={discussion.author.avatar_url}
                  size="xs"
                />
                {discussion.author.full_name}
              </Link>
            )}
            <span>·</span>
            <span>{timeAgo(discussion.created_at)}</span>
            <span>·</span>
            <span>{commentCount === 1 ? "1 comment" : `${commentCount} comments`}</span>
            <span>·</span>
            <span>👁 {discussion.view_count}</span>
            <span className="ml-auto">
              <ReportButton targetType="discussion" targetId={discussion.id} asLink />
            </span>
          </div>
        </CardBody>
      </Card>

      {/* COMMENT TREE */}
      <div className="mb-5 flex flex-col gap-3">
        {discussion.comments.length === 0 ? (
          <EmptyState
            icon="💬"
            title="No comments yet"
            description="Be the first to weigh in."
            className="rounded-xl border border-secondary/10 bg-white py-12"
          />
        ) : (
          discussion.comments.map((comment) => (
            <CommentNode
              key={comment.id}
              comment={comment}
              depth={0}
              currentUserId={user?.id}
              locked={discussion.is_locked}
              mutations={mutations}
            />
          ))
        )}
      </div>

      {/* COMPOSER */}
      {discussion.is_locked ? (
        <Card>
          <CardBody className="text-center text-sm text-secondary/50">
            🔒 This discussion is locked. No new comments can be added.
          </CardBody>
        </Card>
      ) : (
        <Card>
          <CardBody>
            <form onSubmit={postComment}>
              <Textarea
                value={reply}
                onChange={(event) => setReply(event.target.value)}
                rows={3}
                maxLength={5000}
                placeholder="Add to the discussion… use @username to mention someone."
                aria-label="Your comment"
              />
              <div className="mt-3 flex justify-end">
                <Button
                  type="submit"
                  disabled={!reply.trim()}
                  loading={mutations.addComment.isPending}
                >
                  Post comment
                </Button>
              </div>
            </form>
          </CardBody>
        </Card>
      )}
    </div>
  );
}

function countComments(comments: Comment[]): number {
  return comments.reduce((total, comment) => total + 1 + countComments(comment.replies), 0);
}

interface CommentNodeProps {
  comment: Comment;
  depth: number;
  currentUserId?: string;
  locked: boolean;
  mutations: ReturnType<typeof useCommentMutations>;
}

const MAX_DEPTH = 2;

function CommentNode({ comment, depth, currentUserId, locked, mutations }: CommentNodeProps) {
  const [replying, setReplying] = useState(false);
  const [replyText, setReplyText] = useState("");
  const [editing, setEditing] = useState(false);
  const [editText, setEditText] = useState(comment.body);

  const isAuthor = currentUserId && comment.author?.id === currentUserId;

  async function submitReply(event: React.FormEvent) {
    event.preventDefault();
    if (!replyText.trim()) return;
    await mutations.addComment.mutateAsync({
      body: replyText.trim(),
      parent_id: comment.id,
    });
    setReplyText("");
    setReplying(false);
  }

  async function submitEdit(event: React.FormEvent) {
    event.preventDefault();
    if (!editText.trim()) return;
    await mutations.updateComment.mutateAsync({ id: comment.id, body: editText.trim() });
    setEditing(false);
  }

  return (
    <div className={cn(depth > 0 && "ml-5 border-l-2 border-secondary/10 pl-4 sm:ml-8")}>
      <div className="rounded-xl border border-secondary/10 bg-white p-4">
        <div className="mb-2 flex items-center gap-2">
          {comment.author ? (
            <Link
              href={`/dashboard/people/${comment.author.username}`}
              className="flex items-center gap-2 hover:opacity-80"
            >
              <Avatar
                name={comment.author.full_name}
                src={comment.author.avatar_url}
                size="xs"
              />
              <span className="text-sm font-semibold text-secondary">
                {comment.author.full_name}
              </span>
            </Link>
          ) : (
            <span className="text-sm text-secondary/40">Deleted user</span>
          )}
          <span className="text-xs text-secondary/35">{timeAgo(comment.created_at)}</span>
          {comment.updated_at && comment.updated_at !== comment.created_at && (
            <span className="text-xs text-secondary/25">(edited)</span>
          )}
        </div>

        {editing ? (
          <form onSubmit={submitEdit}>
            <Textarea
              value={editText}
              onChange={(event) => setEditText(event.target.value)}
              rows={3}
              maxLength={5000}
            />
            <div className="mt-2 flex gap-2">
              <Button size="sm" type="submit" loading={mutations.updateComment.isPending}>
                Save
              </Button>
              <Button size="sm" variant="ghost" type="button" onClick={() => setEditing(false)}>
                Cancel
              </Button>
            </div>
          </form>
        ) : (
          <p
            className={cn(
              "whitespace-pre-line text-sm leading-relaxed",
              comment.is_deleted ? "italic text-secondary/35" : "text-secondary/80"
            )}
          >
            {comment.body}
          </p>
        )}

        {!comment.is_deleted && !editing && (
          <div className="mt-3 flex flex-wrap items-center gap-3 text-xs">
            <button
              onClick={() => mutations.upvote.mutate(comment.id)}
              disabled={Boolean(isAuthor)}
              title={isAuthor ? "You cannot upvote your own comment" : "Upvote"}
              className={cn(
                "flex items-center gap-1 font-semibold transition-colors",
                comment.has_upvoted ? "text-primary" : "text-secondary/45 hover:text-primary",
                isAuthor && "cursor-not-allowed opacity-40 hover:text-secondary/45"
              )}
            >
              ▲ {comment.upvotes}
            </button>

            {!locked && depth < MAX_DEPTH && (
              <button
                onClick={() => setReplying((value) => !value)}
                className="font-semibold text-secondary/45 transition-colors hover:text-secondary"
              >
                Reply
              </button>
            )}

            {isAuthor && (
              <>
                <button
                  onClick={() => {
                    setEditText(comment.body);
                    setEditing(true);
                  }}
                  className="font-semibold text-secondary/45 transition-colors hover:text-secondary"
                >
                  Edit
                </button>
                <button
                  onClick={() => mutations.deleteComment.mutate(comment.id)}
                  className="font-semibold text-secondary/45 transition-colors hover:text-danger"
                >
                  Delete
                </button>
              </>
            )}

            {!isAuthor && (
              <ReportButton targetType="comment" targetId={comment.id} asLink />
            )}
          </div>
        )}

        {replying && (
          <form onSubmit={submitReply} className="mt-3">
            <Textarea
              value={replyText}
              onChange={(event) => setReplyText(event.target.value)}
              rows={2}
              maxLength={5000}
              placeholder={`Reply to ${comment.author?.full_name ?? "this comment"}…`}
              autoFocus
            />
            <div className="mt-2 flex gap-2">
              <Button size="sm" type="submit" loading={mutations.addComment.isPending}>
                Reply
              </Button>
              <Button size="sm" variant="ghost" type="button" onClick={() => setReplying(false)}>
                Cancel
              </Button>
            </div>
          </form>
        )}
      </div>

      {comment.replies.length > 0 && (
        <div className="mt-3 flex flex-col gap-3">
          {comment.replies.map((child) => (
            <CommentNode
              key={child.id}
              comment={child}
              depth={depth + 1}
              currentUserId={currentUserId}
              locked={locked}
              mutations={mutations}
            />
          ))}
        </div>
      )}
    </div>
  );
}
