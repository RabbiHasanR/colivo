import { dayMonth } from './dates';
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

const STATUSES: Record<string, string> = {
  not_paid: 'Not paid',
  part_paid: 'Part paid',
  paid: 'Paid',
};

/** How much of a bill the home owes is paid: Not paid, Part paid or Paid. */
export function billStatusText(status: string): string {
  return STATUSES[status] ?? status;
}

/** How much of a bill the home owes is paid: "Paid ৳1,000 of ৳2,500". */
export function billPaidText(bill: { paid: string; amount: string }): string {
  return `Paid ${formatTaka(bill.paid)} of ${formatTaka(bill.amount)}`;
}

/** A bill's note and due date, as Bills to pay says them: "December salary · 31 Dec". */
export function dueText(line: {
  note: string | null;
  due_on: string | null;
}): string {
  const parts = [line.note, line.due_on ? dayMonth(line.due_on) : null];
  return parts.filter(Boolean).join(' · ') || '—';
}

/** A class's name in Bills to pay's totals: the "other" class is Household. */
export function classTotalLabel(billClass: string): string {
  return billClass === 'other' ? 'Household' : classLabel(billClass);
}

const STATUS_TONES: Record<string, 'brown' | 'amber' | 'teal'> = {
  not_paid: 'brown',
  part_paid: 'amber',
  paid: 'teal',
};

/** A bill's status tag colour: brown not paid, amber part paid, teal paid. */
export function billStatusTone(status: string): 'brown' | 'amber' | 'teal' {
  return STATUS_TONES[status] ?? 'brown';
}
