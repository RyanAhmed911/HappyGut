-- HappyGut: the personal layer (spec 003) in Postgres, so the app keeps its records across restarts.
-- Read and written by the backend's PostgresStore (services/api/src/happygut_api/db.py, SQLAlchemy models
-- mirror these tables and a test checks they match). Decision AR25 in docs/02-architecture.md.

-- Patients ------------------------------------------------------------------------------------------------
-- Test accounts sign in with the backend's own login, not Supabase Auth, so they have no auth.users row:
-- they are found by account_key instead, and keep their app-level id ("patient-nusrat") in public_id.
alter table core.patients alter column user_id drop not null;
alter table core.patients add column account_key text unique;
alter table core.patients add column public_id text unique;
alter table core.patients add constraint patients_have_a_login check (user_id is not null or account_key is not null);
alter table core.patients add column display_name text not null default '';
alter table core.patients add column reminder_time text not null default '22:30'
  check (reminder_time ~ '^([01][0-9]|2[0-3]):[0-5][0-9]$');
alter table core.patients add column data_version bigint not null default 0;  -- bumped on every change insights read

-- The October draft's medicines table was never written by any version of the app; the app's medicines have
-- text ids and a schedule (times, every N days, start), so it is replaced by core.medicines below.
drop table core.medications;

-- Diary ---------------------------------------------------------------------------------------------------
create table core.diary_days (
  patient_id   uuid not null references core.patients (id) on delete cascade,
  day          date not null,
  entry        jsonb not null,                 -- the stored DiaryEntry (diary.py), validated by the API first
  completed_at timestamptz not null,
  is_synthetic boolean not null default false,
  primary key (patient_id, day)
);

create table core.pending_foods (                -- foods added from meal checks, waiting for that night's diary
  patient_id uuid not null references core.patients (id) on delete cascade,
  day        date not null,
  foods      jsonb not null default '[]',
  primary key (patient_id, day)
);

create table core.stress_periods (
  patient_id uuid not null references core.patients (id) on delete cascade,
  id         text not null,
  type       text not null check (type in ('exam', 'work', 'family', 'fasting', 'travel', 'menstruation', 'other')),
  name       text not null check (length(name) between 1 and 60),
  start_day  date not null,
  end_day    date not null check (end_day >= start_day),
  primary key (patient_id, id)
);

create table core.period_decisions (            -- flares the person confirmed, rejected or entered by hand
  patient_id uuid primary key references core.patients (id) on delete cascade,
  confirmed  date[] not null default '{}',
  rejected   date[] not null default '{}',
  manual     jsonb not null default '[]'       -- [{"start": "2026-11-02", "end": null}, ...]
);

-- Body and care -------------------------------------------------------------------------------------------
create table core.weights (
  patient_id uuid not null references core.patients (id) on delete cascade,
  day        date not null,
  kg         numeric(5, 1) not null check (kg between 20 and 250),
  primary key (patient_id, day)
);

create table core.medicines (                    -- as entered by the person; HappyGut never advises on medicine
  patient_id uuid not null references core.patients (id) on delete cascade,
  id         text not null,
  position   integer not null,                 -- the order they were added in
  name       text not null check (length(name) between 1 and 60),
  times      text[] not null,
  every_days smallint not null default 1 check (every_days >= 1),
  start_day  date not null,
  note       text not null default '',
  primary key (patient_id, id)
);

create table core.doses_taken (
  patient_id  uuid not null,
  day         date not null,
  medicine_id text not null,
  time        text not null,
  primary key (patient_id, day, medicine_id, time),
  foreign key (patient_id, medicine_id) references core.medicines (patient_id, id) on delete cascade
);

create table core.appointments (
  patient_id uuid not null references core.patients (id) on delete cascade,
  id         text not null,
  kind       text not null check (kind in ('blood_test', 'stool_test', 'colonoscopy', 'imaging', 'doctor_visit', 'other')),
  day        date not null,
  time       text,
  note       text not null default '',
  primary key (patient_id, id)
);
create index appointments_by_day on core.appointments (patient_id, day);

-- Row-level security: patients only see their own rows; the backend (service_role) bypasses RLS --------------
alter table core.diary_days       enable row level security;
alter table core.pending_foods    enable row level security;
alter table core.stress_periods   enable row level security;
alter table core.period_decisions enable row level security;
alter table core.weights          enable row level security;
alter table core.medicines        enable row level security;
alter table core.doses_taken      enable row level security;
alter table core.appointments     enable row level security;

create policy "own diary" on core.diary_days
  for all to authenticated using (core.owns_patient(patient_id)) with check (core.owns_patient(patient_id));
create policy "own pending foods" on core.pending_foods
  for all to authenticated using (core.owns_patient(patient_id)) with check (core.owns_patient(patient_id));
create policy "own stress periods" on core.stress_periods
  for all to authenticated using (core.owns_patient(patient_id)) with check (core.owns_patient(patient_id));
create policy "own period decisions" on core.period_decisions
  for all to authenticated using (core.owns_patient(patient_id)) with check (core.owns_patient(patient_id));
create policy "own weights" on core.weights
  for all to authenticated using (core.owns_patient(patient_id)) with check (core.owns_patient(patient_id));
create policy "own medicines" on core.medicines
  for all to authenticated using (core.owns_patient(patient_id)) with check (core.owns_patient(patient_id));
create policy "own doses" on core.doses_taken
  for all to authenticated using (core.owns_patient(patient_id)) with check (core.owns_patient(patient_id));
create policy "own appointments" on core.appointments
  for all to authenticated using (core.owns_patient(patient_id)) with check (core.owns_patient(patient_id));

grant select, insert, update, delete on core.diary_days, core.pending_foods, core.stress_periods,
  core.period_decisions, core.weights, core.medicines, core.doses_taken, core.appointments to authenticated;
grant all on core.diary_days, core.pending_foods, core.stress_periods, core.period_decisions, core.weights,
  core.medicines, core.doses_taken, core.appointments to service_role;
