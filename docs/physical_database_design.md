# Physical Database Design

## 1. Database conventions

- Database: PostgreSQL
- Primary keys: `UUID DEFAULT gen_random_uuid()`
- Timestamps: `TIMESTAMPTZ`
- Flexible configuration: `JSONB`
- Status fields: `TEXT` with `CHECK` constraints
- Naming: `snake_case`
- All tables use `id UUID PRIMARY KEY` unless stated otherwise.

## 2. Table definitions

### A. Geography and data sources

**`states`**

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| name | VARCHAR(100) | NOT NULL, UNIQUE |
| code | VARCHAR(10) | NOT NULL, UNIQUE |
| region | VARCHAR(50) | NULL |

**`districts`**

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| state_id | UUID | FK → states.id, NOT NULL |
| name | VARCHAR(100) | NOT NULL |
| code | VARCHAR(20) | NULL |

Constraints: `UNIQUE(state_id, name)` and `UNIQUE(id, state_id)`. The second constraint supports composite foreign keys that ensure a district belongs to the selected state.

**`data_sources`**

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| source_name | VARCHAR(200) | NOT NULL |
| publisher | VARCHAR(200) | NULL |
| source_url | TEXT | NULL |
| reference_year | SMALLINT | NULL |
| publication_date | DATE | NULL |
| downloaded_at | TIMESTAMPTZ | NULL |
| notes | TEXT | NULL |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

**`regional_indicators`**

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| data_source_id | UUID | FK → data_sources.id, NOT NULL |
| state_id | UUID | FK → states.id, NOT NULL |
| district_id | UUID | NULL, FK → districts(id, state_id) |
| indicator_key | VARCHAR(100) | NOT NULL |
| indicator_value | NUMERIC(18,6) | NOT NULL |
| unit | VARCHAR(50) | NULL |
| reference_period | VARCHAR(50) | NULL |
| geography_level | TEXT | NOT NULL, CHECK: `state` or `district` |

Additional constraint:
- `geography_level = 'state'` requires `district_id IS NULL`.
- `geography_level = 'district'` requires `district_id IS NOT NULL`.

This prevents district-level observations from being accidentally stored as state-level observations.

### B. Candidates and enrollment

**`candidates`**

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| full_name | VARCHAR(200) | NOT NULL |
| phone_e164 | VARCHAR(20) | NULL |
| email | VARCHAR(255) | NULL |
| state_id | UUID | NULL, FK → states.id |
| district_id | UUID | NULL, composite FK → districts(id, state_id) |
| preferred_language | VARCHAR(10) | NOT NULL, DEFAULT `'en'` |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |
| updated_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

Constraint: if `district_id` is provided, `state_id` must also be provided and the district must belong to that state.

Do not make phone or email unique automatically. Shared contact details and imperfect source data can make that assumption unsafe. Add deduplication rules after inspecting the actual data.

**`programs`**

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| name | VARCHAR(200) | NOT NULL |
| description | TEXT | NULL |
| eligibility_rules | JSONB | NOT NULL, DEFAULT `'{}'` |
| is_demo | BOOLEAN | NOT NULL, DEFAULT TRUE |
| status | TEXT | NOT NULL, CHECK: `draft`, `active`, `paused`, `completed` |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

**`enrollments`**

This table represents a candidate's journey for a particular program. It does not mean the candidate has already completed registration.

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| candidate_id | UUID | FK → candidates.id, NOT NULL |
| program_id | UUID | FK → programs.id, NOT NULL |
| current_stage | TEXT | NOT NULL |
| stage_updated_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |
| updated_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

Allowed stages:

`identified`, `contacted`, `replied`, `interested`, `registered`, `docs_uploaded`, `verified`, `oriented`, `enrolled`, `dropped`.

Constraint: `UNIQUE(candidate_id, program_id)`.

MVP assumption: one journey per candidate per program. Re-entry after dropping out will need a separate attempt model if the coordinator requires it.

**`enrollment_history`**

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| enrollment_id | UUID | FK → enrollments.id, NOT NULL |
| from_stage | TEXT | NULL |
| to_stage | TEXT | NOT NULL |
| reason | TEXT | NULL |
| actor_type | TEXT | NOT NULL, CHECK: `system`, `admin`, `agent` |
| actor_user_id | UUID | NULL, FK → app_users.id |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

Every stage change should create a history record. `from_stage` is NULL for the initial stage.

### C. Targeting and campaigns

**`targeting_runs`**

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| program_id | UUID | FK → programs.id, NOT NULL |
| criteria | JSONB | NOT NULL, DEFAULT `'{}'` |
| result_summary | JSONB | NULL |
| status | TEXT | NOT NULL, CHECK: `pending`, `running`, `completed`, `failed` |
| created_by | UUID | NULL, FK → app_users.id |
| started_at | TIMESTAMPTZ | NULL |
| completed_at | TIMESTAMPTZ | NULL |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

**`campaigns`**

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| program_id | UUID | FK → programs.id, NOT NULL |
| targeting_run_id | UUID | NULL, FK → targeting_runs.id |
| name | VARCHAR(200) | NOT NULL |
| channel | TEXT | NOT NULL, CHECK: `whatsapp`, `email`, `sms` |
| status | TEXT | NOT NULL |
| approved_by | UUID | NULL, FK → app_users.id |
| approved_at | TIMESTAMPTZ | NULL |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |
| updated_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

Allowed campaign statuses: `draft`, `pending_approval`, `approved`, `running`, `paused`, `completed`, `cancelled`.

