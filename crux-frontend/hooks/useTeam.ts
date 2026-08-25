"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { errorMessage, teamsApi } from "@/lib/api";
import { toast } from "@/lib/store";
import type { Board, Task, TaskStatus } from "@/types";

const EMPTY_BOARD: Board = { backlog: [], in_progress: [], in_review: [], done: [] };

/** Every team-scoped route accepts the slug, so that is the cache key. */
export function useTeam(slug: string | undefined) {
  return useQuery({
    queryKey: ["team", slug],
    queryFn: () => teamsApi.get(slug as string),
    enabled: Boolean(slug),
  });
}

export function useMyTeams() {
  return useQuery({ queryKey: ["teams", "me"], queryFn: teamsApi.myTeams });
}

export function useMyInvites() {
  return useQuery({ queryKey: ["teams", "invites"], queryFn: teamsApi.myInvites });
}

export function useBoard(slug: string | undefined) {
  return useQuery({
    queryKey: ["board", slug],
    queryFn: () => teamsApi.board(slug as string),
    enabled: Boolean(slug),
  });
}

export function useTaskMutations(slug: string | undefined) {
  const queryClient = useQueryClient();
  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["board", slug] });
    queryClient.invalidateQueries({ queryKey: ["team", slug] });
  };

  const createTask = useMutation({
    mutationFn: (body: Record<string, unknown>) => teamsApi.createTask(slug as string, body),
    onSuccess: () => { invalidate(); toast.success("Task created"); },
    onError: (error) => toast.error(errorMessage(error, "Could not create the task")),
  });

  const updateTask = useMutation({
    mutationFn: ({ taskId, data }: { taskId: string; data: Record<string, unknown> }) =>
      teamsApi.updateTask(taskId, data),
    // Optimistic column move so drag-and-drop feels instant.
    onMutate: async ({ taskId, data }) => {
      if (!("status" in data)) return {};
      await queryClient.cancelQueries({ queryKey: ["board", slug] });
      const previous = queryClient.getQueryData<Board>(["board", slug]);
      if (!previous) return {};

      const nextStatus = data.status as TaskStatus;
      const moved = (Object.values(previous).flat() as Task[]).find((t) => t.id === taskId);
      const next: Board = { ...EMPTY_BOARD };
      (Object.keys(previous) as TaskStatus[]).forEach((column) => {
        next[column] = previous[column].filter((task) => task.id !== taskId);
      });
      if (moved) next[nextStatus] = [...next[nextStatus], { ...moved, status: nextStatus }];

      queryClient.setQueryData(["board", slug], next);
      return { previous };
    },
    onError: (error, _variables, context) => {
      if (context?.previous) queryClient.setQueryData(["board", slug], context.previous);
      toast.error(errorMessage(error, "Could not update the task"));
    },
    onSettled: invalidate,
  });

  const deleteTask = useMutation({
    mutationFn: (taskId: string) => teamsApi.deleteTask(taskId),
    onSuccess: () => { invalidate(); toast.success("Task deleted"); },
    onError: (error) => toast.error(errorMessage(error, "Could not delete the task")),
  });

  return { createTask, updateTask, deleteTask };
}

export function useMilestones(slug: string | undefined) {
  const queryClient = useQueryClient();
  const key = ["milestones", slug];

  const milestones = useQuery({
    queryKey: key,
    queryFn: () => teamsApi.milestones(slug as string),
    enabled: Boolean(slug),
  });

  const createMilestone = useMutation({
    mutationFn: (body: Record<string, unknown>) => teamsApi.createMilestone(slug as string, body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: key });
      toast.success("Milestone added");
    },
    onError: (error) => toast.error(errorMessage(error, "Could not add the milestone")),
  });

  const toggleMilestone = useMutation({
    mutationFn: (id: string) => teamsApi.toggleMilestone(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: key }),
    onError: (error) => toast.error(errorMessage(error)),
  });

  const deleteMilestone = useMutation({
    mutationFn: (id: string) => teamsApi.deleteMilestone(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: key }),
    onError: (error) => toast.error(errorMessage(error)),
  });

  return { milestones, createMilestone, toggleMilestone, deleteMilestone };
}

export function useNotes(slug: string | undefined) {
  const queryClient = useQueryClient();
  const key = ["notes", slug];
  const invalidate = () => queryClient.invalidateQueries({ queryKey: key });

  const notes = useQuery({
    queryKey: key,
    queryFn: () => teamsApi.notes(slug as string),
    enabled: Boolean(slug),
  });

  const createNote = useMutation({
    mutationFn: (body: Record<string, unknown>) => teamsApi.createNote(slug as string, body),
    onSuccess: invalidate,
    onError: (error) => toast.error(errorMessage(error, "Could not create the note")),
  });

  const updateNote = useMutation({
    mutationFn: ({ noteId, data }: { noteId: string; data: Record<string, unknown> }) =>
      teamsApi.updateNote(noteId, data),
    onSuccess: invalidate,
    onError: (error) => toast.error(errorMessage(error, "Could not save the note")),
  });

  const deleteNote = useMutation({
    mutationFn: (noteId: string) => teamsApi.deleteNote(noteId),
    onSuccess: () => { invalidate(); toast.success("Note deleted"); },
    onError: (error) => toast.error(errorMessage(error))
  });

  return { notes, createNote, updateNote, deleteNote };
}

export function useChannels(slug: string | undefined) {
  return useQuery({
    queryKey: ["channels", slug],
    queryFn: () => teamsApi.channels(slug as string),
    enabled: Boolean(slug),
  });
}

export function useMessages(channelId: string | undefined) {
  const queryClient = useQueryClient();
  const key = ["messages", channelId];

  const messages = useQuery({
    queryKey: key,
    queryFn: () => teamsApi.messages(channelId as string),
    enabled: Boolean(channelId),
    // Light polling stands in for websockets; cheap enough at this cadence.
    refetchInterval: 8000,
  });

  const sendMessage = useMutation({
    mutationFn: (content: string) => teamsApi.sendMessage(channelId as string, content),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: key }),
    onError: (error) => toast.error(errorMessage(error, "Message not sent")),
  });

  return { messages, sendMessage };
}

export function useTeamFiles(slug: string | undefined) {
  const queryClient = useQueryClient();
  const key = ["files", slug];

  const files = useQuery({
    queryKey: key,
    queryFn: () => teamsApi.files(slug as string),
    enabled: Boolean(slug),
  });

  const upload = useMutation({
    mutationFn: (file: File) => teamsApi.uploadFile(slug as string, file),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: key });
      toast.success("File uploaded");
    },
    onError: (error) => toast.error(errorMessage(error, "Upload failed")),
  });

  return { files, upload };
}

export function useJoinRequests(slug: string | undefined, enabled = true) {
  const queryClient = useQueryClient();
  const key = ["join-requests", slug];

  const requests = useQuery({
    queryKey: key,
    queryFn: () => teamsApi.listRequests(slug as string),
    enabled: Boolean(slug) && enabled,
  });

  const review = useMutation({
    mutationFn: ({ id, status }: { id: string; status: "accepted" | "rejected" }) =>
      teamsApi.reviewRequest(id, status),
    onSuccess: (_data, variables) => {
      queryClient.invalidateQueries({ queryKey: key });
      queryClient.invalidateQueries({ queryKey: ["team", slug] });
      toast.success(
        variables.status === "accepted" ? "Request accepted" : "Request declined"
      );
    },
    onError: (error) => toast.error(errorMessage(error, "Could not review the request")),
  });

  return { requests, review };
}
