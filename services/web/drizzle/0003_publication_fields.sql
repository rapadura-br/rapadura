ALTER TABLE "evidence" ADD COLUMN "issue_date" date;--> statement-breakpoint
ALTER TABLE "evidence" ADD COLUMN "document_value_cents" bigint;--> statement-breakpoint
ALTER TABLE "evidence" ADD COLUMN "document_url" text;--> statement-breakpoint
ALTER TABLE "evidence" ADD COLUMN "supplier_is_individual" boolean;--> statement-breakpoint
ALTER TABLE "evidence" ADD COLUMN "supplier_name" text;--> statement-breakpoint
ALTER TABLE "politicians" ADD COLUMN "deputy_name" text;--> statement-breakpoint
ALTER TABLE "politicians" ADD COLUMN "party" text;--> statement-breakpoint
ALTER TABLE "politicians" ADD COLUMN "state" text;--> statement-breakpoint
ALTER TABLE "evidence" ADD CONSTRAINT "evidence_official_link" CHECK (starts_with("evidence"."document_url", 'https://www.camara.leg.br/'));--> statement-breakpoint
ALTER TABLE "evidence" ADD CONSTRAINT "evidence_company_name" CHECK ("evidence"."supplier_name" is null or "evidence"."supplier_is_individual" is false);
