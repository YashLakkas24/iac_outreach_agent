-- IAC Outreach Agent - PostgreSQL schema
-- Apply to a new database with:
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f schema.sql
-- Requires PostgreSQL 13+ (gen_random_uuid()).
BEGIN;
CREATE EXTENSION IF NOT EXISTS pgcrypto;
-- -----------------------------------------------------------------------------
-- Shared timestamp trigger
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION set_updated_at() RETURNS TRIGGER AS $$ BEGIN NEW.updated_at = NOW();
RETURN NEW;
END;
$$ LANGUAGE plpgsql;
-- -----------------------------------------------------------------------------
-- Geography and source metadata
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS states (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(100) NOT NULL UNIQUE,
    code VARCHAR(10) NOT NULL UNIQUE,
    region VARCHAR(50)
);
CREATE TABLE IF NOT EXISTS districts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    state_id UUID NOT NULL REFERENCES states(id) ON DELETE RESTRICT,
    name VARCHAR(100) NOT NULL,
    code VARCHAR(20),
    CONSTRAINT uq_district_state_name UNIQUE (state_id, name),
    -- Supports composite FKs that ensure a district belongs to the chosen state.
    CONSTRAINT uq_district_id_state UNIQUE (id, state_id)
);
CREATE TABLE IF NOT EXISTS data_sources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_name VARCHAR(200) NOT NULL,
    publisher VARCHAR(200),
    source_url TEXT,
    reference_year SMALLINT CHECK (
        reference_year IS NULL
        OR reference_year BETWEEN 1900 AND 2200
    ),
    publication_date DATE,
    downloaded_at TIMESTAMPTZ,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS app_users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    role TEXT NOT NULL CHECK (role IN ('admin', 'approver', 'operator')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS regional_indicators (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    data_source_id UUID NOT NULL REFERENCES data_sources(id) ON DELETE RESTRICT,
    state_id UUID NOT NULL,
    district_id UUID,
    indicator_key VARCHAR(100) NOT NULL,
    indicator_value NUMERIC(18, 6) NOT NULL,
    unit VARCHAR(50),
    reference_period VARCHAR(50),
    geography_level TEXT NOT NULL CHECK (geography_level IN ('state', 'district')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_indicator_state FOREIGN KEY (state_id) REFERENCES states(id) ON DELETE RESTRICT,
    CONSTRAINT fk_indicator_district_state FOREIGN KEY (district_id, state_id) REFERENCES districts(id, state_id) ON DELETE RESTRICT,
    CONSTRAINT ck_indicator_geography CHECK (
        (
            geography_level = 'state'
            AND district_id IS NULL
        )
        OR (
            geography_level = 'district'
            AND district_id IS NOT NULL
        )
    )
);
-- -----------------------------------------------------------------------------
-- Programs, candidates, and enrollment funnel
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS programs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(200) NOT NULL,
    description TEXT,
    eligibility_rules JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_demo BOOLEAN NOT NULL DEFAULT TRUE,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (
        status IN ('draft', 'active', 'paused', 'completed')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS candidates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name VARCHAR(200) NOT NULL,
    phone_e164 VARCHAR(20),
    email VARCHAR(255),
    state_id UUID,
    district_id UUID,
    preferred_language VARCHAR(10) NOT NULL DEFAULT 'en',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_candidate_state FOREIGN KEY (state_id) REFERENCES states(id) ON DELETE RESTRICT,
    CONSTRAINT fk_candidate_district_state FOREIGN KEY (district_id, state_id) REFERENCES districts(id, state_id) ON DELETE RESTRICT,
    CONSTRAINT ck_candidate_district_requires_state CHECK (
        district_id IS NULL
        OR state_id IS NOT NULL
    )
);
CREATE TABLE IF NOT EXISTS enrollments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id UUID NOT NULL REFERENCES candidates(id) ON DELETE RESTRICT,
    program_id UUID NOT NULL REFERENCES programs(id) ON DELETE RESTRICT,
    current_stage TEXT NOT NULL DEFAULT 'identified' CHECK (
        current_stage IN (
            'identified',
            'contacted',
            'replied',
            'interested',
            'registered',
            'docs_uploaded',
            'verified',
            'oriented',
            'enrolled',
            'dropped'
        )
    ),
    stage_updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_enrollment_candidate_program UNIQUE (candidate_id, program_id),
    -- Supports composite references from enrollment_history and campaign_candidates.
    CONSTRAINT uq_enrollment_id_candidate UNIQUE (id, candidate_id)
);
CREATE TABLE IF NOT EXISTS enrollment_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    enrollment_id UUID NOT NULL REFERENCES enrollments(id) ON DELETE RESTRICT,
    from_stage TEXT CHECK (
        from_stage IS NULL
        OR from_stage IN (
            'identified',
            'contacted',
            'replied',
            'interested',
            'registered',
            'docs_uploaded',
            'verified',
            'oriented',
            'enrolled',
            'dropped'
        )
    ),
    to_stage TEXT NOT NULL CHECK (
        to_stage IN (
            'identified',
            'contacted',
            'replied',
            'interested',
            'registered',
            'docs_uploaded',
            'verified',
            'oriented',
            'enrolled',
            'dropped'
        )
    ),
    reason TEXT,
    actor_type TEXT NOT NULL CHECK (actor_type IN ('system', 'admin', 'agent')),
    actor_user_id UUID REFERENCES app_users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_admin_history_has_actor CHECK (
        actor_type <> 'admin'
        OR actor_user_id IS NOT NULL
    )
);
-- -----------------------------------------------------------------------------
-- Targeting and campaigns
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS targeting_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    program_id UUID NOT NULL REFERENCES programs(id) ON DELETE RESTRICT,
    criteria JSONB NOT NULL DEFAULT '{}'::jsonb,
    result_summary JSONB,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (
        status IN ('pending', 'running', 'completed', 'failed')
    ),
    created_by UUID REFERENCES app_users(id) ON DELETE
    SET NULL,
        started_at TIMESTAMPTZ,
        completed_at TIMESTAMPTZ,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT uq_targeting_run_id_program UNIQUE (id, program_id),
        CONSTRAINT ck_targeting_run_dates CHECK (
            completed_at IS NULL
            OR started_at IS NULL
            OR completed_at >= started_at
        )
);
CREATE TABLE IF NOT EXISTS campaigns (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    program_id UUID NOT NULL REFERENCES programs(id) ON DELETE RESTRICT,
    targeting_run_id UUID,
    name VARCHAR(200) NOT NULL,
    channel TEXT NOT NULL CHECK (channel IN ('whatsapp', 'email', 'sms')),
    status TEXT NOT NULL DEFAULT 'draft' CHECK (
        status IN (
            'draft',
            'pending_approval',
            'approved',
            'running',
            'paused',
            'completed',
            'cancelled'
        )
    ),
    approved_by UUID REFERENCES app_users(id) ON DELETE RESTRICT,
    approved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_campaign_targeting_run_program FOREIGN KEY (targeting_run_id, program_id) REFERENCES targeting_runs(id, program_id) ON DELETE RESTRICT,
    CONSTRAINT ck_campaign_approval_fields CHECK (
        status NOT IN ('approved', 'running', 'paused', 'completed')
        OR (
            approved_by IS NOT NULL
            AND approved_at IS NOT NULL
        )
    )
);
CREATE TABLE IF NOT EXISTS campaign_candidates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    campaign_id UUID NOT NULL REFERENCES campaigns(id) ON DELETE RESTRICT,
    candidate_id UUID NOT NULL REFERENCES candidates(id) ON DELETE RESTRICT,
    enrollment_id UUID,
    decision TEXT NOT NULL DEFAULT 'pending' CHECK (decision IN ('pending', 'selected', 'excluded')),
    targeting_score NUMERIC(6, 5) CHECK (
        targeting_score IS NULL
        OR targeting_score BETWEEN 0 AND 1
    ),
    decision_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_campaign_candidate UNIQUE (campaign_id, candidate_id),
    CONSTRAINT fk_campaign_candidate_enrollment FOREIGN KEY (enrollment_id, candidate_id) REFERENCES enrollments(id, candidate_id) ON DELETE RESTRICT
);
-- -----------------------------------------------------------------------------
-- Conversations, messages, and consent
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id UUID NOT NULL REFERENCES candidates(id) ON DELETE RESTRICT,
    channel TEXT NOT NULL CHECK (channel IN ('whatsapp', 'email', 'sms', 'web')),
    external_thread_id TEXT,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed', 'handed_off')),
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_message_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE RESTRICT,
    campaign_candidate_id UUID REFERENCES campaign_candidates(id) ON DELETE
    SET NULL,
        direction TEXT NOT NULL CHECK (direction IN ('inbound', 'outbound')),
        channel TEXT NOT NULL CHECK (channel IN ('whatsapp', 'email', 'sms', 'web')),
        body TEXT NOT NULL,
        status TEXT NOT NULL CHECK (
            status IN (
                'queued',
                'sent',
                'delivered',
                'read',
                'failed',
                'received'
            )
        ),
        provider_message_id TEXT,
        error_detail TEXT,
        sent_at TIMESTAMPTZ,
        received_at TIMESTAMPTZ,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT ck_message_direction_status CHECK (
            (
                direction = 'inbound'
                AND status = 'received'
            )
            OR (
                direction = 'outbound'
                AND status IN ('queued', 'sent', 'delivered', 'read', 'failed')
            )
        )
);
CREATE TABLE IF NOT EXISTS consents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id UUID NOT NULL REFERENCES candidates(id) ON DELETE RESTRICT,
    channel TEXT NOT NULL CHECK (channel IN ('whatsapp', 'email', 'sms')),
    purpose VARCHAR(100) NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('granted', 'revoked')),
    evidence_source VARCHAR(100),
    evidence_reference TEXT,
    captured_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
