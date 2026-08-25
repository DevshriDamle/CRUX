"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { FormError } from "@/components/auth/AuthShell";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { Checkbox, Field, Input, Textarea } from "@/components/ui/Field";
import { EmptyState, LoadingState } from "@/components/ui/States";
import { useTeam } from "@/hooks/useTeam";
import { errorMessage, showcaseApi } from "@/lib/api";
import { toast } from "@/lib/store";

interface MetricRow {
  key: string;
  value: string;
}

export default function TeamShowcasePage() {
  const params = useParams<{ slug: string }>();
  const slug = params?.slug;
  const queryClient = useQueryClient();

  const { data: team } = useTeam(slug);
  const isLeader = team?.my_role === "leader";

  const { data: showcase, isLoading } = useQuery({
    queryKey: ["showcase", "team", slug],
    queryFn: () => showcaseApi.forTeam(slug as string),
    enabled: Boolean(slug),
  });

  const [form, setForm] = useState({
    title: "", description: "", demo_url: "", github_url: "", thumbnail_url: "",
    is_published: false,
  });
  const [metrics, setMetrics] = useState<MetricRow[]>([{ key: "", value: "" }]);
  const [error, setError] = useState<string | null>(null);

  // Hydrate the form once the existing showcase (if any) loads.
  useEffect(() => {
    if (!showcase) return;
    setForm({
      title: showcase.title,
      description: showcase.description,
      demo_url: showcase.demo_url ?? "",
      github_url: showcase.github_url ?? "",
      thumbnail_url: showcase.thumbnail_url ?? "",
      is_published: showcase.is_published,
    });
    const entries = Object.entries(showcase.impact_metrics ?? {});
    setMetrics(
      entries.length
        ? entries.map(([key, value]) => ({ key, value: String(value) }))
        : [{ key: "", value: "" }]
    );
  }, [showcase]);

  function buildPayload() {
    const impact_metrics: Record<string, string | number> = {};
    for (const row of metrics) {
      const key = row.key.trim().toLowerCase().replace(/\s+/g, "_");
      if (!key || !row.value.trim()) continue;
      const numeric = Number(row.value);
      impact_metrics[key] = Number.isFinite(numeric) && row.value.trim() !== ""
        ? numeric
        : row.value.trim();
    }
    return {
      title: form.title.trim(),
      description: form.description.trim(),
      demo_url: form.demo_url.trim() || null,
      github_url: form.github_url.trim() || null,
      thumbnail_url: form.thumbnail_url.trim() || null,
      impact_metrics: Object.keys(impact_metrics).length ? impact_metrics : null,
      is_published: form.is_published,
    };
  }

  const save = useMutation({
    mutationFn: () =>
      showcase
        ? showcaseApi.update(showcase.id, buildPayload())
        : showcaseApi.create(slug as string, buildPayload()),
    onSuccess: (saved) => {
      queryClient.invalidateQueries({ queryKey: ["showcase"] });
      queryClient.invalidateQueries({ queryKey: ["team", slug] });
      toast.success(
        saved.is_published ? "Showcase published 🚀" : "Showcase saved as a draft"
      );
      setError(null);
    },
    onError: (err) => setError(errorMessage(err, "Could not save the showcase")),
  });

  function submit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    if (form.title.trim().length < 5) {
      setError("Give the project a title of at least 5 characters.");
      return;
    }
    if (form.description.trim().length < 20) {
      setError("Describe what you built in at least 20 characters.");
      return;
    }
    save.mutate();
  }

  if (isLoading) return <LoadingState label="Loading showcase…" />;

  if (!isLeader && !showcase) {
    return (
      <div className="h-full overflow-y-auto">
        <EmptyState
          icon="🚀"
          title="No showcase yet"
          description="When your team publishes its outcome, it will appear here and in the public Showcase."
        />
      </div>
    );
  }

  if (!isLeader && showcase) {
    return (
      <div className="h-full overflow-y-auto p-5 sm:p-6">
        <div className="mx-auto max-w-3xl">
          <Card>
            <CardHeader>
              <CardTitle>🚀 {showcase.title}</CardTitle>
              <Badge variant={showcase.is_published ? "success" : "neutral"} size="xs">
                {showcase.is_published ? "Published" : "Draft"}
              </Badge>
            </CardHeader>
            <CardBody>
              <p className="prose-crux mb-4">{showcase.description}</p>
              {showcase.is_published && (
                <Link href={`/dashboard/showcase/${showcase.id}`}>
                  <Button variant="outline" size="sm">View public page →</Button>
                </Link>
              )}
              <p className="mt-4 text-xs text-secondary/45">
                Only the team leader can edit the showcase.
              </p>
            </CardBody>
          </Card>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full overflow-y-auto p-5 sm:p-6">
      <div className="mx-auto max-w-3xl">
        <div className="mb-5">
          <h2 className="mb-1 font-display text-lg font-bold text-secondary">
            {showcase ? "Edit your showcase" : "Publish your outcome"}
          </h2>
          <p className="text-sm text-secondary/55">
            This is what closes the loop: the problem you took on, and what you actually shipped.
            Publishing marks the problem completed and awards reputation to every member.
          </p>
        </div>

        <form onSubmit={submit}>
          <FormError message={error} />

          <Card className="mb-5">
            <CardHeader>
              <CardTitle>The project</CardTitle>
              {showcase && (
                <Badge variant={showcase.is_published ? "success" : "neutral"} size="xs">
                  {showcase.is_published ? "Published" : "Draft"}
                </Badge>
              )}
            </CardHeader>
            <CardBody>
              <Field label="Title" htmlFor="showcase_title" required>
                <Input
                  id="showcase_title"
                  value={form.title}
                  onChange={(event) => setForm({ ...form, title: event.target.value })}
                  placeholder="CropGuard: offline leaf disease detection"
                  maxLength={200}
                  required
                />
              </Field>

              <Field
                label="Description"
                htmlFor="showcase_description"
                required
                hint="What did you build, and what does it change for the people affected?"
              >
                <Textarea
                  id="showcase_description"
                  value={form.description}
                  onChange={(event) => setForm({ ...form, description: event.target.value })}
                  rows={7}
                  maxLength={5000}
                  required
                />
              </Field>

              <div className="grid gap-x-5 sm:grid-cols-2">
                <Field label="Demo URL" htmlFor="demo_url">
                  <Input
                    id="demo_url"
                    value={form.demo_url}
                    onChange={(event) => setForm({ ...form, demo_url: event.target.value })}
                    placeholder="cropguard.example.org"
                  />
                </Field>
                <Field label="Repository URL" htmlFor="github_url">
                  <Input
                    id="github_url"
                    value={form.github_url}
                    onChange={(event) => setForm({ ...form, github_url: event.target.value })}
                    placeholder="github.com/team/project"
                  />
                </Field>
              </div>

              <Field label="Thumbnail image URL" htmlFor="thumbnail_url">
                <Input
                  id="thumbnail_url"
                  value={form.thumbnail_url}
                  onChange={(event) => setForm({ ...form, thumbnail_url: event.target.value })}
                  placeholder="https://…"
                />
              </Field>
            </CardBody>
          </Card>

          <Card className="mb-5">
            <CardHeader>
              <CardTitle>Impact metrics</CardTitle>
              <Button
                type="button"
                variant="outline"
                size="xs"
                onClick={() => setMetrics([...metrics, { key: "", value: "" }])}
              >
                + Add metric
              </Button>
            </CardHeader>
            <CardBody>
              <p className="mb-3.5 text-sm text-secondary/55">
                Numbers make the outcome legible. Anything numeric is rendered as a stat.
              </p>
              {metrics.map((metric, index) => (
                <div key={index} className="mb-2.5 flex gap-2.5">
                  <Input
                    value={metric.key}
                    onChange={(event) => {
                      const next = [...metrics];
                      next[index] = { ...metric, key: event.target.value };
                      setMetrics(next);
                    }}
                    placeholder="farmers_reached"
                    aria-label="Metric name"
                  />
                  <Input
                    value={metric.value}
                    onChange={(event) => {
                      const next = [...metrics];
                      next[index] = { ...metric, value: event.target.value };
                      setMetrics(next);
                    }}
                    placeholder="1240"
                    aria-label="Metric value"
                    className="max-w-[140px]"
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => setMetrics(metrics.filter((_, i) => i !== index))}
                    aria-label="Remove metric"
                  >
                    ✕
                  </Button>
                </div>
              ))}
            </CardBody>
          </Card>

          <Card className="mb-5">
            <CardBody>
              <Checkbox
                label="Publish to the public Showcase"
                description="Publishing marks the problem completed and awards +75 reputation to every team member. You can unpublish later."
                checked={form.is_published}
                onChange={(event) => setForm({ ...form, is_published: event.target.checked })}
              />
            </CardBody>
          </Card>

          <div className="flex flex-wrap justify-end gap-3">
            {showcase?.is_published && (
              <Link href={`/dashboard/showcase/${showcase.id}`}>
                <Button variant="outline" type="button">
                  View public page
                </Button>
              </Link>
            )}
            <Button type="submit" loading={save.isPending}>
              {showcase ? "Save changes" : form.is_published ? "Publish" : "Save draft"}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
