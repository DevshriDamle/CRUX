"use client";

import { useMutation, useQuery } from "@tanstack/react-query";

import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { adminApi, errorMessage } from "@/lib/api";
import { toast } from "@/lib/store";
import { formatCount, titleCase } from "@/lib/utils";
import type { TimeSeriesPoint } from "@/types";

export default function AdminAnalyticsPage() {
  const { data: stats, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["admin", "stats"],
    queryFn: adminApi.stats,
  });

  const reindex = useMutation({
    mutationFn: adminApi.reindexEmbeddings,
    onSuccess: (result) => toast.success(result.message),
    onError: (err) => toast.error(errorMessage(err, "Re-index failed")),
  });

  if (isLoading) return <LoadingState label="Loading analytics…" />;
  if (isError || !stats) {
    return <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />;
  }

  const groups: { title: string; icon: string; data: Record<string, number> }[] = [
    { title: "Users", icon: "👤", data: stats.users },
    { title: "Problems", icon: "🔍", data: stats.problems },
    { title: "Teams", icon: "👥", data: stats.teams },
    { title: "Projects", icon: "🚀", data: stats.projects },
    { title: "Engagement", icon: "💬", data: stats.engagement },
    { title: "Moderation", icon: "🛡️", data: stats.moderation },
  ];

  return (
    <div className="flex flex-col gap-4">
      {/* HEADLINE */}
      <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-4">
        <HeadlineStat label="Total users" value={stats.users.total} sub={`${stats.users.active} active`} />
        <HeadlineStat
          label="Problems posted"
          value={stats.problems.total}
          sub={`${stats.problems.open} open`}
        />
        <HeadlineStat
          label="Teams formed"
          value={stats.teams.total}
          sub={`${stats.teams.active} active`}
        />
        <HeadlineStat
          label="Projects shipped"
          value={stats.projects.published}
          sub={`${formatCount(stats.projects.total_views)} views`}
        />
      </div>

      {/* TIME SERIES */}
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Signups (last 30 days)</CardTitle></CardHeader>
          <CardBody>
            <Sparkline points={stats.signups_last_30_days} color="#0B6E88" />
          </CardBody>
        </Card>
        <Card>
          <CardHeader><CardTitle>Problems posted (last 30 days)</CardTitle></CardHeader>
          <CardBody>
            <Sparkline points={stats.problems_last_30_days} color="#FF6B57" />
          </CardBody>
        </Card>
      </div>

      {/* DETAIL GROUPS */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {groups.map((group) => (
          <Card key={group.title}>
            <CardHeader>
              <span aria-hidden>{group.icon}</span>
              <CardTitle>{group.title}</CardTitle>
            </CardHeader>
            <CardBody className="flex flex-col gap-2 text-sm">
              {Object.entries(group.data).map(([key, value]) => (
                <div key={key} className="flex justify-between gap-3">
                  <span className="text-secondary/55">{titleCase(key)}</span>
                  <span className="font-semibold text-secondary">{formatCount(value)}</span>
                </div>
              ))}
            </CardBody>
          </Card>
        ))}
      </div>

      {/* TOP DOMAINS */}
      {stats.top_domains.length > 0 && (
        <Card>
          <CardHeader><CardTitle>Most active domains</CardTitle></CardHeader>
          <CardBody className="flex flex-col gap-2.5">
            {stats.top_domains.map((domain) => {
              const max = stats.top_domains[0].count || 1;
              return (
                <div key={domain.name} className="flex items-center gap-3">
                  <span className="w-6 text-center" aria-hidden>{domain.icon}</span>
                  <span className="w-32 truncate text-sm text-secondary">{domain.name}</span>
                  <div className="h-2 flex-1 overflow-hidden rounded-full bg-secondary/10">
                    <div
                      className="h-full rounded-full bg-primary"
                      style={{ width: `${(domain.count / max) * 100}%` }}
                    />
                  </div>
                  <span className="w-10 text-right text-xs font-semibold text-secondary/60">
                    {domain.count}
                  </span>
                </div>
              );
            })}
          </CardBody>
        </Card>
      )}

      {/* OPS */}
      <Card>
        <CardHeader><CardTitle>Operations</CardTitle></CardHeader>
        <CardBody className="flex flex-wrap items-center gap-3">
          <div className="min-w-0 flex-1">
            <div className="text-sm font-semibold text-secondary">
              Rebuild AI matching index
            </div>
            <div className="text-xs text-secondary/55">
              Re-embeds every user and problem and rebuilds all cached matches. Runs nightly on
              its own; use this after a bulk import or an embedding model change.
            </div>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => reindex.mutate()}
            loading={reindex.isPending}
          >
            Re-index now
          </Button>
        </CardBody>
      </Card>
    </div>
  );
}

function HeadlineStat({
  label, value, sub,
}: { label: string; value: number; sub?: string }) {
  return (
    <Card className="p-5">
      <div className="mb-1.5 text-xs font-medium text-secondary/50">{label}</div>
      <div className="font-display text-2xl font-bold text-secondary">
        {formatCount(value)}
      </div>
      {sub && <div className="mt-0.5 text-xs text-secondary/45">{sub}</div>}
    </Card>
  );
}

/** Minimal inline chart — avoids pulling a charting library for two sparklines. */
function Sparkline({ points, color }: { points: TimeSeriesPoint[]; color: string }) {
  if (!points.length) {
    return (
      <div className="py-6 text-center text-sm text-secondary/40">No data in this window.</div>
    );
  }

  const width = 100;
  const height = 32;
  const max = Math.max(...points.map((point) => point.count), 1);
  const step = points.length > 1 ? width / (points.length - 1) : width;

  const path = points
    .map((point, index) => {
      const x = index * step;
      const y = height - (point.count / max) * height;
      return `${index === 0 ? "M" : "L"}${x.toFixed(2)},${y.toFixed(2)}`;
    })
    .join(" ");

  const total = points.reduce((sum, point) => sum + point.count, 0);

  return (
    <div>
      <div className="mb-2 flex items-baseline gap-2">
        <span className="font-display text-xl font-bold text-secondary">{total}</span>
        <span className="text-xs text-secondary/45">
          across {points.length} {points.length === 1 ? "day" : "days"}
        </span>
      </div>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        preserveAspectRatio="none"
        className="h-16 w-full"
        role="img"
        aria-label={`Trend: ${total} total`}
      >
        <path d={path} fill="none" stroke={color} strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
        <path
          d={`${path} L${width},${height} L0,${height} Z`}
          fill={color}
          opacity="0.08"
        />
      </svg>
      <div className="mt-1 flex justify-between text-[10px] text-secondary/35">
        <span>{points[0]?.date}</span>
        <span>{points[points.length - 1]?.date}</span>
      </div>
    </div>
  );
}
