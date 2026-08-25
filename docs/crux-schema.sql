-- ============================================================
--  CRUX -- PostgreSQL schema
--  Turning Problems into Teams
--
--  Generated from the SQLAlchemy models via Alembic:
--      alembic upgrade head && pg_dump --schema-only
--
--  Do not edit by hand. Change app/models/*.py, autogenerate a
--  migration, and regenerate this file.
--
--  40 tables | 17 enum types | 31 indexes
-- ============================================================


-- --------------------------------------------------------------
--  EXTENSIONS
--  pgvector powers similarity search; pg_trgm powers fuzzy text search.
-- --------------------------------------------------------------

CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA public;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp" WITH SCHEMA public;
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;

-- --------------------------------------------------------------
--  ENUM TYPES
-- --------------------------------------------------------------

CREATE TYPE public.availability AS ENUM (
    'full_time',
    'part_time',
    'weekends',
    'unavailable'
);

CREATE TYPE public.impactcategory AS ENUM (
    'social',
    'environmental',
    'economic',
    'health',
    'education',
    'technology',
    'other'
);

CREATE TYPE public.invitestatus AS ENUM (
    'pending',
    'accepted',
    'declined',
    'revoked'
);

CREATE TYPE public.joinrequeststatus AS ENUM (
    'pending',
    'accepted',
    'rejected',
    'withdrawn'
);

CREATE TYPE public.lookingfortype AS ENUM (
    'hackathon_team',
    'startup_cofounder',
    'research_collaborator',
    'mentor',
    'mentee',
    'social_impact'
);

CREATE TYPE public.problemduration AS ENUM (
    'less_1_month',
    'one_3_months',
    'three_6_months',
    'six_12_months',
    'over_1_year'
);

CREATE TYPE public.problemstatus AS ENUM (
    'open',
    'forming',
    'in_progress',
    'completed',
    'archived'
);

CREATE TYPE public.profilevisibility AS ENUM (
    'public',
    'connections',
    'private'
);

CREATE TYPE public.reportreason AS ENUM (
    'spam',
    'harassment',
    'off_topic',
    'misinformation',
    'inappropriate',
    'other'
);

CREATE TYPE public.reportstatus AS ENUM (
    'open',
    'reviewing',
    'actioned',
    'dismissed'
);

CREATE TYPE public.reporttargettype AS ENUM (
    'problem',
    'comment',
    'discussion',
    'user',
    'showcase',
    'message'
);

CREATE TYPE public.reputationlevel AS ENUM (
    'explorer',
    'collaborator',
    'builder',
    'innovator',
    'impact_leader'
);

CREATE TYPE public.skilllevel AS ENUM (
    'beginner',
    'intermediate',
    'advanced',
    'expert'
);

CREATE TYPE public.taskpriority AS ENUM (
    'low',
    'medium',
    'high',
    'critical'
);

CREATE TYPE public.taskstatus AS ENUM (
    'backlog',
    'in_progress',
    'in_review',
    'done'
);

CREATE TYPE public.teammemberrole AS ENUM (
    'leader',
    'member',
    'mentor'
);

CREATE TYPE public.userrole AS ENUM (
    'user',
    'admin',
    'moderator'
);

-- --------------------------------------------------------------
--  TABLES
-- --------------------------------------------------------------

CREATE TABLE public.ai_match_cache (
    id integer NOT NULL,
    user_id uuid NOT NULL,
    matched_user_id uuid,
    matched_problem_id uuid,
    match_score double precision NOT NULL,
    match_reasons jsonb,
    computed_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);

CREATE TABLE public.audit_logs (
    id uuid NOT NULL,
    actor_id uuid,
    action character varying NOT NULL,
    target_type character varying,
    target_id character varying,
    detail jsonb,
    ip_address inet,
    user_agent character varying,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.auth_tokens (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    token_hash character varying NOT NULL,
    token_type character varying NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    used_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.badges (
    id integer NOT NULL,
    slug character varying NOT NULL,
    name character varying NOT NULL,
    description character varying NOT NULL,
    icon character varying NOT NULL,
    points integer NOT NULL,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.chat_channels (
    id uuid NOT NULL,
    team_id uuid NOT NULL,
    name character varying NOT NULL,
    description text,
    is_default boolean NOT NULL,
    created_by uuid,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.chat_messages (
    id uuid NOT NULL,
    channel_id uuid NOT NULL,
    sender_id uuid,
    content text NOT NULL,
    is_edited boolean NOT NULL,
    is_deleted boolean NOT NULL,
    reply_to_id uuid,
    created_at timestamp with time zone DEFAULT now(),
    edited_at timestamp with time zone
);

CREATE TABLE public.comment_votes (
    id integer NOT NULL,
    comment_id uuid NOT NULL,
    user_id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.comments (
    id uuid NOT NULL,
    discussion_id uuid NOT NULL,
    parent_id uuid,
    author_id uuid,
    body text NOT NULL,
    upvotes integer NOT NULL,
    is_deleted boolean NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.connections (
    id uuid NOT NULL,
    requester_id uuid NOT NULL,
    addressee_id uuid NOT NULL,
    status character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT ck_connection_not_self CHECK ((requester_id <> addressee_id))
);

CREATE TABLE public.discussions (
    id uuid NOT NULL,
    problem_id uuid NOT NULL,
    created_by uuid,
    title character varying NOT NULL,
    category character varying NOT NULL,
    is_pinned boolean NOT NULL,
    is_locked boolean NOT NULL,
    view_count integer NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.domains (
    id integer NOT NULL,
    name character varying NOT NULL,
    slug character varying NOT NULL,
    icon character varying,
    description text,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.files (
    id uuid NOT NULL,
    team_id uuid NOT NULL,
    uploaded_by uuid,
    file_name character varying NOT NULL,
    storage_key character varying NOT NULL,
    mime_type character varying NOT NULL,
    size_bytes integer NOT NULL,
    is_pinned boolean NOT NULL,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.interests (
    id integer NOT NULL,
    name character varying NOT NULL,
    slug character varying NOT NULL,
    icon character varying,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.join_requests (
    id uuid NOT NULL,
    team_id uuid NOT NULL,
    user_id uuid NOT NULL,
    message text,
    status public.joinrequeststatus NOT NULL,
    reviewed_by uuid,
    reviewed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.message_reactions (
    id integer NOT NULL,
    message_id uuid NOT NULL,
    user_id uuid NOT NULL,
    emoji character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.milestones (
    id uuid NOT NULL,
    team_id uuid NOT NULL,
    created_by uuid,
    title character varying NOT NULL,
    description text,
    due_date timestamp with time zone,
    is_complete boolean NOT NULL,
    completed_at timestamp with time zone,
    sort_order integer NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.notes (
    id uuid NOT NULL,
    team_id uuid NOT NULL,
    created_by uuid,
    title character varying NOT NULL,
    content text,
    is_pinned boolean NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.notifications (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    type character varying NOT NULL,
    title character varying NOT NULL,
    body text,
    action_url character varying,
    is_read boolean NOT NULL,
    metadata jsonb,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.problem_embeddings (
    id integer NOT NULL,
    problem_id uuid NOT NULL,
    embedding public.vector(384) NOT NULL,
    model_ver character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.problem_skills (
    id integer NOT NULL,
    problem_id uuid NOT NULL,
    skill_id integer NOT NULL,
    is_required boolean NOT NULL
);

CREATE TABLE public.problems (
    id uuid NOT NULL,
    created_by uuid,
    domain_id integer,
    title character varying NOT NULL,
    slug character varying NOT NULL,
    description text NOT NULL,
    status public.problemstatus NOT NULL,
    impact_category public.impactcategory NOT NULL,
    duration public.problemduration,
    expected_team_size integer,
    location character varying,
    is_remote boolean NOT NULL,
    view_count integer NOT NULL,
    save_count integer NOT NULL,
    is_published boolean NOT NULL,
    is_flagged boolean NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.reports (
    id uuid NOT NULL,
    reporter_id uuid,
    target_type public.reporttargettype NOT NULL,
    target_id uuid NOT NULL,
    reason public.reportreason NOT NULL,
    details text,
    status public.reportstatus NOT NULL,
    resolution text,
    reviewed_by uuid,
    reviewed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.reputation_events (
    id bigint NOT NULL,
    user_id uuid NOT NULL,
    event_type character varying NOT NULL,
    points integer NOT NULL,
    context_id uuid,
    context_type character varying,
    description text,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.reviews (
    id uuid NOT NULL,
    team_id uuid NOT NULL,
    reviewer_id uuid NOT NULL,
    reviewee_id uuid NOT NULL,
    rating smallint NOT NULL,
    comment text,
    created_at timestamp with time zone DEFAULT now(),
    CONSTRAINT ck_review_not_self CHECK ((reviewer_id <> reviewee_id)),
    CONSTRAINT ck_review_rating_range CHECK (((rating >= 1) AND (rating <= 5)))
);

CREATE TABLE public.saved_problems (
    id integer NOT NULL,
    user_id uuid NOT NULL,
    problem_id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.showcase_images (
    id uuid NOT NULL,
    showcase_id uuid NOT NULL,
    url character varying NOT NULL,
    storage_key character varying,
    caption character varying,
    sort_order integer NOT NULL,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.showcases (
    id uuid NOT NULL,
    team_id uuid NOT NULL,
    problem_id uuid NOT NULL,
    title character varying NOT NULL,
    description text NOT NULL,
    demo_url character varying,
    github_url character varying,
    thumbnail_url character varying,
    impact_metrics jsonb,
    is_published boolean NOT NULL,
    view_count integer NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.skills (
    id integer NOT NULL,
    name character varying NOT NULL,
    slug character varying NOT NULL,
    category character varying,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.task_assignees (
    id integer NOT NULL,
    task_id uuid NOT NULL,
    user_id uuid NOT NULL,
    assigned_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.tasks (
    id uuid NOT NULL,
    team_id uuid NOT NULL,
    milestone_id uuid,
    created_by uuid,
    title character varying NOT NULL,
    description text,
    status public.taskstatus NOT NULL,
    priority public.taskpriority NOT NULL,
    due_date timestamp with time zone,
    sort_order integer NOT NULL,
    progress_pct smallint NOT NULL,
    completed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT ck_task_progress_range CHECK (((progress_pct >= 0) AND (progress_pct <= 100)))
);

CREATE TABLE public.team_invites (
    id uuid NOT NULL,
    team_id uuid NOT NULL,
    invitee_id uuid NOT NULL,
    invited_by uuid,
    role public.teammemberrole NOT NULL,
    message text,
    status public.invitestatus NOT NULL,
    responded_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.team_members (
    id uuid NOT NULL,
    team_id uuid NOT NULL,
    user_id uuid NOT NULL,
    role public.teammemberrole NOT NULL,
    joined_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.teams (
    id uuid NOT NULL,
    problem_id uuid NOT NULL,
    name character varying NOT NULL,
    slug character varying NOT NULL,
    mission text,
    avatar_url character varying,
    is_recruiting boolean NOT NULL,
    max_size integer NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.user_badges (
    id integer NOT NULL,
    user_id uuid NOT NULL,
    badge_id integer NOT NULL,
    awarded_at timestamp with time zone DEFAULT now(),
    context text
);

CREATE TABLE public.user_embeddings (
    id integer NOT NULL,
    user_id uuid NOT NULL,
    embedding public.vector(384) NOT NULL,
    model_ver character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.user_interests (
    id integer NOT NULL,
    user_id uuid NOT NULL,
    interest_id integer NOT NULL,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.user_looking_for (
    id integer NOT NULL,
    user_id uuid NOT NULL,
    looking_for public.lookingfortype NOT NULL,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.user_skills (
    id integer NOT NULL,
    user_id uuid NOT NULL,
    skill_id integer NOT NULL,
    level public.skilllevel NOT NULL,
    created_at timestamp with time zone DEFAULT now()
);

CREATE TABLE public.users (
    id uuid NOT NULL,
    email character varying NOT NULL,
    username character varying NOT NULL,
    hashed_password character varying,
    full_name character varying NOT NULL,
    avatar_url character varying,
    bio text,
    mission_statement text,
    location character varying,
    role public.userrole NOT NULL,
    availability public.availability NOT NULL,
    profile_visibility public.profilevisibility NOT NULL,
    reputation_score integer NOT NULL,
    reputation_level public.reputationlevel NOT NULL,
    google_id character varying,
    email_verified boolean NOT NULL,
    github_url character varying,
    linkedin_url character varying,
    portfolio_url character varying,
    show_email boolean NOT NULL,
    show_skills boolean NOT NULL,
    show_reputation boolean NOT NULL,
    allow_ai_matching boolean NOT NULL,
    is_active boolean NOT NULL,
    is_suspended boolean NOT NULL,
    suspended_reason text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    last_seen_at timestamp with time zone
);

-- --------------------------------------------------------------
--  SEQUENCES
--  Backing the integer surrogate keys.
-- --------------------------------------------------------------

CREATE SEQUENCE public.ai_match_cache_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.ai_match_cache_id_seq OWNED BY public.ai_match_cache.id;
CREATE SEQUENCE public.badges_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.badges_id_seq OWNED BY public.badges.id;
CREATE SEQUENCE public.comment_votes_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.comment_votes_id_seq OWNED BY public.comment_votes.id;
CREATE SEQUENCE public.domains_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.domains_id_seq OWNED BY public.domains.id;
CREATE SEQUENCE public.interests_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.interests_id_seq OWNED BY public.interests.id;
CREATE SEQUENCE public.message_reactions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.message_reactions_id_seq OWNED BY public.message_reactions.id;
CREATE SEQUENCE public.problem_embeddings_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.problem_embeddings_id_seq OWNED BY public.problem_embeddings.id;
CREATE SEQUENCE public.problem_skills_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.problem_skills_id_seq OWNED BY public.problem_skills.id;
CREATE SEQUENCE public.reputation_events_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.reputation_events_id_seq OWNED BY public.reputation_events.id;
CREATE SEQUENCE public.saved_problems_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.saved_problems_id_seq OWNED BY public.saved_problems.id;
CREATE SEQUENCE public.skills_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.skills_id_seq OWNED BY public.skills.id;
CREATE SEQUENCE public.task_assignees_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.task_assignees_id_seq OWNED BY public.task_assignees.id;
CREATE SEQUENCE public.user_badges_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.user_badges_id_seq OWNED BY public.user_badges.id;
CREATE SEQUENCE public.user_embeddings_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.user_embeddings_id_seq OWNED BY public.user_embeddings.id;
CREATE SEQUENCE public.user_interests_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.user_interests_id_seq OWNED BY public.user_interests.id;
CREATE SEQUENCE public.user_looking_for_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.user_looking_for_id_seq OWNED BY public.user_looking_for.id;
CREATE SEQUENCE public.user_skills_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;
ALTER SEQUENCE public.user_skills_id_seq OWNED BY public.user_skills.id;
ALTER TABLE ONLY public.ai_match_cache ALTER COLUMN id SET DEFAULT nextval('public.ai_match_cache_id_seq'::regclass);
ALTER TABLE ONLY public.badges ALTER COLUMN id SET DEFAULT nextval('public.badges_id_seq'::regclass);
ALTER TABLE ONLY public.comment_votes ALTER COLUMN id SET DEFAULT nextval('public.comment_votes_id_seq'::regclass);
ALTER TABLE ONLY public.domains ALTER COLUMN id SET DEFAULT nextval('public.domains_id_seq'::regclass);
ALTER TABLE ONLY public.interests ALTER COLUMN id SET DEFAULT nextval('public.interests_id_seq'::regclass);
ALTER TABLE ONLY public.message_reactions ALTER COLUMN id SET DEFAULT nextval('public.message_reactions_id_seq'::regclass);
ALTER TABLE ONLY public.problem_embeddings ALTER COLUMN id SET DEFAULT nextval('public.problem_embeddings_id_seq'::regclass);
ALTER TABLE ONLY public.problem_skills ALTER COLUMN id SET DEFAULT nextval('public.problem_skills_id_seq'::regclass);
ALTER TABLE ONLY public.reputation_events ALTER COLUMN id SET DEFAULT nextval('public.reputation_events_id_seq'::regclass);
ALTER TABLE ONLY public.saved_problems ALTER COLUMN id SET DEFAULT nextval('public.saved_problems_id_seq'::regclass);
ALTER TABLE ONLY public.skills ALTER COLUMN id SET DEFAULT nextval('public.skills_id_seq'::regclass);
ALTER TABLE ONLY public.task_assignees ALTER COLUMN id SET DEFAULT nextval('public.task_assignees_id_seq'::regclass);
ALTER TABLE ONLY public.user_badges ALTER COLUMN id SET DEFAULT nextval('public.user_badges_id_seq'::regclass);
ALTER TABLE ONLY public.user_embeddings ALTER COLUMN id SET DEFAULT nextval('public.user_embeddings_id_seq'::regclass);
ALTER TABLE ONLY public.user_interests ALTER COLUMN id SET DEFAULT nextval('public.user_interests_id_seq'::regclass);
ALTER TABLE ONLY public.user_looking_for ALTER COLUMN id SET DEFAULT nextval('public.user_looking_for_id_seq'::regclass);
ALTER TABLE ONLY public.user_skills ALTER COLUMN id SET DEFAULT nextval('public.user_skills_id_seq'::regclass);

-- --------------------------------------------------------------
--  PRIMARY KEYS & UNIQUE CONSTRAINTS
-- --------------------------------------------------------------

ALTER TABLE ONLY public.ai_match_cache
    ADD CONSTRAINT ai_match_cache_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);
ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.auth_tokens
    ADD CONSTRAINT auth_tokens_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.auth_tokens
    ADD CONSTRAINT auth_tokens_token_hash_key UNIQUE (token_hash);
ALTER TABLE ONLY public.badges
    ADD CONSTRAINT badges_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.badges
    ADD CONSTRAINT badges_slug_key UNIQUE (slug);
ALTER TABLE ONLY public.chat_channels
    ADD CONSTRAINT chat_channels_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.chat_channels
    ADD CONSTRAINT chat_channels_team_id_name_key UNIQUE (team_id, name);
ALTER TABLE ONLY public.chat_messages
    ADD CONSTRAINT chat_messages_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.comment_votes
    ADD CONSTRAINT comment_votes_comment_id_user_id_key UNIQUE (comment_id, user_id);
ALTER TABLE ONLY public.comment_votes
    ADD CONSTRAINT comment_votes_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.comments
    ADD CONSTRAINT comments_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.connections
    ADD CONSTRAINT connections_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.connections
    ADD CONSTRAINT connections_requester_id_addressee_id_key UNIQUE (requester_id, addressee_id);
ALTER TABLE ONLY public.discussions
    ADD CONSTRAINT discussions_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.domains
    ADD CONSTRAINT domains_name_key UNIQUE (name);
ALTER TABLE ONLY public.domains
    ADD CONSTRAINT domains_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.domains
    ADD CONSTRAINT domains_slug_key UNIQUE (slug);
ALTER TABLE ONLY public.files
    ADD CONSTRAINT files_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.files
    ADD CONSTRAINT files_storage_key_key UNIQUE (storage_key);
ALTER TABLE ONLY public.interests
    ADD CONSTRAINT interests_name_key UNIQUE (name);
ALTER TABLE ONLY public.interests
    ADD CONSTRAINT interests_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.interests
    ADD CONSTRAINT interests_slug_key UNIQUE (slug);
ALTER TABLE ONLY public.join_requests
    ADD CONSTRAINT join_requests_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.join_requests
    ADD CONSTRAINT join_requests_team_id_user_id_key UNIQUE (team_id, user_id);
ALTER TABLE ONLY public.message_reactions
    ADD CONSTRAINT message_reactions_message_id_user_id_emoji_key UNIQUE (message_id, user_id, emoji);
ALTER TABLE ONLY public.message_reactions
    ADD CONSTRAINT message_reactions_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.milestones
    ADD CONSTRAINT milestones_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.notes
    ADD CONSTRAINT notes_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.problem_embeddings
    ADD CONSTRAINT problem_embeddings_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.problem_embeddings
    ADD CONSTRAINT problem_embeddings_problem_id_key UNIQUE (problem_id);
ALTER TABLE ONLY public.problem_skills
    ADD CONSTRAINT problem_skills_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.problem_skills
    ADD CONSTRAINT problem_skills_problem_id_skill_id_key UNIQUE (problem_id, skill_id);
ALTER TABLE ONLY public.problems
    ADD CONSTRAINT problems_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.problems
    ADD CONSTRAINT problems_slug_key UNIQUE (slug);
ALTER TABLE ONLY public.reports
    ADD CONSTRAINT reports_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.reputation_events
    ADD CONSTRAINT reputation_events_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.reviews
    ADD CONSTRAINT reviews_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.reviews
    ADD CONSTRAINT reviews_team_id_reviewer_id_reviewee_id_key UNIQUE (team_id, reviewer_id, reviewee_id);
ALTER TABLE ONLY public.saved_problems
    ADD CONSTRAINT saved_problems_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.saved_problems
    ADD CONSTRAINT saved_problems_user_id_problem_id_key UNIQUE (user_id, problem_id);
ALTER TABLE ONLY public.showcase_images
    ADD CONSTRAINT showcase_images_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.showcases
    ADD CONSTRAINT showcases_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.showcases
    ADD CONSTRAINT showcases_team_id_key UNIQUE (team_id);
ALTER TABLE ONLY public.skills
    ADD CONSTRAINT skills_name_key UNIQUE (name);
ALTER TABLE ONLY public.skills
    ADD CONSTRAINT skills_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.skills
    ADD CONSTRAINT skills_slug_key UNIQUE (slug);
ALTER TABLE ONLY public.task_assignees
    ADD CONSTRAINT task_assignees_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.task_assignees
    ADD CONSTRAINT task_assignees_task_id_user_id_key UNIQUE (task_id, user_id);
ALTER TABLE ONLY public.tasks
    ADD CONSTRAINT tasks_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.team_invites
    ADD CONSTRAINT team_invites_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.team_invites
    ADD CONSTRAINT team_invites_team_id_invitee_id_key UNIQUE (team_id, invitee_id);
ALTER TABLE ONLY public.team_members
    ADD CONSTRAINT team_members_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.team_members
    ADD CONSTRAINT team_members_team_id_user_id_key UNIQUE (team_id, user_id);
ALTER TABLE ONLY public.teams
    ADD CONSTRAINT teams_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.teams
    ADD CONSTRAINT teams_slug_key UNIQUE (slug);
ALTER TABLE ONLY public.user_badges
    ADD CONSTRAINT user_badges_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.user_badges
    ADD CONSTRAINT user_badges_user_id_badge_id_key UNIQUE (user_id, badge_id);
ALTER TABLE ONLY public.user_embeddings
    ADD CONSTRAINT user_embeddings_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.user_embeddings
    ADD CONSTRAINT user_embeddings_user_id_key UNIQUE (user_id);
ALTER TABLE ONLY public.user_interests
    ADD CONSTRAINT user_interests_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.user_interests
    ADD CONSTRAINT user_interests_user_id_interest_id_key UNIQUE (user_id, interest_id);
ALTER TABLE ONLY public.user_looking_for
    ADD CONSTRAINT user_looking_for_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.user_looking_for
    ADD CONSTRAINT user_looking_for_user_id_looking_for_key UNIQUE (user_id, looking_for);
ALTER TABLE ONLY public.user_skills
    ADD CONSTRAINT user_skills_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.user_skills
    ADD CONSTRAINT user_skills_user_id_skill_id_key UNIQUE (user_id, skill_id);
ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_google_id_key UNIQUE (google_id);
ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);

-- --------------------------------------------------------------
--  INDEXES
--  Including the HNSW vector and GIN trigram indexes.
-- --------------------------------------------------------------

CREATE INDEX ix_ai_match_cache_user_id ON public.ai_match_cache USING btree (user_id);
CREATE INDEX ix_audit_logs_action_created ON public.audit_logs USING btree (action, created_at);
CREATE INDEX ix_audit_logs_actor_created ON public.audit_logs USING btree (actor_id, created_at);
CREATE INDEX ix_audit_logs_created_at ON public.audit_logs USING btree (created_at);
CREATE INDEX ix_auth_tokens_user_type ON public.auth_tokens USING btree (user_id, token_type);
CREATE INDEX ix_chat_messages_channel_created ON public.chat_messages USING btree (channel_id, created_at);
CREATE INDEX ix_comments_discussion_created ON public.comments USING btree (discussion_id, created_at);
CREATE INDEX ix_connections_addressee_status ON public.connections USING btree (addressee_id, status);
CREATE INDEX ix_discussions_problem_created ON public.discussions USING btree (problem_id, created_at);
CREATE INDEX ix_notifications_user_id ON public.notifications USING btree (user_id);
CREATE INDEX ix_notifications_user_unread ON public.notifications USING btree (user_id, is_read);
CREATE INDEX ix_problem_embeddings_hnsw ON public.problem_embeddings USING hnsw (embedding public.vector_cosine_ops);
CREATE INDEX ix_problems_domain ON public.problems USING btree (domain_id);
CREATE INDEX ix_problems_published_created ON public.problems USING btree (is_published, created_at);
CREATE INDEX ix_problems_status ON public.problems USING btree (status);
CREATE INDEX ix_problems_title_trgm ON public.problems USING gin (title public.gin_trgm_ops);
CREATE INDEX ix_reports_status ON public.reports USING btree (status);
CREATE INDEX ix_reports_status_created ON public.reports USING btree (status, created_at);
CREATE INDEX ix_reports_target ON public.reports USING btree (target_type, target_id);
CREATE INDEX ix_reputation_events_user_id ON public.reputation_events USING btree (user_id);
CREATE INDEX ix_reviews_reviewee ON public.reviews USING btree (reviewee_id);
CREATE INDEX ix_showcases_published_created ON public.showcases USING btree (is_published, created_at);
CREATE INDEX ix_tasks_team_status ON public.tasks USING btree (team_id, status);
CREATE INDEX ix_team_invites_invitee_status ON public.team_invites USING btree (invitee_id, status);
CREATE INDEX ix_teams_is_active ON public.teams USING btree (is_active);
CREATE INDEX ix_user_embeddings_hnsw ON public.user_embeddings USING hnsw (embedding public.vector_cosine_ops);
CREATE UNIQUE INDEX ix_users_email ON public.users USING btree (email);
CREATE INDEX ix_users_fullname_trgm ON public.users USING gin (full_name public.gin_trgm_ops);
CREATE INDEX ix_users_is_active ON public.users USING btree (is_active);
CREATE UNIQUE INDEX ix_users_username ON public.users USING btree (username);
CREATE INDEX ix_users_username_trgm ON public.users USING gin (username public.gin_trgm_ops);

-- --------------------------------------------------------------
--  FOREIGN KEYS
-- --------------------------------------------------------------

ALTER TABLE ONLY public.ai_match_cache
    ADD CONSTRAINT ai_match_cache_matched_problem_id_fkey FOREIGN KEY (matched_problem_id) REFERENCES public.problems(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.ai_match_cache
    ADD CONSTRAINT ai_match_cache_matched_user_id_fkey FOREIGN KEY (matched_user_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.ai_match_cache
    ADD CONSTRAINT ai_match_cache_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_actor_id_fkey FOREIGN KEY (actor_id) REFERENCES public.users(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.auth_tokens
    ADD CONSTRAINT auth_tokens_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.chat_channels
    ADD CONSTRAINT chat_channels_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);
ALTER TABLE ONLY public.chat_channels
    ADD CONSTRAINT chat_channels_team_id_fkey FOREIGN KEY (team_id) REFERENCES public.teams(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.chat_messages
    ADD CONSTRAINT chat_messages_channel_id_fkey FOREIGN KEY (channel_id) REFERENCES public.chat_channels(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.chat_messages
    ADD CONSTRAINT chat_messages_reply_to_id_fkey FOREIGN KEY (reply_to_id) REFERENCES public.chat_messages(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.chat_messages
    ADD CONSTRAINT chat_messages_sender_id_fkey FOREIGN KEY (sender_id) REFERENCES public.users(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.comment_votes
    ADD CONSTRAINT comment_votes_comment_id_fkey FOREIGN KEY (comment_id) REFERENCES public.comments(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.comment_votes
    ADD CONSTRAINT comment_votes_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.comments
    ADD CONSTRAINT comments_author_id_fkey FOREIGN KEY (author_id) REFERENCES public.users(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.comments
    ADD CONSTRAINT comments_discussion_id_fkey FOREIGN KEY (discussion_id) REFERENCES public.discussions(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.comments
    ADD CONSTRAINT comments_parent_id_fkey FOREIGN KEY (parent_id) REFERENCES public.comments(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.connections
    ADD CONSTRAINT connections_addressee_id_fkey FOREIGN KEY (addressee_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.connections
    ADD CONSTRAINT connections_requester_id_fkey FOREIGN KEY (requester_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.discussions
    ADD CONSTRAINT discussions_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.discussions
    ADD CONSTRAINT discussions_problem_id_fkey FOREIGN KEY (problem_id) REFERENCES public.problems(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.files
    ADD CONSTRAINT files_team_id_fkey FOREIGN KEY (team_id) REFERENCES public.teams(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.files
    ADD CONSTRAINT files_uploaded_by_fkey FOREIGN KEY (uploaded_by) REFERENCES public.users(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.join_requests
    ADD CONSTRAINT join_requests_reviewed_by_fkey FOREIGN KEY (reviewed_by) REFERENCES public.users(id);
ALTER TABLE ONLY public.join_requests
    ADD CONSTRAINT join_requests_team_id_fkey FOREIGN KEY (team_id) REFERENCES public.teams(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.join_requests
    ADD CONSTRAINT join_requests_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.message_reactions
    ADD CONSTRAINT message_reactions_message_id_fkey FOREIGN KEY (message_id) REFERENCES public.chat_messages(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.message_reactions
    ADD CONSTRAINT message_reactions_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.milestones
    ADD CONSTRAINT milestones_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);
ALTER TABLE ONLY public.milestones
    ADD CONSTRAINT milestones_team_id_fkey FOREIGN KEY (team_id) REFERENCES public.teams(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.notes
    ADD CONSTRAINT notes_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.notes
    ADD CONSTRAINT notes_team_id_fkey FOREIGN KEY (team_id) REFERENCES public.teams(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.problem_embeddings
    ADD CONSTRAINT problem_embeddings_problem_id_fkey FOREIGN KEY (problem_id) REFERENCES public.problems(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.problem_skills
    ADD CONSTRAINT problem_skills_problem_id_fkey FOREIGN KEY (problem_id) REFERENCES public.problems(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.problem_skills
    ADD CONSTRAINT problem_skills_skill_id_fkey FOREIGN KEY (skill_id) REFERENCES public.skills(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.problems
    ADD CONSTRAINT problems_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.problems
    ADD CONSTRAINT problems_domain_id_fkey FOREIGN KEY (domain_id) REFERENCES public.domains(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.reports
    ADD CONSTRAINT reports_reporter_id_fkey FOREIGN KEY (reporter_id) REFERENCES public.users(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.reports
    ADD CONSTRAINT reports_reviewed_by_fkey FOREIGN KEY (reviewed_by) REFERENCES public.users(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.reputation_events
    ADD CONSTRAINT reputation_events_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.reviews
    ADD CONSTRAINT reviews_reviewee_id_fkey FOREIGN KEY (reviewee_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.reviews
    ADD CONSTRAINT reviews_reviewer_id_fkey FOREIGN KEY (reviewer_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.reviews
    ADD CONSTRAINT reviews_team_id_fkey FOREIGN KEY (team_id) REFERENCES public.teams(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.saved_problems
    ADD CONSTRAINT saved_problems_problem_id_fkey FOREIGN KEY (problem_id) REFERENCES public.problems(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.saved_problems
    ADD CONSTRAINT saved_problems_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.showcase_images
    ADD CONSTRAINT showcase_images_showcase_id_fkey FOREIGN KEY (showcase_id) REFERENCES public.showcases(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.showcases
    ADD CONSTRAINT showcases_problem_id_fkey FOREIGN KEY (problem_id) REFERENCES public.problems(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.showcases
    ADD CONSTRAINT showcases_team_id_fkey FOREIGN KEY (team_id) REFERENCES public.teams(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.task_assignees
    ADD CONSTRAINT task_assignees_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.tasks(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.task_assignees
    ADD CONSTRAINT task_assignees_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.tasks
    ADD CONSTRAINT tasks_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.tasks
    ADD CONSTRAINT tasks_milestone_id_fkey FOREIGN KEY (milestone_id) REFERENCES public.milestones(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.tasks
    ADD CONSTRAINT tasks_team_id_fkey FOREIGN KEY (team_id) REFERENCES public.teams(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.team_invites
    ADD CONSTRAINT team_invites_invited_by_fkey FOREIGN KEY (invited_by) REFERENCES public.users(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.team_invites
    ADD CONSTRAINT team_invites_invitee_id_fkey FOREIGN KEY (invitee_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.team_invites
    ADD CONSTRAINT team_invites_team_id_fkey FOREIGN KEY (team_id) REFERENCES public.teams(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.team_members
    ADD CONSTRAINT team_members_team_id_fkey FOREIGN KEY (team_id) REFERENCES public.teams(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.team_members
    ADD CONSTRAINT team_members_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.teams
    ADD CONSTRAINT teams_problem_id_fkey FOREIGN KEY (problem_id) REFERENCES public.problems(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.user_badges
    ADD CONSTRAINT user_badges_badge_id_fkey FOREIGN KEY (badge_id) REFERENCES public.badges(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.user_badges
    ADD CONSTRAINT user_badges_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.user_embeddings
    ADD CONSTRAINT user_embeddings_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.user_interests
    ADD CONSTRAINT user_interests_interest_id_fkey FOREIGN KEY (interest_id) REFERENCES public.interests(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.user_interests
    ADD CONSTRAINT user_interests_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.user_looking_for
    ADD CONSTRAINT user_looking_for_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.user_skills
    ADD CONSTRAINT user_skills_skill_id_fkey FOREIGN KEY (skill_id) REFERENCES public.skills(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.user_skills
    ADD CONSTRAINT user_skills_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;
