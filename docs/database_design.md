# Database Design

**Project:** IAC Outreach Agent  
**Database:** PostgreSQL  
**Design version:** 0.1  
**Status:** Initial conceptual design

## 1. Objective

Design a relational database for the Automated Outreach & Enrollment Agent MVP.

The database must support:

- Candidate and geographical data management.
- Regional indicator storage and data provenance.
- Program and enrollment management.
- Targeting and campaign management.
- Inbound and outbound communication.
- Consent and opt-out management.
- Candidate enrollment state transitions.
- Analytics and audit events.

The initial implementation will use PostgreSQL in a modular application architecture.

## 2. Database Entities

### 2.1 Geography and Data Management

| Table | Responsibility |
|---|---|
| states | Stores the 15 proposed Indian states. |
| districts | Stores districts belonging to each state. |
| data_sources | Stores information about original datasets and their publishers. |
| regional_indicators | Stores demographic, education, employment, skill and connectivity indicators. |

### 2.2 Candidate and Enrollment Management

| Table | Responsibility |
|---|---|
| candidates | Stores candidate information and geographical association. |
| programs | Stores program details, eligibility configuration and demo status. |
| enrollments | Connects candidates to programs and stores their current enrollment stage. |
| enrollment_history | Records every enrollment state transition. |

A candidate may participate in multiple programs. Therefore, enrollment status belongs to the enrollment record rather than the candidate record.

### 2.3 Targeting and Campaign Management

| Table | Responsibility |
|---|---|
| targeting_runs | Records targeting executions, configurations and outcomes. |
| campaigns | Stores campaign details, program association and approval status. |
| campaign_candidates | Records candidate/enrollment inclusion or exclusion in a campaign. |

Targeting decisions must preserve their reasoning so that administrators can understand why candidates were selected or excluded.

### 2.4 Communication Management

| Table | Responsibility |
|---|---|
| conversations | Stores communication sessions associated with candidates. |
| messages | Stores inbound and outbound messages and their delivery statuses. |
| consents | Stores channel-specific communication permissions and opt-outs. |

Message delivery status must remain independent of enrollment status.

### 2.5 Analytics and Administration

| Table | Responsibility |
|---|---|
| events | Stores application, campaign, communication and analytics events. |
| app_users | Stores authorized administrators and operators. |

## 3. Entity Relationships

```mermaid
erDiagram
    STATES ||--o{ DISTRICTS : contains
    STATES ||--o{ CANDIDATES : locates
    DISTRICTS ||--o{ CANDIDATES : locates

    DATA_SOURCES ||--o{ REGIONAL_INDICATORS : provides
    STATES ||--o{ REGIONAL_INDICATORS : has
    DISTRICTS ||--o{ REGIONAL_INDICATORS : has

    CANDIDATES ||--o{ ENROLLMENTS : applies
    PROGRAMS ||--o{ ENROLLMENTS : receives
    ENROLLMENTS ||--o{ ENROLLMENT_HISTORY : records

    PROGRAMS ||--o{ TARGETING_RUNS : targets
    TARGETING_RUNS ||--o{ CAMPAIGNS : informs
    PROGRAMS ||--o{ CAMPAIGNS : promotes

    CAMPAIGNS ||--o{ CAMPAIGN_CANDIDATES : contains
    ENROLLMENTS ||--o{ CAMPAIGN_CANDIDATES : participates

    CANDIDATES ||--o{ CONVERSATIONS : participates
    CONVERSATIONS ||--o{ MESSAGES : contains
    CANDIDATES ||--o{ CONSENTS : grants

    APP_USERS ||--o{ CAMPAIGNS : approves
    APP_USERS ||--o{ ENROLLMENT_HISTORY : performs
    APP_USERS ||--o{ EVENTS : triggers
```

## 4. Important Table Attributes

### candidates
- id (UUID, Primary Key)
- full_name
- phone
- email
- state_id (Foreign Key)
- district_id (Foreign Key)
- preferred_language
- created_at
- updated_at

### programs
- id (UUID, Primary Key)
- name
- description
- eligibility_rules (JSONB)
- is_demo
- status
- created_at

### enrollments
- id (UUID, Primary Key)
- candidate_id (Foreign Key)
- program_id (Foreign Key)
- current_stage
- created_at
- updated_at

Unique constraint: candidate_id + program_id.

### enrollment_history
- id (UUID, Primary Key)
- enrollment_id (Foreign Key)
- from_stage
- to_stage
- reason
- actor_user_id (Foreign Key, nullable for system actions)
- created_at

