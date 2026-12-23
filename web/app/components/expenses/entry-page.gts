import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn, hash } from '@ember/helper';
import { on } from '@ember/modifier';
import { LinkTo } from '@ember/routing';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Entry } from '../../services/entries';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import type UploadsService from '../../services/uploads';
import { dayMonth, dayTime, formatDate } from '../../utils/dates';
import {
  historyReason,
  historyText,
  itemsText,
  paidFromText,
  paidParts,
  type PaidPart,
  returnReasonText,
  sendsAgain,
  statusText,
} from '../../utils/entries';
import { fundOf } from '../../utils/funds';
import { formatTaka } from '../../utils/money';
import { DEFAULT_TIME_ZONE, monthName, monthOf } from '../../utils/months';
import { firstName } from '../../utils/names';
import { paymentFactsText, purposeText } from '../../utils/payments';
import PayBillPage from '../i-paid/pay-bill-page';
import PaymentForm from '../i-paid/payment-form';
import Button, { buttonClasses } from '../ui/button';
import Card from '../ui/card';
import ScrollBox from '../ui/scroll-box';
import FormDialog from '../ui/form-dialog';
import AddGroceries from './add-groceries';
import DeleteDialog from './delete-dialog';
import EntryActions from './entry-actions';
import EntryStatus from './entry-status';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-[11px] text-left whitespace-nowrap';

type HistoryRow = NonNullable<Entry['history']>[number];

/** A return under its entry: "14 Dec · ৳450 back · Confirmed" (B36). */
const returnRow = (entry: Entry): string =>
  `${dayMonth(entry.occurred_on)} · ${formatTaka(entry.amount)} back · ${statusText(entry)}`;

/** When a history row happened, in the home's time zone. */
const when = (row: HistoryRow): string => dayTime(row.at, DEFAULT_TIME_ZONE);

/**
 * An entry on its own page (colivo-design/web/WebEntryHistory.html): its
 * items, amount, receipt and status, what may be done with it, and its
 * history (B40). It shows `entries.opened`.
 */
export default class EntryPage extends Component {
  @service declare entries: EntriesService;
  @service declare funds: FundsService;
  @service declare router: RouterService;
  @service declare session: SessionService;
  @service declare uploads: UploadsService;

  /** The edit form is open (B41). */
  @tracked editing = false;
  /** The fund a payment being edited went into: who can get it (B8). */
  @tracked paidInto: Fund | undefined;
  /** The delete dialog is open (B42). */
  @tracked deleting = false;

  get entry(): Entry | null {
    return this.entries.opened;
  }

  /** The entry's month, where "‹ Expenses" goes back to (B48). */
  get month(): string {
    return monthOf(this.entry?.occurred_on ?? '');
  }

  /** Money paid into a fund, not groceries (Phase 5 B1). */
  get isPayment(): boolean {
    return this.entry?.kind === 'fund_in';
  }

  /** Rejected: its sender fixes it and sends it again (B28). */
  get again(): boolean {
    return sendsAgain(this.entry);
  }

  /** A bill paid (Phase 5 B28). */
  get isBill(): boolean {
    return this.entry?.kind === 'bill';
  }

  /** A return or exchange on an entry (Phase 5 B34). */
  get isReturn(): boolean {
    return this.entry?.kind === 'return';
  }

  /** "Grocery entry · October", "Payment · December", "Bill entry · …". */
  get eyebrow(): string {
    const date = this.entry?.occurred_on ?? '';
    const what = this.isPayment
      ? 'Payment'
      : this.isBill
        ? 'Bill entry'
        : this.isReturn
          ? 'Return'
          : 'Grocery entry';
    return date ? `${what} · ${monthName(monthOf(date))}` : '';
  }

  /** Groceries' items, what a payment was for ("Rent"), or a bill's name. */
  get title(): string {
    const entry = this.entry;
    if (!entry) return '';
    if (this.isPayment || this.isBill) return purposeText(entry);
    if (this.isReturn) return 'Return or exchange';
    return itemsText(entry);
  }

