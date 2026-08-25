"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { EmptyState } from "@/components/ui/States";
import { notificationsApi } from "@/lib/api";
import { cn, timeAgo } from "@/lib/utils";
import type { Notification } from "@/types";

const TYPE_ICON: Record<string, string> = {
  team_invite: "🤝",
  join_request: "📨",
  join_accepted: "✅",
  join_rejected: "❌",
  invite_accepted: "🎉",
  invite_declined: "↩️",
  ai_match: "✨",
  task_assigned: "📋",
  comment_mention: "💬",
  comment_reply: "↩️",
  discussion_reply: "💬",
  review_received: "⭐",
  badge_awarded: "🏅",
  member_removed: "👋",
  showcase_published: "🚀",
  report_resolved: "🛡️",
  connection_request: "🤝",
};

export function NotificationBell() {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const queryClient = useQueryClient();
  const router = useRouter();

  const { data: countData } = useQuery({
    queryKey: ["notifications", "count"],
    queryFn: notificationsApi.unreadCount,
    refetchInterval: 30_000,
  });

  const { data, isLoading } = useQuery({
    queryKey: ["notifications", "recent"],
    queryFn: () => notificationsApi.list(false, 1),
    enabled: open,
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["notifications"] });
  };

  const markAllRead = useMutation({
    mutationFn: notificationsApi.markAllRead,
    onSuccess: invalidate,
  });

  const markRead = useMutation({
    mutationFn: (id: string) => notificationsApi.markRead(id),
    onSuccess: invalidate,
  });

  useEffect(() => {
    function onClick(event: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  const unread = countData?.unread ?? 0;
  const notifications = data?.items ?? [];

  function handleClick(notification: Notification) {
    if (!notification.is_read) markRead.mutate(notification.id);
    if (notification.action_url) {
      setOpen(false);
      router.push(notification.action_url);
    }
  }

  return (
    <div ref={containerRef} className="relative">
      <button
        onClick={() => setOpen((value) => !value)}
        aria-label={`Notifications${unread ? ` (${unread} unread)` : ""}`}
        className="relative flex h-8 w-8 items-center justify-center rounded-lg border border-secondary/15 bg-white text-base text-secondary/60 transition-colors hover:bg-background"
      >
        🔔
        {unread > 0 && (
          <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full border border-white bg-accent px-1 text-[9px] font-bold text-white">
            {unread > 9 ? "9+" : unread}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 top-10 z-50 w-[360px] overflow-hidden rounded-xl border border-secondary/10 bg-white shadow-xl">
          <div className="flex items-center border-b border-secondary/10 px-4 py-3">
            <span className="flex-1 text-sm font-bold text-secondary">Notifications</span>
            {unread > 0 && (
              <button
                onClick={() => markAllRead.mutate()}
                className="text-xs font-semibold text-primary hover:underline"
              >
                Mark all read
              </button>
            )}
          </div>

          <div className="max-h-[380px] overflow-y-auto">
            {isLoading && (
              <div className="px-4 py-10 text-center text-sm text-secondary/40">Loading…</div>
            )}

            {!isLoading &&
              notifications.map((notification) => (
                <button
                  key={notification.id}
                  onClick={() => handleClick(notification)}
                  className={cn(
                    "flex w-full gap-2.5 border-b border-secondary/10 px-4 py-3 text-left transition-colors last:border-0 hover:bg-background",
                    !notification.is_read && "bg-primary-light/40"
                  )}
                >
                  <span className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-lg border border-secondary/10 bg-background text-sm">
                    {TYPE_ICON[notification.type] ?? "🔔"}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="mb-0.5 block text-sm leading-snug text-secondary">
                      {notification.title}
                    </span>
                    {notification.body && (
                      <span className="block truncate text-xs text-secondary/50">
                        {notification.body}
                      </span>
                    )}
                    <span className="mt-0.5 block text-[11px] text-secondary/35">
                      {timeAgo(notification.created_at)}
                    </span>
                  </span>
                  {!notification.is_read && (
                    <span className="mt-1.5 h-2 w-2 flex-shrink-0 rounded-full bg-accent" />
                  )}
                </button>
              ))}

            {!isLoading && !notifications.length && (
              <EmptyState
                icon="🔔"
                title="Nothing yet"
                description="Join requests, mentions and matches will show up here."
                className="py-10"
              />
            )}
          </div>
        </div>
      )}
    </div>
  );
}
