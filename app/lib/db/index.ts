import { neon } from '@neondatabase/serverless';
import { drizzle } from 'drizzle-orm/neon-http';
import * as schema from './schema';

// One variable everywhere; each environment supplies its own value: Vercel Production -> prod,
// Vercel Preview -> dev, local .env.local -> dev. Local tools never point at prod.
const dbUrl = process.env.POSTGRES_URL;

if (!dbUrl) {
  throw new Error('Database URL not found. Set POSTGRES_URL in environment variables.');
}

const sql = neon(dbUrl);
export const db = drizzle(sql, { schema });
