import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn, hash } from '@ember/helper';
import { on } from '@ember/modifier';
import { LinkTo } from '@ember/routing';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Choices, Entry, WhoCanPay } from '../../services/entries';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import type UploadsService from '../../services/uploads';
import { dayMonth, dayTime, formatDate } from '../../utils/dates';
import {
  areForText,
  billNote,
  historyReason,
  historyText,
  isCorrection,
  itemsText,
  paidFromText,
  paidParts,
  type PaidPart,
  returnReasonText,
  sendsAgain,
  splitText,
  statusText,
} from '../../utils/entries';
import { formatTaka } from '../../utils/money';
import { DEFAULT_TIME_ZONE, monthName, monthOf } from '../../utils/months';
import { firstName } from '../../utils/names';
import { isMove, moveFactsText, moveText } from '../../utils/moves';
import { paymentFactsText, purposeText } from '../../utils/payments';
import PutInForm from '../funds/put-in-form';
import Button, { buttonClasses } from '../ui/button';
import Card from '../ui/card';
import ScrollBox from '../ui/scroll-box';
import FormDialog from '../ui/form-dialog';
import AddGroceries from './add-groceries';
import BillForm from './bill-form';
import DeleteDialog from './delete-dialog';
import EntryActions from './entry-actions';
import EntryStatus from './entry-status';
import PartCorrection from './part-correction';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-[11px] text-left whitespace-nowrap';
const BACK =
  '-my-3 inline-flex min-h-touch items-center text-primary hover:text-primary-hover';

/** What each kind is called over its title; the others are money moved. */
const EYEBROWS: Partial<Record<Entry['kind'], string>> = {
  grocery: 'Grocery entry',
  bill: 'Bill entry',
  return: 'Return',
  fund_in: 'Payment',
};

