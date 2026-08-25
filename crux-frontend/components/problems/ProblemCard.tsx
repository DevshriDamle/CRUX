import Link from "next/link";

import { Avatar } from "@/components/ui/Avatar";
import { Badge, PROBLEM_STATUS_VARIANT } from "@/components/ui/Badge";
import {
  DURATION_LABELS, IMPACT_ICONS, STATUS_LABELS, cn, formatCount, truncate,
} from "@/lib/utils";
import type { Problem } from "@/types";

interface ProblemCardProps {
  problem: Problem;
  className?: string;
  compact?: boolean;
}

export function ProblemCard({ problem, className, compact }: ProblemCardProps) {
  const skills = problem.required_skills ?? [];

  return (
    <Link
      href={`/dashboard/problems/${problem.slug}`}
      className={cn(
        "group flex flex-col rounded-xl border border-secondary/10 bg-white p-5 transition-all",
        "hover:-translate-y-0.5 hover:border-primary hover:shadow-md",
        className
      )}
    >
      <div className="mb-2.5 flex items-start justify-between gap-2">
        <span className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-primary">
          <span aria-hidden>{problem.domain?.icon ?? "🔍"}</span>
          {problem.domain?.name ?? "General"}
        </span>
        <Badge variant={PROBLEM_STATUS_VARIANT[problem.status]} size="xs">
          {STATUS_LABELS[problem.status]}
        </Badge>
      </div>

      <h3 className="mb-2 font-display text-[15px] font-bold leading-snug text-secondary group-hover:text-primary">
        {problem.title}
      </h3>

      {!compact && problem.description && (
        <p className="mb-4 flex-1 text-sm leading-relaxed text-secondary/55 line-clamp-3">
          {truncate(problem.description, 180)}
        </p>
      )}

      {skills.length > 0 && (
        <div className="mb-4 flex flex-wrap gap-1.5">
          {skills.slice(0, 3).map((entry) => (
            <Badge key={entry.skill.id} variant="primary" size="xs">
              {entry.skill.name}
            </Badge>
          ))}
          {skills.length > 3 && (
            <Badge variant="neutral" size="xs">+{skills.length - 3}</Badge>
          )}
        </div>
      )}

      <div className="mt-auto flex items-center justify-between border-t border-secondary/10 pt-3.5">
        <div className="flex items-center gap-2.5 text-xs text-secondary/50">
          <span title="Collaborators">
            👥 {problem.member_count}
            {problem.expected_team_size ? ` / ${problem.expected_team_size}` : ""}
          </span>
          {problem.discussion_count > 0 && (
            <span title="Discussions">💬 {problem.discussion_count}</span>
          )}
          <span title="Views">👁 {formatCount(problem.view_count)}</span>
        </div>

        <div className="flex items-center gap-1.5">
          {problem.duration && (
            <span className="text-[11px] text-secondary/40">
              {DURATION_LABELS[problem.duration]}
            </span>
          )}
          <span title={problem.impact_category} aria-hidden>
            {IMPACT_ICONS[problem.impact_category]}
          </span>
        </div>
      </div>

      {problem.created_by && !compact && (
        <div className="mt-3 flex items-center gap-2 text-xs text-secondary/45">
          <Avatar
            name={problem.created_by.full_name}
            src={problem.created_by.avatar_url}
            size="xs"
          />
          <span className="truncate">Posted by {problem.created_by.full_name}</span>
        </div>
      )}
    </Link>
  );
}

export function ProblemRow({ problem }: { problem: Problem }) {
  return (
    <Link
      href={`/dashboard/problems/${problem.slug}`}
      className="flex gap-3.5 border-b border-secondary/10 px-5 py-4 transition-colors last:border-0 hover:bg-background"
    >
      <div className="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-lg bg-primary-light text-lg">
        {problem.domain?.icon ?? "🔍"}
      </div>
      <div className="min-w-0 flex-1">
        <div className="mb-1 truncate text-sm font-semibold text-secondary">
          {problem.title}
        </div>
        <div className="mb-2 text-xs text-secondary/50">
          {problem.domain?.name ?? "General"} · {problem.member_count}
          {problem.expected_team_size ? `/${problem.expected_team_size}` : ""} collaborators
        </div>
        <div className="flex flex-wrap gap-1.5">
          {(problem.required_skills ?? []).slice(0, 2).map((entry) => (
            <Badge key={entry.skill.id} variant="primary" size="xs">
              {entry.skill.name}
            </Badge>
          ))}
        </div>
      </div>
    </Link>
  );
}
