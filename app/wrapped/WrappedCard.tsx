import type { WrappedCard as Card } from '@/app/lib/wrapped';

// Full class strings (not built from parts) so Tailwind sees them. Unknown kinds — new
// insights added on the Python side — fall back to slate rather than breaking.
const GRADIENTS: Record<string, string> = {
  intro: 'from-indigo-700 to-blue-500',
  loyalty: 'from-purple-700 to-fuchsia-500',
  style: 'from-emerald-700 to-teal-500',
  twin: 'from-rose-600 to-orange-400',
  timing: 'from-sky-800 to-cyan-500',
  highlights: 'from-amber-600 to-orange-500',
  outro: 'from-gray-900 to-indigo-800',
};

export default function WrappedCard({ card }: { card: Card }) {
  const gradient = GRADIENTS[card.kind] ?? 'from-slate-700 to-slate-500';
  const maxBar = Math.max(1, ...(card.chart?.items.map((b) => b.value) ?? []));

  return (
    <section className={`rounded-2xl bg-gradient-to-br ${gradient} p-6 text-white shadow-lg`}>
      <p className="text-xs font-semibold uppercase tracking-widest text-white/75">{card.title}</p>
      {card.label && <h2 className="mt-1 text-3xl font-extrabold leading-tight">{card.label}</h2>}

      {card.stat && (
        <div className="mt-5">
          <p className="text-5xl font-black leading-none tracking-tight">{card.stat.value}</p>
          <p className="mt-2 text-sm text-white/85">{card.stat.caption}</p>
        </div>
      )}

      {card.chart && card.chart.items.length > 0 && (
        <div className="mt-5 space-y-1.5">
          {card.chart.items.map((bar) => (
            <div key={bar.label} className="flex items-center gap-2 text-xs">
              <span className="w-20 shrink-0 truncate text-white/85">{bar.label}</span>
              <div className="h-3 flex-1 rounded-full bg-white/15">
                <div
                  className={`h-3 rounded-full ${bar.highlight ? 'bg-yellow-300' : 'bg-white/70'}`}
                  style={{ width: `${(bar.value / maxBar) * 100}%` }}
                />
              </div>
              <span className="w-8 shrink-0 text-right tabular-nums">{bar.value}</span>
            </div>
          ))}
        </div>
      )}

      {card.bullets.length > 0 && (
        <ul className="mt-5 space-y-1.5 text-sm">
          {card.bullets.map((b) => (
            <li key={b} className="flex gap-2">
              <span aria-hidden className="text-white/60">•</span>
              <span>{b}</span>
            </li>
          ))}
        </ul>
      )}

      {card.commentary.trim() && (
        <p className="mt-5 rounded-xl bg-black/20 p-4 text-sm italic leading-relaxed">{card.commentary}</p>
      )}
    </section>
  );
}
