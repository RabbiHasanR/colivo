/** A phone or email being typed in a form (the editor's draft). */
export interface MethodDraft {
  kind: 'phone' | 'email';
  value: string;
  label: string;
  is_primary: boolean;
}

/** A phone or email as the API sends it: as much as this file needs. */
interface MethodSource {
  kind: 'phone' | 'email';
  shown: string;
  label?: string | null;
  is_primary: boolean;
}

/** One draft row per method, phones shown as people write them. */
export function draftsFrom(methods: MethodSource[]): MethodDraft[] {
  return withAPhone(
    methods.map((each) => ({
      kind: each.kind,
      value: each.shown,
      label: each.label ?? '',
      is_primary: each.is_primary,
    })),
  );
}

/** A form starts with an empty phone row when there is no phone yet. */
export function withAPhone(drafts: MethodDraft[]): MethodDraft[] {
  return drafts.some((each) => each.kind === 'phone')
    ? drafts
    : [...drafts, emptyRow('phone', true)];
}

function emptyRow(kind: MethodDraft['kind'], primary: boolean): MethodDraft {
  return { kind, value: '', label: '', is_primary: primary };
}

/** The rows of one kind, with their place among all rows. */
export function rowsOf(
  drafts: MethodDraft[],
  kind: MethodDraft['kind'],
): Array<{ draft: MethodDraft; at: number; key: string }> {
  const rows: Array<{ draft: MethodDraft; at: number; key: string }> = [];
  drafts.forEach((draft, at) => {
    if (draft.kind === kind) {
      rows.push({ draft, at, key: `${kind}-${rows.length}` });
    }
  });
  return rows;
}

/** Add an empty row of `kind`; the first of its kind is primary. */
export function addRow(
  drafts: MethodDraft[],
  kind: MethodDraft['kind'],
): MethodDraft[] {
  const first = !drafts.some((each) => each.kind === kind);
  return [...drafts, emptyRow(kind, first)];
}

/** Remove the row at `at`; if it was primary, the next of its kind is. */
export function removeRow(drafts: MethodDraft[], at: number): MethodDraft[] {
  const removed = drafts[at];
  const left = drafts.filter((_, index) => index !== at);
  if (!removed?.is_primary) return left;
  const next = left.findIndex((each) => each.kind === removed.kind);
  return next === -1 ? left : choosePrimary(left, next);
}

/** Make the row at `at` the primary one of its kind. */
export function choosePrimary(
  drafts: MethodDraft[],
  at: number,
): MethodDraft[] {
  const kind = drafts[at]?.kind;
  return drafts.map((each, index) =>
    each.kind === kind ? { ...each, is_primary: index === at } : each,
  );
}

/** Change one field of the row at `at`. */
export function changeRow(
  drafts: MethodDraft[],
  at: number,
  changes: Partial<MethodDraft>,
): MethodDraft[] {
  return drafts.map((each, index) =>
    index === at ? { ...each, ...changes } : each,
  );
}

/** What the API is sent: typed rows only, labels trimmed or null. */
export function methodsToSend(drafts: MethodDraft[]): Array<{
  kind: MethodDraft['kind'];
  value: string;
  label: string | null;
  is_primary: boolean;
}> {
  return drafts
    .filter((each) => each.value.trim())
    .map((each) => ({
      kind: each.kind,
      value: each.value.trim(),
      label: each.label.trim() || null,
      is_primary: each.is_primary,
    }));
}

/** A contact's kind as the app says it (FR-109). */
const KIND_LABELS: Record<string, string> = {
  landlord: 'Landlord',
  cook: 'Cook',
  internet: 'Internet',
  electricity: 'Electricity',
  gas: 'Gas',
  caretaker: 'Caretaker',
  other: 'Other',
};

export function kindLabel(kind: string): string {
  return KIND_LABELS[kind] ?? kind;
}

/** The kinds the sidebar's Contacts card names, in its order. */
const CARD_KINDS = ['cook', 'internet'];

/**
 * The sidebar's Contacts card: "Cook Rahima · Internet SpeedNet · 1 past"
 * (colivo-design/web). Each named by their first word; the past count only
 * when there is one.
 */
export function contactsSummary(
  current: Array<{ kind: string; name: string }>,
  pastCount: number,
): string {
  const named = CARD_KINDS.flatMap((kind) =>
    current
      .filter((each) => each.kind === kind)
      .map((each) => `${kindLabel(kind)} ${each.name.split(' ')[0]}`),
  );
  const past = pastCount > 0 ? [`${pastCount} past`] : [];
  return [...named, ...past].join(' · ');
}
