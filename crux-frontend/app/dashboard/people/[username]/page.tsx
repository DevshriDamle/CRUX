"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";

import { ReportButton } from "@/components/moderation/ReportButton";
import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { EmptyState, LoadingState, ProgressBar } from "@/components/ui/States";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { errorMessage, usersApi } from "@/lib/api";
import { toast } from "@/lib/store";
import {
  AVAILABILITY_LABELS, LOOKING_FOR_ICONS, LOOKING_FOR_LABELS, formatDate,
  formatRepLevel, titleCase,
} from "@/lib/utils";

export default function PublicProfilePage() {
  const params = useParams<{ username: string }>();
  const username = params?.username;
  const { user: me } = useCurrentUser();

  const { data: person, isLoading, isError } = useQuery({
    queryKey: ["profile", username],
    queryFn: () => usersApi.profile(username as string),
    enabled: Boolean(username),
  });

  const { data: teams } = useQuery({
    queryKey: ["profile", username, "teams"],
    queryFn: () => usersApi.profileTeams(username as string),
    enabled: Boolean(username),
  });

  const { data: showcases } = useQuery({
    queryKey: ["profile", username, "showcases"],
    queryFn: () => usersApi.profileShowcases(username as string),
    enabled: Boolean(username),
  });

  const { data: reputation } = useQuery({
    queryKey: ["profile", username, "reputation"],
    queryFn: () => usersApi.profileReputation(username as string),
    enabled: Boolean(username),
    retry: false,
  });

  const connect = useMutation({
    mutationFn: () => usersApi.connect(person!.id),
    onSuccess: (result) => toast.success(result.message),
    onError: (error) => toast.error(errorMessage(error, "Could not send the request")),
  });

  if (isLoading) return <LoadingState label="Loading profile…" />;

  if (isError || !person) {
    return (
      <EmptyState
        icon="👤"
        title="Profile unavailable"
        description="This person does not exist, or their profile is private."
        action={{ label: "Browse people", href: "/dashboard/people" }}
      />
    );
  }

  const isSelf = me?.id === person.id;
  const links = [
    { label: "GitHub", url: person.github_url, icon: "🐙" },
    { label: "LinkedIn", url: person.linkedin_url, icon: "💼" },
    { label: "Portfolio", url: person.portfolio_url, icon: "🔗" },
  ].filter((link) => Boolean(link.url));

  return (
    <div className="mx-auto max-w-4xl p-5 sm:p-7">
      <Link
        href="/dashboard/people"
        className="mb-4 inline-block text-sm text-secondary/50 transition-colors hover:text-secondary"
      >
        ← Back to people
      </Link>

      {/* HEADER */}
      <Card className="mb-5 overflow-hidden">
        <div className="h-[100px] bg-gradient-to-br from-secondary via-primary to-[#1a9dbf]" />
        <div className="px-6 pb-6">
          <div className="-mt-10 mb-3">
            <Avatar
              name={person.full_name}
              src={person.avatar_url}
              size="xl"
              className="ring-4 ring-white"
            />
          </div>

          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="min-w-0">
              <div className="font-display text-xl font-bold text-secondary">
                {person.full_name}
              </div>
              <div className="mb-2 text-sm text-secondary/50">
                @{person.username}
                {person.location ? ` · ${person.location}` : ""}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="primary">⭐ {formatRepLevel(person.reputation_level)}</Badge>
                <span className="text-xs text-secondary/50">
                  {person.reputation_score} points
                </span>
                <Badge variant="neutral" size="xs">
                  {AVAILABILITY_LABELS[person.availability]}
                </Badge>
              </div>
            </div>

            {!isSelf && (
              <div className="flex flex-shrink-0 gap-2">
                <ReportButton targetType="user" targetId={person.id} />
                <Button onClick={() => connect.mutate()} loading={connect.isPending}>
                  🤝 Connect
                </Button>
              </div>
            )}
            {isSelf && (
              <Link href="/dashboard/profile/settings">
                <Button variant="outline">Edit your profile</Button>
              </Link>
            )}
          </div>

          {person.mission_statement && (
            <blockquote className="mt-4 max-w-lg rounded-r-lg border-l-[3px] border-primary bg-background px-3.5 py-2.5 text-sm italic leading-relaxed text-secondary">
              “{person.mission_statement}”
            </blockquote>
          )}
        </div>
      </Card>

      <div className="grid gap-5 lg:grid-cols-[1fr_280px]">
        <div className="flex flex-col gap-4">
          {person.bio && (
            <Card>
              <CardHeader><CardTitle>About</CardTitle></CardHeader>
              <CardBody>
                <p className="prose-crux">{person.bio}</p>
              </CardBody>
            </Card>
          )}

          {/* SHIPPED PROJECTS */}
          <Card>
            <CardHeader><CardTitle>🚀 Shipped projects</CardTitle></CardHeader>
            {showcases && showcases.length > 0 ? (
              <div>
                {showcases.map((showcase) => (
                  <Link
                    key={showcase.id}
                    href={`/dashboard/showcase/${showcase.id}`}
                    className="block border-b border-secondary/10 px-5 py-4 transition-colors last:border-0 hover:bg-background"
                  >
                    <div className="mb-1 text-sm font-semibold text-secondary">
                      {showcase.title}
                    </div>
                    <p className="mb-1.5 text-xs leading-relaxed text-secondary/55 line-clamp-2">
                      {showcase.description}
                    </p>
                    <div className="text-xs text-secondary/40">
                      {showcase.team?.name} · 👁 {showcase.view_count}
                    </div>
                  </Link>
                ))}
              </div>
            ) : (
              <EmptyState
                icon="🚀"
                title="No published projects yet"
                className="py-10"
              />
            )}
          </Card>

          {/* TEAMS */}
          <Card>
            <CardHeader><CardTitle>👥 Teams</CardTitle></CardHeader>
            {teams && teams.length > 0 ? (
              <div>
                {teams.map((team) => (
                  <div
                    key={team.id}
                    className="flex items-center gap-3 border-b border-secondary/10 px-5 py-3.5 last:border-0"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-sm font-semibold text-secondary">
                        {team.name}
                      </div>
                      {team.mission && (
                        <div className="truncate text-xs text-secondary/50">{team.mission}</div>
                      )}
                    </div>
                    <span className="text-xs text-secondary/40">
                      {team.member_count} members
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState icon="👥" title="Not on a team yet" className="py-10" />
            )}
          </Card>
        </div>

        {/* SIDEBAR */}
        <div className="flex flex-col gap-4">
          <Card>
            <CardHeader><CardTitle>Skills</CardTitle></CardHeader>
            <CardBody className="flex flex-wrap gap-1.5">
              {person.skills.length ? (
                person.skills.map((entry) => (
                  <Badge key={entry.skill.id} variant="primary" size="xs">
                    {entry.skill.name} · {titleCase(entry.level)}
                  </Badge>
                ))
              ) : (
                <span className="text-xs text-secondary/40">No skills listed.</span>
              )}
            </CardBody>
          </Card>

          <Card>
            <CardHeader><CardTitle>Interests</CardTitle></CardHeader>
            <CardBody className="flex flex-wrap gap-1.5">
              {person.interests.length ? (
                person.interests.map((interest) => (
                  <Badge key={interest.id} variant="success" size="xs">
                    {interest.icon} {interest.name}
                  </Badge>
                ))
              ) : (
                <span className="text-xs text-secondary/40">No interests listed.</span>
              )}
            </CardBody>
          </Card>

          {person.looking_for.length > 0 && (
            <Card>
              <CardHeader><CardTitle>Looking for</CardTitle></CardHeader>
              <CardBody className="flex flex-wrap gap-1.5">
                {person.looking_for.map((value) => (
                  <Badge key={value} variant="accent" size="xs">
                    {LOOKING_FOR_ICONS[value]} {LOOKING_FOR_LABELS[value]}
                  </Badge>
                ))}
              </CardBody>
            </Card>
          )}

          {reputation && (
            <Card>
              <CardHeader><CardTitle>Reputation</CardTitle></CardHeader>
              <CardBody>
                <div className="mb-2 flex items-baseline gap-2">
                  <span className="font-display text-2xl font-bold text-secondary">
                    {reputation.score}
                  </span>
                  <span className="text-xs text-secondary/50">
                    {formatRepLevel(reputation.level)}
                  </span>
                </div>
                <ProgressBar value={reputation.progress_pct} />
                {reputation.badges.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {reputation.badges.slice(0, 8).map((badge) => (
                      <span
                        key={badge.slug}
                        title={`${badge.name} — ${badge.description}`}
                        className="text-lg"
                      >
                        {badge.icon}
                      </span>
                    ))}
                  </div>
                )}
              </CardBody>
            </Card>
          )}

          {links.length > 0 && (
            <Card>
              <CardHeader><CardTitle>Links</CardTitle></CardHeader>
              <CardBody className="flex flex-col gap-2">
                {links.map((link) => (
                  <a
                    key={link.label}
                    href={link.url as string}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="flex items-center gap-2 text-sm text-secondary/70 transition-colors hover:text-primary"
                  >
                    <span aria-hidden>{link.icon}</span>
                    {link.label}
                  </a>
                ))}
              </CardBody>
            </Card>
          )}

          <Card>
            <CardBody className="text-xs text-secondary/45">
              Member since {formatDate(person.created_at)}
            </CardBody>
          </Card>
        </div>
      </div>
    </div>
  );
}
