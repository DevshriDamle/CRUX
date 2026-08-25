"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";

import { ProblemCard } from "@/components/problems/ProblemCard";
import { ProblemFiltersBar } from "@/components/problems/ProblemFilters";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Field";
import { CardSkeleton, EmptyState, ErrorState, Pagination } from "@/components/ui/States";
import { useProblems, type ProblemFilters } from "@/hooks/useProblems";
import { errorMessage } from "@/lib/api";
import { pluralise } from "@/lib/utils";

const PAGE_SIZE = 12;

function ProblemsBrowser() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const [filters, setFilters] = useState<ProblemFilters>(() => ({
    q: searchParams.get("q") ?? undefined,
    domain: searchParams.get("domain") ?? undefined,
    skills: searchParams.get("skills") ?? undefined,
    sort: "recent",
    page: 1,
    page_size: PAGE_SIZE,
  }));
  const [searchInput, setSearchInput] = useState(filters.q ?? "");

  // Debounce the free-text search so we do not query on every keystroke.
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setFilters((current) =>
        current.q === (searchInput || undefined)
          ? current
          : { ...current, q: searchInput || undefined, page: 1 }
      );
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  // Keep the URL shareable as filters change.
  useEffect(() => {
    const params = new URLSearchParams();
    if (filters.q) params.set("q", filters.q);
    if (filters.domain) params.set("domain", filters.domain);
    if (filters.skills) params.set("skills", filters.skills);
    const query = params.toString();
    router.replace(query ? `/dashboard/problems?${query}` : "/dashboard/problems", {
      scroll: false,
    });
  }, [filters.q, filters.domain, filters.skills, router]);

  const patch = useCallback(
    (next: Partial<ProblemFilters>) => setFilters((current) => ({ ...current, ...next })),
    []
  );

  const reset = useCallback(() => {
    setSearchInput("");
    setFilters({ sort: "recent", page: 1, page_size: PAGE_SIZE });
  }, []);

  const { data, isLoading, isError, error, refetch, isPlaceholderData } = useProblems(filters);
  const problems = data?.items ?? [];

  return (
    <div className="mx-auto max-w-6xl p-5 sm:p-7">
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="mb-1 font-display text-xl font-bold text-secondary">
            Problem marketplace
          </h1>
          <p className="text-sm text-secondary/55">
            Real problems looking for the people who can solve them.
          </p>
        </div>
        <Link href="/dashboard/problems/new">
          <Button>+ Post a problem</Button>
        </Link>
      </div>

      <div className="mb-4">
        <Input
          value={searchInput}
          onChange={(event) => setSearchInput(event.target.value)}
          placeholder="Search problems by keyword…"
          aria-label="Search problems"
          className="text-[15px]"
        />
      </div>

      <div className="mb-5">
        <ProblemFiltersBar filters={filters} onChange={patch} onReset={reset} />
      </div>

      {!isLoading && data && (
        <div className="mb-4 text-xs text-secondary/45">
          {pluralise(data.total, "problem")} found
        </div>
      )}

      {isError && <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />}

      {isLoading && (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, index) => (
            <CardSkeleton key={index} />
          ))}
        </div>
      )}

      {!isLoading && !isError && problems.length === 0 && (
        <EmptyState
          icon="🔍"
          title="No problems match those filters"
          description="Try widening your search, or post the problem you want solved."
          action={{ label: "Post a problem", href: "/dashboard/problems/new" }}
        />
      )}

      {!isLoading && problems.length > 0 && (
        <div
          className={
            isPlaceholderData
              ? "grid gap-4 opacity-60 transition-opacity md:grid-cols-2 lg:grid-cols-3"
              : "grid gap-4 transition-opacity md:grid-cols-2 lg:grid-cols-3"
          }
        >
          {problems.map((problem) => (
            <ProblemCard key={problem.id} problem={problem} />
          ))}
        </div>
      )}

      {data && (
        <Pagination
          page={data.page}
          pageSize={data.page_size}
          total={data.total}
          onChange={(page) => {
            patch({ page });
            window.scrollTo({ top: 0, behavior: "smooth" });
          }}
        />
      )}
    </div>
  );
}

export default function ProblemsPage() {
  return (
    <Suspense fallback={<div className="p-7" />}>
      <ProblemsBrowser />
    </Suspense>
  );
}
