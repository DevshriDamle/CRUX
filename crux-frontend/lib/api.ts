// CRUX — API client. Attaches the access token, refreshes it once on 401,
// and normalises the backend's error envelope into a readable message.
import axios, { AxiosError, AxiosRequestConfig, InternalAxiosRequestConfig } from "axios";

import type {
  AdminUser, ApiError, ApiMessage, AuditLogEntry, AuthConfig, Board, Channel,
  ChatMessage, Comment, Connection, CreateProblemPayload, Discussion,
  DiscussionDetail, Domain, DomainWithCount, EnumOptions, Interest, JoinRequest,
  Match, MatchEngineInfo, Milestone, Note, Notification, Paginated,
  PlatformStats, PrivateUserProfile, Problem, ProblemDetail, PublicStats,
  ReputationSummary, Report, Review, SearchResults, Showcase, Skill, Task, Team,
  TeamBrief, TeamFile, TeamInvite, TeamRecommendation, TokenResponse, UserProfile,
} from "@/types";

export const BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

const ACCESS_TOKEN_KEY = "crux_access_token";
const REFRESH_TOKEN_KEY = "crux_refresh_token";

export const tokenStore = {
  get access() {
    if (typeof window === "undefined") return null;
    return window.localStorage.getItem(ACCESS_TOKEN_KEY);
  },
  get refresh() {
    if (typeof window === "undefined") return null;
    return window.localStorage.getItem(REFRESH_TOKEN_KEY);
  },
  set(tokens: { access_token: string; refresh_token: string }) {
    if (typeof window === "undefined") return;
    window.localStorage.setItem(ACCESS_TOKEN_KEY, tokens.access_token);
    window.localStorage.setItem(REFRESH_TOKEN_KEY, tokens.refresh_token);
  },
  clear() {
    if (typeof window === "undefined") return;
    window.localStorage.removeItem(ACCESS_TOKEN_KEY);
    window.localStorage.removeItem(REFRESH_TOKEN_KEY);
  },
};

export const api = axios.create({
  baseURL: `${BASE_URL}/api/v1`,
  headers: { "Content-Type": "application/json" },
  timeout: 30_000,
});

// ── Request: attach the access token ──────────────────────────
api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = tokenStore.access;
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// ── Response: refresh once on 401, then replay ────────────────
let refreshing: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  const refresh_token = tokenStore.refresh;
  if (!refresh_token) return null;
  try {
    const { data } = await axios.post<TokenResponse>(
      `${BASE_URL}/api/v1/auth/refresh`,
      { refresh_token },
      { headers: { "Content-Type": "application/json" }, timeout: 15_000 }
    );
    tokenStore.set(data);
    return data.access_token;
  } catch {
    tokenStore.clear();
    return null;
  }
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const original = error.config as
      | (InternalAxiosRequestConfig & { _retried?: boolean })
      | undefined;

    const isAuthCall = original?.url?.includes("/auth/");
    if (error.response?.status !== 401 || !original || original._retried || isAuthCall) {
      return Promise.reject(error);
    }

    original._retried = true;
    refreshing = refreshing ?? refreshAccessToken().finally(() => { refreshing = null; });
    const token = await refreshing;

    if (!token) {
      // Send the user to sign-in, preserving where they were headed.
      if (typeof window !== "undefined" && !window.location.pathname.startsWith("/auth")) {
        const next = encodeURIComponent(window.location.pathname + window.location.search);
        window.location.href = `/auth/login?next=${next}`;
      }
      return Promise.reject(error);
    }

    original.headers.Authorization = `Bearer ${token}`;
    return api(original);
  }
);

/** Pull a human-readable message out of the backend's error envelope. */
export function errorMessage(error: unknown, fallback = "Something went wrong"): string {
  if (axios.isAxiosError(error)) {
    const payload = error.response?.data as ApiError | undefined;
    const detail = payload?.error;
    if (detail?.details?.length) {
      return detail.details.map((d) => `${d.field}: ${d.message}`).join(", ");
    }
    if (detail?.message) return detail.message;
    if (error.code === "ECONNABORTED") return "The request timed out. Please try again.";
    if (!error.response) return "Cannot reach the server. Is the API running?";
  }
  if (error instanceof Error && error.message) return error.message;
  return fallback;
}

const unwrap = async <T>(promise: Promise<{ data: T }>): Promise<T> => (await promise).data;
const get = <T>(url: string, config?: AxiosRequestConfig) => unwrap<T>(api.get(url, config));
const post = <T>(url: string, body?: unknown, config?: AxiosRequestConfig) =>
  unwrap<T>(api.post(url, body, config));
const patch = <T>(url: string, body?: unknown, config?: AxiosRequestConfig) =>
  unwrap<T>(api.patch(url, body, config));
