"use client";

import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useState } from "react";

import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody } from "@/components/ui/Card";
import { ChipToggle, Input, Select } from "@/components/ui/Field";
import { CardSkeleton, EmptyState, Pagination } from "@/components/ui/States";
import { useInterests, useSkills } from "@/hooks/useLookups";
import { errorMessage, usersApi } from "@/lib/api";
import { toast } from "@/lib/store";
import {
  AVAILABILITY_LABELS, LOOKING_FOR_ICONS, LOOKING_FOR_LABELS, formatRepLevel, truncate,
} from "@/lib/utils";
import type { Availability, LookingForType } from "@/types";

export default function PeopleDirectoryPage() {
  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [skillSlugs, setSkillSlugs] = useState<string[]>([]);
  const [interestSlugs, setInterestSlugs] = useState<string[]>([]);
  const [lookingFor, setLookingFor] = useState<string>("");
  const [availability, setAvailability] = useState<string>("");
  const [page, setPage] = useState(1);

  const { data: skills } = useSkills();
  const { data: interests } = useInterests();

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebounced(search);
      setPage(1);
    }, 300);
    return () => window.clearTimeout(timer);
  }, [search]);

  const { data, isLoading } = useQuery({
    queryKey: ["people", debounced, skillSlugs, interestSlugs, lookingFor, availability, page],
    queryFn: () =>
      usersApi.directory({
        q: debounced || undefined,
        skills: skillSlugs.length ? skillSlugs.join(",") : undefined,
        interests: interestSlugs.length ? interestSlugs.join(",") : undefined,
        looking_for: lookingFor || undefined,
        availability: availability || undefined,
        page,
        page_size: 12,
      }),
    placeholderData: keepPreviousData,
  });

  const connect = useMutation({
    mutationFn: (userId: string) => usersApi.connect(userId),
    onSuccess: (result) => toast.success(result.message),
    onError: (error) => toast.error(errorMessage(error, "Could not send the request")),
  });

  function toggle(list: string[], setList: (next: string[]) => void, slug: string) {
    setList(list.includes(slug) ? list.filter((value) => value !== slug) : [...list, slug]);
    setPage(1);
  }

  const people = data?.items ?? [];
  const hasFilters =
    Boolean(debounced) || skillSlugs.length > 0 || interestSlugs.length > 0 ||
    Boolean(lookingFor) || Boolean(availability);

  return (
    <div className="mx-auto max-w-5xl p-5 sm:p-7">
      <div className="mb-6">
        <h1 className="mb-1 font-display text-xl font-bold text-secondary">People</h1>
        <p className="text-sm text-secondary/55">
          Find collaborators by skill, interest and what they are looking for.
        </p>
      </div>

      <Card className="mb-5">
        <CardBody>
          <Input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search by name, username or mission…"
            aria-label="Search people"
            className="mb-3"
          />

          <div className="mb-3 flex flex-wrap gap-2.5">
            <Select
              aria-label="Looking for"
              value={lookingFor}
              onChange={(event) => {
                setLookingFor(event.target.value);
                setPage(1);
              }}
              className="w-auto min-w-[190px] py-1.5 text-xs"
            >
              <option value="">Looking for anything</option>
              {(Object.keys(LOOKING_FOR_LABELS) as LookingForType[]).map((value) => (
                <option key={value} value={value}>
                  {LOOKING_FOR_LABELS[value]}
                </option>
              ))}
            </Select>

            <Select
              aria-label="Availability"
              value={availability}
              onChange={(event) => {
                setAvailability(event.target.value);
                setPage(1);
              }}
              className="w-auto min-w-[160px] py-1.5 text-xs"
            >
              <option value="">Any availability</option>
              {(Object.keys(AVAILABILITY_LABELS) as Availability[]).map((value) => (
                <option key={value} value={value}>
                  {AVAILABILITY_LABELS[value]}
                </option>
              ))}
            </Select>

            {hasFilters && (
              <button
                onClick={() => {
                  setSearch("");
                  setSkillSlugs([]);
                  setInterestSlugs([]);
                  setLookingFor("");
                  setAvailability("");
                  setPage(1);
                }}
                className="text-xs font-semibold text-secondary/45 hover:text-secondary"
              >
                Clear filters
              </button>
            )}
          </div>

          <div className="mb-2 flex flex-wrap gap-1.5">
            <span className="mr-1 self-center text-[11px] font-bold uppercase tracking-wide text-secondary/35">
              Skills
            </span>
            {(skills ?? []).slice(0, 12).map((skill) => (
              <ChipToggle
                key={skill.id}
                active={skillSlugs.includes(skill.slug)}
                onClick={() => toggle(skillSlugs, setSkillSlugs, skill.slug)}
              >
                {skill.name}
              </ChipToggle>
            ))}
          </div>

          <div className="flex flex-wrap gap-1.5">
            <span className="mr-1 self-center text-[11px] font-bold uppercase tracking-wide text-secondary/35">
              Interests
            </span>
            {(interests ?? []).slice(0, 10).map((interest) => (
              <ChipToggle
                key={interest.id}
                active={interestSlugs.includes(interest.slug)}
                onClick={() => toggle(interestSlugs, setInterestSlugs, interest.slug)}
              >
                {interest.icon} {interest.name}
              </ChipToggle>
            ))}
          </div>
        </CardBody>
      </Card>

      {!isLoading && data && (
        <div className="mb-4 text-xs text-secondary/45">
          {data.total} {data.total === 1 ? "person" : "people"} found
        </div>
      )}

      {isLoading && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, index) => (
            <CardSkeleton key={index} />
          ))}
        </div>
      )}

      {!isLoading && people.length === 0 && (
        <EmptyState
          icon="🤝"
          title="Nobody matches those filters"
          description="Try widening the search — or check the AI matches tab for suggestions."
          action={{ label: "See AI matches", href: "/dashboard/matches" }}
        />
      )}

      {!isLoading && people.length > 0 && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {people.map((person) => (
            <Card key={person.id} className="flex flex-col p-5 transition-colors hover:border-primary">
              <Link
                href={`/dashboard/people/${person.username}`}
                className="mb-3 flex items-center gap-3"
              >
                <Avatar name={person.full_name} src={person.avatar_url} size="md" />
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-semibold text-secondary">
                    {person.full_name}
                  </div>
                  <div className="truncate text-xs text-secondary/45">@{person.username}</div>
                </div>
              </Link>

              {person.mission_statement && (
                <p className="mb-3 text-xs italic leading-relaxed text-secondary/60 line-clamp-2">
                  “{truncate(person.mission_statement, 110)}”
                </p>
              )}

              <div className="mb-3 flex flex-wrap gap-1">
                {person.skills.slice(0, 3).map((entry) => (
                  <Badge key={entry.skill.id} variant="primary" size="xs">
                    {entry.skill.name}
                  </Badge>
                ))}
                {person.skills.length > 3 && (
                  <Badge variant="neutral" size="xs">+{person.skills.length - 3}</Badge>
                )}
              </div>

              {person.looking_for.length > 0 && (
                <div className="mb-3 flex flex-wrap gap-1">
                  {person.looking_for.slice(0, 2).map((value) => (
                    <Badge key={value} variant="accent" size="xs">
                      {LOOKING_FOR_ICONS[value]} {LOOKING_FOR_LABELS[value]}
                    </Badge>
                  ))}
                </div>
              )}

              <div className="mt-auto flex items-center justify-between border-t border-secondary/10 pt-3">
                <span className="text-xs text-secondary/45">
                  ⭐ {formatRepLevel(person.reputation_level)}
                </span>
                <Button
                  size="xs"
                  variant="outline"
                  onClick={() => connect.mutate(person.id)}
                  disabled={connect.isPending}
                >
                  Connect
                </Button>
              </div>
            </Card>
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
