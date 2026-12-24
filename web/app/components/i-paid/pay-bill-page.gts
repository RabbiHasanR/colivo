import type Owner from '@ember/owner';
import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn, get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type BillsService from '../../services/bills';
import type { ToPayLine } from '../../services/bills';
import type { BillCategory } from '../../services/bill-categories';
import type EntriesService from '../../services/entries';
import type { BillPaymentFields, Entry } from '../../services/entries';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import { billChoiceText, billsToChoose } from '../../utils/bills';
import { dayMonth, todayIn } from '../../utils/dates';
import { NEW_RECEIPT_LABEL, SEND_AGAIN, sendsAgain } from '../../utils/entries';
import type { UploadedFile } from '../../utils/files';
import { fundOf, isNone } from '../../utils/funds';
import { newId } from '../../utils/ids';
import { amountToType, formatTaka } from '../../utils/money';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { checksRefusal, entryRefusal, type Refusal } from '../../utils/refusal';
import { eq } from '../../utils/template';
import FilePicker from '../files/file-picker';
import Button from '../ui/button';
import { choiceClasses } from '../ui/choice-classes';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Select, { type SelectOption } from '../ui/select';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';

const RECEIPT_LABEL = '+ Receipt, screenshot or photo (required)';
const NO_RECEIPT = 'Add a receipt, screenshot or photo.';

/** Where a bill was paid from, as the design offers it (WebPayBill.html). */
type From = 'given' | 'given_pocket' | 'pocket';

/** What each choice of Paid from does (requirements.md → Screens). */
const FROM_LINES: Record<From, string> = {
  given: 'Paid with the money you were given.',
  given_pocket: 'The extra above the money given is credited to you.',
  pocket: 'All of it is credited to you.',
};

interface PayBillPageSignature {
  Args: {
    /** The home's bills (bill categories) that are not removed. */
    categories?: BillCategory[];
    /** The home's current contacts, whom a bill may have been paid to. */
    contacts?: Array<{ id: string; name: string }>;
    /** The bill chosen when it opens: from Home's money given or Bills to pay. */
    billId?: string | null;
    /** The current time; tests fix it. */
    now?: Date;
    /** A bill paid to edit, or to fix and send again, instead (B28). */
    entry?: Entry;
    /** Called once the bill paid is saved. */
    onSaved?: (saved: Entry) => void;
  };
}

/**
 * I paid a bill (colivo-design/web/WebPayBill.html): a member reports a bill
 * they paid, toward one of the bills to pay or on the spot under a bill
 * category, from the home fund money given to them, their pocket or both,
 * in one entry with one receipt (B24, B25). It waits for the owner or a
 * manager. Each keeps its id until it is saved,
 * so a retry saves it once.
 */
export default class PayBillPage extends Component<PayBillPageSignature> {
  @service declare bills: BillsService;
  @service declare entries: EntriesService;
  @service declare funds: FundsService;
  @service declare session: SessionService;

  @tracked id = newId();
  @tracked choice = this.args.billId ?? '';
  @tracked chosenFrom: From | null = null;
  @tracked note = '';
  @tracked chosenPaidTo: string | null = null;
  @tracked amount = '';
  @tracked typedDate: string | null = null;
  @tracked receipt: UploadedFile | null = null;
  @tracked refusal: Refusal | null = null;

  /** An edit starts from the bill paid as it is; its bill stays (B28). */
  constructor(owner: Owner, args: PayBillPageSignature['Args']) {
    super(owner, args);
    const { entry } = args;
    if (!entry) return;
    this.choice = entry.bill?.id ?? entry.bill_category?.id ?? '';
    this.typedDate = entry.occurred_on;
    this.amount = amountToType(entry.amount);
    this.note = entry.note ?? '';
    this.chosenPaidTo = entry.paid_to?.id ?? null;
    const pocket = Number(entry.pocket_part) > 0;
    this.chosenFrom =
      entry.shared_from !== 'given'
        ? 'pocket'
        : pocket
          ? 'given_pocket'
          : 'given';
    if (entry.receipt_id && !sendsAgain(entry)) {
      this.receipt = { id: entry.receipt_id, name: 'Current receipt' };
    }
  }

  /** A rejected bill paid fixed and sent again, with a new receipt (B28). */
  get again(): boolean {
    return sendsAgain(this.args.entry);
  }

  get receiptLabel(): string {
    return this.again ? NEW_RECEIPT_LABEL : RECEIPT_LABEL;
  }

  /** Sent again, it waits for its new receipt (B29). */
  get waitsForReceipt(): boolean {
    return this.again && !this.receipt;
  }

  get saveLabel(): string {
    if (this.args.entry) return this.again ? SEND_AGAIN : 'Save changes';
    return this.savedRightAway ? 'Save' : 'Send for confirmation';
  }

  /** The bills to pay of this month and earlier ones. */
  get billLines(): ToPayLine[] {
    return this.bills.toPay ? billsToChoose(this.bills.toPay) : [];
  }

