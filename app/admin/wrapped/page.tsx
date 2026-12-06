import Link from 'next/link';
import { redirect } from 'next/navigation';
import { auth0 } from '@/app/lib/auth0';
import { isAdmin } from '@/app/lib/auth-utils';
import { getOrCreateActiveSeason, getWrappedStatus } from '@/app/lib/actions';
import { lusitana } from '@/app/ui/fonts';
import WrappedPublisher from './WrappedPublisher';

export const dynamic = 'force-dynamic';

export default async function AdminWrappedPage() {
  const session = await auth0.getSession();
  if (!session?.user) redirect('/auth/login');
  if (!isAdmin(session.user)) redirect('/admin');

  const season = await getOrCreateActiveSeason();
  const status = await getWrappedStatus(season.id);
  if (!status) redirect('/admin');
  const published = status.rows.some((r) => r.publishedAt);

  return (
    <main className="space-y-5">
      <div>
        <h1 className={`${lusitana.className} text-2xl md:text-3xl text-gray-900 dark:text-white`}>
          Season Wrapped
        </h1>
        <p className="mt-1 text-sm text-gray-600 dark:text-gray-400">
          {status.rows.length} of {status.activeParticipants} active participants uploaded
          {published ? ' · published' : ' · drafts (only admins can see them)'}. Content is built offline in
          analysis/wrapped and uploaded with scripts/upload-wrapped.ts.
        </p>
        <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">
          Connected database (Neon branch): <span className="font-mono">{status.databaseBranch ?? 'unknown'}</span>
        </p>
      </div>

      {status.tableMissing && (
        <p className="rounded-lg border border-amber-300 bg-amber-50 dark:bg-amber-900/30 dark:border-amber-700 px-4 py-2 text-sm text-amber-800 dark:text-amber-200">
          This database doesn&apos;t have the Wrapped table yet (migration 0008 hasn&apos;t been applied to it), so
          Wrapped is hidden everywhere on this deployment.
        </p>
      )}

      <WrappedPublisher seasonId={season.id} canPublish={status.rows.length > 0 && !published} />

      {status.rows.length > 0 && (
        <div className="bg-white dark:bg-gray-800 shadow rounded-lg overflow-hidden">
          <table className="min-w-full divide-y divide-gray-200 dark:divide-gray-700">
            <thead className="bg-gray-50 dark:bg-gray-700">
              <tr>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-gray-300">Participant</th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-gray-300">Persona</th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-gray-300">Uploaded</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200 dark:divide-gray-700">
              {status.rows.map((r) => (
                <tr key={r.participantId}>
                  <td className="px-4 py-3 text-sm">
                    <Link href={`/wrapped/${r.participantId}`} className="text-blue-600 hover:text-blue-800 hover:underline">
                      {r.name}
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-900 dark:text-white">{r.persona}</td>
                  <td className="px-4 py-3 text-sm text-gray-500 dark:text-gray-400">
                    {r.updatedAt.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </main>
  );
}
