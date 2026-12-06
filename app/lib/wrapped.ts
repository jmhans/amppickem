// Season "Wrapped" content — computed offline by analysis/wrapped (Python), uploaded by
// scripts/upload-wrapped.ts, rendered by app/wrapped. Cards are generic on purpose: a new
// insight added on the Python side needs no changes here (`kind` only picks the card color).

export const WRAPPED_CONTENT_VERSION = 1;

export interface WrappedStat {
  value: string;
  caption: string;
}

export interface WrappedBar {
  label: string;
  value: number;
  highlight?: boolean;
}

export interface WrappedCard {
  kind: string; // 'intro' | 'loyalty' | 'style' | 'twin' | 'timing' | 'highlights' | 'outro' | future kinds
  title: string;
  label: string | null;
  stat: WrappedStat | null;
  bullets: string[];
  chart: { type: 'bars'; items: WrappedBar[] } | null;
  commentary: string;
}

export interface WrappedContent {
  version: number;
  persona: string;
  cards: WrappedCard[];
}

/** Problems with an uploaded content object (empty = valid). Used by the upload script. */
export function wrappedContentProblems(content: unknown, { requireCommentary }: { requireCommentary: boolean }): string[] {
  const problems: string[] = [];
  const c = content as Partial<WrappedContent> | null;
  if (!c || typeof c !== 'object') return ['content is not an object'];
  if (c.version !== WRAPPED_CONTENT_VERSION) problems.push(`version ${c.version} (expected ${WRAPPED_CONTENT_VERSION})`);
  if (!c.persona) problems.push('missing persona');
  if (!Array.isArray(c.cards) || c.cards.length === 0) return [...problems, 'no cards'];
  c.cards.forEach((card, i) => {
    const where = `card ${i + 1} (${card?.kind ?? '?'})`;
    if (!card?.kind || !card.title) problems.push(`${where}: missing kind/title`);
    if (!Array.isArray(card?.bullets)) problems.push(`${where}: bullets must be a list`);
    if (card?.stat && (typeof card.stat.value !== 'string' || typeof card.stat.caption !== 'string')) {
      problems.push(`${where}: malformed stat`);
    }
    if (card?.chart && (!Array.isArray(card.chart.items) || card.chart.items.some((b) => typeof b.value !== 'number'))) {
      problems.push(`${where}: malformed chart`);
    }
    if (requireCommentary && !card?.commentary?.trim()) problems.push(`${where}: empty commentary`);
  });
  return problems;
}

/** Only what the page renders — drops analysis-only fields (facts, draft flags) before upload. */
export function toStoredContent(content: WrappedContent): WrappedContent {
  return {
    version: content.version,
    persona: content.persona,
    cards: content.cards.map((c) => ({
      kind: c.kind,
      title: c.title,
      label: c.label ?? null,
      stat: c.stat ?? null,
      bullets: c.bullets,
      chart: c.chart ?? null,
      commentary: c.commentary ?? '',
    })),
  };
}
