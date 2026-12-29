create table if not exists leads (
  domain text primary key, url text, name text, city text, status text, reason text,
  emails jsonb default '[]', phones jsonb default '[]', address text, source text,
  flags jsonb default '[]', checked_at text,
  stage text, google jsonb, score int, rating int default 0, notes text default '', hidden boolean default false,
  created_at timestamptz default now());
create table if not exists partners (kind text, value text, primary key (kind, value));
create table if not exists search_progress (city text primary key, cycle int, nxt int, saved text);
create table if not exists google_checks (
  id bigint generated always as identity primary key, domain text, at timestamptz default now(),
  seconds real, cost_inr real default 0);
-- no public access: only the secret key on your computer can read or write
alter table leads enable row level security;
alter table partners enable row level security;
alter table search_progress enable row level security;
alter table google_checks enable row level security;
