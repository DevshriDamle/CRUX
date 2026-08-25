// CRUX — TypeScript definitions mirroring the FastAPI response schemas.

// ── ENUMS ─────────────────────────────────────────────────────
export type ReputationLevel =
  | "explorer" | "collaborator" | "builder" | "innovator" | "impact_leader";
export type Availability = "full_time" | "part_time" | "weekends" | "unavailable";
export type SkillLevel = "beginner" | "intermediate" | "advanced" | "expert";
export type ProfileVisibility = "public" | "connections" | "private";
export type LookingForType =
  | "hackathon_team" | "startup_cofounder" | "research_collaborator"
  | "mentor" | "mentee" | "social_impact";
export type ProblemStatus =
  | "open" | "forming" | "in_progress" | "completed" | "archived";
export type ImpactCategory =
  | "social" | "environmental" | "economic" | "health"
  | "education" | "technology" | "other";
export type ProblemDuration =
  | "less_1_month" | "1_3_months" | "3_6_months" | "6_12_months" | "over_1_year";
export type TaskStatus = "backlog" | "in_progress" | "in_review" | "done";
export type TaskPriority = "low" | "medium" | "high" | "critical";
export type TeamMemberRole = "leader" | "member" | "mentor";
export type JoinRequestStatus = "pending" | "accepted" | "rejected" | "withdrawn";
export type InviteStatus = "pending" | "accepted" | "declined" | "revoked";
export type UserRole = "user" | "admin" | "moderator";
export type DiscussionCategory =
  | "general" | "idea" | "feedback" | "resource" | "question";
export type ReportTargetType =
  | "problem" | "comment" | "discussion" | "user" | "showcase" | "message";
export type ReportReason =
  | "spam" | "harassment" | "off_topic" | "misinformation" | "inappropriate" | "other";
export type ReportStatus = "open" | "reviewing" | "actioned" | "dismissed";

// ── SHARED ────────────────────────────────────────────────────
export interface Paginated<T> {
  total: number;
  page: number;
  page_size: number;
  items: T[];
}

export interface ApiMessage {
  message: string;
}

export interface ApiError {
  error: {
    code: string;
    message: string;
    details?: { field: string; message: string }[];
    request_id?: string;
  };
}

// ── LOOKUPS ───────────────────────────────────────────────────
export interface Skill {
  id: number;
  name: string;
  slug: string;
  category: string | null;
}

export interface Interest {
  id: number;
  name: string;
  slug: string;
  icon: string | null;
}

export interface Domain {
  id: number;
  name: string;
  slug: string;
  icon: string | null;
  description: string | null;
}

export interface DomainWithCount extends Domain {
  problem_count: number;
}

export interface UserSkill {
  skill: Skill;
  level: SkillLevel;
}

export interface Badge {
  slug: string;
  name: string;
  description: string;
  icon: string;
  points: number;
  awarded_at: string | null;
}

export interface EnumOptions {
  problem_status: ProblemStatus[];
  impact_category: ImpactCategory[];
  problem_duration: ProblemDuration[];
  task_status: TaskStatus[];
  task_priority: TaskPriority[];
  team_member_role: TeamMemberRole[];
  availability: Availability[];
  looking_for: LookingForType[];
  profile_visibility: ProfileVisibility[];
  skill_level: SkillLevel[];
}

// ── USER ──────────────────────────────────────────────────────
export interface UserBrief {
  id: string;
  username: string;
  full_name: string;
  avatar_url: string | null;
  reputation_level: ReputationLevel;
  reputation_score: number;
}

export interface UserProfile extends UserBrief {
  bio: string | null;
  mission_statement: string | null;
  location: string | null;
  availability: Availability;
  github_url: string | null;
  linkedin_url: string | null;
  portfolio_url: string | null;
  skills: UserSkill[];
  interests: Interest[];
  looking_for: LookingForType[];
  badges: Badge[];
  created_at: string;
}

/** `/users/me` — includes the fields only the owner may see. */
export interface PrivateUserProfile extends UserProfile {
  email: string;
  role: UserRole;
  email_verified: boolean;
  profile_visibility: ProfileVisibility;
  show_email: boolean;
  show_skills: boolean;
  show_reputation: boolean;
  allow_ai_matching: boolean;
  has_password: boolean;
  updated_at: string | null;
}