  get choiceOptions(): SelectOption[] {
    const { entry } = this.args;
    if (entry) {
      // An edit keeps its bill: the only choice (B28).
      const name = entry.bill?.name ?? entry.bill_category?.name ?? '';
      const label = entry.bill ? name : `${name} · Paid on the spot`;
      return [{ value: this.choice, label }];
    }
    const month = this.bills.toPay?.month ?? '';
    return [
      { value: '', label: 'Choose the bill' },
      ...this.billLines.map((line) => ({
        value: line.bill_id ?? '',
        label: billChoiceText(line, month),
      })),
      ...(this.args.categories ?? []).map((category) => ({
        value: category.id,
        label: `${category.name} · Paid on the spot`,
      })),
    ];
  }

  get line(): ToPayLine | undefined {
    return this.billLines.find((each) => each.bill_id === this.choice);
  }

  /** The bill category of a bill paid on the spot (B25). */
  get category(): BillCategory | undefined {
    if (this.line) return undefined;
    return this.args.categories?.find((each) => each.id === this.choice);
  }

  /** Paid on the spot: it says what it was and whom it was paid to. */
  get onTheSpot(): boolean {
    const { entry } = this.args;
    return entry ? !entry.bill : this.category !== undefined;
  }

  /** Whom a bill paid on the spot was paid to: its category's at first. */
  get paidTo(): string {
    return this.chosenPaidTo ?? this.category?.paid_to?.id ?? '';
  }

  get paidToOptions(): SelectOption[] {
    return [
      { value: '', label: 'Choose who got it' },
      ...(this.args.contacts ?? []).map(({ id, name }) => ({
        value: id,
        label: name,
      })),
    ];
  }

  /** What a bill paid names: its bill, or on the spot its category. */
  get paysFor(): Partial<BillPaymentFields> {
    if (!this.category) return { bill_id: this.choice };
    return {
      bill_category_id: this.category.id,
      note: this.note,
      paid_to_contact_id: this.paidTo || null,
    };
  }

  /** The home fund money given to me that I can still spend. */
  get given(): string | undefined {
    // An edit counts its own part as not spent (B28).
    if (this.args.entry) return this.args.entry.spendable?.given;
    const fund: Fund | undefined = fundOf(this.funds.shown, 'home');
    const myId = this.session.me?.membership.id;
    return fund?.with_shoppers.find((each) => each.id === myId)?.can_spend;
  }

  /** "Due 31 Dec · you were given ৳1,500". */
  get dueLine(): string {
    const due = this.line?.due_on;
    return [
      due ? `Due ${dayMonth(due)}` : null,
      this.given ? `you were given ${formatTaka(this.given)}` : null,
    ]
      .filter(Boolean)
      .join(' · ');
  }

  get hasGiven(): boolean {
    return this.given !== undefined && !isNone(this.given);
  }

  /** The money given first while I have some, else the pocket. */
  get from(): From {
    return this.chosenFrom ?? (this.hasGiven ? 'given' : 'pocket');
  }

  /** The money given is offered only while I have some (B24). */
  get fromOptions(): Array<{ value: From; label: string }> {
    const pocket = { value: 'pocket' as const, label: 'All from my pocket' };
    if (!this.hasGiven) return [pocket];
    return [
      {
        value: 'given',
        label: `Money given to me (${formatTaka(this.given ?? '0')})`,
      },
      { value: 'given_pocket', label: 'Given money + my pocket' },
      pocket,
    ];
  }

  get fromLine(): string {
    return FROM_LINES[this.from];
  }

  /** The owner's and a manager's are saved confirmed (FR-75). */
  get savedRightAway(): boolean {
    return this.session.isOwnerOrManager;
  }

  get date(): string {
    return (
      this.typedDate ?? todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE)
    );
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  get receiptError(): string | undefined {
    return this.refusal?.fieldErrors['receipt_id']?.[0];
  }

  @action choose(value: string): void {
    this.choice = value;
    this.chosenPaidTo = null;
  }

  @action setNote(value: string): void {
    this.note = value;
  }

  @action choosePaidTo(value: string): void {
    this.chosenPaidTo = value;
  }

  @action chooseFrom(value: From): void {
    this.chosenFrom = value;
  }

  @action setAmount(value: string): void {
    this.amount = value;
  }

  @action setDate(value: string): void {
    this.typedDate = value;
  }

