// Uploads season Wrapped content built by analysis/wrapped (out/wrapped-<year>.json, gitignored)
// into wrapped_reports. Never touches publishedAt — uploading (or re-uploading an edit) never
// publishes, un-publishes, or re-notifies anyone; that's /admin/wrapped's "Publish" button.
//
// Usage:
//   npx tsx scripts/upload-wrapped.ts                          # dry run against the dev DB
//   npx tsx scripts/upload-wrapped.ts --apply                  # write to the dev DB
//   NODE_ENV=production npx tsx scripts/upload-wrapped.ts --apply   # write to prod
// Options:
//   --file <path>               default analysis/wrapped/out/wrapped-<year>.json (newest)
//   --allow-empty-commentary    upload before commentary is written (for previewing drafts)
//   --placeholder-commentary    fill empty commentary with a placeholder at upload time (the JSON is
//                               untouched), to preview where commentary appears on each card

import { config } from 'dotenv';
config({ path: '.env.local' });

import fs from 'fs';
import path from 'path';

function arg(name: string): string | undefined {
  const i = process.argv.indexOf(name);
  return i >= 0 ? process.argv[i + 1] : undefined;
}

/** JSON with sorted keys — Postgres jsonb doesn't preserve key order, so compare canonically. */
function canonical(value: unknown): string {
  return JSON.stringify(value, (_key, v) =>
    v && typeof v === 'object' && !Array.isArray(v)
      ? Object.fromEntries(Object.entries(v).sort(([a], [b]) => a.localeCompare(b)))
      : v,
  );
}

function defaultFile(): string {
  const dir = path.join(__dirname, '..', 'analysis', 'wrapped', 'out');
  const files = fs.existsSync(dir) ? fs.readdirSync(dir).filter((f) => /^wrapped-\d{4}\.json$/.test(f)).sort() : [];
  if (files.length === 0) {
    console.error(`No wrapped-<year>.json in ${dir}. Run analysis/wrapped/build.py first.`);
    process.exit(1);
  }
  return path.join(dir, files[files.length - 1]);
}

async function main() {
  const apply = process.argv.includes('--apply');
  const allowEmpty = process.argv.includes('--allow-empty-commentary');
  const placeholder = process.argv.includes('--placeholder-commentary');
  const file = arg('--file') ?? defaultFile();

  const { db } = await import('@/app/lib/db');
  const { participants, seasons, wrappedReports } = await import('@/app/lib/db/schema');
  const { wrappedContentProblems, toStoredContent } = await import('@/app/lib/wrapped');
  const { eq } = await import('drizzle-orm');

  const target = process.env.NODE_ENV === 'production' ? 'PRODUCTION' : 'dev';
  const input = JSON.parse(fs.readFileSync(file, 'utf-8'));
  console.log(`${file}\n  season ${input.season}, through week ${input.through_week}, ${input.participants.length} participants -> ${target} database\n`);

  const [season] = await db.select().from(seasons).where(eq(seasons.year, input.season)).limit(1);
  if (!season) {
    console.error(`No season ${input.season} in the ${target} database.`);
    process.exit(1);
  }
  const known = new Map((await db.select({ id: participants.id, name: participants.name }).from(participants)).map((p) => [p.id, p.name]));
  const existing = new Map(
    (await db.select().from(wrappedReports).where(eq(wrappedReports.seasonId, season.id))).map((r) => [r.participantId, r]),
  );

  const problems: string[] = [];
  const changes: { participantId: number; name: string; content: ReturnType<typeof toStoredContent>; isNew: boolean }[] = [];
  let unchanged = 0;
  for (const p of input.participants) {
    if (placeholder) {
      for (const card of p.content.cards ?? []) {
        if (!card.commentary?.trim()) card.commentary = 'Commentary coming soon.';
      }
    }
    if (!known.has(p.participant_id)) {
      problems.push(`${p.name}: participant ${p.participant_id} doesn't exist in the ${target} database`);
      continue;
    }
    const issues = wrappedContentProblems(p.content, { requireCommentary: !allowEmpty });
    if (issues.length) {
      problems.push(...issues.map((i) => `${p.name}: ${i}`));
      continue;
    }
    const content = toStoredContent(p.content);
    const prev = existing.get(p.participant_id);
    if (prev && canonical(prev.content) === canonical(content)) {
      unchanged++;
      continue;
    }
    changes.push({ participantId: p.participant_id, name: p.name, content, isNew: !prev });
  }

  if (problems.length) {
    console.error(`Not uploading. ${problems.length} problem(s):\n  ${problems.slice(0, 30).join('\n  ')}`);
    if (!allowEmpty && problems.some((p) => p.includes('empty commentary'))) {
      console.error('\n(Pass --allow-empty-commentary to upload drafts before commentary is written.)');
    }
    process.exit(1);
  }

  for (const c of changes) console.log(`  ${c.isNew ? 'new    ' : 'changed'}  ${c.name}`);
  if (apply) {
    for (const c of changes) {
      await db
        .insert(wrappedReports)
        .values({ seasonId: season.id, participantId: c.participantId, content: c.content })
        .onConflictDoUpdate({
          target: [wrappedReports.seasonId, wrappedReports.participantId],
          set: { content: c.content, updatedAt: new Date() },
        });
    }
  }
  const newCount = changes.filter((c) => c.isNew).length;
  console.log(
    `\n${apply ? 'Done' : 'Dry run (pass --apply to write)'}: ${newCount} new, ${changes.length - newCount} changed, ${unchanged} unchanged.`,
  );
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
