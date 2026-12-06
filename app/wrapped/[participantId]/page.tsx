import Link from 'next/link';
import { redirect, notFound } from 'next/navigation';
import { auth0 } from '@/app/lib/auth0';
import { getWrappedReport } from '@/app/lib/actions';
import { lusitana } from '@/app/ui/fonts';
import WrappedCard from '../WrappedCard';

export const dynamic = 'force-dynamic';

export default async function WrappedPage({
  params,
}: {
  params: Promise<{ participantId: string }>;
}) {
  const session = await auth0.getSession();
  if (!session?.user) redirect('/auth/login');

  const { participantId } = await params;
  const report = await getWrappedReport(Number(participantId));
  // Missing, or a draft viewed by a non-admin — same response either way, like recaps.
  if (!report) notFound();

  return (
    <main className="mx-auto max-w-xl space-y-4">
      {!report.publishedAt && (
        <p className="rounded-lg border border-amber-300 bg-amber-50 dark:bg-amber-900/30 dark:border-amber-700 px-4 py-2 text-sm font-medium text-amber-800 dark:text-amber-200">
          DRAFT: only admins can see this until Wrapped is published.
        </p>
      )}

      <div className="flex items-center justify-between gap-3">
        <div>
          <h1 className={`${lusitana.className} text-2xl md:text-3xl text-gray-900 dark:text-white`}>
            {report.name}&apos;s Wrapped
          </h1>
          <p className="mt-1 text-sm text-gray-600 dark:text-gray-400">{report.seasonName}</p>
        </div>
        <Link href="/wrapped" className="shrink-0 text-sm text-blue-600 hover:text-blue-800 hover:underline dark:text-blue-400">
          Everyone&apos;s Wrapped
        </Link>
      </div>

      <div className="rounded-2xl bg-gray-900 dark:bg-black px-6 py-8 text-center text-white shadow-lg">
        <p className="text-xs font-semibold uppercase tracking-widest text-white/60">Your pick persona</p>
        <p className="mt-2 text-4xl font-black tracking-tight">{report.content.persona}</p>
      </div>

      {report.content.cards.map((card, i) => (
        <WrappedCard key={`${card.kind}-${i}`} card={card} />
      ))}
    </main>
  );
}
