-- The copilot's READ-ONLY login, copilot_ro, with SELECT on exactly the tables its tools read.
--
-- Idempotent: safe to run on every "docker compose up", on a fresh volume and on an existing one alike.
-- It runs AFTER the switch and banks have started (Flyway creates their tables then), which is why this is
-- not a first-start init script: those run before any table exists, so they could not grant on them.
--
-- Run by the copilot-db-setup service in docker-compose.yml:
--   psql -v ON_ERROR_STOP=1 -v ro_password=... -f copilot-readonly.sql
--
-- Two independent locks (defence in depth): the role's sessions are read-only by default, AND the role has
-- no INSERT/UPDATE/DELETE privilege anywhere. A session can switch read-only off; it still cannot write.

\set ON_ERROR_STOP on

SELECT 'CREATE ROLE copilot_ro LOGIN'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'copilot_ro') \gexec

-- Nothing beyond logging in: no superuser, no creating databases or roles, no replication.
ALTER ROLE copilot_ro WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION
    CONNECTION LIMIT 20 PASSWORD :'ro_password';
-- Every session starts read-only, and no single statement may run longer than 2 seconds.
ALTER ROLE copilot_ro SET default_transaction_read_only = on;
ALTER ROLE copilot_ro SET statement_timeout = '2s';

-- ---- switch: a payment, its history, and its reconciliation -----------------------------------------
\connect switch
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM copilot_ro;      -- start from nothing, every time
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM copilot_ro;
GRANT CONNECT ON DATABASE switch TO copilot_ro;
GRANT USAGE ON SCHEMA public TO copilot_ro;
GRANT SELECT ON transactions, txn_events, recon_runs, recon_items TO copilot_ro;

-- ---- each bank: what was asked and answered, and how much money moved -------------------------------
-- NOT accounts (every customer's balance and VPA): no tool needs it; the money summary comes from the
-- switch's existing /admin/money-summary API instead.
\connect banka
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM copilot_ro;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM copilot_ro;
GRANT CONNECT ON DATABASE banka TO copilot_ro;
GRANT USAGE ON SCHEMA public TO copilot_ro;
GRANT SELECT ON processed_requests, journal_entries, entry_lines TO copilot_ro;

\connect bankb
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM copilot_ro;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM copilot_ro;
GRANT CONNECT ON DATABASE bankb TO copilot_ro;
GRANT USAGE ON SCHEMA public TO copilot_ro;
GRANT SELECT ON processed_requests, journal_entries, entry_lines TO copilot_ro;

\connect bankc
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM copilot_ro;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM copilot_ro;
GRANT CONNECT ON DATABASE bankc TO copilot_ro;
GRANT USAGE ON SCHEMA public TO copilot_ro;
GRANT SELECT ON processed_requests, journal_entries, entry_lines TO copilot_ro;
