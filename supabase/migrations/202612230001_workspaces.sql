begin;
create role agentpulse_api login nosuperuser nocreatedb nocreaterole noinherit nobypassrls;
create schema agentpulse;
revoke all on schema agentpulse from public, anon, authenticated;
grant usage on schema agentpulse to agentpulse_api;
set local search_path = agentpulse, pg_catalog;
create function owner_id() returns uuid language sql stable security invoker
  set search_path = pg_catalog as $$ select nullif(current_setting('agentpulse.uid', true), '')::uuid $$;
revoke all on function owner_id() from public;
grant execute on function owner_id() to agentpulse_api;
create table profiles (
  owner uuid primary key default owner_id() references auth.users(id) on delete cascade,
  full_name text not null default '', dark boolean, onboarded boolean not null default false,
  provider text not null default 'ollama'
);
create table usage (
  owner uuid references auth.users(id) on delete cascade default owner_id(),
  day date default current_date, calls integer not null, primary key(owner,day)
);
create table fault_plans (
    trace_id TEXT, config TEXT NOT NULL,
    owner uuid default owner_id() references auth.users(id) on delete cascade,
    rowid bigint generated always as identity,
    primary key(owner,trace_id)
);
create table local_runs (
    trace_id TEXT, task TEXT NOT NULL, model TEXT NOT NULL,
    request_id TEXT, reused TEXT NOT NULL,
    owner uuid default owner_id() references auth.users(id) on delete cascade,
    rowid bigint generated always as identity,
    primary key(owner,trace_id)
);
create table agents (
    id TEXT, name TEXT, role TEXT,
    owner uuid default owner_id() references auth.users(id) on delete cascade,
    rowid bigint generated always as identity,
    primary key(owner,id)
);
create table workflows (
    id TEXT, label TEXT, scenario TEXT, environment TEXT,
    created_at TEXT, status TEXT, retry_of TEXT, retry_agent TEXT,
    owner uuid default owner_id() references auth.users(id) on delete cascade,
    rowid bigint generated always as identity,
    primary key(owner,id)
);
create table executions (
    trace_id TEXT, span_id TEXT, workflow_id TEXT, parent_span_id TEXT,
    agent_id TEXT, status TEXT, start_at TEXT, end_at TEXT, duration_ms INTEGER,
    input_tokens INTEGER, output_tokens INTEGER, estimated_cost double precision,
    error_message TEXT, input TEXT, output TEXT, environment TEXT,
    owner uuid default owner_id() references auth.users(id) on delete cascade,
    rowid bigint generated always as identity,
    primary key(owner,trace_id,span_id)
);
create table telemetry (
    event_id TEXT, trace_id TEXT, timestamp TEXT, environment TEXT, payload TEXT,
    owner uuid default owner_id() references auth.users(id) on delete cascade,
    rowid bigint generated always as identity,
    primary key(owner,event_id)
);
create table incidents (
    id TEXT, trace_id TEXT, span_id TEXT, agent_id TEXT, timestamp TEXT,
    category TEXT, severity TEXT, message TEXT, root_cause TEXT, action TEXT,
    status TEXT, environment TEXT,
    owner uuid default owner_id() references auth.users(id) on delete cascade,
    rowid bigint generated always as identity,
    primary key(owner,id)
);
alter table local_runs add unique(owner,request_id);
alter table workflows add foreign key(owner,retry_of) references workflows(owner,id);
alter table local_runs add foreign key(owner,trace_id) references workflows(owner,id) on delete cascade;
alter table fault_plans add foreign key(owner,trace_id) references local_runs(owner,trace_id) on delete cascade;
alter table executions add foreign key(owner,workflow_id) references workflows(owner,id) on delete cascade;
alter table executions add foreign key(owner,agent_id) references agents(owner,id);
alter table incidents add foreign key(owner,trace_id,span_id) references executions(owner,trace_id,span_id) on delete cascade;

CREATE INDEX execution_environment_time ON executions(owner,environment, start_at);
CREATE INDEX executions_workflow_time ON executions(owner,workflow_id, start_at);
CREATE INDEX events_trace_time ON telemetry(owner,trace_id, timestamp);
CREATE INDEX events_environment_time ON telemetry(owner,environment, timestamp);
CREATE INDEX incidents_environment_time ON incidents(owner,environment, timestamp);
CREATE INDEX workflows_environment_time ON workflows(owner,environment, created_at);

do $$
declare t text;
begin
 foreach t in array array['profiles','agents','workflows','local_runs','fault_plans','executions','telemetry','incidents','usage'] loop
   execute format('alter table %I enable row level security', t);
   execute format('alter table %I force row level security', t);
   execute format('revoke all on %I from public, anon, authenticated', t);
   execute format('grant select, insert, update on %I to agentpulse_api', t);
   execute format('create policy own_read on %I for select to agentpulse_api using (owner = owner_id())', t);
   execute format('create policy own_add on %I for insert to agentpulse_api with check (owner = owner_id())', t);
   execute format('create policy own_edit on %I for update to agentpulse_api using (owner = owner_id()) with check (owner = owner_id())', t);
   execute format('create policy own_delete on %I for delete to agentpulse_api using (owner = owner_id())', t);
 end loop;
end $$;
grant delete on workflows, incidents, telemetry, executions, local_runs, fault_plans to agentpulse_api;
revoke update on telemetry, agents, local_runs, fault_plans from agentpulse_api;
commit;