export interface Connection {
  id: string;
  status: string;
  direction: "incoming" | "outgoing";
  user: UserBrief;
  created_at: string;
}

// ── REPUTATION ────────────────────────────────────────────────
export interface ReputationEvent {
  id: number;
  event_type: string;
  points: number;
  description: string | null;
  context_type: string | null;
  context_id: string | null;
  created_at: string;
}

export interface ReputationSummary {
  score: number;
  level: ReputationLevel;
  next_level: ReputationLevel | null;
  points_to_next_level: number | null;
  progress_pct: number;
  badges: Badge[];
  recent_events: ReputationEvent[];
  breakdown: Record<string, number>;
}

export interface Review {
  id: string;
  rating: number;
  comment: string | null;
  reviewer: UserBrief | null;
  created_at: string;
}

// ── PROBLEM ───────────────────────────────────────────────────
export interface ProblemSkill {
  skill: Skill;
  is_required: boolean;
}

export interface Problem {
  id: string;
  title: string;
  slug: string;
  status: ProblemStatus;
  impact_category: ImpactCategory;
  domain: Domain | null;
  required_skills: ProblemSkill[];
  expected_team_size: number | null;
  duration: ProblemDuration | null;
  team_count: number;
  member_count: number;
  discussion_count: number;
  view_count: number;
  save_count: number;
  is_saved: boolean;
  created_at: string;
  created_by: UserBrief | null;
  // Present on the detail response.
  description?: string;
  location?: string | null;
  is_remote?: boolean;
  updated_at?: string | null;
}

export interface ProblemDetail extends Problem {
  description: string;
  is_remote: boolean;
}

export interface CreateProblemPayload {
  title: string;
  description: string;
  domain_id?: number | null;
  impact_category: ImpactCategory;
  duration?: ProblemDuration | null;
  expected_team_size?: number | null;
  location?: string | null;
  is_remote: boolean;
  skill_ids: number[];
}

// ── TEAM ──────────────────────────────────────────────────────
export interface TeamMember {
  user: UserBrief;
  role: TeamMemberRole;
  joined_at: string | null;
}

export interface TeamBrief {
  id: string;
  name: string;
  slug: string;
  mission: string | null;
  is_recruiting: boolean;
  max_size: number;
  member_count: number;
  members: TeamMember[];
  created_at: string;
}

export interface Team extends TeamBrief {
  progress_pct: number;
  total_tasks: number;
  done_tasks: number;
  open_requests: number;
  my_role: TeamMemberRole | null;
  problem: Problem | null;
}

export interface JoinRequest {
  id: string;
  user: UserBrief | null;
  team: TeamBrief | null;
  message: string | null;
  status: JoinRequestStatus;
  created_at: string;
}

export interface TeamInvite {
  id: string;
  team: TeamBrief | null;
  invitee: UserBrief | null;
  inviter: UserBrief | null;
  role: TeamMemberRole;
  message: string | null;
  status: InviteStatus;
  created_at: string;
}

// ── WORKSPACE ─────────────────────────────────────────────────
export interface Task {
  id: string;
  title: string;
  description: string | null;
  status: TaskStatus;
  priority: TaskPriority;
  due_date: string | null;
  progress_pct: number;
  milestone_id: string | null;
  sort_order: number;
  assignees: UserBrief[];
  creator: UserBrief | null;
  created_at: string;
  updated_at: string | null;
}

export interface Board {
  backlog: Task[];
  in_progress: Task[];
  in_review: Task[];
  done: Task[];
}

export interface Milestone {
  id: string;
  title: string;
  description: string | null;
  due_date: string | null;
  is_complete: boolean;
  sort_order: number;
  created_at: string;
}

export interface Note {
  id: string;
  title: string;
  content: string | null;
  is_pinned: boolean;
  author: UserBrief | null;
  created_at: string;
  updated_at: string | null;
}

export interface TeamFile {
  id: string;
  file_name: string;
  url: string;
  mime_type: string;
  size_bytes: number;
  is_pinned: boolean;
  uploader: UserBrief | null;
  created_at: string;
}

export interface Channel {
  id: string;
  name: string;
  description: string | null;
  is_default: boolean;
  created_at: string;
}

export interface ChatMessage {
  id: string;
  content: string;
  is_edited: boolean;
  sender: UserBrief | null;
  reply_to_id: string | null;
  created_at: string;
}

