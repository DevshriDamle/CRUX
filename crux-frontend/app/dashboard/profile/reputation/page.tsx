"use client";

import { useQuery } from "@tanstack/react-query";

import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { EmptyState, LoadingState, ProgressBar } from "@/components/ui/States";
import { usersApi } from "@/lib/api";
import { cn, formatRepLevel, timeAgo, titleCase } from "@/lib/utils";
import type { ReputationLevel } from "@/types";

const LEVELS: { key: ReputationLevel; icon: string; min: number; max: number }[] = [
  { key: "explorer", icon: "🧭", min: 0, max: 250 },
  { key: "collaborator", icon: "🤝", min: 250, max: 750 },
  { key: "builder", icon: "⚡", min: 750, max: 2000 },
  { key: "innovator", icon: "💡", min: 2000, max: 5000 },
  { key: "impact_leader", icon: "🌍", min: 5000, max: Number.POSITIVE_INFINITY },
];

const EARN_MORE = [
  { icon: "🚀", title: "Ship a project", description: "Publish to the Showcase", points: "+75" },
  { icon: "📝", title: "Post a problem", description: "Add a real-world problem", points: "+20" },
  { icon: "🎤", title: "Mentor a team", description: "Accept a mentor role", points: "+30" },
  { icon: "⭐", title: "Get reviewed", description: "Peer review from a teammate", points: "+5 to +15" },
  { icon: "✅", title: "Complete tasks", description: "Finish work on your board", points: "+5 each" },
  { icon: "🏁", title: "Hit a milestone", description: "Close out a team milestone", points: "+15" },
];

const ALL_BADGES = [
  "problem-poster", "first-problem", "team-player", "fast-starter", "builder",
  "mentor", "connector", "innovator", "discussion-starter", "showcase-star",
  "impact-maker", "well-reviewed", "ai-advocate", "streak-30",
];

