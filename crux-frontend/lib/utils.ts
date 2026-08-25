import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

import type {
  Availability, ImpactCategory, LookingForType, ProblemDuration, ProblemStatus,
  TaskPriority, TaskStatus,
} from "@/types";

/** Merge Tailwind classes safely, resolving conflicts. */
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

// ── DATES ─────────────────────────────────────────────────────
export function timeAgo(dateStr: string | null | undefined): string {
  if (!dateStr) return "";
  const date = new Date(dateStr);
  if (Number.isNaN(date.getTime())) return "";

  const seconds = Math.floor((Date.now() - date.getTime()) / 1000);
  if (seconds < 0) return "just now";

  const intervals: [number, string][] = [
    [31536000, "y"], [2592000, "mo"], [604800, "w"],
    [86400, "d"], [3600, "h"], [60, "m"],
  ];
  for (const [secs, label] of intervals) {
    const count = Math.floor(seconds / secs);
    if (count >= 1) return `${count}${label} ago`;
  }
  return "just now";
}

export function formatDate(dateStr: string | null | undefined): string {
  if (!dateStr) return "—";
  const date = new Date(dateStr);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString(undefined, {
    year: "numeric", month: "short", day: "numeric",
  });
}

export function formatShortDate(dateStr: string | null | undefined): string {
  if (!dateStr) return "";
  const date = new Date(dateStr);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export function formatTime(dateStr: string): string {
  const date = new Date(dateStr);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
}

export function isOverdue(dueDate: string | null | undefined): boolean {
  if (!dueDate) return false;
  return new Date(dueDate).getTime() < Date.now();
}

// ── NAMES & AVATARS ───────────────────────────────────────────
export function getInitials(name: string | null | undefined): string {
  if (!name) return "?";
  return name
    .split(" ")
    .filter(Boolean)
    .map((part) => part[0])
    .join("")
    .toUpperCase()
    .slice(0, 2) || "?";
}

const AVATAR_COLORS = [
  "#0B6E88", "#534AB7", "#0F6E56", "#BA7517", "#A32D2D", "#7F77DD", "#1B7F9E",
];

export function colorFromString(str: string | null | undefined): string {
  if (!str) return AVATAR_COLORS[0];
  let hash = 0;
  for (let i = 0; i < str.length; i++) {
    hash = str.charCodeAt(i) + ((hash << 5) - hash);
  }
  return AVATAR_COLORS[Math.abs(hash) % AVATAR_COLORS.length];
}

// ── NUMBERS ───────────────────────────────────────────────────
export function formatCount(n: number | null | undefined): string {
  const value = n ?? 0;
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`;
  if (value >= 1000) return `${(value / 1000).toFixed(value >= 10_000 ? 0 : 1)}k`;
  return String(value);
}

export function formatBytes(bytes: number): string {
  if (bytes >= 1024 * 1024 * 1024) return `${(bytes / 1024 ** 3).toFixed(1)} GB`;
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 ** 2).toFixed(1)} MB`;
  if (bytes >= 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${bytes} B`;
}

// ── LABELS ────────────────────────────────────────────────────
export function titleCase(value: string | null | undefined): string {
  if (!value) return "";
  return value
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

export const REPUTATION_LABELS: Record<string, string> = {
  explorer: "Explorer",
  collaborator: "Collaborator",
  builder: "Builder",
  innovator: "Innovator",
  impact_leader: "Impact Leader",
};

export const REPUTATION_ICONS: Record<string, string> = {
  explorer: "🧭",
  collaborator: "🤝",
  builder: "⚡",
  innovator: "💡",
  impact_leader: "🌍",
};

export function formatRepLevel(level: string | null | undefined): string {
  if (!level) return "";
  return REPUTATION_LABELS[level] ?? titleCase(level);
}

export const STATUS_LABELS: Record<ProblemStatus, string> = {
  open: "Open",
  forming: "Forming",
  in_progress: "In progress",
  completed: "Completed",
  archived: "Archived",
};

export const DURATION_LABELS: Record<ProblemDuration, string> = {
  less_1_month: "Under 1 month",
  "1_3_months": "1–3 months",
  "3_6_months": "3–6 months",
  "6_12_months": "6–12 months",
  over_1_year: "Over a year",
};

export const IMPACT_LABELS: Record<ImpactCategory, string> = {
  social: "Social",
  environmental: "Environmental",
  economic: "Economic",
  health: "Health",
  education: "Education",
  technology: "Technology",
  other: "Other",
};

export const IMPACT_ICONS: Record<ImpactCategory, string> = {
  social: "💙",
  environmental: "🌍",
  economic: "💰",
  health: "🏥",
  education: "🎓",
  technology: "🤖",
  other: "🔍",
};

export const AVAILABILITY_LABELS: Record<Availability, string> = {
  full_time: "Full time",
  part_time: "Part time",
  weekends: "Weekends",
  unavailable: "Not available",
};

export const LOOKING_FOR_LABELS: Record<LookingForType, string> = {
  hackathon_team: "Hackathon team",
  startup_cofounder: "Startup co-founder",
  research_collaborator: "Research collaborator",
  mentor: "A mentor",
  mentee: "Someone to mentor",
  social_impact: "Social impact project",
};

export const LOOKING_FOR_ICONS: Record<LookingForType, string> = {
  hackathon_team: "🏆",
  startup_cofounder: "🚀",
  research_collaborator: "🔬",
  mentor: "🎓",
  mentee: "🌱",
  social_impact: "💙",
};

export const TASK_STATUS_LABELS: Record<TaskStatus, string> = {
  backlog: "Backlog",
  in_progress: "In progress",
  in_review: "In review",
  done: "Done",
};

export const PRIORITY_LABELS: Record<TaskPriority, string> = {
  low: "Low",
  medium: "Medium",
  high: "High",
  critical: "Critical",
};

export const DISCUSSION_CATEGORY_LABELS: Record<string, string> = {
  general: "General",
  idea: "Idea",
  feedback: "Feedback",
  resource: "Resource",
  question: "Question",
};

export const DISCUSSION_CATEGORY_ICONS: Record<string, string> = {
  general: "💬",
  idea: "💡",
  feedback: "🔍",
  resource: "📚",
  question: "❓",
};

// ── MISC ──────────────────────────────────────────────────────
/** Truncate on a word boundary. */
export function truncate(text: string | null | undefined, max: number): string {
  if (!text) return "";
  if (text.length <= max) return text;
  const cut = text.slice(0, max);
  const lastSpace = cut.lastIndexOf(" ");
  return `${(lastSpace > max * 0.6 ? cut.slice(0, lastSpace) : cut).trimEnd()}…`;
}

/** Resolve a possibly-relative API URL (local uploads) to an absolute one. */
export function resolveMediaUrl(url: string | null | undefined): string | null {
  if (!url) return null;
  if (url.startsWith("http://") || url.startsWith("https://")) return url;
  const base = process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "";
  return `${base}${url.startsWith("/") ? "" : "/"}${url}`;
}

export function pluralise(count: number, singular: string, plural?: string): string {
  return `${count} ${count === 1 ? singular : plural ?? `${singular}s`}`;
}
