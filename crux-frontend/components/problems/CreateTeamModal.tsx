"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { FormError } from "@/components/auth/AuthShell";
import { Button } from "@/components/ui/Button";
import { Field, Input, Textarea } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { errorMessage, teamsApi } from "@/lib/api";
import { toast } from "@/lib/store";

interface CreateTeamModalProps {
  open: boolean;
  onClose: () => void;
  problemId: string;
  problemTitle: string;
}

export function CreateTeamModal({
  open, onClose, problemId, problemTitle,
}: CreateTeamModalProps) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [mission, setMission] = useState("");
  const [maxSize, setMaxSize] = useState("6");
  const [error, setError] = useState<string | null>(null);

  const createTeam = useMutation({
    mutationFn: () =>
      teamsApi.create({
        problem_id: problemId,
        name: name.trim(),
        mission: mission.trim() || undefined,
        max_size: Number(maxSize) || 6,
      }),
    onSuccess: (team) => {
      queryClient.invalidateQueries({ queryKey: ["teams"] });
      queryClient.invalidateQueries({ queryKey: ["problem-teams", problemId] });
      toast.success(`${team.name} created — you are the team leader`);
      router.push(`/dashboard/teams/${team.slug}`);
    },
    onError: (err) => setError(errorMessage(err, "Could not create the team")),
  });

  function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    if (name.trim().length < 2) {
      setError("Give your team a name.");
      return;
    }
    createTeam.mutate();
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Form a team"
      description={`You will lead this team on “${problemTitle}”.`}
      footer={
        <>
          <Button variant="outline" onClick={onClose} type="button">
            Cancel
          </Button>
          <Button onClick={handleSubmit} loading={createTeam.isPending}>
            Create team
          </Button>
        </>
      }
    >
      <form onSubmit={handleSubmit}>
        <FormError message={error} />

        <Field label="Team name" htmlFor="team_name" required>
          <Input
            id="team_name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="CropGuard AI"
            maxLength={100}
            autoFocus
            required
          />
        </Field>

        <Field
          label="Mission"
          htmlFor="team_mission"
          hint="One line on the approach you are taking. This is what recruits will read first."
        >
          <Textarea
            id="team_mission"
            value={mission}
            onChange={(event) => setMission(event.target.value)}
            placeholder="Offline-first leaf disease detection that runs on the phones farmers already own."
            maxLength={400}
            rows={3}
          />
        </Field>

        <Field label="Maximum team size" htmlFor="team_size">
          <Input
            id="team_size"
            type="number"
            min={2}
            max={50}
            value={maxSize}
            onChange={(event) => setMaxSize(event.target.value)}
          />
        </Field>
      </form>
    </Modal>
  );
}
