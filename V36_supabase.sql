create table if not exists public.ae_diagnostics (
 kind text not null, record_id text not null, payload jsonb not null,
 primary key(kind,record_id)
);
alter table public.ae_diagnostics enable row level security;
revoke all on public.ae_diagnostics from anon, authenticated;
grant select, insert, update, delete on public.ae_diagnostics to service_role;
