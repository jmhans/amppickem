'use client';

import { useState, useTransition } from 'react';
import { useRouter } from 'next/navigation';
import { publishWrapped, sendWrappedTest } from '@/app/lib/actions';

type SendResult = { success: true; emailed: number; pushed: number; failed: number; failedNames: string[] } | { success: false; error: string };

function describe(result: SendResult): string {
  if (!result.success) return result.error;
  const failedNote = result.failed > 0 ? `, ${result.failed} failed (${result.failedNames.join(', ')})` : '';
  return `Sent: ${result.emailed} emailed, ${result.pushed} pushed${failedNote}.`;
}

export default function WrappedPublisher({ seasonId, canPublish }: { seasonId: number; canPublish: boolean }) {
  const router = useRouter();
  const [isPending, startTransition] = useTransition();
  const [message, setMessage] = useState<string | null>(null);

  function handleTest() {
    setMessage(null);
    startTransition(async () => setMessage(describe(await sendWrappedTest())));
  }

  function handlePublish() {
    if (!confirm("Publish everyone's Wrapped now? Every participant with notifications on will be emailed or pushed. This can't be undone.")) return;
    setMessage(null);
    startTransition(async () => {
      const result = await publishWrapped(seasonId);
      setMessage(describe(result));
      if (result.success) router.refresh();
    });
  }

  return (
    <div className="rounded-lg border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 p-5 shadow-sm">
      <div className="flex flex-wrap gap-3">
        <button
          onClick={handleTest}
          disabled={isPending}
          className="rounded-lg border border-gray-300 dark:border-gray-600 px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-200 hover:bg-gray-50 dark:hover:bg-gray-700 disabled:opacity-50"
        >
          Send test notification to me
        </button>
        {canPublish && (
          <button
            onClick={handlePublish}
            disabled={isPending}
            className="rounded-lg bg-green-600 hover:bg-green-700 disabled:opacity-50 px-4 py-2 text-sm font-medium text-white transition-colors"
          >
            {isPending ? 'Working…' : 'Publish & notify everyone'}
          </button>
        )}
      </div>
      <p className="mt-2 text-xs text-gray-500 dark:text-gray-400">
        The test goes only to your own entry, linking to your draft. Publishing makes every uploaded Wrapped visible to the
        whole league and notifies each person with a link to theirs, per their notification preference.
      </p>
      {message && <p className="mt-2 text-sm text-gray-600 dark:text-gray-300">{message}</p>}
    </div>
  );
}