export default function ReputationPage() {
  const { data: reputation, isLoading } = useQuery({
    queryKey: ["reputation", "me"],
    queryFn: usersApi.myReputation,
  });

  const { data: reviews } = useQuery({
    queryKey: ["reviews", "me"],
    queryFn: usersApi.myReviews,
  });

  if (isLoading || !reputation) return <LoadingState label="Loading reputation…" />;

  const currentIndex = LEVELS.findIndex((level) => level.key === reputation.level);
  const earnedSlugs = new Set(reputation.badges.map((badge) => badge.slug));

  const breakdown = Object.entries(reputation.breakdown).sort((a, b) => b[1] - a[1]);
  const breakdownTotal = breakdown.reduce((sum, [, points]) => sum + points, 0) || 1;

  return (
    <div className="flex flex-col gap-4">
      {/* SUMMARY */}
      <Card>
        <CardBody>
          <div className="flex flex-wrap items-center gap-4">
            <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-primary-light text-3xl">
              {LEVELS[currentIndex]?.icon ?? "🧭"}
            </div>
            <div className="min-w-0 flex-1">
              <div className="font-display text-2xl font-bold text-secondary">
                {reputation.score} points
              </div>
              <div className="mb-2 text-sm text-secondary/55">
                {formatRepLevel(reputation.level)}
                {reputation.next_level && (
                  <>
                    {" · "}
                    {reputation.points_to_next_level} more to reach{" "}
                    {formatRepLevel(reputation.next_level)}
                  </>
                )}
              </div>
              <ProgressBar value={reputation.progress_pct} />
            </div>
          </div>
        </CardBody>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        {/* LEVELS */}
        <Card>
          <CardHeader><CardTitle>🏆 Level progression</CardTitle></CardHeader>
          <CardBody className="flex flex-col gap-3.5">
            {LEVELS.map((level, index) => {
              const reached = index <= currentIndex;
              const current = index === currentIndex;
              return (
                <div
                  key={level.key}
                  className={cn("flex items-center gap-3", !reached && "opacity-40")}
                >
                  <div
                    className={cn(
                      "flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-[10px] text-base",
                      current
                        ? "bg-success-light"
                        : "border border-secondary/10 bg-background"
                    )}
                  >
                    {level.icon}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div
                      className={cn(
                        "text-sm font-bold",
                        current ? "text-success" : "text-secondary/70"
                      )}
                    >
                      {formatRepLevel(level.key)}
                    </div>
                    <div className="text-xs text-secondary/40">
                      {level.min} – {Number.isFinite(level.max) ? level.max : "∞"} points
                    </div>
                  </div>
                  {current && (
                    <span className="text-xs font-bold text-success">Current</span>
                  )}
                </div>
              );
            })}
          </CardBody>
        </Card>

        {/* HOW TO EARN */}
        <Card>
          <CardHeader><CardTitle>📈 How to earn more</CardTitle></CardHeader>
          <CardBody className="flex flex-col gap-3">
            {EARN_MORE.map((item) => (
              <div key={item.title} className="flex items-center gap-3">
                <span className="text-lg" aria-hidden>{item.icon}</span>
                <div className="min-w-0 flex-1">
                  <div className="text-sm font-semibold text-secondary">{item.title}</div>
                  <div className="text-xs text-secondary/45">{item.description}</div>
                </div>
                <Badge variant="success" size="xs">{item.points}</Badge>
              </div>
            ))}
          </CardBody>
        </Card>
      </div>

      {/* WHERE POINTS CAME FROM */}
      {breakdown.length > 0 && (
        <Card>
          <CardHeader><CardTitle>Where your points came from</CardTitle></CardHeader>
          <CardBody className="flex flex-col gap-3">
            {breakdown.map(([eventType, points]) => (
              <div key={eventType}>
                <div className="mb-1 flex justify-between text-xs">
                  <span className="text-secondary/60">{titleCase(eventType)}</span>
                  <span className="font-semibold text-secondary">{points}</span>
                </div>
                <ProgressBar value={(points / breakdownTotal) * 100} className="h-1" />
              </div>
            ))}
          </CardBody>
        </Card>
      )}

      {/* BADGES */}
      <Card>
        <CardHeader>
          <CardTitle>🏅 Badges</CardTitle>
          <span className="text-xs text-secondary/45">
            {reputation.badges.length} / {ALL_BADGES.length} earned
          </span>
        </CardHeader>
        <CardBody>
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3">
            {reputation.badges.map((badge) => (
              <div
                key={badge.slug}
                className="rounded-xl border border-success/20 bg-success-light/50 p-3"
              >
                <div className="mb-1 text-xl">{badge.icon}</div>
                <div className="text-xs font-bold text-secondary">{badge.name}</div>
                <div className="text-[11px] leading-snug text-secondary/50">
                  {badge.description}
                </div>
                {badge.awarded_at && (
                  <div className="mt-1 text-[10px] text-secondary/35">
                    {timeAgo(badge.awarded_at)}
                  </div>
                )}
              </div>
            ))}

            {ALL_BADGES.filter((slug) => !earnedSlugs.has(slug)).map((slug) => (
              <div
                key={slug}
                className="rounded-xl border border-dashed border-secondary/15 bg-background p-3 opacity-50"
              >
                <div className="mb-1 text-xl grayscale">🔒</div>
                <div className="text-xs font-bold text-secondary/60">
                  {titleCase(slug.replace(/-/g, "_"))}
                </div>
                <div className="text-[11px] text-secondary/40">Not earned yet</div>
              </div>
            ))}
          </div>
        </CardBody>
      </Card>

      {/* PEER REVIEWS */}
      <Card>
        <CardHeader><CardTitle>⭐ Peer reviews</CardTitle></CardHeader>
        {reviews && reviews.length > 0 ? (
          <div>
            {reviews.map((review) => (
              <div
                key={review.id}
                className="flex gap-3 border-b border-secondary/10 px-5 py-4 last:border-0"
              >
                {review.reviewer && (
                  <Avatar
                    name={review.reviewer.full_name}
                    src={review.reviewer.avatar_url}
                    size="sm"
                  />
                )}
                <div className="min-w-0 flex-1">
                  <div className="mb-1 flex items-center gap-2">
                    <span className="text-sm font-semibold text-secondary">
                      {review.reviewer?.full_name ?? "A teammate"}
                    </span>
                    <span className="text-xs text-warning">
                      {"⭐".repeat(review.rating)}
                    </span>
                    <span className="text-xs text-secondary/35">
                      {timeAgo(review.created_at)}
                    </span>
                  </div>
                  {review.comment && (
                    <p className="text-sm leading-relaxed text-secondary/70">
                      “{review.comment}”
                    </p>
                  )}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            icon="⭐"
            title="No reviews yet"
            description="Teammates can review you from the team workspace once you have worked together."
            className="py-10"
          />
        )}
      </Card>

      {/* LEDGER */}
      <Card>
        <CardHeader><CardTitle>Recent activity</CardTitle></CardHeader>
        {reputation.recent_events.length > 0 ? (
          <div>
            {reputation.recent_events.map((event) => (
              <div
                key={event.id}
                className="flex items-center gap-3 border-b border-secondary/10 px-5 py-2.5 last:border-0"
              >
                <span
                  className={cn(
                    "w-12 text-sm font-bold",
                    event.points >= 0 ? "text-success" : "text-danger"
                  )}
                >
                  {event.points >= 0 ? "+" : ""}
                  {event.points}
                </span>
                <span className="min-w-0 flex-1 truncate text-sm text-secondary/70">
                  {event.description ?? titleCase(event.event_type)}
                </span>
                <span className="text-xs text-secondary/35">{timeAgo(event.created_at)}</span>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            icon="📊"
            title="No reputation events yet"
            description="Post a problem or join a team to get started."
            className="py-10"
          />
        )}
      </Card>
    </div>
  );
}
