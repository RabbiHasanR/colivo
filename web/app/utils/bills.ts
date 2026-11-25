import { formatTaka } from './money';

/** A bill's group as the design says it, and its tag's colour. */
const CLASSES: Record<
  string,
  { label: string; tone: 'grey' | 'blue' | 'purple' }
> = {
  rent: { label: 'Rent', tone: 'grey' },
  prepaid: { label: 'Prepaid', tone: 'blue' },
  postpaid: { label: 'Postpaid', tone: 'purple' },
  other: { label: 'Other', tone: 'grey' },
};

export function classLabel(billClass: string): string {
  return CLASSES[billClass]?.label ?? billClass;
}

export function classTone(billClass: string): 'grey' | 'blue' | 'purple' {
  return CLASSES[billClass]?.tone ?? 'grey';
}

/** How a bill is split, from its group: "By room" for rent, else "Equal". */
export function splitLabel(split: string): string {
  return split === 'by_room' ? 'By room' : 'Equal';
}

/** A bill's estimate every month, or "Actual only" without one (FR-100). */
export function estimateText(estimate: string | null | undefined): string {
  return estimate ? formatTaka(estimate) : 'Actual only';
}

/** Whom a bill is paid to: "Rahima Begum · 01911-223344", "… (left)", or "—". */
export function paidToText(
  paidTo:
    { name: string; phone?: string | null; left: boolean } | null | undefined,
): string {
  if (!paidTo) return '—';
  if (paidTo.left) return `${paidTo.name} (left)`;
  return paidTo.phone ? `${paidTo.name} · ${paidTo.phone}` : paidTo.name;
}
