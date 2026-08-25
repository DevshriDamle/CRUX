import { HTMLAttributes } from "react";

import { cn } from "@/lib/utils";
import type { ProblemStatus, TaskPriority } from "@/types";

export type BadgeVariant =
  | "primary" | "success" | "warning" | "danger" | "purple" | "neutral" | "accent";

interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
  size?: "xs" | "sm";
}

const VARIANTS: Record<BadgeVariant, string> = {
  primary: "bg-primary-light text-primary",
  success: "bg-success-light text-success",
  warning: "bg-warning-light text-warning",
  danger: "bg-danger-light text-danger",
  purple: "bg-purple-light text-purple",
  accent: "bg-accent-light text-accent",
  neutral: "bg-background text-secondary/60 border border-secondary/10",
};

export function Badge({ className, variant = "neutral", size = "sm", ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-md font-semibold whitespace-nowrap",
        size === "xs" ? "text-[10px] px-1.5 py-0.5" : "text-xs px-2.5 py-1",
        VARIANTS[variant],
        className
      )}
      {...props}
    />
  );
}

/** Consistent colour for a problem's lifecycle stage, used across every surface. */
export const PROBLEM_STATUS_VARIANT: Record<ProblemStatus, BadgeVariant> = {
  open: "success",
  forming: "warning",
  in_progress: "primary",
  completed: "purple",
  archived: "neutral",
};

export const PRIORITY_VARIANT: Record<TaskPriority, BadgeVariant> = {
  low: "neutral",
  medium: "warning",
  high: "danger",
  critical: "danger",
};
