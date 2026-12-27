import { dayMonth } from './dates';
import { formatTaka } from './money';
import { monthName } from './months';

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

const STATUS_TONES: Record<string, 'brown' | 'amber' | 'teal'> = {
  not_paid: 'brown',
  part_paid: 'amber',
  paid: 'teal',
};

/** A bill's status tag colour: brown not paid, amber part paid, teal paid. */
export function billStatusTone(status: string): 'brown' | 'amber' | 'teal' {
  return STATUS_TONES[status] ?? 'brown';
}

/** Which bill?'s last choice: one that isn't in our bills (B57, B67). */
export const ANOTHER_BILL = { value: 'another', label: '+ Another bill' };

/**
 * After "Plumber ৳800 is saved.": a bill saved to our bills with it is one
 * of ours from now on (B58, B69).
 */
export function nowOursText(newBill: string | undefined): string {
  return newBill ? ` ${newBill} is now in our bills.` : '';
}

interface BillLine {
  bill_id: string | null;
  name: string;
  bill_category: { bill_class: string };
  month: string;
  amount: string;
}

/** What the home still owes: this month's bills, then earlier months'. */
export function linesLeft<T>(toPay: {
  lines: readonly T[];
  earlier: ReadonlyArray<{ lines: readonly T[] }>;
}): T[] {
  return [...toPay.lines, ...toPay.earlier.flatMap((each) => each.lines)];
}

/**
 * The bills money can be given for or paid toward (B23, B24): those with
 * something left; Estimated lines have no bill yet, so they aren't among
 * them.
 */
export function billsToChoose<T extends BillLine>(
  toPay: Parameters<typeof linesLeft<T>>[0],
): T[] {
  return linesLeft(toPay).filter((line) => line.bill_id !== null);
}

/**
 * What Mark paid opens the form on (Phase 5, B60): the line's bill, or for
 * an Estimated one, which has none yet, its bill category and month.
 */
export function lineId(line: {
  bill_id: string | null;
  bill_category: { id: string };
  month: string;
}): string {
  return line.bill_id ?? `${line.bill_category.id}.${line.month}`;
}

/**
 * A bill to choose: "Cook · ৳1,500 · Postpaid", or "Cook · ৳300 · From
 * November" for an earlier month's (B23).
 */
export function billChoiceText(line: BillLine, month: string): string {
  const when =
    line.month === month
      ? classLabel(line.bill_category.bill_class)
      : `From ${monthName(line.month)}`;
  return `${line.name} · ${formatTaka(line.amount)} · ${when}`;
}

/**
 * A bill to pay among Add expense's bills: "Electricity · ৳1,840 to pay",
 * "Gas · Estimated ৳1,080", or "Cook · ৳300 to pay · From November" for an
 * earlier month's (Phase 5, B54).
 */
export function toPayChoiceText(
  line: { name: string; month: string; amount: string; estimated: boolean },
  month: string,
): string {
  const amount = formatTaka(line.amount);
  return [
    line.name,
    line.estimated ? `Estimated ${amount}` : `${amount} to pay`,
    ...(line.month === month ? [] : [`From ${monthName(line.month)}`]),
  ].join(' · ');
}