-- -----------------------------------------------------------------------------
-- Generic audit / analytics events
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_type VARCHAR(100) NOT NULL,
    candidate_id UUID REFERENCES candidates(id) ON DELETE
    SET NULL,
        campaign_id UUID REFERENCES campaigns(id) ON DELETE
    SET NULL,
        actor_type TEXT NOT NULL CHECK (
            actor_type IN ('candidate', 'admin', 'system', 'agent')
        ),
        source VARCHAR(100),
        idempotency_key VARCHAR(200),
        properties JSONB NOT NULL DEFAULT '{}'::jsonb,
        occurred_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
-- -----------------------------------------------------------------------------
-- Indexes
-- -----------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_candidates_state_district ON candidates (state_id, district_id);
CREATE INDEX IF NOT EXISTS idx_candidates_phone ON candidates (phone_e164)
WHERE phone_e164 IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_regional_indicators_lookup ON regional_indicators (indicator_key, state_id, district_id);
CREATE INDEX IF NOT EXISTS idx_enrollments_program_stage ON enrollments (program_id, current_stage);
CREATE INDEX IF NOT EXISTS idx_enrollment_history_timeline ON enrollment_history (enrollment_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_targeting_runs_program_created ON targeting_runs (program_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_campaigns_program_status ON campaigns (program_id, status);
CREATE INDEX IF NOT EXISTS idx_campaign_candidates_campaign_decision ON campaign_candidates (campaign_id, decision);
CREATE INDEX IF NOT EXISTS idx_campaign_candidates_candidate ON campaign_candidates (candidate_id);
CREATE INDEX IF NOT EXISTS idx_conversations_candidate_channel_status ON conversations (candidate_id, channel, status);
CREATE INDEX IF NOT EXISTS idx_messages_conversation_created ON messages (conversation_id, created_at);
CREATE UNIQUE INDEX IF NOT EXISTS uq_messages_channel_provider_id ON messages (channel, provider_message_id)
WHERE provider_message_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_consents_latest_lookup ON consents (
    candidate_id,
    channel,
    purpose,
    captured_at DESC,
    created_at DESC
);
CREATE INDEX IF NOT EXISTS idx_events_type_occurred ON events (event_type, occurred_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS uq_events_source_idempotency ON events (source, idempotency_key)
WHERE source IS NOT NULL
    AND idempotency_key IS NOT NULL;
-- -----------------------------------------------------------------------------
-- updated_at triggers
-- -----------------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_candidates_updated_at ON candidates;
CREATE TRIGGER trg_candidates_updated_at BEFORE
UPDATE ON candidates FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS trg_enrollments_updated_at ON enrollments;
CREATE TRIGGER trg_enrollments_updated_at BEFORE
UPDATE ON enrollments FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS trg_campaigns_updated_at ON campaigns;
CREATE TRIGGER trg_campaigns_updated_at BEFORE
UPDATE ON campaigns FOR EACH ROW EXECUTE FUNCTION set_updated_at();
-- Notes for application implementation:
-- 1. Update enrollments.current_stage and insert enrollment_history in one transaction.
-- 2. Validate allowed stage transitions in the backend.
-- 3. Before every outbound send, check the latest consent row for the candidate,
--    channel, and purpose. A latest status of 'revoked' blocks the send.
-- 4. Validate campaign/program/enrollment consistency in the backend.
-- 5. Keep provider webhook processing idempotent using events.source + idempotency_key.
-- 6. Do not interpret a message delivery status as an enrollment stage.
COMMIT;
CREATE TABLE IF NOT EXISTS district_segments (
    run_id UUID NOT NULL REFERENCES targeting_runs(id) ON DELETE CASCADE,
    district_id UUID NOT NULL REFERENCES districts(id) ON DELETE RESTRICT,
    impact_score NUMERIC(8, 5) NOT NULL CHECK (impact_score >= 0),
    cluster_id INTEGER NOT NULL,
    persona_label VARCHAR(100) NOT NULL,
    preferred_channel VARCHAR(30) NOT NULL CHECK (
        preferred_channel IN ('whatsapp', 'email', 'sms')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, district_id)
);
CREATE INDEX idx_district_segments_cluster ON district_segments(run_id, cluster_id);
create table if not exists campaign_contents(
    id UUID PRIMARY key default gen_random_uuid(),
    campaign_id UUID not null references campaign(id) on delete cascade,
    segment_id integer,
    personal_label varchar(100),
    language varchar (10) not null,
    content_type varchar(30) not NULL check(
        content_type IN(
            'message',
            'call_script',
            'poster_copy'
        )
    ),
    body text not null,
    variant_label varchar(50) not null,
    review_status varchar(20) not null default 'pending' check (
        review_status in ('pending', 'approved', 'rejected')
    ),
    create_at TIMESTAMPTZ not null default NOW(),
    constraint ck_campaign_content_segment_persona check (
        segment_id is not null
        or persona_label is not NULL
    ),
    constraint uq_campaign_content_variant unique(
        campaign_id,
        segment_id,
        persona_label,
        language,
        content_type,
        variant_label
    )
);
create index idx_campaign_contents_campaign on campaign_contents(campaign_id);
CREATE index idx_campaign_contents_ab_testing on campaign_contents(
    campaign_id,
    persona_label,
    language,
    content_type,
    variant_label
)