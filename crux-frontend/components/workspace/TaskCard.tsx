"use client";

import { Avatar } from "@/components/ui/Avatar";
import { cn, formatShortDate, isOverdue } from "@/lib/utils";
import type { Task, TaskPriority } from "@/types";

const PRIORITY_COLOR: Record<TaskPriority, string> = {
  low: "#9DAFC0",
  medium: "#BA7517",
  high: "#E85B48",
  critical: "#A32D2D",
};

interface TaskCardProps {
  task: Task;
  onClick: () => void;
  onDragStart: (event: React.DragEvent) => void;
  onDragEnd?: () => void;
  dragging?: boolean;
}

export function TaskCard({ task, onClick, onDragStart, onDragEnd, dragging }: TaskCardProps) {
  const overdue = task.status !== "done" && isOverdue(task.due_date);

  return (
    <div
      draggable
      onDragStart={onDragStart}
      onDragEnd={onDragEnd}
      onClick={onClick}
      onKeyDown={(event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          onClick();
        }
      }}
      role="button"
      tabIndex={0}
      className={cn(
        "relative cursor-pointer rounded-[10px] border border-secondary/10 bg-white p-3.5 transition-all",
        "hover:border-primary hover:shadow-sm",
        dragging && "opacity-40"
      )}
    >
      <span
        className="absolute bottom-2 left-0 top-2 w-[3px] rounded-r"
        style={{ backgroundColor: PRIORITY_COLOR[task.priority] }}
        aria-hidden
      />

      <div className="mb-2 pl-1.5 text-sm font-semibold leading-snug text-secondary">
        {task.title}
      </div>

      {task.progress_pct > 0 && task.status !== "done" && (
        <div className="mb-2 ml-1.5 h-1 overflow-hidden rounded-full bg-background">
          <div
            className="h-full rounded-full bg-primary"
            style={{ width: `${task.progress_pct}%` }}
          />
        </div>
      )}

      <div className="flex items-center gap-2 pl-1.5">
        <div className="flex -space-x-1.5">
          {task.assignees.slice(0, 3).map((assignee) => (
            <Avatar
              key={assignee.id}
              name={assignee.full_name}
              src={assignee.avatar_url}
              size="xs"
              className="ring-2 ring-white"
            />
          ))}
          {task.assignees.length > 3 && (
            <span className="flex h-6 w-6 items-center justify-center rounded-full bg-background text-[9px] font-bold text-secondary/50 ring-2 ring-white">
              +{task.assignees.length - 3}
            </span>
          )}
        </div>

        {task.due_date && (
          <span
            className={cn(
              "ml-auto text-xs",
              overdue ? "font-semibold text-danger" : "text-secondary/40"
            )}
          >
            📅 {formatShortDate(task.due_date)}
            {overdue && " ⚠"}
          </span>
        )}
      </div>
    </div>
  );
}
