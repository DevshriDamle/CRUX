"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { Card, CardHeader, CardTitle } from "@/components/ui/Card";
import { EmptyState, ListSkeleton, Pagination } from "@/components/ui/States";
import { notificationsApi } from "@/lib/api";
import { cn, timeAgo } from "@/lib/utils";

const TYPE_STYLE: Record<string, { icon: string; background: string }> = {
  task_assigned: { icon: "📋", background: "#E6F4F8" },
  join_request: { icon: "📨", background: "#FAEEDA" },
  join_accepted: { icon: "✅", background: "#E1F5EE" },
  join_rejected: { icon: "❌", background: "#FCEBEB" },
  team_invite: { icon: "🤝", background: "#FFF1EF" },
  invite_accepted: { icon: "🎉", background: "#E1F5EE" },
  invite_declined: { icon: "↩️", background: "#F1F4F8" },
  ai_match: { icon: "✨", background: "#EEEDFE" },
  comment_mention: { icon: "💬", background: "#EEEDFE" },
  comment_reply: { icon: "↩️", background: "#E6F4F8" },
  discussion_reply: { icon: "💬", background: "#E6F4F8" },
  review_received: { icon: "⭐", background: "#E1F5EE" },
  badge_awarded: { icon: "🏅", background: "#FAEEDA" },
  showcase_published: { icon: "🚀", background: "#FFF1EF" },
  member_removed: { icon: "👋", background: "#F1F4F8" },
  connection_request: { icon: "🤝", background: "#E6F4F8" },
  report_resolved: { icon: "🛡️", background: "#F1F4F8" },
};

export default function ActivityPage() {
  const [page, setPage] = useState(1);

  const { data, isLoading } = useQuery({
    queryKey: ["notifications", "activity", page],
    queryFn: () => notificationsApi.list(false, page),
  });

  const items = data?.items ?? [];

  return (
    <Card>
      <CardHeader>
        <span className="text-base" aria-hidden>⚡</span>
        <CardTitle>Activity feed</CardTitle>
        {data && <span className="text-xs text-secondary/45">{data.total} events</span>}
      </CardHeader>

      {isLoading && <ListSkeleton rows={5} />}

      {!isLoading && items.length === 0 && (
        <EmptyState
          icon="⚡"
          title="No activity yet"
          description="Join requests, mentions, matches and badges all land here."
          action={{ label: "Browse problems", href: "/dashboard/problems" }}
          className="py-14"
        />
      )}

      {!isLoading &&
        items.map((notification) => {
          const style = TYPE_STYLE[notification.type] ?? { icon: "🔔", background: "#F8FAFC" };
          const content = (
            <>
              <span
                className="mt-0.5 flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-md text-sm"
                style={{ backgroundColor: style.background }}
              >
                {style.icon}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block text-sm leading-relaxed text-secondary">
                  {notification.title}
                </span>
                {notification.body && (
                  <span className="mt-0.5 block text-xs text-secondary/50">
                    {notification.body}
                  </span>
                )}
                <span className="mt-0.5 block text-[11px] text-secondary/35">
                  {timeAgo(notification.created_at)}
                </span>
              </span>
              {!notification.is_read && (
                <span className="mt-2 h-2 w-2 flex-shrink-0 rounded-full bg-accent" />
              )}
            </>
          );

          const className = cn(
            "flex gap-2.5 border-b border-secondary/10 px-5 py-3 last:border-0",
            notification.action_url && "transition-colors hover:bg-background"
          );

          return notification.action_url ? (
            <Link key={notification.id} href={notification.action_url} className={className}>
              {content}
            </Link>
          ) : (
            <div key={notification.id} className={className}>
              {content}
            </div>
          );
        })}

      {data && data.total > data.page_size && (
        <div className="px-5 pb-4">
          <Pagination
            page={data.page}
            pageSize={data.page_size}
            total={data.total}
            onChange={setPage}
          />
        </div>
      )}
    </Card>
  );
}
