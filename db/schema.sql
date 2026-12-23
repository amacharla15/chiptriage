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

create table runs (
  id serial primary key,
  commit_sha text not null references commits(sha),
  status text not null default 'running' check (status in ('running', 'grouping', 'done', 'error')),
  total int not null,
  created_at timestamptz not null default now(),
  finished_at timestamptz
);

create table failure_groups (
  id serial primary key,
  signatures text[] not null,
  first_bad_commit text not null references commits(sha),
  first_run_id int not null references runs(id),
  status text not null default 'open' check (status in ('open', 'fixed', 'reopened')),
  fixed_commit text references commits(sha),   -- the commit where it was seen to be fixed
  owner_id int references owners(id),
  created_at timestamptz not null default now()
);

create table test_results (
  run_id int not null references runs(id),
  test_id text not null,
  status text not null check (status in ('pass', 'fail', 'hang', 'error')),
  seconds real not null,
  log_key text not null,
  trace_key text not null,
  -- the rest is filled in for failed tests, once the whole run is finished
  signature text,
  diff_line int,                  -- first trace line that differs from the last pass
  pass_commit text references commits(sha),
  pass_trace_key text,
  first_bad_commit text references commits(sha),
  group_id int references failure_groups(id),
  finished_at timestamptz not null default now(),
  primary key (run_id, test_id)
);

create table agent_reports (
  id serial primary key,
  group_id int not null references failure_groups(id),
  commit_sha text not null references commits(sha),   -- the first bad commit it looked at
  status text not null default 'pending' check (status in ('pending', 'ready', 'failed')),
  cause text,
  file text,
  line int,
  evidence jsonb,
  rejected_lines int,     -- evidence lines thrown out because they are not in the log or traces
  error text,
  verdict text check (verdict in ('accepted', 'rejected')),
  created_at timestamptz not null default now()
);

create index on test_results (test_id, status);
create index on test_results (group_id);

insert into owners (name) values ('Ana Costa'), ('Ben Okafor'), ('Chen Wei');
