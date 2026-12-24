CREATE TABLE "review_exports" (
	"run_id" text PRIMARY KEY NOT NULL,
	"last_seq" bigint NOT NULL,
	"exported_at" timestamp with time zone NOT NULL
);
--> statement-breakpoint
GRANT SELECT, INSERT ON "review_exports" TO rapadura_jobs;
