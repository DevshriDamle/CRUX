"use client";

import { useEffect, useState } from "react";

import { Avatar } from "@/components/ui/Avatar";
import { Button } from "@/components/ui/Button";
import { Select, Textarea } from "@/components/ui/Field";
import { ConfirmDialog } from "@/components/ui/Modal";
import { cn, timeAgo } from "@/lib/utils";
import type { Task, TaskPriority, TaskStatus, TeamMember } from "@/types";

const STATUS_OPTIONS: TaskStatus[] = ["backlog", "in_progress", "in_review", "done"];
const PRIORITY_OPTIONS: TaskPriority[] = ["low", "medium", "high", "critical"];

interface TaskDetailPanelProps {
  task: Task | null;
  members: TeamMember[];
  onClose: () => void;
  onUpdate: (taskId: string, data: Record<string, unknown>) => void;
  onDelete: (taskId: string) => void;
}

export function TaskDetailPanel({
  task, members, onClose, onUpdate, onDelete,
}: TaskDetailPanelProps) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);

  // Reset the local draft whenever a different task is opened.
  useEffect(() => {
    setTitle(task?.title ?? "");
    setDescription(task?.description ?? "");
  }, [task?.id, task?.title, task?.description]);

  if (!task) return null;

  const assigneeIds = new Set(task.assignees.map((assignee) => assignee.id));

  function toggleAssignee(userId: string) {
    if (!task) return;
    const next = assigneeIds.has(userId)
      ? task.assignees.filter((a) => a.id !== userId).map((a) => a.id)
      : [...task.assignees.map((a) => a.id), userId];
    onUpdate(task.id, { assignee_ids: next });
  }

  return (
    <aside className="flex h-full w-full flex-shrink-0 flex-col border-l border-secondary/10 bg-white sm:w-[340px]">
      <div className="flex flex-shrink-0 items-center gap-2.5 border-b border-secondary/10 px-4 py-3.5">
        <input
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          onBlur={() => {
            if (title.trim() && title !== task.title) onUpdate(task.id, { title: title.trim() });
          }}
          aria-label="Task title"
          className="flex-1 bg-transparent font-display text-[15px] font-bold text-secondary outline-none"
        />
        <button
          onClick={onClose}
          aria-label="Close task details"
          className="flex h-7 w-7 items-center justify-center rounded-md border border-secondary/15 text-xs text-secondary/50 transition-colors hover:bg-background"
        >
          ✕
        </button>
      </div>

      <div className="flex-1 overflow-y-auto px-4 py-4">
        <PanelField label="Status">
          <Select
            value={task.status}
            onChange={(event) => onUpdate(task.id, { status: event.target.value })}
            className="py-1.5 text-sm"
          >
            {STATUS_OPTIONS.map((status) => (
              <option key={status} value={status}>
                {status.replace("_", " ")}
              </option>
            ))}
          </Select>
        </PanelField>

        <PanelField label="Priority">
          <Select
            value={task.priority}
            onChange={(event) => onUpdate(task.id, { priority: event.target.value })}
            className="py-1.5 text-sm"
          >
            {PRIORITY_OPTIONS.map((priority) => (
              <option key={priority} value={priority}>
                {priority}
              </option>
            ))}
          </Select>
        </PanelField>

        <PanelField label="Assignees">
          <div className="flex flex-col gap-1">
            {members.map((member) => {
              const active = assigneeIds.has(member.user.id);
              return (
                <button
                  key={member.user.id}
                  onClick={() => toggleAssignee(member.user.id)}
                  className={cn(
                    "flex items-center gap-2 rounded-lg border px-2 py-1.5 text-left transition-colors",
                    active
                      ? "border-primary bg-primary-light"
                      : "border-transparent hover:bg-background"
                  )}
                >
                  <Avatar
                    name={member.user.full_name}
                    src={member.user.avatar_url}
                    size="xs"
                  />
                  <span className="min-w-0 flex-1 truncate text-xs font-medium text-secondary">
                    {member.user.full_name}
                  </span>
                  {active && <span className="text-xs font-bold text-primary">✓</span>}
                </button>
              );
            })}
            {members.length === 0 && (
              <span className="text-xs text-secondary/40">No team members to assign.</span>
            )}
          </div>
        </PanelField>

        <PanelField label="Due date">
          <input
            type="date"
            defaultValue={task.due_date ? task.due_date.slice(0, 10) : ""}
            onChange={(event) =>
              onUpdate(task.id, {
                due_date: event.target.value
                  ? new Date(event.target.value).toISOString()
                  : null,
              })
            }
            className="w-full rounded-lg border border-secondary/15 bg-white px-2.5 py-1.5 text-sm outline-none focus:border-primary"
          />
        </PanelField>

        <PanelField label="Description">
          <Textarea
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            onBlur={() => {
              if (description !== (task.description ?? "")) {
                onUpdate(task.id, { description });
              }
            }}
            rows={5}
            maxLength={5000}
            placeholder="What needs doing, and what does done look like?"
            className="text-sm"
          />
        </PanelField>

        <PanelField label={`Progress — ${task.progress_pct}%`}>
          <input
            type="range"
            min={0}
            max={100}
            step={5}
            value={task.progress_pct}
            onChange={(event) =>
              onUpdate(task.id, { progress_pct: Number(event.target.value) })
            }
            aria-label="Task progress"
            className="w-full accent-primary"
          />
        </PanelField>

        <div className="mt-2 border-t border-secondary/10 pt-3 text-xs text-secondary/40">
          {task.creator && <div>Created by {task.creator.full_name}</div>}
          <div>Added {timeAgo(task.created_at)}</div>
        </div>

        <Button
          variant="outline"
          size="sm"
          fullWidth
          className="!border-danger/30 !text-danger mt-4"
          onClick={() => setConfirmDelete(true)}
        >
          Delete task
        </Button>
      </div>

      <ConfirmDialog
        open={confirmDelete}
        onClose={() => setConfirmDelete(false)}
        onConfirm={() => {
          onDelete(task.id);
          setConfirmDelete(false);
          onClose();
        }}
        title="Delete this task?"
        description="This cannot be undone."
        confirmLabel="Delete"
        destructive
      />
    </aside>
  );
}

function PanelField({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="mb-4">
      <div className="mb-1.5 text-[11px] font-bold uppercase tracking-wide text-secondary/40">
        {label}
      </div>
      {children}
    </div>
  );
}
