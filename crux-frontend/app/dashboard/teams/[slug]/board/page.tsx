"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { TaskCard } from "@/components/workspace/TaskCard";
import { TaskDetailPanel } from "@/components/workspace/TaskDetailPanel";
import { Button } from "@/components/ui/Button";
import { Field, Input, Select } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { LoadingState } from "@/components/ui/States";
import { useBoard, useTaskMutations, useTeam } from "@/hooks/useTeam";
import { cn } from "@/lib/utils";
import type { Board, Task, TaskPriority, TaskStatus } from "@/types";

const COLUMNS: {
  key: keyof Board;
  label: string;
  dot: string;
  header: string;
  text: string;
}[] = [
  { key: "backlog", label: "Backlog", dot: "#888780", header: "#F1EFE8", text: "#5F5E5A" },
  { key: "in_progress", label: "In Progress", dot: "#0B6E88", header: "#E6F4F8", text: "#0B6E88" },
  { key: "in_review", label: "In Review", dot: "#534AB7", header: "#EEEDFE", text: "#534AB7" },
  { key: "done", label: "Done", dot: "#0F6E56", header: "#E1F5EE", text: "#0F6E56" },
];

export default function BoardPage() {
  const params = useParams<{ slug: string }>();
  const slug = params?.slug;

  const { data: team } = useTeam(slug);
  const { data: board, isLoading } = useBoard(slug);
  const { createTask, updateTask, deleteTask } = useTaskMutations(slug);

  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [dragTaskId, setDragTaskId] = useState<string | null>(null);
  const [dropTarget, setDropTarget] = useState<TaskStatus | null>(null);
  const [composer, setComposer] = useState<TaskStatus | null>(null);
  const [newTask, setNewTask] = useState({ title: "", priority: "medium" as TaskPriority });

  // Keep the open panel in sync with fresh board data.
  const selectedTask =
    (board ? (Object.values(board).flat() as Task[]) : []).find(
      (task) => task.id === selectedTaskId
    ) ?? null;

  useEffect(() => {
    if (selectedTaskId && board && !selectedTask) setSelectedTaskId(null);
  }, [board, selectedTask, selectedTaskId]);

  function handleDrop(status: TaskStatus) {
    setDropTarget(null);
    if (!dragTaskId) return;
    const task = (Object.values(board ?? {}).flat() as Task[]).find((t) => t.id === dragTaskId);
    if (task && task.status !== status) {
      updateTask.mutate({ taskId: dragTaskId, data: { status } });
    }
    setDragTaskId(null);
  }

  function submitTask(event: React.FormEvent) {
    event.preventDefault();
    if (!newTask.title.trim() || !composer) return;
    createTask.mutate(
      { title: newTask.title.trim(), status: composer, priority: newTask.priority },
      {
        onSuccess: () => {
          setNewTask({ title: "", priority: "medium" });
          setComposer(null);
        },
      }
    );
  }

  if (isLoading || !board) return <LoadingState label="Loading board…" />;

  return (
    <div className="flex h-full overflow-hidden">
      <div className="flex flex-1 items-start gap-3.5 overflow-x-auto p-5 scrollbar-thin">
        {COLUMNS.map((column) => {
          const tasks = board[column.key];
          const isTarget = dropTarget === column.key;
          return (
            <div
              key={column.key}
              className="w-[280px] flex-shrink-0"
              onDragOver={(event) => {
                event.preventDefault();
                setDropTarget(column.key as TaskStatus);
              }}
              onDragLeave={() => setDropTarget(null)}
              onDrop={() => handleDrop(column.key as TaskStatus)}
            >
              <div
                className="flex items-center gap-2 rounded-t-[10px] px-3.5 py-2.5"
                style={{ backgroundColor: column.header }}
              >
                <span
                  className="h-2 w-2 rounded-full"
                  style={{ backgroundColor: column.dot }}
                  aria-hidden
                />
                <span
                  className="text-xs font-bold uppercase tracking-wide"
                  style={{ color: column.text }}
                >
                  {column.label}
                </span>
                <span
                  className="ml-auto rounded-full px-1.5 py-0.5 text-[11px] font-bold text-white"
                  style={{ backgroundColor: column.dot }}
                >
                  {tasks.length}
                </span>
              </div>

              <div
                className={cn(
                  "flex min-h-[220px] flex-col gap-2 rounded-b-[10px] border-2 border-transparent bg-background p-2 transition-colors",
                  isTarget && "border-primary/40 bg-primary-light/40"
                )}
              >
                {tasks.map((task) => (
                  <TaskCard
                    key={task.id}
                    task={task}
                    dragging={dragTaskId === task.id}
                    onClick={() => setSelectedTaskId(task.id)}
                    onDragStart={() => setDragTaskId(task.id)}
                    onDragEnd={() => {
                      setDragTaskId(null);
                      setDropTarget(null);
                    }}
                  />
                ))}

                <button
                  onClick={() => setComposer(column.key as TaskStatus)}
                  className="rounded-lg border-2 border-dashed border-secondary/15 px-2.5 py-2 text-left text-xs font-semibold text-secondary/50 transition-colors hover:border-primary hover:bg-primary-light hover:text-primary"
                >
                  + Add task
                </button>
              </div>
            </div>
          );
        })}
      </div>

      {selectedTask && (
        <TaskDetailPanel
          task={selectedTask}
          members={team?.members ?? []}
          onClose={() => setSelectedTaskId(null)}
          onUpdate={(taskId, data) => updateTask.mutate({ taskId, data })}
          onDelete={(taskId) => deleteTask.mutate(taskId)}
        />
      )}

      <Modal
        open={Boolean(composer)}
        onClose={() => setComposer(null)}
        title="Add a task"
        description={composer ? `It will land in ${composer.replace("_", " ")}.` : undefined}
        size="sm"
        footer={
          <>
            <Button variant="outline" onClick={() => setComposer(null)}>
              Cancel
            </Button>
            <Button onClick={submitTask} loading={createTask.isPending}>
              Add task
            </Button>
          </>
        }
      >
        <form onSubmit={submitTask}>
          <Field label="Title" htmlFor="task_title" required>
            <Input
              id="task_title"
              value={newTask.title}
              onChange={(event) => setNewTask({ ...newTask, title: event.target.value })}
              placeholder="Quantise the model to int8"
              autoFocus
              required
            />
          </Field>
          <Field label="Priority" htmlFor="task_priority">
            <Select
              id="task_priority"
              value={newTask.priority}
              onChange={(event) =>
                setNewTask({ ...newTask, priority: event.target.value as TaskPriority })
              }
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="critical">Critical</option>
            </Select>
          </Field>
        </form>
      </Modal>
    </div>
  );
}
