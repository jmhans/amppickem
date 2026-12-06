import Link from 'next/link';
import { redirect } from 'next/navigation';
import { auth0 } from '@/app/lib/auth0';
import { getOrCreateActiveSeason, getWrappedIndex } from '@/app/lib/actions';
import { lusitana } from '@/app/ui/fonts';

export const dynamic = 'force-dynamic';

export default async function WrappedIndexPage() {
  const session = await auth0.getSession();
  if (!session?.user) redirect('/auth/login');

  const [season, reports] = await Promise.all([getOrCreateActiveSeason(), getWrappedIndex()]);

  return (
    <main className="space-y-5">
      <div>
        <h1 className={`${lusitana.className} text-2xl md:text-3xl text-gray-900 dark:text-white`}>
          Season Wrapped
        </h1>
        <p className="mt-1 text-sm text-gray-600 dark:text-gray-400">
          {season.name}: everyone&apos;s pick persona. Tap a name for the full breakdown.
        </p>
      </div>

      {reports.length === 0 ? (
        <p className="rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 p-6 text-center text-sm text-gray-500">
          Wrapped arrives after the regular season wraps up.
        </p>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {reports.map((r) => (
            <Link
              key={r.participantId}
              href={`/wrapped/${r.participantId}`}
              className="rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 p-4 shadow-sm transition-colors hover:border-fuchsia-400 dark:hover:border-fuchsia-500"
            >
              <div className="flex items-center justify-between gap-2">
                <p className="font-semibold text-gray-900 dark:text-white">{r.name}</p>
                {!r.published && (
                  <span className="rounded-full bg-gray-100 dark:bg-gray-700 px-2 py-0.5 text-xs font-medium text-gray-600 dark:text-gray-300">
                    Draft
                  </span>
                )}
              </div>
              <p className="mt-1 text-sm font-medium text-fuchsia-700 dark:text-fuchsia-300">{r.persona}</p>
            </Link>
          ))}
        </div>
      )}
    </main>
  );
}