  /**
   * "12 Oct 2026 · bought by Maruf · paid from their pocket"; a bill's
   * "paid by Maruf to Rahima"; or a payment's: whom it was paid to, how,
   * and its transaction ID.
   */
  get facts(): string {
    const entry = this.entry;
    if (!entry) return '';
    if (this.isPayment) return paymentFactsText(entry);
    if (this.isReturn) {
      return `${formatDate(entry.occurred_on)} · returned by ${firstName(entry.member.name)}`;
    }
    const paidFrom = paidFromText(entry, this.myId).toLowerCase();
    const who = firstName(entry.member.name);
    const to = entry.paid_to ? ` to ${firstName(entry.paid_to.name)}` : '';
    const what = this.isBill ? `paid by ${who}${to}` : `bought by ${who}`;
    return `${formatDate(entry.occurred_on)} · ${what} · paid from ${paidFrom}`;
  }

  /** What each source paid of groceries (B57); a payment has no parts. */
  get paid(): PaidPart[] {
    if (!this.entry || this.isPayment || this.isReturn) return [];
    return paidParts(this.entry, this.myId);
  }

  /** A return's Value returned, Taken instead, Money back and Reason. */
  get returnFacts(): Array<{ label: string; value: string }> {
    const entry = this.entry;
    if (!entry || !this.isReturn) return [];
    const taken = entry.taken ?? '0';
    return [
      { label: 'Value returned', value: formatTaka(entry.returned ?? '0') },
      ...(Number(taken) > 0
        ? [
            {
              label: 'Taken instead',
              value: `${entry.note ?? ''} ${formatTaka(taken)}`,
            },
          ]
        : []),
      { label: 'Money back', value: formatTaka(entry.amount) },
      { label: 'Reason', value: returnReasonText(entry.return_reason ?? '') },
    ];
  }

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  /** The entry a return is on. */
  get originalId(): string {
    return this.entry?.original_id ?? '';
  }

  /**
   * A history row's Change cell; "My pocket" when I bought them, and money
   * given named by the entry's fund.
   */
  change = (row: HistoryRow): string =>
    historyText(
      row,
      this.entry?.member.id === this.myId,
      this.entry?.fund ?? null,
    );

  /** A payment's form needs its fund's holders, read as it opens (B8). */
  @action async edit(open: boolean): Promise<void> {
    const fund = this.entry?.fund;
    if (open && this.isPayment && fund) {
      this.paidInto = fundOf(await this.funds.list(), fund);
    }
    this.editing = open;
  }

  @action delete(open: boolean): void {
    this.deleting = open;
  }

  /** Deleted: back to Expenses at its month, where it is gone (B49). */
  @action deleted(): void {
    this.deleting = false;
    this.router.transitionTo('authenticated.expenses.index', {
      queryParams: { month: this.month },
    });
  }

  /** A photo shows as itself; a PDF, the other kind, as a tile (B47). */
  get receiptIsPhoto(): boolean {
    return this.entry?.receipt_type?.startsWith('image/') ?? false;
  }

  /** Open the receipt in a new tab, as a row does (B7). */
  @action async openReceipt(id: string): Promise<void> {
    await this.uploads.open(id);
  }

