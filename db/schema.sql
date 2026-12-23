create table commits (
  sha text primary key,
  position int not null unique,   -- 0 is the oldest commit
  message text not null,
  author text not null,
  committed_at timestamptz not null
);

create table owners (
  id serial primary key,
  name text not null unique
);

create table failure_groups (
  id serial primary key,
  signatures text[] not null,
  first_bad_commit text references commits(sha),
  status text not null default 'open' check (status in ('open', 'fixed', 'reopened')),
  owner_id int references owners(id),
  created_at timestamptz not null default now()
);

create table runs (
  id serial primary key,
  commit_sha text not null references commits(sha),
  status text not null default 'running' check (status in ('running', 'done', 'error')),
  total int not null,
  created_at timestamptz not null default now(),
  finished_at timestamptz
);

create table test_results (
  run_id int not null references runs(id),
  test_id text not null,
  status text not null check (status in ('pass', 'fail', 'hang', 'error')),
  seconds real not null,
  log_key text not null,
  trace_key text not null,
  signature text,
  diff_line int,
  group_id int references failure_groups(id),
  finished_at timestamptz not null default now(),
  primary key (run_id, test_id)
);

create table agent_reports (
  id serial primary key,
  group_id int not null references failure_groups(id),
  cause text not null,
  file text not null,
  line int not null,
  evidence jsonb not null,
  verdict text check (verdict in ('accepted', 'rejected')),
  created_at timestamptz not null default now()
);

insert into owners (name) values ('Ana Costa'), ('Ben Okafor'), ('Chen Wei');
