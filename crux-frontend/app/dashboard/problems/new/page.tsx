"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { Checkbox, ChipToggle, Field, Input, Select, Textarea } from "@/components/ui/Field";
import { FormError } from "@/components/auth/AuthShell";
import { useDomains, useSkills } from "@/hooks/useLookups";
import { useCreateProblem } from "@/hooks/useProblems";
import { errorMessage } from "@/lib/api";
import { toast } from "@/lib/store";
import { DURATION_LABELS, IMPACT_LABELS } from "@/lib/utils";
import type { ImpactCategory, ProblemDuration } from "@/types";

const MIN_TITLE = 10;
const MIN_DESCRIPTION = 50;
const MAX_SKILLS = 8;

export default function NewProblemPage() {
  const router = useRouter();
  const { data: domains } = useDomains();
  const { data: skills } = useSkills();
  const createProblem = useCreateProblem();

  const [form, setForm] = useState({
    title: "",
    description: "",
    domain_id: "",
    impact_category: "other" as ImpactCategory,
    duration: "" as ProblemDuration | "",
    expected_team_size: "5",
    is_remote: true,
    location: "",
  });
  const [skillIds, setSkillIds] = useState<number[]>([]);
  const [error, setError] = useState<string | null>(null);

  const titleShort = form.title.length > 0 && form.title.trim().length < MIN_TITLE;
  const descriptionShort =
    form.description.length > 0 && form.description.trim().length < MIN_DESCRIPTION;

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

    if (form.title.trim().length < MIN_TITLE) {
      setError(`Give the problem a title of at least ${MIN_TITLE} characters.`);
      return;
    }
    if (form.description.trim().length < MIN_DESCRIPTION) {
      setError(
        `Describe the problem in at least ${MIN_DESCRIPTION} characters so collaborators understand it.`
      );
      return;
    }

    try {
      const problem = await createProblem.mutateAsync({
        title: form.title.trim(),
        description: form.description.trim(),
        domain_id: form.domain_id ? Number(form.domain_id) : null,
        impact_category: form.impact_category,
        duration: form.duration || null,
        expected_team_size: form.expected_team_size
          ? Number(form.expected_team_size)
          : null,
        is_remote: form.is_remote,
        location: form.is_remote ? null : form.location.trim() || null,
        skill_ids: skillIds,
      });
      toast.success("Problem posted");
      router.push(`/dashboard/problems/${problem.slug}`);
    } catch (err) {
      setError(errorMessage(err, "Could not post the problem"));
    }
  }

  return (
    <div className="mx-auto max-w-3xl p-5 sm:p-7">
      <Link
        href="/dashboard/problems"
        className="mb-4 inline-block text-sm text-secondary/50 transition-colors hover:text-secondary"
      >
        ← Back to problems
      </Link>

      <div className="mb-6">
        <h1 className="mb-1 font-display text-xl font-bold text-secondary">Post a problem</h1>
        <p className="text-sm text-secondary/55">
          Describe a real problem worth solving. The people who can help will be matched to it.
        </p>
      </div>

      <form onSubmit={handleSubmit} noValidate>
        <FormError message={error} />

        <Card className="mb-5">
          <CardHeader>
            <CardTitle>The problem</CardTitle>
          </CardHeader>
          <CardBody>
            <Field
              label="Title"
              htmlFor="title"
              required
              hint="Be specific. “AI-powered crop disease detection for smallholder farms” beats “AI for agriculture”."
              error={titleShort ? `At least ${MIN_TITLE} characters` : undefined}
            >
              <Input
                id="title"
                value={form.title}
                invalid={titleShort}
                maxLength={200}
                onChange={(event) => setForm({ ...form, title: event.target.value })}
                placeholder="What problem needs solving?"
                required
              />
            </Field>

            <Field
              label="Description"
              htmlFor="description"
              required
              hint={`${form.description.length} / 5000 characters. Cover who is affected, why it is hard, and what a good outcome looks like.`}
              error={descriptionShort ? `At least ${MIN_DESCRIPTION} characters` : undefined}
            >
              <Textarea
                id="description"
                value={form.description}
                invalid={descriptionShort}
                maxLength={5000}
                rows={10}
                onChange={(event) => setForm({ ...form, description: event.target.value })}
                placeholder={
                  "Who is affected, and how badly?\n\nWhat makes this hard or unsolved today?\n\nWhat would a good outcome look like?"
                }
                required
              />
            </Field>
          </CardBody>
        </Card>

        <Card className="mb-5">
          <CardHeader>
            <CardTitle>Classification</CardTitle>
          </CardHeader>
          <CardBody>
            <div className="grid gap-x-5 sm:grid-cols-2">
              <Field label="Domain" htmlFor="domain">
                <Select
                  id="domain"
                  value={form.domain_id}
                  onChange={(event) => setForm({ ...form, domain_id: event.target.value })}
                >
                  <option value="">Choose a domain…</option>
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
                    setForm({ ...form, impact_category: event.target.value as ImpactCategory })
                  }
                >
                  {(Object.keys(IMPACT_LABELS) as ImpactCategory[]).map((impact) => (
                    <option key={impact} value={impact}>
                      {IMPACT_LABELS[impact]}
                    </option>
                  ))}
                </Select>
              </Field>

              <Field label="Expected duration" htmlFor="duration">
                <Select
                  id="duration"
                  value={form.duration}
                  onChange={(event) =>
                    setForm({ ...form, duration: event.target.value as ProblemDuration | "" })
                  }
                >
                  <option value="">Not sure yet</option>
                  {(Object.keys(DURATION_LABELS) as ProblemDuration[]).map((duration) => (
                    <option key={duration} value={duration}>
                      {DURATION_LABELS[duration]}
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
              description="Turn this off if collaborators need to be in a specific place."
              checked={form.is_remote}
              onChange={(event) => setForm({ ...form, is_remote: event.target.checked })}
              className="mb-4"
            />

            {!form.is_remote && (
              <Field label="Location" htmlFor="location">
                <Input
                  id="location"
                  value={form.location}
                  onChange={(event) => setForm({ ...form, location: event.target.value })}
                  placeholder="Nairobi, Kenya"
                  maxLength={120}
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
            <p className="mb-3.5 text-sm text-secondary/55">
              These drive matching, so pick the skills a collaborator genuinely needs.
            </p>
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

        <div className="flex justify-end gap-3">
          <Link href="/dashboard/problems">
            <Button variant="outline" type="button">
              Cancel
            </Button>
          </Link>
          <Button type="submit" loading={createProblem.isPending}>
            Post problem
          </Button>
        </div>
      </form>
    </div>
  );
}
