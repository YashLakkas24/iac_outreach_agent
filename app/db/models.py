"""SQLAlchemy 2.x ORM models. Alembic migrations manage the database schema."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from sqlalchemy import MetaData

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    # Check constraints are explicitly named where needed; unnamed checks use PostgreSQL defaults.
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class State(Base):
    __tablename__ = "states"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)
    region: Mapped[str | None] = mapped_column(String(50))


class District(Base):
    __tablename__ = "districts"
    __table_args__ = (
        UniqueConstraint("state_id", "name", name="uq_district_state_name"),
        UniqueConstraint("id", "state_id", name="uq_district_id_state"),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    state_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("states.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str | None] = mapped_column(String(20))


class DataSource(Base):
    __tablename__ = "data_sources"
    __table_args__ = (
        CheckConstraint(
            "reference_year IS NULL OR reference_year BETWEEN 1900 AND 2200"
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    publisher: Mapped[str | None] = mapped_column(String(200))
    source_url: Mapped[str | None] = mapped_column(Text)
    reference_year: Mapped[int | None] = mapped_column(SmallInteger)
    publication_date: Mapped[date | None] = mapped_column(Date)
    downloaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AppUser(Base):
    __tablename__ = "app_users"
    __table_args__ = (CheckConstraint("role IN ('admin', 'approver', 'operator')"),)
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class RegionalIndicator(Base):
    __tablename__ = "regional_indicators"
    __table_args__ = (
        ForeignKeyConstraint(
            ["district_id", "state_id"],
            ["districts.id", "districts.state_id"],
            ondelete="RESTRICT",
            name="fk_indicator_district_state",
        ),
        CheckConstraint("geography_level IN ('state', 'district')"),
        CheckConstraint(
            "(geography_level = 'state' AND district_id IS NULL) OR (geography_level = 'district' AND district_id IS NOT NULL)",
            name="ck_indicator_geography",
        ),
        Index(
            "idx_regional_indicators_lookup", "indicator_key", "state_id", "district_id"
        ),
        Index(
            "uq_regional_indicator_state_period",
            "data_source_id",
            "state_id",
            "indicator_key",
            text("COALESCE(reference_period, '')"),
            unique=True,
            postgresql_where=text("geography_level = 'state'"),
        ),
        Index(
            "uq_regional_indicator_district_period",
            "data_source_id",
            "district_id",
            "indicator_key",
            text("COALESCE(reference_period, '')"),
            unique=True,
            postgresql_where=text("geography_level = 'district'"),
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    data_source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("data_sources.id", ondelete="RESTRICT"),
        nullable=False,
    )
    state_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("states.id", ondelete="RESTRICT"), nullable=False
    )
    district_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    indicator_key: Mapped[str] = mapped_column(String(100), nullable=False)
    indicator_value: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    unit: Mapped[str | None] = mapped_column(String(50))
    reference_period: Mapped[str | None] = mapped_column(String(50))
    geography_level: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Program(Base):
    __tablename__ = "programs"
    __table_args__ = (
        CheckConstraint("status IN ('draft', 'active', 'paused', 'completed')"),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    eligibility_rules: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb"), nullable=False
    )
    is_demo: Mapped[bool] = mapped_column(
        Boolean, server_default=text("true"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        Text, server_default=text("'draft'"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Candidate(Base):
    __tablename__ = "candidates"
    __table_args__ = (
        ForeignKeyConstraint(
            ["district_id", "state_id"],
            ["districts.id", "districts.state_id"],
            ondelete="RESTRICT",
            name="fk_candidate_district_state",
        ),
        CheckConstraint(
            "district_id IS NULL OR state_id IS NOT NULL",
            name="ck_candidate_district_requires_state",
        ),
        Index("idx_candidates_state_district", "state_id", "district_id"),
        Index(
            "idx_candidates_phone",
            "phone_e164",
            postgresql_where=text("phone_e164 IS NOT NULL"),
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone_e164: Mapped[str | None] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(255))
    state_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("states.id", ondelete="RESTRICT")
    )
    district_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    preferred_language: Mapped[str] = mapped_column(
        String(10), server_default=text("'en'"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint(
            "candidate_id", "program_id", name="uq_enrollment_candidate_program"
        ),
        UniqueConstraint("id", "candidate_id", name="uq_enrollment_id_candidate"),
        CheckConstraint(
            "current_stage IN ('identified','contacted','replied','interested','registered','docs_uploaded','verified','oriented','enrolled','dropped')"
        ),
        Index("idx_enrollments_program_stage", "program_id", "current_stage"),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("candidates.id", ondelete="RESTRICT"),
        nullable=False,
    )
    program_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("programs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    current_stage: Mapped[str] = mapped_column(
        Text, server_default=text("'identified'"), nullable=False
    )
    stage_updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class EnrollmentHistory(Base):
    __tablename__ = "enrollment_history"
    __table_args__ = (
        CheckConstraint(
            "from_stage IS NULL OR from_stage IN ('identified','contacted','replied','interested','registered','docs_uploaded','verified','oriented','enrolled','dropped')"
        ),
        CheckConstraint(
            "to_stage IN ('identified','contacted','replied','interested','registered','docs_uploaded','verified','oriented','enrolled','dropped')"
        ),
        CheckConstraint("actor_type IN ('system','admin','agent')"),
        CheckConstraint(
            "actor_type <> 'admin' OR actor_user_id IS NOT NULL",
            name="ck_admin_history_has_actor",
        ),
        Index("idx_enrollment_history_timeline", "enrollment_id", "created_at"),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    enrollment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("enrollments.id", ondelete="RESTRICT"),
        nullable=False,
    )
    from_stage: Mapped[str | None] = mapped_column(Text)
    to_stage: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    actor_type: Mapped[str] = mapped_column(Text, nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TargetingRun(Base):
    __tablename__ = "targeting_runs"
    __table_args__ = (
        UniqueConstraint("id", "program_id", name="uq_targeting_run_id_program"),
        CheckConstraint("status IN ('pending','running','completed','failed')"),
        CheckConstraint(
            "completed_at IS NULL OR started_at IS NULL OR completed_at >= started_at"
        ),
        Index("idx_targeting_runs_program_created", "program_id", "created_at"),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    program_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("programs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    criteria: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb"), nullable=False
    )
    result_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(
        Text, server_default=text("'pending'"), nullable=False
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="SET NULL")
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Campaign(Base):
    __tablename__ = "campaigns"
    __table_args__ = (
        ForeignKeyConstraint(
            ["targeting_run_id", "program_id"],
            ["targeting_runs.id", "targeting_runs.program_id"],
            ondelete="RESTRICT",
            name="fk_campaign_targeting_run_program",
        ),
        CheckConstraint("channel IN ('whatsapp', 'email', 'sms', 'voice')"),
        CheckConstraint(
            "status IN ('draft','pending_approval','approved','running','paused','completed','cancelled')"
        ),
        CheckConstraint(
            "status NOT IN ('approved','running','paused','completed') OR (approved_by IS NOT NULL AND approved_at IS NOT NULL)",
            name="ck_campaign_approval_fields",
        ),
        Index("idx_campaigns_program_status", "program_id", "status"),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    program_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("programs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    targeting_run_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    channel: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        Text, server_default=text("'draft'"), nullable=False
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT")
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class CampaignCandidate(Base):
    __tablename__ = "campaign_candidates"
    __table_args__ = (
        UniqueConstraint("campaign_id", "candidate_id", name="uq_campaign_candidate"),
        ForeignKeyConstraint(
            ["enrollment_id", "candidate_id"],
            ["enrollments.id", "enrollments.candidate_id"],
            ondelete="RESTRICT",
            name="fk_campaign_candidate_enrollment",
        ),
        CheckConstraint("decision IN ('pending','selected','excluded')"),
        CheckConstraint("targeting_score IS NULL OR targeting_score BETWEEN 0 AND 1"),
        Index("idx_campaign_candidates_campaign_decision", "campaign_id", "decision"),
        Index("idx_campaign_candidates_candidate", "candidate_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    campaign_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("campaigns.id", ondelete="RESTRICT"),
        nullable=False,
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("candidates.id", ondelete="RESTRICT"),
        nullable=False,
    )
    enrollment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    decision: Mapped[str] = mapped_column(
        Text, server_default=text("'pending'"), nullable=False
    )
    targeting_score: Mapped[Decimal | None] = mapped_column(Numeric(6, 5))
    decision_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (
        CheckConstraint("channel IN ('whatsapp','email','sms','voice','web')"),
        CheckConstraint("status IN ('open','closed','handed_off')"),
        Index(
            "idx_conversations_candidate_channel_status",
            "candidate_id",
            "channel",
            "status",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("candidates.id", ondelete="RESTRICT"),
        nullable=False,
    )
    channel: Mapped[str] = mapped_column(Text, nullable=False)
    external_thread_id: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        Text, server_default=text("'open'"), nullable=False
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint("channel IN ('whatsapp','email','sms','voice','web')"),
        CheckConstraint("direction IN ('inbound','outbound')"),
        CheckConstraint(
            "status IN ('queued','sent','delivered','read','failed','received')"
        ),
        CheckConstraint(
            "(direction = 'inbound' AND status = 'received') OR (direction = 'outbound' AND status IN ('queued','sent','delivered','read','failed'))",
            name="ck_message_direction_status",
        ),
        Index("idx_messages_conversation_created", "conversation_id", "created_at"),
        Index(
            "uq_messages_channel_provider_id",
            "channel",
            "provider",
            "provider_message_id",
            unique=True,
            postgresql_where=text("provider_message_id IS NOT NULL"),
        ),
    )
    provider: Mapped[str] = mapped_column(
        String(50),
        server_default=text("'stub'"),
        nullable=False,
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("conversations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    campaign_candidate_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("campaign_candidates.id", ondelete="SET NULL")
    )
    direction: Mapped[str] = mapped_column(Text, nullable=False)
    channel: Mapped[str] = mapped_column(Text, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    provider_message_id: Mapped[str | None] = mapped_column(Text)
    error_detail: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Consent(Base):
    __tablename__ = "consents"
    __table_args__ = (
        CheckConstraint("channel IN ('whatsapp','email','sms','voice')"),
        CheckConstraint("status IN ('granted','revoked')"),
        Index(
            "idx_consents_latest_lookup",
            "candidate_id",
            "channel",
            "purpose",
            "captured_at",
            "created_at",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("candidates.id", ondelete="RESTRICT"),
        nullable=False,
    )
    channel: Mapped[str] = mapped_column(Text, nullable=False)
    purpose: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_source: Mapped[str | None] = mapped_column(String(100))
    evidence_reference: Mapped[str | None] = mapped_column(Text)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("actor_type IN ('candidate','admin','system','agent')"),
        Index("idx_events_type_occurred", "event_type", "occurred_at"),
        Index(
            "uq_events_source_idempotency",
            "source",
            "idempotency_key",
            unique=True,
            postgresql_where=text("source IS NOT NULL AND idempotency_key IS NOT NULL"),
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    candidate_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("candidates.id", ondelete="SET NULL")
    )
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("campaigns.id", ondelete="SET NULL")
    )
    actor_type: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str | None] = mapped_column(String(100))
    idempotency_key: Mapped[str | None] = mapped_column(String(200))
    properties: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb"), nullable=False
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class DistrictSegment(Base):
    __tablename__ = "district_segments"

    __table_args__ = (
        CheckConstraint("impact_score >= 0"),
        CheckConstraint(
            "preferred_channel IN ('whatsapp', 'email', 'sms', 'voice')",
            name="ck_district_segments_preferred_channel",
        ),
        Index(
            "idx_district_segments_cluster",
            "run_id",
            "cluster_id",
        ),
    )

    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("targeting_runs.id", ondelete="CASCADE"),
        primary_key=True,
    )

    district_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("districts.id", ondelete="RESTRICT"),
        primary_key=True,
    )

    impact_score: Mapped[Decimal] = mapped_column(
        Numeric(8, 5),
        nullable=False,
    )

    cluster_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    persona_label: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    preferred_channel: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class DistrictAlias(Base):
    __tablename__ = "district_aliases"

    __table_args__ = (
        CheckConstraint(
            "length(btrim(alias)) > 0",
            name="ck_district_alias_nonempty",
        ),
        CheckConstraint(
            "length(btrim(source)) > 0",
            name="ck_district_alias_source_nonempty",
        ),
        Index(
            "idx_district_aliases_lookup",
            "source",
            text("lower(alias)"),
        ),
        Index(
            "idx_district_aliases_district",
            "district_id",
        ),
        UniqueConstraint(
            "source",
            "alias",
            name="uq_district_alias_source_alias",
        ),
        Index(
            "idx_district_aliases_alias_lower",
            text("lower(alias)"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    district_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("districts.id", ondelete="CASCADE"),
        nullable=False,
    )

    alias: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    source: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class CampaignContent(Base):
    __tablename__ = "campaign_contents"

    __table_args__ = (
        CheckConstraint("content_type IN ('message', 'call_script', 'poster_copy')"),
        CheckConstraint("review_status IN ('pending', 'approved', 'rejected')"),
        CheckConstraint("segment_id IS NOT NULL OR persona_label IS NOT NULL"),
        UniqueConstraint(
            "campaign_id",
            "segment_id",
            "persona_label",
            "language",
            "content_type",
            "variant_label",
            name="uq_campaign_content_variant",
        ),
        Index(
            "idx_campaign_contents_ab_testing",
            "campaign_id",
            "persona_label",
            "language",
            "content_type",
            "variant_label",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )

    campaign_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("campaigns.id", ondelete="CASCADE"),
        nullable=False,
    )

    segment_id: Mapped[int | None] = mapped_column(Integer)

    persona_label: Mapped[str | None] = mapped_column(String(100))

    language: Mapped[str] = mapped_column(String(10), nullable=False)

    content_type: Mapped[str] = mapped_column(String(30), nullable=False)

    body: Mapped[str] = mapped_column(Text, nullable=False)

    variant_label: Mapped[str] = mapped_column(String(50), nullable=False)

    review_status: Mapped[str] = mapped_column(
        String(20), server_default=text("'pending'"), nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
