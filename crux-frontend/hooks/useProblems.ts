"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { discussionsApi, errorMessage, problemsApi } from "@/lib/api";
import { toast } from "@/lib/store";
import type { CreateProblemPayload } from "@/types";

export interface ProblemFilters {
  q?: string;
  domain?: string;
  status?: string;
  impact?: string;
  duration?: string;
  skills?: string;
  saved?: boolean;
  mine?: boolean;
  sort?: string;
  page?: number;
  page_size?: number;
}

export function useProblems(filters: ProblemFilters) {
  // Drop empty values so the cache key stays stable across equivalent filters.
  const params = Object.fromEntries(
    Object.entries(filters).filter(([, value]) => value !== undefined && value !== "" && value !== false)
  );

  return useQuery({
    queryKey: ["problems", params],
    queryFn: () => problemsApi.list(params),
    placeholderData: keepPreviousData,
  });
}

export function useProblem(identifier: string | undefined) {
  return useQuery({
    queryKey: ["problem", identifier],
    queryFn: () => problemsApi.get(identifier as string),
    enabled: Boolean(identifier),
  });
}

export function useProblemTeams(problemId: string | undefined) {
  return useQuery({
    queryKey: ["problem-teams", problemId],
    queryFn: () => problemsApi.teams(problemId as string),
    enabled: Boolean(problemId),
  });
}

export function useCreateProblem() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: CreateProblemPayload) => problemsApi.create(body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["problems"] });
      queryClient.invalidateQueries({ queryKey: ["matches"] });
    },
    onError: (error) => toast.error(errorMessage(error, "Could not post the problem")),
  });
}

export function useUpdateProblem() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: Record<string, unknown> }) =>
      problemsApi.update(id, body),
    onSuccess: (problem) => {
      queryClient.invalidateQueries({ queryKey: ["problems"] });
      queryClient.invalidateQueries({ queryKey: ["problem", problem.slug] });
      toast.success("Problem updated");
    },
    onError: (error) => toast.error(errorMessage(error, "Could not update the problem")),
  });
}

export function useToggleSaveProblem() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => problemsApi.toggleSave(id),
    onSuccess: (result) => {
      queryClient.invalidateQueries({ queryKey: ["problems"] });
      queryClient.invalidateQueries({ queryKey: ["problem"] });
      toast.success(result.saved ? "Saved" : "Removed from saved");
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
}

// ── DISCUSSIONS ───────────────────────────────────────────────
export function useDiscussions(identifier: string | undefined, category?: string) {
  return useQuery({
    queryKey: ["discussions", identifier, category ?? "all"],
    queryFn: () =>
      discussionsApi.listForProblem(identifier as string, {
        page_size: 50,
        ...(category ? { category } : {}),
      }),
    enabled: Boolean(identifier),
  });
}

export function useDiscussion(id: string | undefined) {
  return useQuery({
    queryKey: ["discussion", id],
    queryFn: () => discussionsApi.get(id as string),
    enabled: Boolean(id),
  });
}

export function useCreateDiscussion(problemIdentifier: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { title: string; category: string; body?: string }) =>
      discussionsApi.create(problemIdentifier as string, body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["discussions", problemIdentifier] });
      queryClient.invalidateQueries({ queryKey: ["problem", problemIdentifier] });
      toast.success("Discussion started");
    },
    onError: (error) => toast.error(errorMessage(error, "Could not start the discussion")),
  });
}

export function useCommentMutations(discussionId: string | undefined) {
  const queryClient = useQueryClient();
  const invalidate = () =>
    queryClient.invalidateQueries({ queryKey: ["discussion", discussionId] });

  const addComment = useMutation({
    mutationFn: (body: { body: string; parent_id?: string | null }) =>
      discussionsApi.addComment(discussionId as string, body),
    onSuccess: invalidate,
    onError: (error) => toast.error(errorMessage(error, "Could not post your comment")),
  });

  const updateComment = useMutation({
    mutationFn: ({ id, body }: { id: string; body: string }) =>
      discussionsApi.updateComment(id, body),
    onSuccess: invalidate,
    onError: (error) => toast.error(errorMessage(error)),
  });

  const deleteComment = useMutation({
    mutationFn: (id: string) => discussionsApi.deleteComment(id),
    onSuccess: invalidate,
    onError: (error) => toast.error(errorMessage(error)),
  });

  const upvote = useMutation({
    mutationFn: (id: string) => discussionsApi.upvote(id),
    onSuccess: invalidate,
    onError: (error) => toast.error(errorMessage(error)),
  });

  return { addComment, updateComment, deleteComment, upvote };
}
