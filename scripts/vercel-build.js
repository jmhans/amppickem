// Vercel auto-detects a "vercel-build" package.json script and runs it instead of "build" -- see
// that script's comment for why this can't just be `drizzle-kit migrate && next build` directly.
//
// The database comes from POSTGRES_URL, which Vercel sets per environment (Production -> prod,
// Preview -> dev). Migrations run only for a real Production deployment (a merge to the
// configured Production Branch), gated on VERCEL_ENV -- NOT NODE_ENV, which Vercel sets to
// 'production' for every build, previews included. Preview builds skip migrations; the dev
// database is migrated locally with `npm run db:migrate`.
const { execSync } = require('child_process');

if (process.env.VERCEL_ENV === 'production') {
  console.log('[vercel-build] Production deployment — running pending migrations...');
  execSync('npx drizzle-kit migrate', { stdio: 'inherit' });
} else {
  console.log(`[vercel-build] Skipping migrations (VERCEL_ENV=${process.env.VERCEL_ENV ?? 'undefined'})`);
}

execSync('next build', { stdio: 'inherit' });
