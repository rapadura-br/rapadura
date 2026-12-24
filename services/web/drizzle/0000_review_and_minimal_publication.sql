CREATE TABLE "current_publication_run" (
	"singleton" boolean PRIMARY KEY DEFAULT true NOT NULL,
	"run_id" text NOT NULL,
	CONSTRAINT "current_publication_run_singleton" CHECK ("current_publication_run"."singleton")
);
--> statement-breakpoint
CREATE TABLE "evidence" (
	"run_id" text NOT NULL,
	"indicio_id" text NOT NULL,
	"position" integer NOT NULL,
	"dataset" text NOT NULL,
	"raw_key" text NOT NULL,
	"record_key" text NOT NULL,
	CONSTRAINT "evidence_run_id_indicio_id_position_pk" PRIMARY KEY("run_id","indicio_id","position")
);
--> statement-breakpoint
CREATE TABLE "indicios" (
	"run_id" text NOT NULL,
	"id" text NOT NULL,
	"politician_id" text NOT NULL,
	"rule_id" text NOT NULL,
	"rule_version" integer NOT NULL,
	"severity" text NOT NULL,
	"match_basis" text NOT NULL,
	"needs_rereview" boolean NOT NULL,
	CONSTRAINT "indicios_run_id_id_pk" PRIMARY KEY("run_id","id"),
	CONSTRAINT "indicios_rule_version" CHECK ("indicios"."rule_version" >= 1),
	CONSTRAINT "indicios_direct_match" CHECK ("indicios"."match_basis" = 'DIRECT_ID')
);
--> statement-breakpoint
CREATE TABLE "politicians" (
	"run_id" text NOT NULL,
	"politician_id" text NOT NULL,
	CONSTRAINT "politicians_run_id_politician_id_pk" PRIMARY KEY("run_id","politician_id")
);
--> statement-breakpoint
CREATE TABLE "publication_runs" (
	"run_id" text PRIMARY KEY NOT NULL,
	"manifest_sha256" text NOT NULL,
	"loaded_at" timestamp with time zone NOT NULL
);
--> statement-breakpoint
CREATE TABLE "review_decisions" (
	"seq" bigint PRIMARY KEY GENERATED ALWAYS AS IDENTITY (sequence name "review_decisions_seq_seq" INCREMENT BY 1 MINVALUE 1 MAXVALUE 9223372036854775807 START WITH 1 CACHE 1),
	"indicio_id" text NOT NULL,
	"rule_version" integer NOT NULL,
	"decision" text NOT NULL,
	"decided_at" timestamp with time zone NOT NULL,
	"reason" text NOT NULL,
	"reviewer_id" text NOT NULL,
	"politician_id" text NOT NULL,
	"rule_id" text NOT NULL,
	"publication_run_id" text NOT NULL,
	CONSTRAINT "review_decisions_reason" CHECK ("review_decisions"."reason" ~ '[^[:space:]]'),
	CONSTRAINT "review_decisions_rule_version" CHECK ("review_decisions"."rule_version" >= 1),
	CONSTRAINT "review_decisions_decision" CHECK ("review_decisions"."decision" in ('confirmed', 'discarded'))
);
--> statement-breakpoint
CREATE TABLE "account" (
	"id" text PRIMARY KEY NOT NULL,
	"account_id" text NOT NULL,
	"provider_id" text NOT NULL,
	"user_id" text NOT NULL,
	"access_token" text,
	"refresh_token" text,
	"id_token" text,
	"access_token_expires_at" timestamp with time zone,
	"refresh_token_expires_at" timestamp with time zone,
	"scope" text,
	"password" text,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "rate_limit" (
	"id" text PRIMARY KEY NOT NULL,
	"key" text NOT NULL,
	"count" integer NOT NULL,
	"last_request" bigint NOT NULL,
	CONSTRAINT "rate_limit_key_unique" UNIQUE("key")
);
--> statement-breakpoint
CREATE TABLE "session" (
	"id" text PRIMARY KEY NOT NULL,
	"expires_at" timestamp with time zone NOT NULL,
	"token" text NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL,
	"ip_address" text,
	"user_agent" text,
	"user_id" text NOT NULL,
	CONSTRAINT "session_token_unique" UNIQUE("token")
);
--> statement-breakpoint
CREATE TABLE "two_factor" (
	"id" text PRIMARY KEY NOT NULL,
	"secret" text NOT NULL,
	"backup_codes" text NOT NULL,
	"user_id" text NOT NULL,
	"verified" boolean DEFAULT false NOT NULL,
	"failed_verification_count" integer DEFAULT 0 NOT NULL,
	"locked_until" timestamp with time zone,
	CONSTRAINT "two_factor_user_id_unique" UNIQUE("user_id")
);
--> statement-breakpoint
CREATE TABLE "used_totp_codes" (
	"user_id" text NOT NULL,
	"code" text NOT NULL,
	"used_at" timestamp with time zone NOT NULL,
	CONSTRAINT "used_totp_codes_user_id_code_pk" PRIMARY KEY("user_id","code")
);
--> statement-breakpoint
CREATE TABLE "user" (
	"id" text PRIMARY KEY NOT NULL,
	"name" text NOT NULL,
	"email" text NOT NULL,
	"email_verified" boolean DEFAULT false NOT NULL,
	"image" text,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL,
	"two_factor_enabled" boolean DEFAULT false NOT NULL,
	CONSTRAINT "user_email_unique" UNIQUE("email")
);
--> statement-breakpoint
CREATE TABLE "verification" (
	"id" text PRIMARY KEY NOT NULL,
	"identifier" text NOT NULL,
	"value" text NOT NULL,
	"expires_at" timestamp with time zone NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
ALTER TABLE "current_publication_run" ADD CONSTRAINT "current_publication_run_run_id_publication_runs_run_id_fk" FOREIGN KEY ("run_id") REFERENCES "public"."publication_runs"("run_id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "evidence" ADD CONSTRAINT "evidence_run_id_indicio_id_indicios_run_id_id_fk" FOREIGN KEY ("run_id","indicio_id") REFERENCES "public"."indicios"("run_id","id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "indicios" ADD CONSTRAINT "indicios_run_id_politician_id_politicians_run_id_politician_id_fk" FOREIGN KEY ("run_id","politician_id") REFERENCES "public"."politicians"("run_id","politician_id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "politicians" ADD CONSTRAINT "politicians_run_id_publication_runs_run_id_fk" FOREIGN KEY ("run_id") REFERENCES "public"."publication_runs"("run_id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "review_decisions" ADD CONSTRAINT "review_decisions_reviewer_id_user_id_fk" FOREIGN KEY ("reviewer_id") REFERENCES "public"."user"("id") ON DELETE restrict ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "account" ADD CONSTRAINT "account_user_id_user_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."user"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "session" ADD CONSTRAINT "session_user_id_user_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."user"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "two_factor" ADD CONSTRAINT "two_factor_user_id_user_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."user"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "used_totp_codes" ADD CONSTRAINT "used_totp_codes_user_id_user_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."user"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
CREATE INDEX "indicios_politician" ON "indicios" USING btree ("run_id","politician_id");--> statement-breakpoint
CREATE INDEX "review_decisions_latest" ON "review_decisions" USING btree ("indicio_id","seq" DESC NULLS LAST);--> statement-breakpoint
CREATE INDEX "account_user" ON "account" USING btree ("user_id");--> statement-breakpoint
CREATE INDEX "session_user" ON "session" USING btree ("user_id");--> statement-breakpoint
CREATE INDEX "verification_identifier" ON "verification" USING btree ("identifier");