  @action uploaded(file: UploadedFile): void {
    this.receipt = file;
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    // Every bill paid needs its receipt (FR-74).
    this.refusal = this.receipt
      ? null
      : checksRefusal({ receipt_id: [NO_RECEIPT] });
    if (!this.receipt) return;
    let saved: Entry;
    const paidFrom = this.from === 'pocket' ? 'pocket' : 'given';
    const { entry } = this.args;
    try {
      saved = entry
        ? await this.entries.edit(entry.id, {
            kind: 'bill',
            occurred_on: this.date,
            amount: this.amount,
            paid_from: paidFrom,
            with_pocket: this.from === 'given_pocket',
            note: this.note || null,
            paid_to_contact_id: this.paidTo || null,
            receipt_id: this.receipt.id,
          })
        : await this.entries.payBill({
            id: this.id,
            ...this.paysFor,
            occurred_on: this.date,
            amount: this.amount,
            paid_from: paidFrom,
            with_pocket: this.from === 'given_pocket',
            receipt_id: this.receipt.id,
          });
    } catch (error) {
      // Not saved: the form keeps what was typed, and the same id goes
      // with the next try (NFR-08).
      this.refusal = entryRefusal(error, 'bill');
      if (!this.refusal) throw error;
      return;
    }
    // Saved: the next bill paid is another one.
    this.id = newId();
    this.amount = '';
    this.note = '';
    this.receipt = null;
    this.args.onSaved?.(saved);
  }

  <template>
    <form class="flex flex-col" {{on "submit" this.submit}}>
      <Stack>
        <Field
          @label="Bill"
          @errors={{get this.fieldErrors "bill_id"}}
          data-test-field="bill_id"
          as |id|
        >
          <Select
            id={{id}}
            @options={{this.choiceOptions}}
            @value={{this.choice}}
            @onChange={{this.choose}}
            disabled={{if @entry true}}
            data-test-pay-bill-choice
          />
        </Field>
        {{#if this.onTheSpot}}
          <Field
            @label="What was it?"
            @errors={{get this.fieldErrors "note"}}
            data-test-field="note"
            as |id|
          >
            <TextInput
              id={{id}}
              @value={{this.note}}
              @onInput={{this.setNote}}
              data-test-pay-bill-note
            />
          </Field>
          <Field
            @label="Paid to"
            @errors={{get this.fieldErrors "paid_to_contact_id"}}
            data-test-field="paid_to_contact_id"
            as |id|
          >
            <Select
              id={{id}}
              @options={{this.paidToOptions}}
              @value={{this.paidTo}}
              @onChange={{this.choosePaidTo}}
              data-test-pay-bill-paid-to
            />
          </Field>
        {{/if}}
        {{#if this.dueLine}}
          <p class="text-[13px] text-muted" data-test-pay-bill-due>
            {{this.dueLine}}
          </p>
        {{/if}}
        <Field
          @label="Amount you actually paid (৳)"
          @errors={{get this.fieldErrors "amount"}}
          data-test-field="amount"
          as |id|
        >
          <TextInput
            id={{id}}
            inputmode="decimal"
            @value={{this.amount}}
            @onInput={{this.setAmount}}
            data-test-pay-bill-amount
          />
        </Field>
        <Field
          @label="Date"
          @errors={{get this.fieldErrors "occurred_on"}}
          as |id|
        >
          <DateInput
            id={{id}}
            @value={{this.date}}
            @onInput={{this.setDate}}
            data-test-pay-bill-date
          />
        </Field>
        <fieldset class="flex min-w-0 flex-col gap-1.5">
          <legend class="pb-1.5 text-xs text-muted">Paid from</legend>
          <div class="flex flex-wrap gap-1.5">
            {{#each this.fromOptions as |option|}}
              <label
                class={{choiceClasses (eq option.value this.from)}}
                data-test-pay-bill-from={{option.value}}
              >
                <input
                  type="radio"
                  class="sr-only"
                  name="paid-from"
                  value={{option.value}}
                  checked={{eq option.value this.from}}
                  {{on "change" (fn this.chooseFrom option.value)}}
                />
                {{option.label}}
              </label>
            {{/each}}
          </div>
          <p
            class="mt-1 rounded-field bg-tag-rent px-3.5 py-3 text-sm text-tag-rent-ink"
            data-test-pay-bill-from-line
          >
            {{this.fromLine}}
          </p>
        </fieldset>
        <FilePicker
          @purpose="receipt"
          @look="required"
          @label={{if this.receipt this.receipt.name this.receiptLabel}}
          @onUploaded={{this.uploaded}}
          data-test-pay-bill-receipt
        />
        {{#if this.receiptError}}
          <FormError data-test-receipt-error>{{this.receiptError}}</FormError>
        {{/if}}
        {{#if this.refusal.message}}
          <FormError
            data-test-pay-bill-error
          >{{this.refusal.message}}</FormError>
        {{/if}}
        <div>
          <Button
            type="submit"
            disabled={{this.waitsForReceipt}}
            data-test-save-pay-bill
          >{{this.saveLabel}}</Button>
        </div>
        {{#unless @entry}}
          <p class="text-[13px] text-muted" data-test-pay-bill-who-confirms>
            {{if
              this.savedRightAway
              "Saved right away."
              "Waits for the owner or a manager."
            }}
          </p>
        {{/unless}}
      </Stack>
    </form>
  </template>
}
