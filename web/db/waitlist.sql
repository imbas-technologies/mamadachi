-- People who asked to hear about Mamadachi. Run once in the Supabase SQL editor.
create table public.waitlist (
  email text primary key check (email = lower(email) and email ~ '^[^\s@]+@[^\s@]+\.[^\s@]+$' and length(email) <= 254),
  wants_to_test boolean not null default false,
  created_at timestamptz not null default now()
);

-- Only the server function, which uses the secret key, may touch this.
alter table public.waitlist enable row level security;
revoke all on public.waitlist from anon, authenticated;
grant select, insert, update, delete on public.waitlist to service_role;