const del = <T>(url: string, config?: AxiosRequestConfig) => unwrap<T>(api.delete(url, config));

// ── AUTH ──────────────────────────────────────────────────────
export const authApi = {
  config: () => get<AuthConfig>("/auth/config"),
  register: (body: { email: string; username: string; full_name: string; password: string }) =>
    post<TokenResponse>("/auth/register", body),
  login: (email: string, password: string) =>
    post<TokenResponse>("/auth/login", { email, password }),
  logout: () => post<ApiMessage>("/auth/logout"),
  googleUrl: () => get<{ auth_url: string; state: string }>("/auth/google"),
  googleCallback: (code: string, state?: string) =>
    post<TokenResponse>("/auth/google/callback", { code, state }),
  verifyEmail: (token: string) => post<ApiMessage>("/auth/verify-email", { token }),
  resendVerification: () => post<ApiMessage>("/auth/resend-verification"),
  forgotPassword: (email: string) => post<ApiMessage>("/auth/forgot-password", { email }),
  resetPassword: (token: string, new_password: string) =>
    post<ApiMessage>("/auth/reset-password", { token, new_password }),
  changePassword: (current_password: string, new_password: string) =>
    post<ApiMessage>("/auth/change-password", { current_password, new_password }),
};

// ── USERS ─────────────────────────────────────────────────────
export const usersApi = {
  me: () => get<PrivateUserProfile>("/users/me"),
  updateMe: (body: Record<string, unknown>) => patch<PrivateUserProfile>("/users/me", body),
  deactivate: () => del<ApiMessage>("/users/me"),
  updateSkills: (skills: { skill_id: number; level: string }[]) =>
    patch<PrivateUserProfile>("/users/me/skills", { skills }),
  updateInterests: (interest_ids: number[]) =>
    patch<PrivateUserProfile>("/users/me/interests", { interest_ids }),
  updateLookingFor: (looking_for: string[]) =>
    patch<PrivateUserProfile>("/users/me/looking-for", { looking_for }),
  uploadAvatar: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return post<{ avatar_url: string }>("/users/me/avatar", form, {
      headers: { "Content-Type": "multipart/form-data" },
    });
  },
  directory: (params: Record<string, unknown>) =>
    get<Paginated<UserProfile>>("/users", { params }),
  profile: (username: string) => get<UserProfile>(`/users/${username}`),
  profileTeams: (username: string) => get<TeamBrief[]>(`/users/${username}/teams`),
  profileShowcases: (username: string) => get<Showcase[]>(`/users/${username}/showcases`),
  profileReputation: (username: string) =>
    get<ReputationSummary>(`/users/${username}/reputation`),
  myReputation: () => get<ReputationSummary>("/users/me/reputation"),
  myReviews: () => get<Review[]>("/users/me/reviews"),
  connections: (status = "accepted", page = 1) =>
    get<Paginated<Connection>>("/users/me/connections", { params: { status, page } }),
  connect: (userId: string) =>
    post<{ message: string; status: string; connection_id: string }>(`/users/${userId}/connect`),
  respondConnection: (connectionId: string, action: "accept" | "decline" | "block") =>
    patch<{ message: string; status: string }>(
      `/users/connections/${connectionId}`, undefined, { params: { action } }
    ),
};

// ── LOOKUPS & SEARCH ──────────────────────────────────────────
export const lookupsApi = {
  skills: () => get<Skill[]>("/skills"),
  interests: () => get<Interest[]>("/interests"),
  domains: () => get<Domain[]>("/domains"),
  domainsWithCounts: () => get<DomainWithCount[]>("/problems/domains"),
  enums: () => get<EnumOptions>("/enums"),
  search: (q: string, limit = 5) => get<SearchResults>("/search", { params: { q, limit } }),
  publicStats: () => get<PublicStats>("/stats/public"),
};

// ── PROBLEMS ──────────────────────────────────────────────────
export const problemsApi = {
  list: (params: Record<string, unknown>) =>
    get<Paginated<Problem>>("/problems", { params }),
  get: (identifier: string) => get<ProblemDetail>(`/problems/${identifier}`),
  create: (body: CreateProblemPayload) => post<ProblemDetail>("/problems", body),
  update: (id: string, body: Partial<CreateProblemPayload> & { status?: string }) =>
    patch<ProblemDetail>(`/problems/${id}`, body),
  remove: (id: string) => del<void>(`/problems/${id}`),
  toggleSave: (id: string) => post<{ saved: boolean }>(`/problems/${id}/save`),
  teams: (id: string) => get<Paginated<TeamBrief>>(`/problems/${id}/teams`),
  suggestedPeople: (id: string, top_k = 8) =>
    get<Match[]>(`/problems/${id}/matches`, { params: { top_k } }),
};

