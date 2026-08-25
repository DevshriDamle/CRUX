import Link from "next/link";

import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { cn } from "@/lib/utils";
import type { Match, MatchReasons } from "@/types";

/** Colour the score so a 92% and a 41% never look alike. */
export function matchTone(score: number) {
  const pct = Math.round(score * 100);
  if (pct >= 85) return { color: "#0F6E56", background: "#E1F5EE", label: "Strong match" };
  if (pct >= 70) return { color: "#0B6E88", background: "#E6F4F8", label: "Good match" };
  if (pct >= 50) return { color: "#BA7517", background: "#FAEEDA", label: "Possible match" };
  return { color: "#5A6C80", background: "#F1F4F8", label: "Weak match" };
}

export function MatchScore({ score, className }: { score: number; className?: string }) {
  const tone = matchTone(score);
  return (
    <span
      className={cn(
        "inline-flex flex-shrink-0 items-center rounded-full px-2.5 py-1 text-xs font-bold",
        className
      )}
      style={{ color: tone.color, backgroundColor: tone.background }}
      title={tone.label}
    >
      {Math.round(score * 100)}% match
    </span>
  );
}

export function MatchReasonChips({
  reasons, limit = 5,
}: { reasons: MatchReasons | null | undefined; limit?: number }) {
  if (!reasons) return null;

  const chips: { label: string; className: string }[] = [
    ...(reasons.shared_interests ?? []).map((value) => ({
      label: `🌱 ${value}`, className: "bg-success-light text-success",
    })),
    ...(reasons.skills_you_have ?? []).map((value) => ({
      label: `⚡ ${value}`, className: "bg-primary-light text-primary",
    })),
    ...(reasons.complementary_skills ?? []).map((value) => ({
      label: `🔗 ${value}`, className: "bg-purple-light text-purple",
    })),
    ...(reasons.skills_you_could_learn ?? []).map((value) => ({
      label: `📚 ${value}`, className: "bg-warning-light text-warning",
    })),
  ];

  if (!chips.length) return null;

  return (
    <div className="flex flex-wrap gap-1.5">
      {chips.slice(0, limit).map((chip, index) => (
        <span
          key={`${chip.label}-${index}`}
          className={cn("rounded-full px-2 py-0.5 text-[11px] font-semibold", chip.className)}
        >
          {chip.label}
        </span>
      ))}
    </div>
  );
}

/** The hero match on the dashboard — one big, well-explained recommendation. */
export function MatchCard({ match }: { match: Match }) {
  const pct = Math.round(match.match_score * 100);
  const problem = match.problem;
  const person = match.user;

  const href = problem
    ? `/dashboard/problems/${problem.slug}`
    : person
      ? `/dashboard/people/${person.username}`
      : "/dashboard/matches";

  return (
    <div className="rounded-2xl bg-gradient-to-br from-primary to-secondary p-6 text-white">
      <div className="mb-2 text-xs font-semibold uppercase tracking-wide opacity-75">
        🤖 Top AI match
      </div>

      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0 flex-1">
          <div className="mb-1 font-display text-4xl font-bold leading-none">
            {pct}
            <span className="text-2xl opacity-60">%</span>
          </div>

          <div className="mb-1.5 text-base font-semibold leading-snug">
            {problem?.title ?? person?.full_name ?? "A promising match"}
          </div>

          {person && (
            <div className="mb-2 flex items-center gap-2 text-sm opacity-80">
              <Avatar name={person.full_name} src={person.avatar_url} size="xs" />
              @{person.username}
            </div>
          )}

          {problem?.domain && (
            <div className="mb-2 text-sm opacity-70">
              {problem.domain.icon} {problem.domain.name}
            </div>
          )}

          {match.match_reasons?.summary && (
            <p className="mb-3 max-w-lg text-sm leading-relaxed opacity-85">
              {match.match_reasons.summary}
            </p>
          )}

          <div className="flex flex-wrap gap-1.5">
            {[
              ...(match.match_reasons?.shared_interests ?? []),
              ...(match.match_reasons?.complementary_skills ?? []),
              ...(match.match_reasons?.skills_you_have ?? []),
            ]
              .slice(0, 4)
              .map((value) => (
                <span
                  key={value}
                  className="rounded-full border border-white/25 bg-white/15 px-2.5 py-1 text-xs"
                >
                  {value}
                </span>
              ))}
          </div>
        </div>

        <div className="flex flex-shrink-0 gap-2">
          <Link href={href}>
            <Button variant="outline" className="!border-white/30 !bg-white/20 !text-white">
              View
            </Button>
          </Link>
          <Link href="/dashboard/matches">
            <Button variant="accent">All matches</Button>
          </Link>
        </div>
      </div>
    </div>
  );
}