  <template>
    {{#if this.entry}}
      <div class="flex flex-col gap-5" data-test-entry-page>
        <div class="flex flex-col gap-1">
          <p class="text-[13px] text-muted">
            <LinkTo
              @route="authenticated.expenses.index"
              @query={{hash month=this.month}}
              class="-my-3 inline-flex min-h-touch items-center text-primary hover:text-primary-hover"
              data-test-back-to-expenses
            >‹ Expenses</LinkTo>
          </p>
          <p class="text-[13px] text-muted" data-test-entry-eyebrow>
            {{this.eyebrow}}
          </p>
          <h1
            class="min-w-0 text-3xl font-semibold break-words"
            data-test-entry-title
          >
            {{this.title}}
          </h1>
        </div>
        <div class="flex flex-wrap items-start gap-4">
          <div class="flex min-w-0 flex-[999_1_640px] flex-col gap-4">
            <Card class="flex min-w-0 flex-col" aria-label="Entry">
              <h2 class="px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold">
                Entry
              </h2>
              <div class="flex flex-wrap gap-4 px-4 pt-1 pb-4">
                {{#if this.entry.receipt_id}}
                  <div class="flex min-w-0 flex-[1_1_220px] flex-col gap-2">
                    <button
                      type="button"
                      class="flex h-[220px] items-center justify-center overflow-hidden rounded-xl bg-tag-rent"
                      aria-label="Open receipt in a new tab"
                      {{on "click" (fn this.openReceipt this.entry.receipt_id)}}
                    >
                      {{#if this.receiptIsPhoto}}
                        <img
                          src={{this.entry.receipt_url}}
                          alt=""
                          class="size-full object-contain"
                          data-test-receipt-picture
                        />
                      {{else}}
                        <span
                          class="text-lg font-semibold text-muted"
                          data-test-receipt-pdf
                        >PDF</span>
                      {{/if}}
                    </button>
                    <Button
                      @variant="outline"
                      data-test-open-receipt
                      {{on "click" (fn this.openReceipt this.entry.receipt_id)}}
                    >Open receipt</Button>
                  </div>
                {{/if}}
                <div class="flex min-w-0 flex-[1_1_260px] flex-col gap-1.5">
                  <p
                    class="font-display text-[28px] font-semibold"
                    data-test-entry-amount
                  >{{formatTaka this.entry.amount}}</p>
                  <p class="text-sm/normal text-ink-soft" data-test-entry-facts>
                    {{this.facts}}
                  </p>
                  <ul class="flex flex-col gap-0.5 text-sm tabular-nums">
                    {{#each this.paid as |part|}}
                      <li class="flex gap-2" data-test-entry-paid>
                        <span class="text-ink-soft">{{part.source}}</span>
                        <span class="font-semibold">{{formatTaka
                            part.amount
                          }}</span>
                      </li>
                    {{/each}}
                  </ul>
                  {{#if this.isReturn}}
                    <ul class="flex flex-col text-sm tabular-nums">
                      {{#each this.returnFacts as |fact|}}
                        <li
                          class="flex justify-between gap-3 border-t border-divider py-1.5"
                          data-test-entry-return-fact
                        >
                          <span class="text-ink-soft">{{fact.label}}</span>
                          <span>{{fact.value}}</span>
                        </li>
                      {{/each}}
                    </ul>
                    <p class="text-sm">
                      <LinkTo
                        @route="authenticated.expenses.entry"
                        @model={{this.originalId}}
                        class="inline-flex min-h-touch items-center text-primary hover:text-primary-hover"
                        data-test-return-of
                      >Open the entry it returns ›</LinkTo>
                    </p>
                    {{#if this.entry.taken_receipt_id}}
                      <Button
                        @variant="outline"
                        data-test-open-taken-receipt
                        {{on
                          "click"
                          (fn this.openReceipt this.entry.taken_receipt_id)
                        }}
                      >Open receipt for what was taken</Button>
                    {{/if}}
                  {{/if}}
                  {{#if this.entry.lines.length}}
                    <ul class="flex flex-col text-sm tabular-nums">
                      {{#each this.entry.lines as |line|}}
                        <li
                          class="flex justify-between gap-3 border-t border-divider py-1.5"
                          data-test-entry-line
                        >
                          <span>{{line.name}}</span>
                          <span>{{formatTaka line.price}}</span>
                        </li>
                      {{/each}}
                    </ul>
                  {{/if}}
                  {{#if this.entry.returns.length}}
                    <ul
                      class="flex flex-col text-sm tabular-nums"
                      aria-label="Returns"
                    >
                      {{#each this.entry.returns as |returned|}}
                        <li class="border-t border-divider">
                          <LinkTo
                            @route="authenticated.expenses.entry"
                            @model={{returned.id}}
                            class="flex min-h-touch items-center text-primary hover:text-primary-hover"
                            data-test-entry-return={{returned.id}}
                          >{{returnRow returned}}</LinkTo>
                        </li>
                      {{/each}}
                    </ul>
                  {{/if}}
                  <EntryStatus @entry={{this.entry}} />
                  <div class="flex flex-wrap items-center gap-2 pt-1">
                    {{#if this.entry.can_return}}
                      <LinkTo
                        @route="authenticated.expenses.return"
                        @model={{this.entry.id}}
                        class={{buttonClasses "secondary"}}
                        data-test-return-entry
                      >Return or exchange</LinkTo>
                    {{/if}}
                    {{#if this.entry.can_edit}}
                      {{#if this.again}}
                        <Button
                          @variant="secondary"
                          data-test-fix-entry
                          {{on "click" (fn this.edit true)}}
                        >Fix and send again</Button>
                      {{else}}
                        <Button
                          @variant="secondary"
                          data-test-edit-entry
                          {{on "click" (fn this.edit true)}}
                        >Edit</Button>
                      {{/if}}
                    {{/if}}
                    {{#if this.entry.can_delete}}
                      <Button
                        @variant="secondary"
                        data-test-delete-entry
                        {{on "click" (fn this.delete true)}}
                      >Delete</Button>
                    {{/if}}
                    <EntryActions @entry={{this.entry}} />
                  </div>
                </div>
              </div>
            </Card>
            <Card
              class="flex min-w-0 flex-col overflow-hidden"
              aria-label="History"
            >
              <h2 class="px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold">
                History
              </h2>
              <ScrollBox>
                <table
                  class="w-full border-collapse text-sm tabular-nums"
                  data-test-history
                >
                  <thead>
                    <tr>
                      <th scope="col" class={{HEAD}}>When</th>
                      <th scope="col" class={{HEAD}}>Who</th>
                      <th scope="col" class={{HEAD}}>Change</th>
                      <th scope="col" class={{HEAD}}>Reason</th>
                    </tr>
                  </thead>
                  <tbody>
                    {{#each this.entry.history as |row|}}
                      <tr class="border-t border-divider" data-test-history-row>
                        <th scope="row" class="{{CELL}} font-medium">
                          {{when row}}
                        </th>
                        <td class={{CELL}}>{{firstName row.by}}</td>
                        <td class={{CELL}}>{{this.change row}}</td>
                        <td class="{{CELL}} text-ink-soft">{{historyReason
                            row
                          }}</td>
                      </tr>
                    {{/each}}
                  </tbody>
                </table>
              </ScrollBox>
            </Card>
          </div>
          <p
            class="flex-[1_1_300px] rounded-field bg-tag-rent px-3.5 py-3 text-sm/normal text-tag-rent-ink"
            data-test-entry-note
          >Only a waiting entry can be edited; a rejected one can be fixed and
            sent again. Deleting asks for a reason. Nothing is really erased; it
            stays in the history.</p>
        </div>
      </div>
      {{#if this.editing}}
        {{#if this.isPayment}}
          {{#if this.paidInto}}
            <FormDialog
              @title={{if this.again "Fix and send again" "Edit payment"}}
              @onClose={{fn this.edit false}}
            >
              <PaymentForm
                @fund={{this.paidInto}}
                @entry={{this.entry}}
                @onSaved={{fn this.edit false}}
              />
            </FormDialog>
          {{/if}}
        {{else if this.isBill}}
          <FormDialog
            @title={{if this.again "Fix and send again" "Edit bill paid"}}
            @onClose={{fn this.edit false}}
          >
            <PayBillPage
              @entry={{this.entry}}
              @onSaved={{fn this.edit false}}
            />
          </FormDialog>
        {{else}}
          <FormDialog
            @title={{if this.again "Fix and send again" "Edit groceries"}}
            @onClose={{fn this.edit false}}
          >
            <AddGroceries
              @entry={{this.entry}}
              @onSaved={{fn this.edit false}}
            />
          </FormDialog>
        {{/if}}
      {{/if}}
      {{#if this.deleting}}
        <DeleteDialog
          @entry={{this.entry}}
          @onClose={{fn this.delete false}}
          @onDeleted={{this.deleted}}
        />
      {{/if}}
    {{/if}}
  </template>
}
