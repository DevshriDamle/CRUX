"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { Select } from "@/components/ui/Field";
import { EmptyState, ListSkeleton, Pagination } from "@/components/ui/States";
import { adminApi } from "@/lib/api";
import { timeAgo } from "@/lib/utils";

const ACTIONS = [
  "auth.login", "auth.login_failed", "auth.register", "auth.password_reset",
  "auth.password_changed", "auth.google_link", "admin.suspend_user",
  "admin.unsuspend_user", "admin.change_role", "admin.delete_problem",
  "admin.resolve_report", "content.reported",
];

const ACTION_STYLE: Record<string, { icon: string; variant: "neutral" | "warning" | "danger" | "primary" }> = {
  "auth.login": { icon: "🔑", variant: "neutral" },
  "auth.login_failed": { icon: "⛔", variant: "warning" },
  "auth.register": { icon: "✨", variant: "primary" },
  "auth.password_reset": { icon: "🔒", variant: "warning" },
  "auth.password_changed": { icon: "🔒", variant: "warning" },
  "auth.google_link": { icon: "🔗", variant: "neutral" },
  "admin.suspend_user": { icon: "🚫", variant: "danger" },
  "admin.unsuspend_user": { icon: "✅", variant: "primary" },
  "admin.change_role": { icon: "🛡️", variant: "danger" },
  "admin.delete_problem": { icon: "🗑️", variant: "danger" },
  "admin.resolve_report": { icon: "⚖️", variant: "primary" },
  "content.reported": { icon: "⚑", variant: "warning" },
};

export default function AdminAuditPage() {
  const [action, setAction] = useState("");
  const [page, setPage] = useState(1);

  const { data, isLoading } = useQuery({
    queryKey: ["admin", "audit", action, page],
    queryFn: () =>
      adminApi.auditLogs({ action: action || undefined, page, page_size: 30 }),
    placeholderData: keepPreviousData,
  });

  const entries = data?.items ?? [];

  return (
    <div>
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <div className="min-w-0 flex-1">
          <h2 className="mb-1 font-display text-lg font-bold text-secondary">Audit log</h2>
          <p className="text-sm text-secondary/55">
            Append-only record of privileged and security-relevant actions.
          </p>
        </div>
        <Select
          aria-label="Filter by action"
          value={action}
          onChange={(event) => {
            setAction(event.target.value);
            setPage(1);
          }}
          className="w-auto min-w-[200px] py-1.5 text-xs"
        >
          <option value="">All actions</option>
          {ACTIONS.map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </Select>
      </div>

      <Card>
        {isLoading && <ListSkeleton rows={6} />}

        {!isLoading && entries.length === 0 && (
          <EmptyState icon="📜" title="No audit entries match this filter" className="py-14" />
        )}

        {!isLoading &&
          entries.map((entry) => {
            const style = ACTION_STYLE[entry.action] ?? { icon: "•", variant: "neutral" as const };
            return (
              <div
                key={entry.id}
                className="flex flex-wrap items-center gap-3 border-b border-secondary/10 px-5 py-3 last:border-0"
              >
                <span className="w-5 text-center" aria-hidden>{style.icon}</span>

                <Badge variant={style.variant} size="xs">
                  {entry.action}
                </Badge>

                {entry.actor ? (
                  <span className="flex items-center gap-1.5 text-xs text-secondary/60">
                    <Avatar
                      name={entry.actor.full_name}
                      src={entry.actor.avatar_url}
                      size="xs"
                    />
                    {entry.actor.full_name}
                  </span>
                ) : (
                  <span className="text-xs text-secondary/35">system</span>
                )}

                {entry.target_type && (
                  <span className="truncate text-xs text-secondary/45">
                    → {entry.target_type}
                  </span>
                )}

                {entry.detail && Object.keys(entry.detail).length > 0 && (
                  <span className="truncate text-xs text-secondary/45">
                    {Object.entries(entry.detail)
                      .map(([key, value]) => `${key}=${String(value)}`)
                      .join(" · ")}
                  </span>
                )}

                <span className="ml-auto flex-shrink-0 text-xs text-secondary/35">
                  {entry.ip_address && <span className="mr-2">{entry.ip_address}</span>}
                  {timeAgo(entry.created_at)}
                </span>
              </div>
            );
          })}
      </Card>

      {data && (
        <Pagination
          page={data.page}
          pageSize={data.page_size}
          total={data.total}
          onChange={setPage}
        />
      )}
    </div>
  );
}