type HistoryRow = NonNullable<Entry['history']>[number];
type Part = NonNullable<Entry['split']>['parts'][number];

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

  /** The form to edit it (B41) or correct it (Phase 5 B39) is open. */
  @tracked editing = false;
  /** Whom an expense can be paid to, and our bills (B42, B99). */
  @tracked choices: Choices = { payees: [], bills: [] };
  /** Who can pay, while an expense in parts is edited (B165). */
  @tracked whoCanPay?: WhoCanPay;
  /** The funds, while a payment is edited: who can get it (B8). */
  @tracked fundsNow: Fund[] = [];
  /** The delete dialog is open (B42). */
  @tracked deleting = false;

  get entry(): Entry | null {
    return this.entries.opened;
  }

  /** The entry's month, where "‹ Expenses" or "‹ Funds" goes back to (B48). */
  get month(): string {
    return monthOf(this.entry?.occurred_on ?? '');
  }

  /**
   * The whole expense, when this is one part of it (B167). A correction that
   * waits, or an earlier version, is shown as itself.
   */
  get split(): Entry['split'] {
    const { id, split } = this.entry ?? {};
    return split?.parts.some((part) => part.id === id) ? split : null;
  }

  /** A confirmed expense is corrected one part at a time (B169). */
  get changesPart(): boolean {
    return Boolean(this.split && this.entry?.can_correct);
  }

  /** The amount of all of it. */
  get amount(): string {
    return this.split?.amount ?? this.entry?.amount ?? '0';
  }

  /** "Hijam's part", or "your part". */
  get partName(): string {
    const { id, name } = this.entry?.member ?? { id: '', name: '' };
    return id === this.myId ? 'your part' : `${firstName(name)}'s part`;
  }

  /** Which of the buttons act on every part, and which on this one (B164). */
  get actsOn(): string {
    const { entry } = this;
    if (!entry || !this.split) return '';
    const whole = [
      entry.can_edit && (this.again ? 'Fix and send again' : 'Edit'),
      entry.can_delete && 'Delete',
      entry.can_confirm && 'Confirm',
      entry.can_confirm && 'Reject',
      !entry.can_confirm && entry.can_withdraw && 'Withdraw',
    ];
    const part = [
      entry.can_return && 'Return or exchange',
      entry.can_correct && (this.sendsCorrection ? 'Send correction' : 'Edit'),
    ];
    return [
      areForText(whole, 'the whole expense'),
      areForText(part, this.partName),
    ]
      .filter(Boolean)
      .join(' ');
  }

  /** Money still in someone's hands: it is listed on Funds (Phase 5 B63). */
  get isMoved(): boolean {
    return this.entry !== null && isMove(this.entry);
  }

  /** Money paid into a fund, not groceries (Phase 5 B1). */
  get isPayment(): boolean {
    return this.entry?.kind === 'fund_in';
  }

  /** Rejected: its sender fixes it and sends it again (B28). */
  get again(): boolean {
    return sendsAgain(this.entry);
  }

  /** A member's change to a confirmed entry is sent as a correction (B39). */
  get sendsCorrection(): boolean {
    return Boolean(this.entry?.can_correct) && !this.session.isOwnerOrManager;
  }

  /** The owner or a manager changes a confirmed entry directly (B42). */
  get canEdit(): boolean {
    const { entry } = this;
    return Boolean(
      entry?.can_edit || (entry?.can_correct && !this.sendsCorrection),
    );
  }

  get formTitle(): string {
    if (this.again) return 'Fix and send again';
    if (this.sendsCorrection) return 'Send correction';
    if (this.changesPart) return `Edit ${this.partName}`;
    if (this.isPayment) return 'Edit payment';
    return this.isBill ? 'Edit bill paid' : 'Edit groceries';
  }

  /** A bill paid (Phase 5 B28). */
  get isBill(): boolean {
    return this.entry?.kind === 'bill';
  }

  /** A return or exchange on an entry (Phase 5 B34). */
  get isReturn(): boolean {
    return this.entry?.kind === 'return';
  }

  /** "Grocery entry · October", "Payment · December", "Money moved · …". */
  get eyebrow(): string {
    const { entry } = this;
    if (!entry) return '';
    const what = EYEBROWS[entry.kind] ?? 'Money moved';
    return `${what} · ${monthName(monthOf(entry.occurred_on))}`;
  }

  /**
   * Groceries' items, what a payment was for ("Rent"), a bill's name, or
   * what else moved ("Given for Plumber").
   */
  get title(): string {
    const entry = this.entry;
    if (!entry) return '';
    if (this.isPayment || this.isBill) return purposeText(entry);
    if (this.isReturn) return 'Return or exchange';
    if (this.isMoved) return moveText(entry);
    return itemsText(entry);
  }

  /**
   * "12 Oct 2026 · bought by Maruf from Karim Store · paid from their
   * pocket"; a bill's
   * "paid by Maruf to Rahima Begum"; or a payment's: whom it was paid to, how,
   * and its transaction ID; else who had the money and has it now.
   */
  get facts(): string {
    const entry = this.entry;
    if (!entry) return '';
    if (this.isPayment) return paymentFactsText(entry);
    if (this.isMoved) return moveFactsText(entry);
    if (this.isReturn) {
      return `${formatDate(entry.occurred_on)} · returned by ${firstName(entry.member.name)}`;
    }
    const payee = entry.paid_to?.name;
    if (this.split) {
      const from = !this.isBill && payee ? `bought from ${payee} · ` : '';
      const to = this.isBill && payee ? ` to ${payee}` : '';
      return `${formatDate(entry.occurred_on)} · ${from}${splitText(this.split)}${to}`;
    }
    const words = paidFromText(entry, this.myId);
    // A new fund keeps the name it was given.
    const paidFrom =
      entry.fund?.kind === 'custom' ? words : words.toLowerCase();
    const who = firstName(entry.member.name);
    const what = this.isBill
      ? `paid by ${who}${payee ? ` to ${payee}` : ''}`
      : `bought by ${who}${payee ? ` from ${payee}` : ''}`;
    return `${formatDate(entry.occurred_on)} · ${what} · paid from ${paidFrom}`;
  }

  /** What a bill paid was noted with: "December salary". */
  get note(): string | null {
    return this.entry && this.isBill ? billNote(this.entry) : null;
  }

  /** What each source paid of an expense (B57). */
  get paid(): PaidPart[] {
    if (!this.entry || this.isMoved || this.isReturn || this.split) return [];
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

  /** Where a part came from, under Paid by. */
  partPaidFrom = (part: Part): string => paidFromText(part, this.myId);

  isThisOne = (part: Part): boolean => part.id === this.entry?.id;

  /** A history row's Change cell; "My pocket" when I bought them. */
  change = (row: HistoryRow): string =>
    historyText(row, this.entry?.member.id === this.myId);

  /**
   * What the form chooses from is read as it opens: a payment's holders
   * (B8), or whom an expense can be paid to and our bills (B42; Phase 5,
   * B112), and who can pay one in parts. An owed bill's payment keeps both; a
   * part's correction chooses from neither.
   */
  @action async edit(open: boolean): Promise<void> {
    if (open && this.isPayment) this.fundsNow = await this.funds.list();
    if (open && !this.isPayment && !this.changesPart) {
      const [choices, whoCanPay] = await Promise.all([
        this.entry?.bill ? this.choices : this.entries.choices(),
        this.split ? this.entries.spendableBy() : undefined,
      ]);
      this.choices = choices;
      this.whoCanPay = whoCanPay;
    }
    this.editing = open;
  }

  /**
   * Saved: a correction that counts at once opens as its own page (B42), and
   * an expense in parts edited from another part's page as its first (B165).
   */
  @action saved(entry: Entry): void {
    this.editing = false;
    const counts = entry.status === 'confirmed' || !isCorrection(entry);
    if (entry.id !== this.entry?.id && counts) {
      this.router.transitionTo('authenticated.expenses.entry', entry.id);
    }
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
            {{#if this.isMoved}}
              <LinkTo
                @route="authenticated.funds"
                @query={{hash month=this.month}}
                class={{BACK}}
                data-test-back-to-funds
              >‹ Funds</LinkTo>
            {{else}}
              <LinkTo
                @route="authenticated.expenses.index"
                @query={{hash month=this.month}}
                class={{BACK}}
                data-test-back-to-expenses
              >‹ Expenses</LinkTo>
            {{/if}}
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
                  >{{formatTaka this.amount}}</p>
                  <p class="text-sm/normal text-ink-soft" data-test-entry-facts>
                    {{this.facts}}
                  </p>
                  {{#if this.note}}
                    <p
                      class="text-sm/normal text-ink-soft"
                      data-test-entry-note
                    >{{this.note}}</p>
                  {{/if}}
                  {{#if this.split}}
                    <p class="pt-1 text-xs text-muted">Paid by</p>
                    <ul
                      class="flex flex-col text-sm tabular-nums"
                      aria-label="Paid by"
                    >
                      {{#each this.split.parts as |part|}}
                        <li class="border-t border-divider">
                          <LinkTo
                            @route="authenticated.expenses.entry"
                            @model={{part.id}}
                            class="flex min-h-touch items-center justify-between gap-3
                              {{if
                                (this.isThisOne part)
                                'font-semibold text-ink'
                                'text-primary hover:text-primary-hover'
                              }}"
                            aria-current={{if (this.isThisOne part) "page"}}
                            data-test-paid-part={{part.id}}
                          >
                            <span>{{firstName part.member.name}}
                              ·
                              {{this.partPaidFrom part}}</span>
                            <span>{{formatTaka part.amount}}</span>
                          </LinkTo>
                        </li>
                      {{/each}}
                    </ul>
                  {{/if}}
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
                  {{#if this.entry.bill}}
                    <LinkTo
                      @route="authenticated.expenses.bill"
                      @model={{this.entry.bill.id}}
                      class="inline-flex min-h-touch items-center text-sm text-primary hover:text-primary-hover"
                      data-test-see-bill
                    >See the bill ›</LinkTo>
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
                  {{#if this.entry.replaced_by}}
                    <LinkTo
                      @route="authenticated.expenses.entry"
                      @model={{this.entry.replaced_by}}
                      class="inline-flex min-h-touch items-center text-sm text-primary hover:text-primary-hover"
                      data-test-current-version
                    >Corrected · see the current one ›</LinkTo>
                  {{else}}
                    <EntryStatus @entry={{this.entry}} />
                  {{/if}}
                  {{#if this.entry.cant_change}}
                    <p
                      class="text-[13px] text-muted"
                      data-test-cant-change
                    >{{this.entry.cant_change}}</p>
                  {{/if}}
                  <div class="flex flex-wrap items-center gap-2 pt-1">
                    {{#if this.entry.can_return}}
                      <LinkTo
                        @route="authenticated.expenses.return"
                        @model={{this.entry.id}}
                        class={{buttonClasses "secondary"}}
                        data-test-return-entry
                      >Return or exchange</LinkTo>
                    {{/if}}
                    {{#if this.sendsCorrection}}
                      <Button
                        @variant="secondary"
                        data-test-correct-entry
                        {{on "click" (fn this.edit true)}}
                      >Send correction</Button>
                    {{/if}}
                    {{#if this.canEdit}}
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
                  {{#if this.actsOn}}
                    <p class="text-[13px] text-muted" data-test-acts-on>
                      {{this.actsOn}}
                    </p>
                  {{/if}}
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
                        <td
                          class="min-w-60 px-3.5 py-[11px] text-left"
                        >{{this.change row}}</td>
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
          >Once an entry is confirmed, a member's change is sent for
            confirmation with Send correction; the owner or a manager changes it
            directly and the member is told. A rejected one can be fixed and
            sent again. Correcting or deleting asks for a reason. Nothing is
            really erased; it stays in the history.</p>
        </div>
      </div>
      {{#if this.editing}}
        {{#if this.isPayment}}
          <FormDialog @title={{this.formTitle}} @onClose={{fn this.edit false}}>
            <PutInForm
              @funds={{this.fundsNow}}
              @entry={{this.entry}}
              @onSaved={{this.saved}}
            />
          </FormDialog>
        {{else if this.changesPart}}
          <FormDialog @title={{this.formTitle}} @onClose={{fn this.edit false}}>
            <PartCorrection @entry={{this.entry}} @onSaved={{this.saved}} />
          </FormDialog>
        {{else if this.isBill}}
          <FormDialog @title={{this.formTitle}} @onClose={{fn this.edit false}}>
            <BillForm
              @entry={{this.entry}}
              @spendableBy={{this.whoCanPay}}
              @categories={{this.choices.bills}}
              @contacts={{this.choices.payees}}
              @onSaved={{this.saved}}
            />
          </FormDialog>
        {{else}}
          <FormDialog @title={{this.formTitle}} @onClose={{fn this.edit false}}>
            <AddGroceries
              @entry={{this.entry}}
              @spendableBy={{this.whoCanPay}}
              @contacts={{this.choices.payees}}
              @onSaved={{this.saved}}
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
