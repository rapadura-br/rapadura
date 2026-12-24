-- Least privilege (AD-39). Each environment creates the roles rapadura_web and rapadura_jobs, with their passwords,
-- before this migration runs.

-- AD-34: a decision is never changed or removed, whatever the role.
CREATE FUNCTION reject_review_decision_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
	RAISE EXCEPTION 'review_decisions is append-only' USING ERRCODE = 'insufficient_privilege';
END;
$$;
--> statement-breakpoint
CREATE TRIGGER review_decisions_append_only
	BEFORE UPDATE OR DELETE OR TRUNCATE ON "review_decisions"
	FOR EACH STATEMENT EXECUTE FUNCTION reject_review_decision_change();
--> statement-breakpoint
-- The highest seq is the current decision, so nobody chooses it: an identity column still accepts an explicit value
-- with OVERRIDING SYSTEM VALUE. SECURITY DEFINER, because the site role has no right over the sequence.
CREATE FUNCTION assign_review_decision_seq() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
	NEW.seq := nextval(pg_get_serial_sequence('public.review_decisions', 'seq'));
	RETURN NEW;
END;
$$;
--> statement-breakpoint
CREATE TRIGGER review_decisions_assign_seq
	BEFORE INSERT ON "review_decisions"
	FOR EACH ROW EXECUTE FUNCTION assign_review_decision_seq();
--> statement-breakpoint
-- Postgres lets everyone create temporary tables by default.
DO $$ BEGIN EXECUTE format('REVOKE TEMPORARY ON DATABASE %I FROM PUBLIC', current_database()); END $$;
--> statement-breakpoint
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC;
--> statement-breakpoint
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
--> statement-breakpoint
GRANT USAGE ON SCHEMA public TO rapadura_web, rapadura_jobs;
--> statement-breakpoint
GRANT SELECT ON "publication_runs", "current_publication_run", "politicians", "indicios", "evidence" TO rapadura_web;
--> statement-breakpoint
GRANT SELECT, INSERT ON "review_decisions" TO rapadura_web;
--> statement-breakpoint
GRANT SELECT, INSERT, UPDATE ON "user" TO rapadura_web;
--> statement-breakpoint
GRANT SELECT, INSERT, DELETE ON "used_totp_codes" TO rapadura_web;
--> statement-breakpoint
GRANT SELECT, INSERT, UPDATE, DELETE ON "session", "account", "verification", "two_factor", "rate_limit" TO rapadura_web;
--> statement-breakpoint
GRANT SELECT, INSERT, UPDATE, DELETE
	ON "publication_runs", "current_publication_run", "politicians", "indicios", "evidence" TO rapadura_jobs;
--> statement-breakpoint
-- The jobs never see the reason or the reviewer.
GRANT SELECT ("seq", "indicio_id", "rule_version", "decision", "decided_at", "politician_id", "rule_id", "publication_run_id")
	ON "review_decisions" TO rapadura_jobs;
