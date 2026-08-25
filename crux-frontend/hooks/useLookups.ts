"use client";

import { useQuery } from "@tanstack/react-query";

import { lookupsApi } from "@/lib/api";
import type { Skill } from "@/types";

/** Lookup data barely changes, so cache it for the whole session. */
const STATIC = { staleTime: 30 * 60_000, gcTime: 60 * 60_000 };

export function useSkills() {
  return useQuery({ queryKey: ["skills"], queryFn: lookupsApi.skills, ...STATIC });
}

export function useInterests() {
  return useQuery({ queryKey: ["interests"], queryFn: lookupsApi.interests, ...STATIC });
}

export function useDomains() {
  return useQuery({ queryKey: ["domains"], queryFn: lookupsApi.domains, ...STATIC });
}

export function useDomainsWithCounts() {
  return useQuery({
    queryKey: ["domains", "counts"],
    queryFn: lookupsApi.domainsWithCounts,
    staleTime: 5 * 60_000,
  });
}

export function useEnums() {
  return useQuery({ queryKey: ["enums"], queryFn: lookupsApi.enums, ...STATIC });
}

/** Skills grouped by category, for the grouped pickers in profile settings. */
export function useSkillsByCategory() {
  const query = useSkills();

  const grouped: Record<string, Skill[]> = {};
  for (const skill of query.data ?? []) {
    const category = skill.category ?? "Other";
    (grouped[category] ??= []).push(skill);
  }

  return { ...query, grouped };
}
