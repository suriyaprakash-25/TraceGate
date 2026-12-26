-- TraceGate Production PostgreSQL 16 Schema (Blueprint)
-- ACID human-approval records, immutable audit log, and fast triage indexes.

CREATE TABLE IF NOT EXISTS investigations (
    investigation_id    TEXT PRIMARY KEY,
    incident_id         TEXT NOT NULL,
    classification      TEXT NOT NULL,
    status              TEXT NOT NULL,
    playbook_used       TEXT NOT NULL DEFAULT 'generic_fallback',
    confidence_score    NUMERIC(4,3),
    confidence_level    TEXT,
    submitted_by        TEXT NOT NULL,
    bundle_sha256       TEXT,
    actions_executed    INT NOT NULL DEFAULT 0 CHECK (actions_executed = 0),
    payload_json        JSONB NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at        TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS evidence_items (
    id                  BIGSERIAL PRIMARY KEY,
    investigation_id    TEXT NOT NULL REFERENCES investigations(investigation_id) ON DELETE CASCADE,
    evidence_id         TEXT NOT NULL,
    source_type         TEXT NOT NULL,
    source_name         TEXT NOT NULL,
    observed_at         TIMESTAMPTZ,
    redacted_content    TEXT NOT NULL,
    metadata            JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (investigation_id, evidence_id)
);

CREATE TABLE IF NOT EXISTS approvals (
    approval_id         BIGSERIAL PRIMARY KEY,
    investigation_id    TEXT NOT NULL REFERENCES investigations(investigation_id) ON DELETE CASCADE,
    status              TEXT NOT NULL CHECK (
                            status IN ('pending', 'approved_for_manual_execution', 'rejected', 'request_more_investigation')
                        ),
    reviewer_subject    TEXT NOT NULL,
    reviewer_role       TEXT NOT NULL CHECK (reviewer_role IN ('approver', 'admin')),
    notes               TEXT NOT NULL DEFAULT '',
    executed            BOOLEAN NOT NULL DEFAULT FALSE CHECK (executed = FALSE),
    decided_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Recommended indexes for low-latency triage & analytics
CREATE INDEX IF NOT EXISTS idx_investigations_incident_created
    ON investigations (incident_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_investigations_class_status
    ON investigations (classification, status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_approvals_pending
    ON approvals (decided_at ASC) WHERE status = 'pending';
CREATE INDEX IF NOT EXISTS idx_evidence_inv_source_ts
    ON evidence_items (investigation_id, source_type, observed_at);
CREATE INDEX IF NOT EXISTS idx_evidence_metadata_gin
    ON evidence_items USING GIN (metadata);
