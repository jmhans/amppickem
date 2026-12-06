CREATE TABLE "amppickem"."wrapped_reports" (
	"id" serial PRIMARY KEY NOT NULL,
	"season_id" integer NOT NULL,
	"participant_id" integer NOT NULL,
	"content" jsonb NOT NULL,
	"published_at" timestamp,
	"created_at" timestamp DEFAULT now() NOT NULL,
	"updated_at" timestamp DEFAULT now() NOT NULL,
	CONSTRAINT "wrapped_reports_season_participant_uniq" UNIQUE("season_id","participant_id")
);
--> statement-breakpoint
ALTER TABLE "amppickem"."wrapped_reports" ADD CONSTRAINT "wrapped_reports_season_id_seasons_id_fk" FOREIGN KEY ("season_id") REFERENCES "amppickem"."seasons"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "amppickem"."wrapped_reports" ADD CONSTRAINT "wrapped_reports_participant_id_participants_id_fk" FOREIGN KEY ("participant_id") REFERENCES "amppickem"."participants"("id") ON DELETE cascade ON UPDATE no action;