// ── DISCUSSIONS ───────────────────────────────────────────────
export const discussionsApi = {
  listForProblem: (identifier: string, params?: Record<string, unknown>) =>
    get<Paginated<Discussion>>(`/problems/${identifier}/discussions`, { params }),
  create: (identifier: string, body: { title: string; category: string; body?: string }) =>
    post<Discussion>(`/problems/${identifier}/discussions`, body),
  get: (id: string) => get<DiscussionDetail>(`/discussions/${id}`),
  update: (id: string, body: Record<string, unknown>) =>
    patch<Discussion>(`/discussions/${id}`, body),
  remove: (id: string) => del<void>(`/discussions/${id}`),
  comments: (id: string) => get<Comment[]>(`/discussions/${id}/comments`),
  addComment: (id: string, body: { body: string; parent_id?: string | null }) =>
    post<Comment>(`/discussions/${id}/comments`, body),
  updateComment: (commentId: string, body: string) =>
    patch<Comment>(`/comments/${commentId}`, { body }),
  deleteComment: (commentId: string) => del<void>(`/comments/${commentId}`),
  upvote: (commentId: string) =>
    post<{ upvoted: boolean; upvotes: number }>(`/comments/${commentId}/upvote`),
};

// ── TEAMS ─────────────────────────────────────────────────────
export const teamsApi = {
  myTeams: () => get<Team[]>("/teams/me"),
  myInvites: () => get<TeamInvite[]>("/teams/invites"),
  myJoinRequests: () => get<JoinRequest[]>("/teams/requests/mine"),
  get: (identifier: string) => get<Team>(`/teams/${identifier}`),
  create: (body: { problem_id: string; name: string; mission?: string; max_size?: number }) =>
    post<Team>("/teams", body),
  update: (identifier: string, body: Record<string, unknown>) =>
    patch<Team>(`/teams/${identifier}`, body),
  archive: (identifier: string) => del<void>(`/teams/${identifier}`),

  requestJoin: (identifier: string, message?: string) =>
    post<JoinRequest>(`/teams/${identifier}/join`, { message }),
  listRequests: (identifier: string) => get<JoinRequest[]>(`/teams/${identifier}/requests`),
  reviewRequest: (requestId: string, status: "accepted" | "rejected") =>
    patch<JoinRequest>(`/teams/requests/${requestId}`, { status }),
  withdrawRequest: (requestId: string) => del<void>(`/teams/requests/${requestId}`),

  invite: (identifier: string, body: { username?: string; user_id?: string; role?: string; message?: string }) =>
    post<TeamInvite>(`/teams/${identifier}/invites`, body),
  respondInvite: (inviteId: string, action: "accept" | "decline") =>
    patch<TeamInvite>(`/teams/invites/${inviteId}`, { action }),

  removeMember: (identifier: string, userId: string) =>
    del<void>(`/teams/${identifier}/members/${userId}`),
  updateMemberRole: (identifier: string, userId: string, role: string) =>
    patch<{ user: unknown; role: string }>(`/teams/${identifier}/members/${userId}`, { role }),

  board: (identifier: string) => get<Board>(`/teams/${identifier}/board`),
  createTask: (identifier: string, body: Record<string, unknown>) =>
    post<Task>(`/teams/${identifier}/tasks`, body),
  updateTask: (taskId: string, body: Record<string, unknown>) =>
    patch<Task>(`/teams/tasks/${taskId}`, body),
  deleteTask: (taskId: string) => del<void>(`/teams/tasks/${taskId}`),

  milestones: (identifier: string) => get<Milestone[]>(`/teams/${identifier}/milestones`),
  createMilestone: (identifier: string, body: Record<string, unknown>) =>
    post<Milestone>(`/teams/${identifier}/milestones`, body),
  toggleMilestone: (milestoneId: string) =>
    post<Milestone>(`/teams/milestones/${milestoneId}/toggle`),
  deleteMilestone: (milestoneId: string) => del<void>(`/teams/milestones/${milestoneId}`),

  notes: (identifier: string) => get<Note[]>(`/teams/${identifier}/notes`),
  createNote: (identifier: string, body: Record<string, unknown>) =>
    post<Note>(`/teams/${identifier}/notes`, body),
  updateNote: (noteId: string, body: Record<string, unknown>) =>
    patch<Note>(`/teams/notes/${noteId}`, body),
  deleteNote: (noteId: string) => del<void>(`/teams/notes/${noteId}`),

  channels: (identifier: string) => get<Channel[]>(`/teams/${identifier}/channels`),
  createChannel: (identifier: string, body: { name: string; description?: string }) =>
    post<Channel>(`/teams/${identifier}/channels`, body),
  messages: (channelId: string, page = 1) =>
    get<ChatMessage[]>(`/teams/channels/${channelId}/messages`, {
      params: { page, page_size: 50 },
    }),
  sendMessage: (channelId: string, content: string, reply_to_id?: string) =>
    post<ChatMessage>(`/teams/channels/${channelId}/messages`, { content, reply_to_id }),
  deleteMessage: (messageId: string) => del<void>(`/teams/messages/${messageId}`),

  files: (identifier: string) => get<TeamFile[]>(`/teams/${identifier}/files`),
  uploadFile: (identifier: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return post<TeamFile>(`/teams/${identifier}/files`, form, {
      headers: { "Content-Type": "multipart/form-data" },
    });
  },

  review: (identifier: string, body: { reviewee_id: string; rating: number; comment?: string }) =>
    post<Review>(`/teams/${identifier}/reviews`, body),
};

