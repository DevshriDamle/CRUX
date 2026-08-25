"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useState } from "react";

import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { Input, Select } from "@/components/ui/Field";
import { CardSkeleton, EmptyState, Pagination } from "@/components/ui/States";
import { useDomains } from "@/hooks/useLookups";
import { showcaseApi } from "@/lib/api";
import { formatCount, truncate } from "@/lib/utils";

export default function ShowcasePage() {
  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [domain, setDomain] = useState("");
  const [sort, setSort] = useState("recent");
  const [page, setPage] = useState(1);

  const { data: domains } = useDomains();

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebounced(search);
      setPage(1);
    }, 300);
    return () => window.clearTimeout(timer);
  }, [search]);

  const { data, isLoading } = useQuery({
    queryKey: ["showcases", debounced, domain, sort, page],
    queryFn: () =>
      showcaseApi.list({
        q: debounced || undefined,
        domain: domain || undefined,
        sort,
        page,
        page_size: 9,
      }),
    placeholderData: keepPreviousData,
  });

  const showcases = data?.items ?? [];

  return (
    <div className="mx-auto max-w-5xl p-5 sm:p-7">
      <div className="mb-6">
        <h1 className="mb-1 font-display text-xl font-bold text-secondary">🚀 Showcase</h1>
        <p className="text-sm text-secondary/55">
          Problems that became solutions. Every project here started as a problem someone posted.
        </p>
      </div>

      <div className="mb-5 flex flex-wrap gap-2.5">
        <Input
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Search projects…"
          aria-label="Search projects"
          className="max-w-xs"
        />
        <Select
          aria-label="Domain"
          value={domain}
          onChange={(event) => {
            setDomain(event.target.value);
            setPage(1);
          }}
          className="w-auto min-w-[160px]"
        >
          <option value="">All domains</option>
          {(domains ?? []).map((item) => (
            <option key={item.id} value={item.slug}>
              {item.name}
            </option>
          ))}
        </Select>
        <Select
          aria-label="Sort by"
          value={sort}
          onChange={(event) => {
            setSort(event.target.value);
            setPage(1);
          }}
          className="w-auto min-w-[150px]"
        >
          <option value="recent">Newest first</option>
          <option value="popular">Most viewed</option>
        </Select>
      </div>

      {isLoading && (
        <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, index) => (
            <CardSkeleton key={index} />
          ))}
        </div>
      )}

      {!isLoading && showcases.length === 0 && (
        <EmptyState
          icon="🚀"
          title="No projects published yet"
          description="When a team publishes its outcome, it lands here."
          action={{ label: "Browse problems", href: "/dashboard/problems" }}
        />
      )}

      {!isLoading && showcases.length > 0 && (
        <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          {showcases.map((showcase) => (
            <Link key={showcase.id} href={`/dashboard/showcase/${showcase.id}`}>
              <Card className="flex h-full flex-col overflow-hidden transition-all hover:-translate-y-0.5 hover:border-primary hover:shadow-md">
                <div className="h-1.5 bg-gradient-to-r from-primary to-accent" />
                <div className="flex flex-1 flex-col p-5">
                  <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-primary">
                    {showcase.problem?.domain?.icon} {showcase.problem?.domain?.name ?? "Project"}
                  </div>

                  <h3 className="mb-2 font-display text-base font-bold leading-snug text-secondary">
                    {showcase.title}
                  </h3>

                  <p className="mb-4 flex-1 text-sm leading-relaxed text-secondary/55 line-clamp-3">
                    {truncate(showcase.description, 160)}
                  </p>

                  {showcase.impact_metrics &&
                    Object.keys(showcase.impact_metrics).length > 0 && (
                      <div className="mb-4 flex flex-wrap gap-3 border-t border-secondary/10 pt-3.5">
                        {Object.entries(showcase.impact_metrics)
                          .slice(0, 2)
                          .map(([key, value]) => (
                            <div key={key}>
                              <div className="font-display text-base font-bold text-primary">
                                {typeof value === "number" ? formatCount(value) : String(value)}
                              </div>
                              <div className="text-[11px] capitalize text-secondary/45">
                                {key.replace(/_/g, " ")}
                              </div>
                            </div>
                          ))}
                      </div>
                    )}

                  <div className="mt-auto flex items-center justify-between border-t border-secondary/10 pt-3">
                    <div className="flex min-w-0 items-center gap-2">
                      <div className="flex -space-x-1.5">
                        {(showcase.team?.members ?? []).slice(0, 3).map((member) => (
                          <Avatar
                            key={member.user.id}
                            name={member.user.full_name}
                            src={member.user.avatar_url}
                            size="xs"
                            className="ring-2 ring-white"
                          />
                        ))}
                      </div>
                      <span className="truncate text-xs text-secondary/45">
                        {showcase.team?.name}
                      </span>
                    </div>
                    <Badge variant="neutral" size="xs">
                      👁 {formatCount(showcase.view_count)}
                    </Badge>
                  </div>
                </div>
              </Card>
            </Link>
          ))}
        </div>
      )}

      {data && (
        <Pagination
          page={data.page}
          pageSize={data.page_size}
          total={data.total}
          onChange={(next) => {
            setPage(next);
            window.scrollTo({ top: 0, behavior: "smooth" });
          }}
        />
      )}
    </div>
  );
}
