"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";

import { ReportButton } from "@/components/moderation/ReportButton";
import { ShareButton } from "@/components/problems/ShareButton";
import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { EmptyState, LoadingState } from "@/components/ui/States";
import { showcaseApi } from "@/lib/api";
import { formatCount, formatDate, resolveMediaUrl, titleCase } from "@/lib/utils";

export default function ShowcaseDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params?.id;

  const { data: showcase, isLoading, isError } = useQuery({
    queryKey: ["showcase", id],
    queryFn: () => showcaseApi.get(id as string),
    enabled: Boolean(id),
  });

  if (isLoading) return <LoadingState label="Loading project…" />;

  if (isError || !showcase) {
    return (
      <EmptyState
        icon="🚀"
        title="Project not found"
        description="It may have been unpublished."
        action={{ label: "Back to Showcase", href: "/dashboard/showcase" }}
      />
    );
  }

  const metrics = Object.entries(showcase.impact_metrics ?? {});

  return (
    <div className="mx-auto max-w-4xl p-5 sm:p-7">
      <Link
        href="/dashboard/showcase"
        className="mb-4 inline-block text-sm text-secondary/50 transition-colors hover:text-secondary"
      >
        ← Back to Showcase
      </Link>

      {/* HERO */}
      <Card className="mb-5 overflow-hidden">
        <div className="h-2 bg-gradient-to-r from-primary to-accent" />
        {showcase.thumbnail_url && (
          // Arbitrary external host — plain img avoids next/image host config.
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={resolveMediaUrl(showcase.thumbnail_url) ?? ""}
            alt=""
            className="h-56 w-full object-cover"
          />
        )}
        <CardBody>
          <div className="mb-2.5 flex flex-wrap items-center gap-2">
            {showcase.problem?.domain && (
              <span className="text-xs font-semibold uppercase tracking-wide text-primary">
                {showcase.problem.domain.icon} {showcase.problem.domain.name}
              </span>
            )}
            {!showcase.is_published && <Badge variant="warning" size="xs">Draft</Badge>}
          </div>

          <h1 className="mb-3 font-display text-2xl font-bold leading-snug text-secondary">
            {showcase.title}
          </h1>

          <div className="mb-4 flex flex-wrap items-center gap-3 text-xs text-secondary/50">
            <span>👁 {formatCount(showcase.view_count)} views</span>
            <span>·</span>
            <span>Published {formatDate(showcase.created_at)}</span>
          </div>

          <div className="flex flex-wrap gap-2">
            {showcase.demo_url && (
              <a href={showcase.demo_url} target="_blank" rel="noreferrer noopener">
                <Button size="sm">🔗 Live demo</Button>
              </a>
            )}
            {showcase.github_url && (
              <a href={showcase.github_url} target="_blank" rel="noreferrer noopener">
                <Button variant="outline" size="sm">🐙 Source code</Button>
              </a>
            )}
            {showcase.problem && (
              <Link href={`/dashboard/problems/${showcase.problem.slug}`}>
                <Button variant="outline" size="sm">🔍 The original problem</Button>
              </Link>
            )}
            <ShareButton
              path={`/dashboard/showcase/${showcase.id}`}
              title={showcase.title}
              text="A project shipped on CRUX"
            />
            <ReportButton targetType="showcase" targetId={showcase.id} />
          </div>
        </CardBody>
      </Card>

      {/* IMPACT METRICS */}
      {metrics.length > 0 && (
        <Card className="mb-5">
          <CardHeader><CardTitle>📊 Impact</CardTitle></CardHeader>
          <CardBody>
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              {metrics.map(([key, value]) => (
                <div key={key}>
                  <div className="font-display text-2xl font-bold text-primary">
                    {typeof value === "number" ? formatCount(value) : String(value)}
                  </div>
                  <div className="mt-0.5 text-xs capitalize text-secondary/50">
                    {key.replace(/_/g, " ")}
                  </div>
                </div>
              ))}
            </div>
          </CardBody>
        </Card>
      )}

      <div className="grid gap-5 lg:grid-cols-[1fr_260px]">
        <div className="flex flex-col gap-5">
          <Card>
            <CardHeader><CardTitle>About this project</CardTitle></CardHeader>
            <CardBody>
              <p className="prose-crux">{showcase.description}</p>
            </CardBody>
          </Card>

          {showcase.images.length > 0 && (
            <Card>
              <CardHeader><CardTitle>Screenshots</CardTitle></CardHeader>
              <CardBody className="grid gap-3 sm:grid-cols-2">
                {showcase.images.map((image) => (
                  <figure key={image.id}>
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={resolveMediaUrl(image.url) ?? ""}
                      alt={image.caption ?? ""}
                      className="w-full rounded-lg border border-secondary/10"
                    />
                    {image.caption && (
                      <figcaption className="mt-1.5 text-xs text-secondary/45">
                        {image.caption}
                      </figcaption>
                    )}
                  </figure>
                ))}
              </CardBody>
            </Card>
          )}

          {showcase.problem && (
            <Card>
              <CardHeader>
                <CardTitle>🔍 The problem it solves</CardTitle>
                <Link
                  href={`/dashboard/problems/${showcase.problem.slug}`}
                  className="text-xs font-semibold text-primary"
                >
                  Open →
                </Link>
              </CardHeader>
              <CardBody>
                <div className="mb-1.5 font-semibold text-secondary">
                  {showcase.problem.title}
                </div>
                {showcase.problem.description && (
                  <p className="text-sm leading-relaxed text-secondary/60 line-clamp-4">
                    {showcase.problem.description}
                  </p>
                )}
              </CardBody>
            </Card>
          )}
        </div>

        {/* TEAM */}
        <div>
          <Card>
            <CardHeader><CardTitle>👥 The team</CardTitle></CardHeader>
            {showcase.team ? (
              <div>
                <div className="border-b border-secondary/10 px-5 py-3">
                  <div className="text-sm font-semibold text-secondary">
                    {showcase.team.name}
                  </div>
                  {showcase.team.mission && (
                    <div className="mt-0.5 text-xs leading-relaxed text-secondary/50">
                      {showcase.team.mission}
                    </div>
                  )}
                </div>
                {showcase.team.members.map((member) => (
                  <Link
                    key={member.user.id}
                    href={`/dashboard/people/${member.user.username}`}
                    className="flex items-center gap-2.5 border-b border-secondary/10 px-5 py-3 transition-colors last:border-0 hover:bg-background"
                  >
                    <Avatar
                      name={member.user.full_name}
                      src={member.user.avatar_url}
                      size="sm"
                    />
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-sm font-medium text-secondary">
                        {member.user.full_name}
                      </div>
                      <div className="text-xs text-secondary/45">
                        {titleCase(member.role)}
                      </div>
                    </div>
                  </Link>
                ))}
              </div>
            ) : (
              <CardBody className="text-sm text-secondary/45">
                Team information is unavailable.
              </CardBody>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