// ── SHOWCASE ──────────────────────────────────────────────────
export const showcaseApi = {
  list: (params: Record<string, unknown>) =>
    get<Paginated<Showcase>>("/showcases", { params }),
  mine: () => get<Showcase[]>("/showcases/mine"),
  get: (id: string) => get<Showcase>(`/showcases/${id}`),
  forTeam: (identifier: string) => get<Showcase | null>(`/showcases/team/${identifier}`),
  create: (identifier: string, body: Record<string, unknown>) =>
    post<Showcase>(`/showcases/team/${identifier}`, body),
  update: (id: string, body: Record<string, unknown>) =>
    patch<Showcase>(`/showcases/${id}`, body),
  remove: (id: string) => del<void>(`/showcases/${id}`),
  uploadImage: (id: string, file: File, caption?: string) => {
    const form = new FormData();
    form.append("file", file);
    return post(`/showcases/${id}/images`, form, {
      headers: { "Content-Type": "multipart/form-data" },
      params: caption ? { caption } : undefined,
    });
  },
  deleteImage: (imageId: string) => del<void>(`/showcases/images/${imageId}`),
};

// ── AI MATCHES ────────────────────────────────────────────────
export const matchesApi = {
  problems: (top_k = 10) => get<Match[]>("/matches/problems", { params: { top_k } }),
  users: (top_k = 10) => get<Match[]>("/matches/users", { params: { top_k } }),
  teams: (top_k = 10) =>
    get<TeamRecommendation[]>("/matches/teams", { params: { top_k } }),
  cached: () => get<Match[]>("/matches/cached"),
  refresh: () => post<ApiMessage>("/matches/refresh"),
  engine: () => get<MatchEngineInfo>("/matches/engine"),
};

// ── NOTIFICATIONS ─────────────────────────────────────────────
export const notificationsApi = {
  list: (unread_only = false, page = 1) =>
    get<Paginated<Notification>>("/notifications", {
      params: { unread_only, page, page_size: 20 },
    }),
  unreadCount: () => get<{ unread: number }>("/notifications/unread-count"),
  markRead: (id: string) => patch<ApiMessage>(`/notifications/${id}/read`),
  markAllRead: () => post<ApiMessage>("/notifications/mark-all-read"),
  remove: (id: string) => del<void>(`/notifications/${id}`),
};

// ── MODERATION & ADMIN ────────────────────────────────────────
export const moderationApi = {
  report: (body: {
    target_type: string; target_id: string; reason: string; details?: string;
  }) => post<Report>("/reports", body),
};

export const adminApi = {
  stats: () => get<PlatformStats>("/admin/stats"),
  reports: (params: Record<string, unknown>) =>
    get<Paginated<Report>>("/admin/reports", { params }),
  resolveReport: (id: string, body: {
    status: string; resolution?: string; unpublish_target?: boolean;
  }) => patch<Report>(`/admin/reports/${id}`, body),
  users: (params: Record<string, unknown>) =>
    get<Paginated<AdminUser>>("/admin/users", { params }),
  suspendUser: (id: string, reason: string) =>
    post<AdminUser>(`/admin/users/${id}/suspend`, { reason }),
  unsuspendUser: (id: string) => post<AdminUser>(`/admin/users/${id}/unsuspend`),
  changeRole: (id: string, role: string) =>
    patch<AdminUser>(`/admin/users/${id}/role`, { role }),
  unpublishProblem: (id: string) => del<ApiMessage>(`/admin/problems/${id}`),
  auditLogs: (params: Record<string, unknown>) =>
    get<Paginated<AuditLogEntry>>("/admin/audit-logs", { params }),
  reindexEmbeddings: () => post<ApiMessage>("/admin/reindex-embeddings"),
};