// ── DISCUSSIONS ───────────────────────────────────────────────
export interface Comment {
  id: string;
  body: string;
  upvotes: number;
  has_upvoted: boolean;
  author: UserBrief | null;
  parent_id: string | null;
  is_deleted: boolean;
  created_at: string;
  updated_at: string | null;
  replies: Comment[];
}

export interface Discussion {
  id: string;
  title: string;
  category: DiscussionCategory;
  is_pinned: boolean;
  is_locked: boolean;
  view_count: number;
  author: UserBrief | null;
  comment_count: number;
  last_activity_at: string | null;
  created_at: string;
}

export interface DiscussionDetail extends Discussion {
  problem_id: string;
  comments: Comment[];
}

// ── SHOWCASE ──────────────────────────────────────────────────
export interface ShowcaseImage {
  id: string;
  url: string;
  caption: string | null;
  sort_order: number;
}

export interface Showcase {
  id: string;
  title: string;
  description: string;
  demo_url: string | null;
  github_url: string | null;
  thumbnail_url: string | null;
  impact_metrics: Record<string, string | number> | null;
  is_published: boolean;
  view_count: number;
  images: ShowcaseImage[];
  team: TeamBrief | null;
  problem: Problem | null;
  created_at: string;
  updated_at: string | null;
}

// ── AI MATCHING ───────────────────────────────────────────────
export interface MatchReasons {
  shared_interests: string[];
  complementary_skills: string[];
  skills_you_have: string[];
  skills_you_could_learn: string[];
  your_skills_they_need: string[];
  summary: string | null;
}

export interface Match {
  match_score: number;
  match_reasons: MatchReasons | null;
  user?: UserBrief | null;
  problem?: Problem | null;
}

export interface TeamRecommendation {
  team: TeamBrief;
  problem: Problem | null;
  match_score: number;
  match_reasons: MatchReasons | null;
  open_seats: number;
}

export interface MatchEngineInfo {
  encoder: string;
  semantic: boolean;
  dimensions: number;
  similarity: string;
  index: string;
  vector_weight: number;
  overlap_weight: number;
}

// ── NOTIFICATIONS ─────────────────────────────────────────────
export interface Notification {
  id: string;
  type: string;
  title: string;
  body: string | null;
  action_url: string | null;
  is_read: boolean;
  created_at: string;
}

// ── SEARCH ────────────────────────────────────────────────────
export interface SearchResults {
  problems: Problem[];
  people: UserBrief[];
  teams: TeamBrief[];
}

export interface PublicStats {
  open_problems: number;
  collaborators: number;
  teams_formed: number;
  projects_shipped: number;
}

// ── AUTH ──────────────────────────────────────────────────────
export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface AuthConfig {
  google_enabled: boolean;
  email_enabled: boolean;
  min_password_length: number;
}

// ── MODERATION / ADMIN ────────────────────────────────────────
export interface Report {
  id: string;
  target_type: ReportTargetType;
  target_id: string;
  reason: ReportReason;
  details: string | null;
  status: ReportStatus;
  resolution: string | null;
  reporter: UserBrief | null;
  reviewer: UserBrief | null;
  reviewed_at: string | null;
  created_at: string;
  target_preview: Record<string, unknown> | null;
}

export interface AdminUser extends UserBrief {
  email: string;
  role: UserRole;
  email_verified: boolean;
  is_active: boolean;
  is_suspended: boolean;
  suspended_reason: string | null;
  created_at: string;
  last_seen_at: string | null;
}

export interface AuditLogEntry {
  id: string;
  action: string;
  target_type: string | null;
  target_id: string | null;
  detail: Record<string, unknown> | null;
  ip_address: string | null;
  actor: UserBrief | null;
  created_at: string;
}

export interface TimeSeriesPoint {
  date: string;
  count: number;
}

export interface PlatformStats {
  users: Record<string, number>;
  problems: Record<string, number>;
  teams: Record<string, number>;
  projects: Record<string, number>;
  engagement: Record<string, number>;
  moderation: Record<string, number>;
  signups_last_30_days: TimeSeriesPoint[];
  problems_last_30_days: TimeSeriesPoint[];
  top_domains: { name: string; icon: string | null; count: number }[];
}
