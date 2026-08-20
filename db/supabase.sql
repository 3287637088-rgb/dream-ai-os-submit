create extension if not exists pgcrypto;

create table if not exists dreams (
 id uuid primary key default gen_random_uuid(),
 dream_code text unique not null,
 user_id text,
 dream_text text not null,
 status text not null default 'SUBMITTED',
 risk_level text,
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now(),
 deleted_at timestamptz
);

create table if not exists consents (
 id uuid primary key default gen_random_uuid(),
 dream_id uuid not null references dreams(id) on delete cascade,
 public_consent boolean not null default false,
 ai_consent boolean not null default false,
 commercial_consent boolean not null default false,
 consent_version text not null,
 consented_at timestamptz not null default now()
);

create table if not exists moderation_reviews (
 id uuid primary key default gen_random_uuid(),
 dream_id uuid not null references dreams(id) on delete cascade,
 risk_level text not null,
 categories jsonb not null default '[]',
 privacy_flags jsonb not null default '[]',
 ai_recommendation text,
 human_decision text,
 reason text,
 reviewed_at timestamptz,
 created_at timestamptz not null default now()
);

create table if not exists stories (
 id uuid primary key default gen_random_uuid(),
 dream_id uuid not null references dreams(id) on delete cascade,
 version int not null default 1,
 title text, logline text, story text, mood text, visual_style text,
 created_at timestamptz not null default now()
);

create table if not exists storyboards (
 id uuid primary key default gen_random_uuid(),
 dream_id uuid not null references dreams(id) on delete cascade,
 version int not null default 1,
 payload jsonb not null,
 created_at timestamptz not null default now()
);

create table if not exists videos (
 id uuid primary key default gen_random_uuid(),
 dream_id uuid not null references dreams(id) on delete cascade,
 status text not null default 'GENERATING',
 video_url text, thumbnail_url text,
 generation_cost numeric(12,4) default 0,
 model_records jsonb not null default '[]',
 qa_result text,
 final_approval boolean not null default false,
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now()
);

create table if not exists social_posts (
 id uuid primary key default gen_random_uuid(),
 video_id uuid not null references videos(id) on delete cascade,
 platform text not null,
 post_id text,
 title text, caption text,
 status text not null default 'DRAFT',
 published_at timestamptz,
 metrics jsonb not null default '{}'
);

create table if not exists workflow_logs (
 id uuid primary key default gen_random_uuid(),
 dream_id uuid references dreams(id) on delete cascade,
 step text not null,
 status text not null,
 input_version text,
 output_version text,
 error_message text,
 created_at timestamptz not null default now()
);
