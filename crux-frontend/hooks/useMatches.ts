"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { errorMessage, matchesApi } from "@/lib/api";
import { toast } from "@/lib/store";

/** User → Problem matches, ranked by the engine. */
export function useProblemMatches(topK = 10, enabled = true) {
  return useQuery({
    queryKey: ["matches", "problems", topK],
    queryFn: () => matchesApi.problems(topK),
    enabled,
    staleTime: 2 * 60_000,
  });
}

/** User → User collaborator matches. */
export function useUserMatches(topK = 10, enabled = true) {
  return useQuery({
    queryKey: ["matches", "users", topK],
    queryFn: () => matchesApi.users(topK),
    enabled,
    staleTime: 2 * 60_000,
  });
}

/** Recruiting teams on problems that match the user. */
export function useTeamRecommendations(topK = 10, enabled = true) {
  return useQuery({
    queryKey: ["matches", "teams", topK],
    queryFn: () => matchesApi.teams(topK),
    enabled,
    staleTime: 2 * 60_000,
  });
}

/** The nightly pre-computed cache — cheapest read, used on the dashboard. */
export function useCachedMatches(enabled = true) {
  return useQuery({
    queryKey: ["matches", "cached"],
    queryFn: matchesApi.cached,
    enabled,
    staleTime: 5 * 60_000,
  });
}

export function useMatchEngine() {
  return useQuery({
    queryKey: ["matches", "engine"],
    queryFn: matchesApi.engine,
    staleTime: 30 * 60_000,
  });
}

export function useRefreshMatches() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: matchesApi.refresh,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["matches"] });
      toast.success("Matches refreshed");
    },
    onError: (error) => toast.error(errorMessage(error, "Could not refresh matches")),
  });
}
