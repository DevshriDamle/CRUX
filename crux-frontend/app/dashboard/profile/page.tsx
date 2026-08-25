"use client";

import Link from "next/link";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/States";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import {
  AVAILABILITY_LABELS, LOOKING_FOR_ICONS, LOOKING_FOR_LABELS, formatDate, titleCase,
} from "@/lib/utils";
import type { SkillLevel } from "@/types";

const LEVEL_VARIANT: Record<SkillLevel, "neutral" | "primary" | "purple"> = {
  beginner: "neutral",
  intermediate: "primary",
  advanced: "primary",
  expert: "purple",
};

export default function ProfileOverviewPage() {
  const { user } = useCurrentUser();
  if (!user) return null;

  const links = [
    { label: "GitHub", url: user.github_url, icon: "🐙" },
    { label: "LinkedIn", url: user.linkedin_url, icon: "💼" },
    { label: "Portfolio", url: user.portfolio_url, icon: "🔗" },
  ].filter((link) => Boolean(link.url));

  const profileIncomplete =
    !user.mission_statement || user.skills.length === 0 || user.interests.length === 0;

  return (
    <div className="flex flex-col gap-4">
      {profileIncomplete && (
        <Card className="border-primary/25 bg-primary-light/40">
          <CardBody className="flex flex-wrap items-center gap-3">
            <span className="text-xl" aria-hidden>✨</span>
            <div className="min-w-0 flex-1">
              <div className="text-sm font-semibold text-secondary">
                Finish your profile to get better matches
              </div>
              <div className="text-xs text-secondary/60">
                The matching engine reads your mission statement, skills and interests.
                {!user.mission_statement && " Add a mission statement."}
                {user.skills.length === 0 && " Add your skills."}
                {user.interests.length === 0 && " Add your interests."}
              </div>
            </div>
            <Link href="/dashboard/profile/settings">
              <Button size="sm">Complete profile</Button>
            </Link>
          </CardBody>
        </Card>
      )}

      {user.bio && (
        <Card>
          <CardHeader><CardTitle>About</CardTitle></CardHeader>
          <CardBody>
            <p className="prose-crux">{user.bio}</p>
          </CardBody>
        </Card>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Skills</CardTitle>
            <span className="text-xs text-secondary/45">{user.skills.length}</span>
          </CardHeader>
          <CardBody>
            {user.skills.length ? (
              <div className="flex flex-wrap gap-1.5">
                {user.skills.map((entry) => (
                  <Badge key={entry.skill.id} variant={LEVEL_VARIANT[entry.level]}>
                    {entry.skill.name}
                    <span className="opacity-60"> · {titleCase(entry.level)}</span>
                  </Badge>
                ))}
              </div>
            ) : (
              <EmptyState
                icon="⚡"
                title="No skills yet"
                description="Skills drive who you get matched with."
                action={{ label: "Add skills", href: "/dashboard/profile/settings" }}
                className="py-8"
              />
            )}
          </CardBody>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Interests</CardTitle>
            <span className="text-xs text-secondary/45">{user.interests.length}</span>
          </CardHeader>
          <CardBody>
            {user.interests.length ? (
              <div className="flex flex-wrap gap-1.5">
                {user.interests.map((interest) => (
                  <Badge key={interest.id} variant="success">
                    {interest.icon} {interest.name}
                  </Badge>
                ))}
              </div>
            ) : (
              <EmptyState
                icon="🌱"
                title="No interests yet"
                description="Interests decide which problems surface for you."
                action={{ label: "Add interests", href: "/dashboard/profile/settings" }}
                className="py-8"
              />
            )}
          </CardBody>
        </Card>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Looking for</CardTitle></CardHeader>
          <CardBody>
            {user.looking_for.length ? (
              <div className="flex flex-wrap gap-1.5">
                {user.looking_for.map((value) => (
                  <Badge key={value} variant="accent">
                    {LOOKING_FOR_ICONS[value]} {LOOKING_FOR_LABELS[value]}
                  </Badge>
                ))}
              </div>
            ) : (
              <p className="text-sm text-secondary/45">
                Nothing set — tell people what kind of collaboration you want.
              </p>
            )}
          </CardBody>
        </Card>

        <Card>
          <CardHeader><CardTitle>Details</CardTitle></CardHeader>
          <CardBody className="flex flex-col gap-2.5 text-sm">
            <DetailRow label="Availability" value={AVAILABILITY_LABELS[user.availability]} />
            <DetailRow label="Location" value={user.location ?? "Not set"} />
            <DetailRow label="Member since" value={formatDate(user.created_at)} />
            <DetailRow label="Profile visibility" value={titleCase(user.profile_visibility)} />
          </CardBody>
        </Card>
      </div>

      {links.length > 0 && (
        <Card>
          <CardHeader><CardTitle>Links</CardTitle></CardHeader>
          <CardBody className="flex flex-wrap gap-2">
            {links.map((link) => (
              <a
                key={link.label}
                href={link.url as string}
                target="_blank"
                rel="noreferrer noopener"
                className="flex items-center gap-2 rounded-lg border border-secondary/15 px-3 py-2 text-sm text-secondary transition-colors hover:border-primary hover:text-primary"
              >
                <span aria-hidden>{link.icon}</span>
                {link.label}
              </a>
            ))}
          </CardBody>
        </Card>
      )}

      {user.badges.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Badges</CardTitle>
            <Link
              href="/dashboard/profile/reputation"
              className="text-xs font-semibold text-primary"
            >
              All badges →
            </Link>
          </CardHeader>
          <CardBody className="flex flex-wrap gap-2">
            {user.badges.map((badge) => (
              <span
                key={badge.slug}
                title={badge.description}
                className="flex items-center gap-1.5 rounded-full border border-secondary/10 bg-background px-3 py-1.5 text-xs font-medium text-secondary/75"
              >
                <span aria-hidden>{badge.icon}</span>
                {badge.name}
              </span>
            ))}
          </CardBody>
        </Card>
      )}
    </div>
  );
}

function DetailRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4">
      <span className="text-secondary/50">{label}</span>
      <span className="text-right font-medium text-secondary">{value}</span>
    </div>
  );
}
