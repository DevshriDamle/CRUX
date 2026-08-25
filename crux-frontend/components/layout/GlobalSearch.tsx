"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { Avatar } from "@/components/ui/Avatar";
import { Spinner } from "@/components/ui/States";
import { lookupsApi } from "@/lib/api";
import { cn } from "@/lib/utils";

/** Debounce so we search on pauses, not on every keystroke. */
function useDebounced<T>(value: T, delay = 250): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), delay);
    return () => window.clearTimeout(timer);
  }, [value, delay]);
  return debounced;
}

export function GlobalSearch() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const debounced = useDebounced(query);

  const { data, isFetching } = useQuery({
    queryKey: ["search", debounced],
    queryFn: () => lookupsApi.search(debounced),
    enabled: debounced.trim().length >= 2,
  });

  // Close on outside click.
  useEffect(() => {
    function onClick(event: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  // Cmd/Ctrl+K focuses search from anywhere in the dashboard.
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        inputRef.current?.focus();
        setOpen(true);
      }
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  function go(href: string) {
    setOpen(false);
    setQuery("");
    router.push(href);
  }

  const results = data ?? { problems: [], people: [], teams: [] };
  const isEmpty =
    !results.problems.length && !results.people.length && !results.teams.length;

  return (
    <div ref={containerRef} className="relative w-full max-w-md">
      <div className="relative">
        <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-sm text-secondary/35">
          🔍
        </span>
        <input
          ref={inputRef}
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && query.trim().length >= 2) {
              go(`/dashboard/problems?q=${encodeURIComponent(query.trim())}`);
            }
          }}
          placeholder="Search problems, people, teams…"
          aria-label="Search"
          className="w-full rounded-lg border border-secondary/15 bg-background py-1.5 pl-9 pr-12 text-sm outline-none transition-colors focus:border-primary focus:bg-white"
        />
        <kbd className="pointer-events-none absolute right-2.5 top-1/2 hidden -translate-y-1/2 rounded border border-secondary/15 bg-white px-1.5 py-0.5 text-[10px] font-medium text-secondary/35 sm:block">
          ⌘K
        </kbd>
      </div>

      {open && query.trim().length >= 2 && (
        <div className="absolute left-0 right-0 top-11 z-50 max-h-[420px] overflow-y-auto rounded-xl border border-secondary/10 bg-white shadow-xl">
          {isFetching && (
            <div className="flex items-center justify-center gap-2 px-4 py-6 text-sm text-secondary/45">
              <Spinner className="h-4 w-4" /> Searching…
            </div>
          )}

          {!isFetching && isEmpty && (
            <div className="px-4 py-6 text-center text-sm text-secondary/45">
              No matches for “{query}”
            </div>
          )}

          {!isFetching && results.problems.length > 0 && (
            <Group label="Problems">
              {results.problems.map((problem) => (
                <button
                  key={problem.id}
                  onClick={() => go(`/dashboard/problems/${problem.slug}`)}
                  className="flex w-full items-center gap-2.5 px-4 py-2.5 text-left transition-colors hover:bg-background"
                >
                  <span className="text-base" aria-hidden>{problem.domain?.icon ?? "🔍"}</span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-medium text-secondary">
                      {problem.title}
                    </span>
                    <span className="block text-xs text-secondary/45">
                      {problem.domain?.name ?? "General"} · {problem.member_count} collaborators
                    </span>
                  </span>
                </button>
              ))}
            </Group>
          )}

          {!isFetching && results.people.length > 0 && (
            <Group label="People">
              {results.people.map((person) => (
                <button
                  key={person.id}
                  onClick={() => go(`/dashboard/people/${person.username}`)}
                  className="flex w-full items-center gap-2.5 px-4 py-2.5 text-left transition-colors hover:bg-background"
                >
                  <Avatar name={person.full_name} src={person.avatar_url} size="xs" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-medium text-secondary">
                      {person.full_name}
                    </span>
                    <span className="block text-xs text-secondary/45">@{person.username}</span>
                  </span>
                </button>
              ))}
            </Group>
          )}

          {!isFetching && results.teams.length > 0 && (
            <Group label="Teams">
              {results.teams.map((team) => (
                <button
                  key={team.id}
                  onClick={() => go(`/dashboard/teams/${team.slug}`)}
                  className="flex w-full items-center gap-2.5 px-4 py-2.5 text-left transition-colors hover:bg-background"
                >
                  <span className="text-base" aria-hidden>👥</span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-medium text-secondary">
                      {team.name}
                    </span>
                    <span className="block text-xs text-secondary/45">
                      {team.member_count} / {team.max_size} members
                    </span>
                  </span>
                </button>
              ))}
            </Group>
          )}

          {!isFetching && !isEmpty && (
            <Link
              href={`/dashboard/problems?q=${encodeURIComponent(query.trim())}`}
              onClick={() => setOpen(false)}
              className="block border-t border-secondary/10 px-4 py-2.5 text-center text-xs font-semibold text-primary hover:bg-background"
            >
              See all results for “{query}” →
            </Link>
          )}
        </div>
      )}
    </div>
  );
}

function Group({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className={cn("border-b border-secondary/10 last:border-b-0")}>
      <div className="px-4 pb-1 pt-2.5 text-[10px] font-bold uppercase tracking-wider text-secondary/35">
        {label}
      </div>
      {children}
    </div>
  );
}
