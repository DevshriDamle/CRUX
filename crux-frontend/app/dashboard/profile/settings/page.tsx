"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { ChipToggle, Field, Input, Select, Textarea } from "@/components/ui/Field";
import { LoadingState } from "@/components/ui/States";
import { ME_QUERY_KEY, useCurrentUser, useUpdateProfile } from "@/hooks/useCurrentUser";
import { useInterests, useSkillsByCategory } from "@/hooks/useLookups";
import { errorMessage, usersApi } from "@/lib/api";
import { toast } from "@/lib/store";
import {
  AVAILABILITY_LABELS, LOOKING_FOR_ICONS, LOOKING_FOR_LABELS, titleCase,
} from "@/lib/utils";
import type { Availability, LookingForType, SkillLevel } from "@/types";

const SKILL_LEVELS: SkillLevel[] = ["beginner", "intermediate", "advanced", "expert"];
const LOOKING_FOR_OPTIONS = Object.keys(LOOKING_FOR_LABELS) as LookingForType[];
const MAX_SKILLS = 20;

export default function ProfileSettingsPage() {
  const { user, isLoading } = useCurrentUser();
  const queryClient = useQueryClient();
  const updateProfile = useUpdateProfile();
  const avatarInput = useRef<HTMLInputElement>(null);

  const { grouped: skillsByCategory, isLoading: skillsLoading } = useSkillsByCategory();
  const { data: interests } = useInterests();

  const [form, setForm] = useState({
    full_name: "", username: "", bio: "", mission_statement: "", location: "",
    availability: "part_time" as Availability,
    github_url: "", linkedin_url: "", portfolio_url: "",
  });
  const [selectedSkills, setSelectedSkills] = useState<Map<number, SkillLevel>>(new Map());
  const [selectedInterests, setSelectedInterests] = useState<Set<number>>(new Set());
  const [selectedLookingFor, setSelectedLookingFor] = useState<Set<LookingForType>>(new Set());

  // Hydrate local state once the profile arrives.
  useEffect(() => {
    if (!user) return;
    setForm({
      full_name: user.full_name,
      username: user.username,
      bio: user.bio ?? "",
      mission_statement: user.mission_statement ?? "",
      location: user.location ?? "",
      availability: user.availability,
      github_url: user.github_url ?? "",
      linkedin_url: user.linkedin_url ?? "",
      portfolio_url: user.portfolio_url ?? "",
    });
    setSelectedSkills(new Map(user.skills.map((entry) => [entry.skill.id, entry.level])));
    setSelectedInterests(new Set(user.interests.map((interest) => interest.id)));
    setSelectedLookingFor(new Set(user.looking_for));
  }, [user]);

  const saveSkills = useMutation({
    mutationFn: () =>
      usersApi.updateSkills(
        Array.from(selectedSkills.entries()).map(([skill_id, level]) => ({ skill_id, level }))
      ),
    onSuccess: (updated) => {
      queryClient.setQueryData(ME_QUERY_KEY, updated);
      queryClient.invalidateQueries({ queryKey: ["matches"] });
      toast.success("Skills updated");
    },
    onError: (error) => toast.error(errorMessage(error, "Could not save your skills")),
  });

  const saveInterests = useMutation({
    mutationFn: () => usersApi.updateInterests(Array.from(selectedInterests)),
    onSuccess: (updated) => {
      queryClient.setQueryData(ME_QUERY_KEY, updated);
      queryClient.invalidateQueries({ queryKey: ["matches"] });
      toast.success("Interests updated");
    },
    onError: (error) => toast.error(errorMessage(error, "Could not save your interests")),
  });

  const saveLookingFor = useMutation({
    mutationFn: () => usersApi.updateLookingFor(Array.from(selectedLookingFor)),
    onSuccess: (updated) => {
      queryClient.setQueryData(ME_QUERY_KEY, updated);
      toast.success("Preferences updated");
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  const uploadAvatar = useMutation({
    mutationFn: (file: File) => usersApi.uploadAvatar(file),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ME_QUERY_KEY });
      toast.success("Avatar updated");
    },
    onError: (error) => toast.error(errorMessage(error, "Could not upload the image")),
  });

  if (isLoading || !user) return <LoadingState label="Loading settings…" />;

  function toggleSkill(id: number) {
    setSelectedSkills((current) => {
      const next = new Map(current);
      if (next.has(id)) next.delete(id);
      else if (next.size < MAX_SKILLS) next.set(id, "intermediate");
      return next;
    });
  }

  function setSkillLevel(id: number, level: SkillLevel) {
    setSelectedSkills((current) => new Map(current).set(id, level));
  }

  return (
    <div className="flex flex-col gap-4">
      {/* AVATAR */}
      <Card>
        <CardHeader><CardTitle>Profile picture</CardTitle></CardHeader>
        <CardBody className="flex flex-wrap items-center gap-4">
          <Avatar name={user.full_name} src={user.avatar_url} size="xl" />
          <div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => avatarInput.current?.click()}
              loading={uploadAvatar.isPending}
            >
              Upload new picture
            </Button>
            <p className="mt-2 text-xs text-secondary/45">
              JPEG, PNG, WebP or GIF · up to 5MB
            </p>
            <input
              ref={avatarInput}
              type="file"
              accept="image/jpeg,image/png,image/webp,image/gif"
              className="hidden"
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (file) uploadAvatar.mutate(file);
                event.target.value = "";
              }}
            />
          </div>
        </CardBody>
      </Card>

      {/* BASICS */}
      <Card>
        <CardHeader><CardTitle>Basic information</CardTitle></CardHeader>
        <CardBody>
          <div className="grid gap-x-5 sm:grid-cols-2">
            <Field label="Full name" htmlFor="full_name">
              <Input
                id="full_name"
                value={form.full_name}
                onChange={(event) => setForm({ ...form, full_name: event.target.value })}
                maxLength={100}
              />
            </Field>
            <Field label="Username" htmlFor="username" hint="Your profile lives at /people/username">
              <Input
                id="username"
                value={form.username}
                onChange={(event) =>
                  setForm({ ...form, username: event.target.value.toLowerCase() })
                }
                maxLength={30}
              />
            </Field>
          </div>

          <Field
            label="Mission statement"
            htmlFor="mission"
            hint="One sentence on what you are trying to change. This carries the most weight in matching."
          >
            <Textarea
              id="mission"
              value={form.mission_statement}
              onChange={(event) =>
                setForm({ ...form, mission_statement: event.target.value })
              }
              rows={2}
              maxLength={400}
              placeholder="Using AI and IoT to improve agricultural sustainability."
            />
          </Field>

          <Field label="Bio" htmlFor="bio" hint={`${form.bio.length} / 500`}>
            <Textarea
              id="bio"
              value={form.bio}
              onChange={(event) => setForm({ ...form, bio: event.target.value })}
              rows={4}
              maxLength={500}
              placeholder="What you work on, and what you are good at."
            />
          </Field>

          <div className="grid gap-x-5 sm:grid-cols-2">
            <Field label="Location" htmlFor="location">
              <Input
                id="location"
                value={form.location}
                onChange={(event) => setForm({ ...form, location: event.target.value })}
                placeholder="Mumbai, India"
                maxLength={100}
              />
            </Field>
            <Field label="Availability" htmlFor="availability">
              <Select
                id="availability"
                value={form.availability}
                onChange={(event) =>
                  setForm({ ...form, availability: event.target.value as Availability })
                }
              >
                {(Object.keys(AVAILABILITY_LABELS) as Availability[]).map((value) => (
                  <option key={value} value={value}>
                    {AVAILABILITY_LABELS[value]}
                  </option>
                ))}
              </Select>
            </Field>
          </div>

          <div className="grid gap-x-5 sm:grid-cols-3">
            <Field label="GitHub" htmlFor="github">
              <Input
                id="github"
                value={form.github_url}
                onChange={(event) => setForm({ ...form, github_url: event.target.value })}
                placeholder="github.com/you"
              />
            </Field>
            <Field label="LinkedIn" htmlFor="linkedin">
              <Input
                id="linkedin"
                value={form.linkedin_url}
                onChange={(event) => setForm({ ...form, linkedin_url: event.target.value })}
                placeholder="linkedin.com/in/you"
              />
            </Field>
            <Field label="Portfolio" htmlFor="portfolio">
              <Input
                id="portfolio"
                value={form.portfolio_url}
                onChange={(event) => setForm({ ...form, portfolio_url: event.target.value })}
                placeholder="yoursite.com"
              />
            </Field>
          </div>

          <div className="flex justify-end">
            <Button
              onClick={() => updateProfile.mutate(form)}
              loading={updateProfile.isPending}
            >
              Save changes
            </Button>
          </div>
        </CardBody>
      </Card>

      {/* SKILLS */}
      <Card>
        <CardHeader>
          <CardTitle>Skills</CardTitle>
          <span className="text-xs text-secondary/45">
            {selectedSkills.size} / {MAX_SKILLS}
          </span>
        </CardHeader>
        <CardBody>
          <p className="mb-4 text-sm text-secondary/55">
            Pick what you can actually contribute, then set your level on each.
          </p>

          {skillsLoading && <LoadingState label="Loading skills…" className="py-8" />}

          {Object.entries(skillsByCategory).map(([category, skills]) => (
            <div key={category} className="mb-4">
              <div className="mb-2 text-[11px] font-bold uppercase tracking-wide text-secondary/35">
                {category}
              </div>
              <div className="flex flex-wrap gap-1.5">
                {skills.map((skill) => (
                  <ChipToggle
                    key={skill.id}
                    active={selectedSkills.has(skill.id)}
                    onClick={() => toggleSkill(skill.id)}
                  >
                    {skill.name}
                  </ChipToggle>
                ))}
              </div>
            </div>
          ))}

          {selectedSkills.size > 0 && (
            <div className="mt-5 border-t border-secondary/10 pt-4">
              <div className="mb-2.5 text-[11px] font-bold uppercase tracking-wide text-secondary/35">
                Your level
              </div>
              <div className="flex flex-col gap-2">
                {Array.from(selectedSkills.entries()).map(([skillId, level]) => {
                  const skill = Object.values(skillsByCategory)
                    .flat()
                    .find((entry) => entry.id === skillId);
                  if (!skill) return null;
                  return (
                    <div key={skillId} className="flex items-center gap-3">
                      <span className="min-w-0 flex-1 truncate text-sm text-secondary">
                        {skill.name}
                      </span>
                      <div className="flex gap-1">
                        {SKILL_LEVELS.map((value) => (
                          <button
                            key={value}
                            onClick={() => setSkillLevel(skillId, value)}
                            aria-pressed={level === value}
                            className={
                              level === value
                                ? "rounded-md bg-primary px-2 py-1 text-[11px] font-semibold text-white"
                                : "rounded-md bg-background px-2 py-1 text-[11px] font-medium text-secondary/50 hover:text-secondary"
                            }
                          >
                            {titleCase(value)}
                          </button>
                        ))}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          <div className="mt-4 flex justify-end">
            <Button onClick={() => saveSkills.mutate()} loading={saveSkills.isPending}>
              Save skills
            </Button>
          </div>
        </CardBody>
      </Card>

      {/* INTERESTS */}
      <Card>
        <CardHeader>
          <CardTitle>Interests</CardTitle>
          <span className="text-xs text-secondary/45">{selectedInterests.size} selected</span>
        </CardHeader>
        <CardBody>
          <p className="mb-4 text-sm text-secondary/55">
            Interests decide which problems the engine surfaces for you.
          </p>
          <div className="flex flex-wrap gap-1.5">
            {(interests ?? []).map((interest) => (
              <ChipToggle
                key={interest.id}
                active={selectedInterests.has(interest.id)}
                onClick={() =>
                  setSelectedInterests((current) => {
                    const next = new Set(current);
                    if (next.has(interest.id)) next.delete(interest.id);
                    else next.add(interest.id);
                    return next;
                  })
                }
              >
                {interest.icon} {interest.name}
              </ChipToggle>
            ))}
          </div>
          <div className="mt-4 flex justify-end">
            <Button onClick={() => saveInterests.mutate()} loading={saveInterests.isPending}>
              Save interests
            </Button>
          </div>
        </CardBody>
      </Card>

      {/* LOOKING FOR */}
      <Card>
        <CardHeader><CardTitle>What are you looking for?</CardTitle></CardHeader>
        <CardBody>
          <div className="flex flex-wrap gap-1.5">
            {LOOKING_FOR_OPTIONS.map((value) => (
              <ChipToggle
                key={value}
                active={selectedLookingFor.has(value)}
                onClick={() =>
                  setSelectedLookingFor((current) => {
                    const next = new Set(current);
                    if (next.has(value)) next.delete(value);
                    else next.add(value);
                    return next;
                  })
                }
              >
                {LOOKING_FOR_ICONS[value]} {LOOKING_FOR_LABELS[value]}
              </ChipToggle>
            ))}
          </div>
          <div className="mt-4 flex justify-end">
            <Button onClick={() => saveLookingFor.mutate()} loading={saveLookingFor.isPending}>
              Save preferences
            </Button>
          </div>
        </CardBody>
      </Card>

      <Card>
        <CardBody className="flex flex-wrap items-center gap-3">
          <Badge variant="neutral">Privacy, password and account settings</Badge>
          <span className="min-w-0 flex-1 text-sm text-secondary/55">
            Visibility, email verification and password live in Settings.
          </span>
          <Button variant="outline" size="sm" onClick={() => (window.location.href = "/dashboard/settings")}>
            Open settings
          </Button>
        </CardBody>
      </Card>
    </div>
  );
}