### data_sources
- id (UUID, Primary Key)
- source_name
- publisher
- source_url
- reference_year
- publication_date
- downloaded_at
- description

### regional_indicators
- id (UUID, Primary Key)
- data_source_id (Foreign Key)
- state_id (Foreign Key)
- district_id (Foreign Key, nullable)
- indicator_name
- indicator_value
- unit
- reference_period
- geography_level
- created_at

### targeting_runs
- id (UUID, Primary Key)
- program_id (Foreign Key)
- configuration (JSONB)
- status
- started_at
- completed_at
**`district_segments`**

| Column | Type | Constraint |
|---|---|---|
| run_id | UUID | FK → targeting_runs.id, NOT NULL |
| district_id | UUID | FK → districts.id, NOT NULL |
| impact_score | NUMERIC(8,5) | NOT NULL, CHECK >= 0 |
| cluster_id | INTEGER | NOT NULL |
| persona_label | VARCHAR(100) | NOT NULL |
| preferred_channel | VARCHAR(30) | NOT NULL |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

Primary key: `PRIMARY KEY(run_id, district_id)`.

`preferred_channel` stores the configured MVP channel default for
the district segment. It is not an individual candidate preference
or consent record.

The current default is configured in `config/channel_policy.yaml`.

The actual campaign channel is stored in `campaigns.channel`.
Candidate-level channel consent must be checked before dispatch.
### campaigns
- id (UUID, Primary Key)
- program_id (Foreign Key)
- targeting_run_id (Foreign Key)
- name
- status
- approved_by (Foreign Key, nullable)
- approved_at
- created_at

### campaign_candidates
- id (UUID, Primary Key)
- campaign_id (Foreign Key)
- enrollment_id (Foreign Key)
- decision
- reason
- targeting_score
- created_at

### conversations
- id (UUID, Primary Key)
- candidate_id (Foreign Key)
- channel
- status
- created_at
- updated_at

### messages
- id (UUID, Primary Key)
- conversation_id (Foreign Key)
- campaign_candidate_id (Foreign Key, nullable)
- direction
- channel
- body
- status
- provider_message_id
- created_at

### consents
- id (UUID, Primary Key)
- candidate_id (Foreign Key)
- channel
- purpose
- status
- captured_at
- revoked_at

### events
- id (UUID, Primary Key)
- event_type
- candidate_id (Foreign Key, nullable)
- campaign_id (Foreign Key, nullable)
- occurred_at
- properties (JSONB)

### app_users
- id (UUID, Primary Key)
- name
- email
- role
- created_at

## 5. Important Database Rules

1. Use UUID primary keys for major entities.
2. Enforce foreign-key relationships.
3. Prevent duplicate enrollments for the same candidate and program in the initial MVP.
4. Validate enrollment transitions through backend business logic.
5. Record every enrollment transition in enrollment_history.
6. Keep message delivery status separate from candidate enrollment status.
7. Store consent separately for each communication channel and purpose.
8. Preserve source, reference period and geographical granularity for every regional indicator.
9. Use JSONB for flexible configurations and event properties, not as a replacement for relational tables.
10. Avoid collecting unnecessary sensitive candidate information.

## 6. Enrollment State Model

The initial funnel is:

identified → contacted → replied → interested → registered → docs_uploaded → verified → oriented → enrolled

A candidate may enter dropped from an applicable active stage.

The backend validates every transition and stores its history.

An LLM may interpret candidate messages and recommend an action, but it cannot directly modify enrollment state.

## 7. Communication Status Model

Message status and enrollment status are separate.

Example:

Candidate enrollment stage: contacted

Message delivery status:
- sent
- delivered
- failed
- read

A failed delivery must not be treated as a successful contact.

## 8. Data Integrity and Security

- Use database constraints and foreign keys.
- Use indexes on frequently queried foreign keys and filtering columns.
- Store credentials outside source control.
- Restrict administrative operations through authentication and authorization.
- Maintain an audit trail for important operations.
- Minimize personal information stored in the database.
- Enforce opt-out restrictions before communication dispatch.

## 9. Future Extensions

The schema should allow future additions such as:

- Multiple communication providers.
- Additional Indian states and districts.
- More demonstration and official programs.
- Background job tracking.
- Document verification metadata.
- Advanced targeting and segmentation.
- Additional analytics events.

These extensions should not require redesigning the core candidate and enrollment relationship.
