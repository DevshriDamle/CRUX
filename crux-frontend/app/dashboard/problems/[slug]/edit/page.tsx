"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { FormError } from "@/components/auth/AuthShell";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { Checkbox, ChipToggle, Field, Input, Select, Textarea } from "@/components/ui/Field";
import { ConfirmDialog } from "@/components/ui/Modal";
import { EmptyState, LoadingState } from "@/components/ui/States";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { useDomains, useSkills } from "@/hooks/useLookups";
import { useProblem, useUpdateProblem } from "@/hooks/useProblems";
import { errorMessage, problemsApi } from "@/lib/api";
import { toast } from "@/lib/store";
import { DURATION_LABELS, IMPACT_LABELS, STATUS_LABELS } from "@/lib/utils";
import type {
  ImpactCategory, ProblemDuration, ProblemStatus,
} from "@/types";

const MAX_SKILLS = 8;

export default function EditProblemPage() {
  const params = useParams<{ slug: string }>();
  const slug = params?.slug;
  const router = useRouter();

  const { user } = useCurrentUser();
  const { data: problem, isLoading } = useProblem(slug);
  const { data: domains } = useDomains();
  const { data: skills } = useSkills();
  const updateProblem = useUpdateProblem();

  const [form, setForm] = useState({
    title: "",
    description: "",
    domain_id: "",
    impact_category: "other" as ImpactCategory,
    duration: "" as ProblemDuration | "",
    expected_team_size: "",
    status: "open" as ProblemStatus,
    is_remote: true,
    location: "",
  });
  const [skillIds, setSkillIds] = useState<number[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [confirmUnpublish, setConfirmUnpublish] = useState(false);
  const [unpublishing, setUnpublishing] = useState(false);

  useEffect(() => {
    if (!problem) return;
    setForm({
      title: problem.title,
      description: problem.description ?? "",
      domain_id: problem.domain ? String(problem.domain.id) : "",
      impact_category: problem.impact_category,
      duration: problem.duration ?? "",
      expected_team_size: problem.expected_team_size
        ? String(problem.expected_team_size)
        : "",
      status: problem.status,
      is_remote: problem.is_remote ?? true,
      location: problem.location ?? "",
    });
    setSkillIds(problem.required_skills.map((entry) => entry.skill.id));
  }, [problem]);

  if (isLoading) return <LoadingState label="Loading problem…" />;

  if (!problem) {
    return (
      <EmptyState
        icon="🔍"
        title="Problem not found"
        action={{ label: "Back to problems", href: "/dashboard/problems" }}
      />
    );
  }

  const canEdit =
    problem.created_by?.id === user?.id ||
    user?.role === "admin" ||
    user?.role === "moderator";

  if (!canEdit) {
    return (
      <EmptyState
        icon="🔒"
        title="You cannot edit this problem"
        description="Only the person who posted it can make changes."
        action={{
          label: "Back to the problem",
          href: `/dashboard/problems/${problem.slug}`,
        }}
      />
    );
  }

  function toggleSkill(id: number) {
    setSkillIds((current) =>
      current.includes(id)
        ? current.filter((value) => value !== id)
        : current.length >= MAX_SKILLS
          ? current
          : [...current, id]
    );
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);

    if (form.title.trim().length < 10) {
      setError("The title must be at least 10 characters.");
      return;
    }
    if (form.description.trim().length < 50) {
      setError("The description must be at least 50 characters.");
      return;
    }

    try {
      const updated = await updateProblem.mutateAsync({
        id: problem!.id,
        body: {
          title: form.title.trim(),
          description: form.description.trim(),
          domain_id: form.domain_id ? Number(form.domain_id) : null,
          impact_category: form.impact_category,
          duration: form.duration || null,
          expected_team_size: form.expected_team_size
            ? Number(form.expected_team_size)
            : null,
          status: form.status,
          is_remote: form.is_remote,
          location: form.is_remote ? null : form.location.trim() || null,
          skill_ids: skillIds,
        },
      });
      router.push(`/dashboard/problems/${updated.slug}`);
    } catch (err) {
      setError(errorMessage(err, "Could not save your changes"));
    }
  }

  async function unpublish() {
    setUnpublishing(true);
    try {
      await problemsApi.remove(problem!.id);
      toast.success("Problem unpublished");
      router.push("/dashboard/problems");
    } catch (err) {
      toast.error(errorMessage(err, "Could not unpublish the problem"));
    } finally {
      setUnpublishing(false);
      setConfirmUnpublish(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl p-5 sm:p-7">
      <Link
        href={`/dashboard/problems/${problem.slug}`}
        className="mb-4 inline-block text-sm text-secondary/50 transition-colors hover:text-secondary"
      >
        ← Back to the problem
      </Link>

      <div className="mb-6">
        <h1 className="mb-1 font-display text-xl font-bold text-secondary">Edit problem</h1>
        <p className="text-sm text-secondary/55">
          Changes re-run the matching engine, so keep the skills accurate.
        </p>
      </div>

      <form onSubmit={handleSubmit} noValidate>
        <FormError message={error} />

        <Card className="mb-5">
          <CardHeader><CardTitle>The problem</CardTitle></CardHeader>
          <CardBody>
            <Field label="Title" htmlFor="title" required>
              <Input
                id="title"
                value={form.title}
                maxLength={200}
                onChange={(event) => setForm({ ...form, title: event.target.value })}
                required
              />
            </Field>

            <Field
              label="Description"
              htmlFor="description"
              required
              hint={`${form.description.length} / 5000 characters`}
            >
              <Textarea
                id="description"
                value={form.description}
                rows={10}
                maxLength={5000}
                onChange={(event) => setForm({ ...form, description: event.target.value })}
                required
              />
            </Field>
          </CardBody>
        </Card>

        <Card className="mb-5">
          <CardHeader><CardTitle>Classification</CardTitle></CardHeader>
          <CardBody>
            <div className="grid gap-x-5 sm:grid-cols-2">
              <Field label="Status" htmlFor="status">
                <Select
                  id="status"
                  value={form.status}
                  onChange={(event) =>
                    setForm({ ...form, status: event.target.value as ProblemStatus })
                  }
                >
                  {(Object.keys(STATUS_LABELS) as ProblemStatus[]).map((value) => (
                    <option key={value} value={value}>
                      {STATUS_LABELS[value]}
                    </option>
                  ))}
                </Select>
              </Field>

              <Field label="Domain" htmlFor="domain">
                <Select
                  id="domain"
                  value={form.domain_id}
                  onChange={(event) => setForm({ ...form, domain_id: event.target.value })}
                >
                  <option value="">No domain</option>
                  {(domains ?? []).map((domain) => (
                    <option key={domain.id} value={domain.id}>
                      {domain.icon} {domain.name}
                    </option>
                  ))}
                </Select>
              </Field>

              <Field label="Impact area" htmlFor="impact">
                <Select
                  id="impact"
                  value={form.impact_category}
                  onChange={(event) =>
                    setForm({
                      ...form,
                      impact_category: event.target.value as ImpactCategory,
                    })
                  }
                >
                  {(Object.keys(IMPACT_LABELS) as ImpactCategory[]).map((value) => (
                    <option key={value} value={value}>
                      {IMPACT_LABELS[value]}
                    </option>
                  ))}
                </Select>
              </Field>

              <Field label="Expected duration" htmlFor="duration">
                <Select
                  id="duration"
                  value={form.duration}
                  onChange={(event) =>
                    setForm({
                      ...form,
                      duration: event.target.value as ProblemDuration | "",
                    })
                  }
                >
                  <option value="">Not sure yet</option>
                  {(Object.keys(DURATION_LABELS) as ProblemDuration[]).map((value) => (
                    <option key={value} value={value}>
                      {DURATION_LABELS[value]}
                    </option>
                  ))}
                </Select>
              </Field>

              <Field label="Ideal team size" htmlFor="team_size">
                <Input
                  id="team_size"
                  type="number"
                  min={1}
                  max={50}
                  value={form.expected_team_size}
                  onChange={(event) =>
                    setForm({ ...form, expected_team_size: event.target.value })
                  }
                />
              </Field>
            </div>

            <Checkbox
              label="This can be worked on remotely"
              checked={form.is_remote}
              onChange={(event) => setForm({ ...form, is_remote: event.target.checked })}
              className="mb-4"
            />

            {!form.is_remote && (
              <Field label="Location" htmlFor="location">
                <Input
                  id="location"
                  value={form.location}
                  maxLength={120}
                  onChange={(event) => setForm({ ...form, location: event.target.value })}
                />
              </Field>
            )}
          </CardBody>
        </Card>

        <Card className="mb-5">
          <CardHeader>
            <CardTitle>Skills needed</CardTitle>
            <span className="text-xs text-secondary/45">
              {skillIds.length} / {MAX_SKILLS}
            </span>
          </CardHeader>
          <CardBody>
            <div className="flex flex-wrap gap-1.5">
              {(skills ?? []).map((skill) => (
                <ChipToggle
                  key={skill.id}
                  active={skillIds.includes(skill.id)}
                  onClick={() => toggleSkill(skill.id)}
                >
                  {skill.name}
                </ChipToggle>
              ))}
            </div>
          </CardBody>
        </Card>

        <div className="flex flex-wrap items-center gap-3">
          <Button
            type="button"
            variant="ghost"
            className="!text-danger"
            onClick={() => setConfirmUnpublish(true)}
          >
            Unpublish
          </Button>
          <div className="flex-1" />
          <Link href={`/dashboard/problems/${problem.slug}`}>
            <Button variant="outline" type="button">Cancel</Button>
          </Link>
          <Button type="submit" loading={updateProblem.isPending}>
            Save changes
          </Button>
        </div>
      </form>

      <ConfirmDialog
        open={confirmUnpublish}
        onClose={() => setConfirmUnpublish(false)}
        onConfirm={unpublish}
        title="Unpublish this problem?"
        description="It disappears from the marketplace and from matching. Teams, discussions and history are kept."
        confirmLabel="Unpublish"
        destructive
        loading={unpublishing}
      />
    </div>
  );
}