**`campaign_candidates`**

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| campaign_id | UUID | FK → campaigns.id, NOT NULL |
| candidate_id | UUID | FK → candidates.id, NOT NULL |
| enrollment_id | UUID | NULL, FK → enrollments.id |
| decision | TEXT | NOT NULL, CHECK: `pending`, `selected`, `excluded` |
| targeting_score | NUMERIC(6,5) | NULL, CHECK: between 0 and 1 |
| decision_reason | TEXT | NULL |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

Constraint: `UNIQUE(campaign_id, candidate_id)`.

The direct candidate reference matters: a candidate can be targeted before an enrollment record exists. When an enrollment is created, the optional `enrollment_id` can be populated. Backend validation must ensure that the candidate, enrollment, and campaign all refer to the correct program.

### D. Communication and consent

**`conversations`**

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| candidate_id | UUID | FK → candidates.id, NOT NULL |
| channel | TEXT | NOT NULL, CHECK: `whatsapp`, `email`, `sms`, `web` |
| external_thread_id | TEXT | NULL |
| status | TEXT | NOT NULL, CHECK: `open`, `closed`, `handed_off` |
| started_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |
| last_message_at | TIMESTAMPTZ | NULL |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

**`messages`**

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| conversation_id | UUID | FK → conversations.id, NOT NULL |
| campaign_candidate_id | UUID | NULL, FK → campaign_candidates.id |
| direction | TEXT | NOT NULL, CHECK: `inbound`, `outbound` |
| channel | TEXT | NOT NULL |
| body | TEXT | NOT NULL |
| status | TEXT | NOT NULL |
| provider_message_id | TEXT | NULL |
| error_detail | TEXT | NULL |
| sent_at | TIMESTAMPTZ | NULL |
| received_at | TIMESTAMPTZ | NULL |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

Allowed message statuses: `queued`, `sent`, `delivered`, `read`, `failed`, `received`.

A message's delivery status is separate from the candidate's enrollment stage.

**`consents`**

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| candidate_id | UUID | FK → candidates.id, NOT NULL |
| channel | TEXT | NOT NULL |
| purpose | VARCHAR(100) | NOT NULL |
| status | TEXT | NOT NULL, CHECK: `granted`, `revoked` |
| evidence_source | VARCHAR(100) | NULL |
| evidence_reference | TEXT | NULL |
| captured_at | TIMESTAMPTZ | NOT NULL |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

Treat consent records as append-only. A new grant or revocation creates a new record. Before sending, check the latest consent decision for the candidate, channel, and purpose.

### E. Analytics and users

**`events`**

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| event_type | VARCHAR(100) | NOT NULL |
| candidate_id | UUID | NULL, FK → candidates.id |
| campaign_id | UUID | NULL, FK → campaigns.id |
| actor_type | TEXT | NOT NULL, CHECK: `candidate`, `admin`, `system`, `agent` |
| source | VARCHAR(100) | NULL |
| idempotency_key | VARCHAR(200) | NULL |
| properties | JSONB | NOT NULL, DEFAULT `'{}'` |
| occurred_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

Use `idempotency_key` to prevent duplicate processing of retried provider webhooks. A unique constraint on `(source, idempotency_key)` can be used when both values are present.

**`app_users`**

| Column | Type | Constraint |
|---|---|---|
| id | UUID | PK |
| full_name | VARCHAR(200) | NOT NULL |
| email | VARCHAR(255) | NOT NULL, UNIQUE |
| role | TEXT | NOT NULL, CHECK: `admin`, `approver`, `operator` |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

## 3. Important indexes

Create indexes for common filters, joins, and lookups:

| Table | Index |
|---|---|
| candidates | `(state_id, district_id)` |
| candidates | `phone_e164` where not NULL, for lookup and deduplication |
| districts | `(state_id, name)` |
| regional_indicators | `(indicator_key, state_id, district_id)` |
| enrollments | `(candidate_id, program_id)` |
| enrollments | `(program_id, current_stage)` |
| enrollment_history | `(enrollment_id, created_at DESC)` |
| targeting_runs | `(program_id, created_at DESC)` |
| campaigns | `(program_id, status)` |
| campaign_candidates | `(campaign_id, decision)` |
| campaign_candidates | `(candidate_id)` |
| conversations | `(candidate_id, channel, status)` |
| messages | `(conversation_id, created_at)` |
| messages | Unique index on `provider_message_id` where not NULL |
| consents | `(candidate_id, channel, purpose, captured_at DESC)` |
| events | `(event_type, occurred_at DESC)` |
| events | Unique `(source, idempotency_key)` where both are not NULL |

## 4. Data integrity rules

1. Use foreign keys for relationships. Do not rely only on application-level checks.
2. Validate enrollment stage transitions in the backend against the approved funnel.
3. Insert an `enrollment_history` record whenever `current_stage` changes.
4. Validate that a campaign's program matches the associated enrollment's program.
5. Check consent before every live outbound message. An opt-out must prevent further sends for the relevant channel and purpose.
6. Keep inbound and outbound messages in the same `messages` table, distinguished by `direction`.
7. Keep message delivery state independent from enrollment state.
8. Avoid hard-deleting candidates, messages, consent records, and enrollment history. Use controlled retention or anonymization policies.
9. Store only the personal data needed for outreach and enrollment.
10. Preserve the source and reference period for every regional indicator. Never silently assign state-level data to districts.

## 5. Decisions to revisit after the MVP

- Whether candidates can re-enter a program after dropping out.
- Whether a candidate can have multiple active conversations on the same channel.
- Whether consent needs a separate evidence/audit table.
- Whether targeting scores should be versioned with the model and feature configuration.
- Whether multiple campaigns can contact the same candidate concurrently.

These are not blockers for the first implementation. Keep the MVP schema small enough to build and test.