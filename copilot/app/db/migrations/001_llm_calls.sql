-- Every call the LLM gateway makes, including failures and refusals: the audit trail for tokens, cost and
-- latency. Written by the copilot only, in its own schema. It never touches the switch or bank databases.
CREATE TABLE copilot.llm_calls (
    id             BIGSERIAL     PRIMARY KEY,
    created_at     TIMESTAMPTZ   NOT NULL DEFAULT now(),
    purpose        VARCHAR(50)   NOT NULL,              -- e.g. "ask", "classify", "classify:repair"
    provider       VARCHAR(20)   NOT NULL,
    model          VARCHAR(100)  NOT NULL,              -- the model that answered (or was last tried)
    input_tokens   INTEGER       NOT NULL DEFAULT 0 CHECK (input_tokens >= 0),
    output_tokens  INTEGER       NOT NULL DEFAULT 0 CHECK (output_tokens >= 0),
    cost_usd       NUMERIC(14,8) NOT NULL DEFAULT 0 CHECK (cost_usd >= 0),
    latency_ms     INTEGER       NOT NULL DEFAULT 0 CHECK (latency_ms >= 0),
    attempts       INTEGER       NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    status         VARCHAR(20)   NOT NULL CHECK (status IN ('ok', 'error', 'refused', 'invalid_output')),
    error          VARCHAR(500)
);

-- The daily budget and the stats read "today's rows" on every call.
CREATE INDEX idx_llm_calls_created ON copilot.llm_calls (created_at);
