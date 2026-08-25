"use client";

import { Badge } from "@/components/ui/Badge";
import { Select } from "@/components/ui/Field";
import { useDomains, useSkills } from "@/hooks/useLookups";
import type { ProblemFilters as Filters } from "@/hooks/useProblems";
import { DURATION_LABELS, IMPACT_LABELS, STATUS_LABELS, cn } from "@/lib/utils";
import type { ImpactCategory, ProblemDuration, ProblemStatus } from "@/types";

interface ProblemFiltersProps {
  filters: Filters;
  onChange: (patch: Partial<Filters>) => void;
  onReset: () => void;
}

const SORTS = [
  { value: "recent", label: "Newest first" },
  { value: "popular", label: "Most viewed" },
  { value: "saved", label: "Most saved" },
  { value: "oldest", label: "Oldest first" },
];

export function ProblemFiltersBar({ filters, onChange, onReset }: ProblemFiltersProps) {
  const { data: domains } = useDomains();
  const { data: skills } = useSkills();

  const activeSkills = filters.skills ? filters.skills.split(",").filter(Boolean) : [];

  const activeCount = [
    filters.domain, filters.status, filters.impact, filters.duration,
    activeSkills.length ? "skills" : undefined, filters.saved ? "saved" : undefined,
    filters.mine ? "mine" : undefined,
  ].filter(Boolean).length;

  function toggleSkill(slug: string) {
    const next = activeSkills.includes(slug)
      ? activeSkills.filter((value) => value !== slug)
      : [...activeSkills, slug];
    onChange({ skills: next.join(","), page: 1 });
  }

  return (
    <div className="rounded-xl border border-secondary/10 bg-white p-4">
      <div className="flex flex-wrap items-center gap-2.5">
        <Select
          aria-label="Domain"
          value={filters.domain ?? ""}
          onChange={(event) => onChange({ domain: event.target.value || undefined, page: 1 })}
          className="w-auto min-w-[150px] py-1.5 text-xs"
        >
          <option value="">All domains</option>
          {(domains ?? []).map((domain) => (
            <option key={domain.id} value={domain.slug}>
              {domain.name}
            </option>
          ))}
        </Select>

        <Select
          aria-label="Status"
          value={filters.status ?? ""}
          onChange={(event) => onChange({ status: event.target.value || undefined, page: 1 })}
          className="w-auto min-w-[130px] py-1.5 text-xs"
        >
          <option value="">Any status</option>
          {(Object.keys(STATUS_LABELS) as ProblemStatus[]).map((status) => (
            <option key={status} value={status}>
              {STATUS_LABELS[status]}
            </option>
          ))}
        </Select>

        <Select
          aria-label="Impact area"
          value={filters.impact ?? ""}
          onChange={(event) => onChange({ impact: event.target.value || undefined, page: 1 })}
          className="w-auto min-w-[140px] py-1.5 text-xs"
        >
          <option value="">Any impact</option>
          {(Object.keys(IMPACT_LABELS) as ImpactCategory[]).map((impact) => (
            <option key={impact} value={impact}>
              {IMPACT_LABELS[impact]}
            </option>
          ))}
        </Select>

        <Select
          aria-label="Duration"
          value={filters.duration ?? ""}
          onChange={(event) => onChange({ duration: event.target.value || undefined, page: 1 })}
          className="w-auto min-w-[150px] py-1.5 text-xs"
        >
          <option value="">Any duration</option>
          {(Object.keys(DURATION_LABELS) as ProblemDuration[]).map((duration) => (
            <option key={duration} value={duration}>
              {DURATION_LABELS[duration]}
            </option>
          ))}
        </Select>

        <Select
          aria-label="Sort by"
          value={filters.sort ?? "recent"}
          onChange={(event) => onChange({ sort: event.target.value, page: 1 })}
          className="w-auto min-w-[140px] py-1.5 text-xs"
        >
          {SORTS.map((sort) => (
            <option key={sort.value} value={sort.value}>
              {sort.label}
            </option>
          ))}
        </Select>

        <div className="ml-auto flex items-center gap-2">
          <FilterToggle
            active={Boolean(filters.saved)}
            onClick={() => onChange({ saved: !filters.saved, page: 1 })}
          >
            🔖 Saved
          </FilterToggle>
          <FilterToggle
            active={Boolean(filters.mine)}
            onClick={() => onChange({ mine: !filters.mine, page: 1 })}
          >
            ✍️ Mine
          </FilterToggle>
          {activeCount > 0 && (
            <button
              onClick={onReset}
              className="text-xs font-semibold text-secondary/45 hover:text-secondary"
            >
              Clear ({activeCount})
            </button>
          )}
        </div>
      </div>

      {skills && skills.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1.5 border-t border-secondary/10 pt-3">
          <span className="mr-1 self-center text-[11px] font-bold uppercase tracking-wide text-secondary/35">
            Skills
          </span>
          {skills.slice(0, 14).map((skill) => {
            const active = activeSkills.includes(skill.slug);
            return (
              <button
                key={skill.id}
                onClick={() => toggleSkill(skill.slug)}
                aria-pressed={active}
                className={cn(
                  "rounded-full border px-2.5 py-1 text-[11px] font-semibold transition-colors",
                  active
                    ? "border-primary bg-primary text-white"
                    : "border-secondary/12 bg-background text-secondary/60 hover:border-primary/40 hover:text-primary"
                )}
              >
                {skill.name}
              </button>
            );
          })}
          {activeSkills.length > 0 && (
            <Badge variant="primary" size="xs" className="self-center">
              {activeSkills.length} selected
            </Badge>
          )}
        </div>
      )}
    </div>
  );
}

function FilterToggle({
  active, onClick, children,
}: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      onClick={onClick}
      aria-pressed={active}
      className={cn(
        "rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition-colors",
        active
          ? "border-primary bg-primary-light text-primary"
          : "border-secondary/15 bg-white text-secondary/55 hover:text-secondary"
      )}
    >
      {children}
    </button>
  );
}
