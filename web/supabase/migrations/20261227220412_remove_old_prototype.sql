-- Clears out the first prototype's tables. Does nothing on a new database.
drop table if exists public.users, public.button_mapping, public.event_log;
drop type if exists public.event_type;
