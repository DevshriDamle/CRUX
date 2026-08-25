"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { FormError } from "@/components/auth/AuthShell";
import { Avatar } from "@/components/ui/Avatar";
import { Button } from "@/components/ui/Button";
import { Field, Input, Select, Textarea } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { errorMessage, teamsApi, usersApi } from "@/lib/api";
import { toast } from "@/lib/store";
import { cn } from "@/lib/utils";
import type { TeamMemberRole } from "@/types";

interface InviteMemberModalProps {
  open: boolean;
  onClose: () => void;
  teamSlug: string;
  teamName: string;
}

export function InviteMemberModal({
  open, onClose, teamSlug, teamName,
}: InviteMemberModalProps) {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [username, setUsername] = useState("");
  const [role, setRole] = useState<TeamMemberRole>("member");
  const [message, setMessage] = useState("");
  const [error, setError] = useState<string | null>(null);

  // Only search once there is enough to narrow on.
  const { data: results, isFetching } = useQuery({
    queryKey: ["people-search", search],
    queryFn: () => usersApi.directory({ q: search, page_size: 6 }),
    enabled: open && search.trim().length >= 2,
  });

  const invite = useMutation({
    mutationFn: () =>
      teamsApi.invite(teamSlug, {
        username: username.trim(),
        role,
        message: message.trim() || undefined,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["team", teamSlug] });
      toast.success(`Invite sent to @${username}`);
      reset();
      onClose();
    },
    onError: (err) => setError(errorMessage(err, "Could not send the invite")),
  });

  function reset() {
    setSearch("");
    setUsername("");
    setRole("member");
    setMessage("");
    setError(null);
  }

  function submit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    if (!username.trim()) {
      setError("Pick someone to invite.");
      return;
    }
    invite.mutate();
  }

  return (
    <Modal
      open={open}
      onClose={() => {
        reset();
        onClose();
      }}
      title={`Invite someone to ${teamName}`}
      description="Search by name or username, or type a username directly."
      footer={
        <>
          <Button variant="outline" onClick={onClose} type="button">
            Cancel
          </Button>
          <Button onClick={submit} loading={invite.isPending} disabled={!username.trim()}>
            Send invite
          </Button>
        </>
      }
    >
      <form onSubmit={submit}>
        <FormError message={error} />

        <Field label="Find a collaborator" htmlFor="invite_search">
          <Input
            id="invite_search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search by name or username…"
            autoFocus
          />
        </Field>

        {search.trim().length >= 2 && (
          <div className="mb-4 max-h-52 overflow-y-auto rounded-lg border border-secondary/10">
            {isFetching && (
              <div className="px-3 py-4 text-center text-xs text-secondary/45">Searching…</div>
            )}
            {!isFetching && (results?.items.length ?? 0) === 0 && (
              <div className="px-3 py-4 text-center text-xs text-secondary/45">
                No one found for “{search}”
              </div>
            )}
            {results?.items.map((person) => (
              <button
                key={person.id}
                type="button"
                onClick={() => {
                  setUsername(person.username);
                  setSearch(person.full_name);
                }}
                className={cn(
                  "flex w-full items-center gap-2.5 border-b border-secondary/10 px-3 py-2.5 text-left transition-colors last:border-0 hover:bg-background",
                  username === person.username && "bg-primary-light"
                )}
              >
                <Avatar name={person.full_name} src={person.avatar_url} size="xs" />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium text-secondary">
                    {person.full_name}
                  </span>
                  <span className="block truncate text-xs text-secondary/45">
                    @{person.username}
                    {person.skills.length > 0 &&
                      ` · ${person.skills.slice(0, 2).map((s) => s.skill.name).join(", ")}`}
                  </span>
                </span>
                {username === person.username && (
                  <span className="text-xs font-bold text-primary">✓</span>
                )}
              </button>
            ))}
          </div>
        )}

        <Field label="Username" htmlFor="invite_username" required>
          <Input
            id="invite_username"
            value={username}
            onChange={(event) => setUsername(event.target.value.toLowerCase())}
            placeholder="aaravkumar"
            required
          />
        </Field>

        <Field label="Role" htmlFor="invite_role">
          <Select
            id="invite_role"
            value={role}
            onChange={(event) => setRole(event.target.value as TeamMemberRole)}
          >
            <option value="member">Member</option>
            <option value="mentor">Mentor</option>
            <option value="leader">Co-leader</option>
          </Select>
        </Field>

        <Field label="Message" htmlFor="invite_message" hint="Optional.">
          <Textarea
            id="invite_message"
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            rows={3}
            maxLength={500}
            placeholder="We could really use your IoT experience on the sensor side…"
          />
        </Field>
      </form>
    </Modal>
  );
}
