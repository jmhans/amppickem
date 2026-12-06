import { config } from 'dotenv';
import { defineConfig } from 'drizzle-kit';

config({ path: '.env.local' });

// Same single variable as app/lib/db: dev locally, prod only in the Vercel Production build
// (scripts/vercel-build.js is the only thing that migrates prod).
const dbUrl = process.env.POSTGRES_URL;

export default defineConfig({
  out: './drizzle',
  schema: './app/lib/db/schema.ts',
  dialect: 'postgresql',
  schemaFilter: ['amppickem'],
  dbCredentials: {
    url: dbUrl!,
  },
});
