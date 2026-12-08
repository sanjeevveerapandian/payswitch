-- Every tool call, successful or not: which tool, with which arguments, how long it took, how many rows it
-- returned, and the error if it failed. The audit trail of what the copilot looked at.
CREATE TABLE copilot.tool_calls (
    id           BIGSERIAL    PRIMARY KEY,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    tool         VARCHAR(64)  NOT NULL,
    args         JSONB        NOT NULL,
    duration_ms  INTEGER      NOT NULL CHECK (duration_ms >= 0),
    row_count    INTEGER      NOT NULL DEFAULT 0 CHECK (row_count >= 0),
    error        VARCHAR(500)                       -- NULL = the call succeeded
);

CREATE INDEX idx_tool_calls_created ON copilot.tool_calls (created_at);