/** Compact row used in the matches list. */
export function ProblemMatchRow({ match, rank }: { match: Match; rank: number }) {
  const problem = match.problem;
  if (!problem) return null;

  return (
    <div className="flex gap-4 rounded-xl border border-secondary/10 bg-white p-5 transition-colors hover:border-primary">
      <div className="w-8 flex-shrink-0 text-center">
        <span className="font-display text-lg font-bold text-secondary/25">#{rank}</span>
      </div>

      <div className="flex h-11 w-11 flex-shrink-0 items-center justify-center rounded-xl bg-primary-light text-xl">
        {problem.domain?.icon ?? "🔍"}
      </div>

      <div className="min-w-0 flex-1">
        <div className="mb-1.5 flex items-start justify-between gap-3">
          <Link
            href={`/dashboard/problems/${problem.slug}`}
            className="text-[15px] font-semibold leading-snug text-secondary hover:text-primary"
          >
            {problem.title}
          </Link>
          <MatchScore score={match.match_score} />
        </div>

        <div className="mb-2.5 text-xs text-secondary/50">
          {problem.domain?.name ?? "General"} · {problem.member_count}
          {problem.expected_team_size ? `/${problem.expected_team_size}` : ""} collaborators
        </div>

        {match.match_reasons?.summary && (
          <p className="mb-2.5 text-xs leading-relaxed text-secondary/60">
            {match.match_reasons.summary}
          </p>
        )}

        <div className="mb-3 flex flex-wrap gap-1.5">
          {(problem.required_skills ?? []).slice(0, 4).map((entry) => (
            <Badge key={entry.skill.id} variant="primary" size="xs">
              {entry.skill.name}
            </Badge>
          ))}
        </div>

        <MatchReasonChips reasons={match.match_reasons} />
      </div>
    </div>
  );
}

export function CollaboratorMatchCard({
  match, onConnect, connecting,
}: { match: Match; onConnect?: (userId: string) => void; connecting?: boolean }) {
  const person = match.user;
  if (!person) return null;

  return (
    <div className="rounded-xl border border-secondary/10 bg-white p-5 transition-colors hover:border-primary">
      <div className="mb-3 flex items-center gap-3">
        <Avatar name={person.full_name} src={person.avatar_url} size="md" />
        <div className="min-w-0 flex-1">
          <Link
            href={`/dashboard/people/${person.username}`}
            className="block truncate text-sm font-semibold text-secondary hover:text-primary"
          >
            {person.full_name}
          </Link>
          <div className="truncate text-xs text-secondary/50">@{person.username}</div>
        </div>
        <MatchScore score={match.match_score} />
      </div>

      {match.match_reasons?.summary && (
        <p className="mb-3 text-xs leading-relaxed text-secondary/60">
          {match.match_reasons.summary}
        </p>
      )}

      <MatchReasonChips reasons={match.match_reasons} limit={4} />

      <div className="mt-3 border-t border-secondary/10 pt-3">
        {onConnect ? (
          <Button
            size="sm"
            fullWidth
            loading={connecting}
            onClick={() => onConnect(person.id)}
          >
            Connect
          </Button>
        ) : (
          <Link href={`/dashboard/people/${person.username}`}>
            <Button size="sm" variant="outline" fullWidth>
              View profile
            </Button>
          </Link>
        )}
      </div>
    </div>
  );
}
