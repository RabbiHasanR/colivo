import type Owner from '@ember/owner';
import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { fn, get } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type { BillCategory } from '../../services/bill-categories';
import type BillsService from '../../services/bills';
import type { Bill, BillsToPay, ToPayLine } from '../../services/bills';
import type EntriesService from '../../services/entries';
import type {
  BillPaymentFields,
  EntriesMonth,
  Entry,
} from '../../services/entries';
import type SessionService from '../../services/session';
import {
  classLabel,
  lineId,
  linesLeft,
  toPayChoiceText,
} from '../../utils/bills';
import { todayIn } from '../../utils/dates';
import {
  BILL_SOURCES,
  corrects,
  hasPocketPart,
  KEEPS_SOURCE_HINT,
  keepsSource,
  linesSum,
  NEW_RECEIPT_LABEL,
  paidFromOptions,
  paidFromText,
  PART_LABELS,
  partHint,
  payerOptions,
  reasonCheck,
  reasonLabelText,
  saveChangeText,
  sendsAgain,
  sourceOf,
  startingSource,
  type Spendable,
  whoConfirmsText,
} from '../../utils/entries';
import type { UploadedFile } from '../../utils/files';
import { newId } from '../../utils/ids';
import { amountToType, formatTaka } from '../../utils/money';
import { DEFAULT_TIME_ZONE, formatMonth } from '../../utils/months';
import { checksRefusal, entryRefusal, type Refusal } from '../../utils/refusal';
import { eq } from '../../utils/template';
import FilePicker from '../files/file-picker';
import Button from '../ui/button';
import Checkbox from '../ui/checkbox';
import { choiceClasses } from '../ui/choice-classes';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Select, { type SelectOption } from '../ui/select';
import TextInput from '../ui/text-input';
import ItemLines, { type ItemLine } from './item-lines';

const RECEIPT_LABEL = '+ Receipt, screenshot or photo (required)';
const NO_RECEIPT = 'Add a receipt, screenshot or photo.';

/** Which bill?'s last choice: one that isn't in our bills (B57). */
const ANOTHER = 'another';

/** What type of bill is it? The landlord's rent is always there. */
const CLASS_OPTIONS = ['prepaid', 'postpaid', 'other'].map((value) => ({
  value,
  label: classLabel(value),
}));

/** Is it paid? */
const PAID = [
  { paid: true, value: 'yes', label: 'Yes, paid' },
  { paid: false, value: 'no', label: 'Not paid yet' },
];

/** Someone who can pay a bill, or be paid one. */
interface Person {
  id: string;
  name: string;
}

/** A bill saved to our bills with its first payment, or its amount. */
type NewBill = NonNullable<BillPaymentFields['new_bill']>;

/** A bill category to choose: one of our bills, or an entry's own. */
type Category = Pick<BillCategory, 'id' | 'name' | 'starting'> &
  Partial<Pick<BillCategory, 'paid_to'>>;

interface BillFormSignature {
  Args: {
    /** Things bought for the home, not one of its bills. */
    household?: boolean;
    /** The bill to pay it opens on, by its `lineId` (B60). */
    bill?: string | null;
    /** The money it opens from, by its Paid from value: Pay ›'s "given". */
    from?: string | null;
    /** A bill paid to edit, fix and send again, or correct; none is new. */
    entry?: Entry;
    /** The home's current members, who may have paid it. */
    members?: Person[];
    /** What each member can spend now; those with nothing left out. */
    spendableBy?: EntriesMonth['spendable_by'];
    /** The home's bills (bill categories) that are not removed. */
    categories?: BillCategory[];
    /** The home's current contacts, whom it may have been paid to. */
    contacts?: Person[];
    /** What the home still owes now, for a new one. */
    toPay?: BillsToPay;
    /** The current time; tests fix it. */
    now?: Date;
    /**
     * Called once it is saved, with it as saved, and what the bill saved to
     * our bills with it is called, if one was.
     */
    onSaved?: (saved: Entry, newBill?: string) => void;
    /** Called once a bill not paid yet is added. */
    onAdded?: (added: Bill, newBill?: string) => void;
  };
}

/**
 * Add expense's form for a bill or household things (Phase 5, B54): one of
 * the bills to pay, or one of our bills paid on the spot, with a receipt;
 * or, for the owner and managers, a bill not paid yet. Each keeps its id
 * until it is saved, so a retry saves it once. With an entry, it changes it
 * instead (B28, B39).
 */
export default class BillForm extends Component<BillFormSignature> {
  @service declare bills: BillsService;
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  @tracked id = newId();
  /** The id an Estimated line is added with, kept for a retry. */
  readonly newBillId = newId();
  /** The bill an Estimated line became, once added (B60). */
  private addedBillId: string | null = null;
  /** Which bill?: a bill to pay's id, a bill category's, or another. */
  @tracked choice = '';
  /** What another bill is called. */
  @tracked newName = '';
  /** Save it to our bills for next time, as this type (B58). */
  @tracked savesBill = false;
  @tracked billClass: NewBill['bill_class'] = 'postpaid';
  @tracked saidPaid = true;
  @tracked note = '';
  @tracked typedAmount: string | null = null;
  /** Household things as priced items, instead of an amount (B55). */
  @tracked lines: ItemLine[] = [];
  @tracked typedMonth: string | null = null;
  @tracked dueOn = '';
  @tracked typedDate: string | null = null;
  @tracked typedPayer: string | null = null;
  @tracked source: BillPaymentFields['paid_from'] = 'pocket';
  @tracked sharedPart = '';
  @tracked typedPaidTo: string | null = null;
  @tracked receipt: UploadedFile | null = null;
  @tracked refusal: Refusal | null = null;
  /** Why it is corrected (B39). */
  @tracked reason = '';

  /** A change starts from the bill paid as it is (B28, B39). */
  constructor(owner: Owner, args: BillFormSignature['Args']) {
    super(owner, args);
    const { entry } = args;
    if (args.bill && this.owed.some((line) => lineId(line) === args.bill)) {
      this.choice = args.bill;
    }
    if (!entry) {
      this.setPaidFrom(startingSource(args.from, this.paidFrom));
      return;
    }
    this.choice = entry.bill?.id ?? entry.bill_category?.id ?? '';
    this.typedDate = entry.occurred_on;
    this.note = entry.note ?? '';
    this.lines = entry.lines.map(({ name, price }) => ({
      name,
      price: amountToType(price),
    }));
    if (!this.hasLines) this.typedAmount = amountToType(entry.amount);
    this.typedPaidTo = entry.paid_to?.id ?? '';
    this.setPaidFrom(sourceOf(entry));
    if (this.fromFund && (this.sourceKept || hasPocketPart(entry))) {
      this.sharedPart = amountToType(entry.shared_part);
    }
    if (entry.receipt_id && !sendsAgain(entry)) {
      this.receipt = { id: entry.receipt_id, name: 'Current receipt' };
    }
  }

  /** A confirmed one is corrected: its new version says why (B39). */
  get correcting(): boolean {
    return corrects(this.args.entry);
  }

  /** A member's correction keeps where it was paid from (B41). */
  get sourceKept(): boolean {
    return keepsSource(this.args.entry, this.session.isOwnerOrManager);
  }

  /** Sent again, it waits for its new receipt (B29). */
  get waitsForReceipt(): boolean {
    return sendsAgain(this.args.entry) && !this.receipt;
  }

  /**
   * The bills to pay of this month and earlier ones. An Estimated line has
   * no bill yet: it is there only when it is the one marked paid (B60).
   */
  get owed(): ToPayLine[] {
    const { toPay, bill } = this.args;
    if (!toPay) return [];
    return linesLeft(toPay).filter(
      (line) => line.bill_id !== null || lineId(line) === bill,
    );
  }

  /**
   * Our bills that can be paid on the spot. Household has a choice of its
   * own, and one already to pay this month is offered as that.
   */
  get others(): BillCategory[] {
    const month = this.args.toPay?.month;
    const owedNow = this.owed
      .filter((line) => line.month === month)
      .map((line) => line.bill_category.id);
    return (this.args.categories ?? []).filter(
      ({ id, starting }) => starting !== 'household' && !owedNow.includes(id),
    );
  }

  /**
   * Which bill?: not asked of household things, until they are corrected
   * to one of our bills (B42).
   */
  get asksBill(): boolean {
    return this.args.entry
      ? this.correcting || !this.isHousehold
      : !this.args.household;
  }

  /** An edit keeps its bill; a correction on the spot may change it (B42). */
  get billKept(): boolean {
    const { entry } = this.args;
    return Boolean(entry && (entry.bill || !this.correcting));
  }

  /** An entry's own bill category first, as it may be removed since. */
  get entryCategories(): Category[] {
    const own = this.args.entry?.bill_category;
    if (!own) return [];
    const others = (this.args.categories ?? []).filter(
      ({ id }) => id !== own.id,
    );
    return [own, ...others];
  }

  get billOptions(): SelectOption[] {
    const { entry } = this.args;
    if (entry?.bill) {
      return [{ value: entry.bill.id, label: entry.bill.name }];
    }
    if (entry) {
      return this.entryCategories.map(({ id, name }) => ({
        value: id,
        label: name,
      }));
    }
    const month = this.args.toPay?.month ?? '';
    return [
      { value: '', label: 'Choose the bill' },
      ...this.owed.map((line) => ({
        value: lineId(line),
        label: toPayChoiceText(line, month),
      })),
      ...this.others.map(({ id, name }) => ({ value: id, label: name })),
      { value: ANOTHER, label: '+ Another bill' },
    ];
  }

  /** The bill to pay chosen. */
  get line(): ToPayLine | undefined {
    return this.owed.find((each) => lineId(each) === this.choice);
  }

  /** A bill that isn't in our bills. */
  get isAnother(): boolean {
    return this.choice === ANOTHER;
  }

  /** The owner and managers can save another bill to our bills (B58). */
  get asksToSaveBill(): boolean {
    return this.isAnother && this.session.isOwnerOrManager;
  }

  /** Another bill, to be one of our bills from now on. */
  get newBill(): NewBill | undefined {
    return this.asksToSaveBill && this.savesBill
      ? { name: this.newName, bill_class: this.billClass }
      : undefined;
  }

  /** The bill category paid on the spot; another bill is Household's. */
  get category(): Category | undefined {
    if (this.args.entry) {
      return this.entryCategories.find(({ id }) => id === this.choice);
    }
    return this.args.household || this.isAnother
      ? this.args.categories?.find(({ starting }) => starting === 'household')
      : this.others.find(({ id }) => id === this.choice);
  }

  get isHousehold(): boolean {
    return !this.isAnother && this.category?.starting === 'household';
  }

  /**
   * Is it paid?: the owner and managers can add a bill not paid yet. A bill
   * already to pay is being paid, as are household things.
   */
  get asksIfPaid(): boolean {
    return (
      this.session.isOwnerOrManager &&
      !this.args.entry &&
      !this.isHousehold &&
      !this.line
    );
  }

  get isPaid(): boolean {
    return !this.asksIfPaid || this.saidPaid;
  }

  get hasLines(): boolean {
    return this.lines.length > 0;
  }

  /** The amount typed; a bill to pay starts at what is left of it (B60). */
  get amount(): string {
    const { line } = this;
    const left = line && !line.estimated ? amountToType(line.amount) : '';
    return this.typedAmount ?? left;
  }

  /** An Estimated line asks what was really paid. */
  get amountHint(): string | undefined {
    return this.line?.estimated
      ? `Estimated ${formatTaka(this.line.amount)}. Enter what was really paid.`
      : undefined;
  }

  /** The amount typed, or the running sum of the items' prices. */
  get amountShown(): string {
    return this.hasLines
      ? linesSum(this.lines.map((line) => line.price))
      : this.amount;
  }

  /** Household things say what they were, or their items (B55). */
  get asksItems(): boolean {
    return this.isHousehold || this.hasLines;
  }

  /** One of our bills paid on the spot may say what it was. */
  get asksNote(): boolean {
    return (
      this.isPaid &&
      !this.asksItems &&
      !this.isAnother &&
      this.category !== undefined
    );
  }

  /** Whom a bill was paid to: household things don't say; an owed bill's
   * payment keeps whom it says. */
  get asksPaidTo(): boolean {
    const { entry, household } = this.args;
    return entry ? !entry.bill : !household && this.choice !== '';
  }

  /** The months a bill can be for: the home's first month to this one. */
  get months(): SelectOption[] {
    return (this.args.toPay?.months ?? []).map((value) => ({
      value,
      label: formatMonth(value),
    }));
  }

  get month(): string {
    return this.typedMonth ?? this.args.toPay?.month ?? '';
  }

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  /**
   * A member's bill is theirs; the owner and managers record for anyone. A
   * change keeps its payer.
   */
  get choosesPayer(): boolean {
    return this.session.isOwnerOrManager && !this.args.entry;
  }

  get payers(): SelectOption[] {
    return payerOptions(this.args.members ?? [], this.myId);
  }

  get payer(): string {
    return this.args.entry?.member.id ?? this.typedPayer ?? this.myId;
  }

  /** What the payer can spend on bills: home fund cash and money given. */
  get spendable(): Spendable {
    // An entry says what its payer can spend, its own part included.
    const own = this.args.entry?.spendable;
    if (own) return own;
    const { home_fund, given_for_bills } =
      this.args.spendableBy?.find((each) => each.member_id === this.payer) ??
      {};
    return { home_fund, given: given_for_bills };
  }

  get paidFrom(): SelectOption[] {
    const { entry } = this.args;
    if (entry && this.sourceKept) {
      return [{ value: this.source, label: paidFromText(entry, this.myId) }];
    }
    const mine = this.payer === this.myId;
    return paidFromOptions(mine, this.spendable, BILL_SOURCES);
  }

  get paidFromHint(): string | undefined {
    return this.sourceKept ? KEEPS_SOURCE_HINT : undefined;
  }

  /** From shared money: what it doesn't cover is the pocket's (B61). */
  get fromFund(): boolean {
    return this.source !== 'pocket';
  }

  get sharedPartLabel(): string {
    return PART_LABELS[this.source] ?? '';
  }

  get sharedPartHint(): string | undefined {
    if (this.sourceKept) return undefined;
    const mine = this.payer === this.myId;
    return partHint(mine, this.spendable[this.source]);
  }

  get saveLabel(): string {
    const { entry } = this.args;
    if (entry) return saveChangeText(entry, this.session.isOwnerOrManager);
    return this.isPaid ? 'Save expense' : 'Add to To pay';
  }

  get whoConfirms(): string {
    if (!this.isPaid) return 'It becomes an expense when someone pays it.';
    return whoConfirmsText(this.session.me?.membership.role);
  }

  get date(): string {
    return (
      this.typedDate ?? todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE)
    );
  }

  /** Whom it was paid to: chosen, else the bill's own Paid to (FR-111). */
  get paidTo(): string {
    const own = this.line?.paid_to ?? this.category?.paid_to;
    return this.typedPaidTo ?? own?.id ?? '';
  }

  get paidToOptions(): SelectOption[] {
    const contacts = this.args.contacts ?? [];
    // Whom an entry was paid to may have left since.
    const own = this.args.entry?.paid_to;
    const left = own && !contacts.some(({ id }) => id === own.id);
    return [
      { value: '', label: 'No one named' },
      ...(left ? [...contacts, own] : contacts).map(({ id, name }) => ({
        value: id,
        label: name,
      })),
    ];
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  /** What another bill is called goes as its note, or as a new bill's name. */
  get nameErrors(): string[] | undefined {
    return this.fieldErrors['new_bill.name'] ?? this.fieldErrors['note'];
  }

  get receiptError(): string | undefined {
    return this.refusal?.fieldErrors['receipt_id']?.[0];
  }

  get receiptLabel(): string {
    if (this.receipt) return this.receipt.name;
    return sendsAgain(this.args.entry) ? NEW_RECEIPT_LABEL : RECEIPT_LABEL;
  }

  /** Another bill is paid to its own contact, and starts at what is left. */
  @action choose(value: string): void {
    this.choice = value;
    this.typedPaidTo = null;
    if (this.line) this.typedAmount = null;
  }

  @action setNewName(value: string): void {
    this.newName = value;
  }

  @action setSavesBill(checked: boolean): void {
    this.savesBill = checked;
  }

  @action setBillClass(value: string): void {
    this.billClass = value as NewBill['bill_class'];
  }

  @action sayPaid(paid: boolean): void {
    this.saidPaid = paid;
  }

  @action setMonth(value: string): void {
    this.typedMonth = value;
  }

  @action setDueOn(value: string): void {
    this.dueOn = value;
  }

  @action setNote(value: string): void {
    this.note = value;
  }

  @action setLines(lines: ItemLine[]): void {
    this.lines = lines;
  }

  @action setAmount(value: string): void {
    this.typedAmount = value;
  }

  @action setDate(value: string): void {
    this.typedDate = value;
  }

  /** Another payer has other money: Paid from starts again at the pocket. */
  @action setPayer(value: string): void {
    this.typedPayer = value;
    this.setPaidFrom('pocket');
  }

  @action setPaidFrom(value: string): void {
    // Every Paid from value is a source.
    this.source = value as BillPaymentFields['paid_from'];
    this.sharedPart = '';
  }

  @action setSharedPart(value: string): void {
    this.sharedPart = value;
  }

  @action setPaidTo(value: string): void {
    this.typedPaidTo = value;
  }

  @action uploaded(file: UploadedFile): void {
    this.receipt = file;
  }

  @action setReason(value: string): void {
    this.reason = value;
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    // Every bill paid needs its receipt (FR-74).
    this.refusal = checksRefusal({
      ...(this.isPaid && !this.receipt ? { receipt_id: [NO_RECEIPT] } : {}),
      ...reasonCheck(this.args.entry, this.reason),
    });
    if (this.refusal) return;
    const { entry } = this.args;
    try {
      if (entry || this.isPaid) {
        const saved = await (entry ? this.change(entry) : this.pay());
        this.args.onSaved?.(saved, this.newBill?.name);
      } else {
        const added = await this.add();
        this.args.onAdded?.(added, this.newBill?.name);
      }
    } catch (error) {
      // Not saved: the form keeps what was typed, and the same id goes
      // with the next try (NFR-08).
      this.refusal = entryRefusal(error, 'bill');
      if (!this.refusal) throw error;
    }
  }

  /** The new bill it is for, or the bill category it goes under and what
   * it was. */
  private get bill() {
    if (this.newBill) return { new_bill: this.newBill };
    const said = this.isAnother ? this.newName : this.note;
    return {
      bill_category_id: this.category?.id,
      ...(said && !this.hasLines ? { note: said } : {}),
    };
  }

  /** Add a bill not paid yet: the home owes it from now. */
  private add(): Promise<Bill> {
    return this.bills.add({
      id: this.id,
      ...this.bill,
      month: this.month,
      amount: this.amount,
      ...(this.dueOn ? { due_on: this.dueOn } : {}),
    });
  }

  /** What was paid, when, and from where. */
  private get spent() {
    return {
      ...(this.hasLines ? { lines: this.lines } : { amount: this.amount }),
      occurred_on: this.date,
      paid_from: this.source,
      with_pocket: this.fromFund,
      // Left empty, the API takes all the payer has, up to the amount.
      ...(this.fromFund && this.sharedPart
        ? { shared_part: this.sharedPart }
        : {}),
      receipt_id: this.receipt!.id,
    };
  }

  /** Change a bill paid, or correct it once it is confirmed (B28, B39). */
  private change(entry: Entry): Promise<Entry> {
    const fields = {
      kind: 'bill' as const,
      ...this.spent,
      ...(this.hasLines ? {} : { note: this.note || null }),
      paid_to_contact_id: this.paidTo || null,
    };
    if (!this.correcting) return this.entries.edit(entry.id, fields);
    return this.entries.correct(entry.id, {
      ...fields,
      id: this.id,
      ...(this.billKept ? {} : { bill_category_id: this.choice }),
      reason: this.reason,
    });
  }

  /** The bill a line is; an Estimated one is first added, at what was paid. */
  private async billOf(line: ToPayLine): Promise<string> {
    if (line.bill_id) return line.bill_id;
    this.addedBillId ??= (
      await this.bills.add({
        id: this.newBillId,
        bill_category_id: line.bill_category.id,
        month: line.month,
        amount: this.amount,
      })
    ).id;
    return this.addedBillId;
  }

  /** Report it paid, with its receipt. */
  private async pay(): Promise<Entry> {
    const { line } = this;
    const paysFor = line ? { bill_id: await this.billOf(line) } : this.bill;
    return this.entries.payBill({
      id: this.id,
      // None means mine.
      ...(this.payer !== this.myId ? { member_id: this.payer } : {}),
      ...paysFor,
      ...this.spent,
      ...(this.asksPaidTo && this.paidTo
        ? { paid_to_contact_id: this.paidTo }
        : {}),
    });
  }

  <template>
    <form
      class="flex flex-col gap-3"
      data-test-bill-form
      {{on "submit" this.submit}}
    >
      {{#if this.asksBill}}
        <Field
          @label="Which bill?"
          @errors={{get this.fieldErrors "bill_id"}}
          data-test-field="bill_id"
          as |id|
        >
          <Select
            id={{id}}
            class="disabled:bg-page disabled:text-ink-soft"
            @options={{this.billOptions}}
            @value={{this.choice}}
            @onChange={{this.choose}}
            disabled={{this.billKept}}
            data-test-expense-bill
          />
        </Field>
      {{/if}}
      {{#if this.isAnother}}
        <Field
          @label="What is the bill?"
          @errors={{this.nameErrors}}
          data-test-field="bill_name"
          as |id|
        >
          <TextInput
            id={{id}}
            placeholder="e.g. plumber, water bill"
            maxlength="40"
            @value={{this.newName}}
            @onInput={{this.setNewName}}
            data-test-expense-bill-name
          />
        </Field>
      {{/if}}
      {{#if this.asksToSaveBill}}
        <Checkbox
          @checked={{this.savesBill}}
          @onChange={{this.setSavesBill}}
          data-test-expense-save-bill
        >Save it to our bills for next time</Checkbox>
      {{/if}}
      {{#if this.newBill}}
        <Field
          @label="What type of bill is it?"
          @errors={{get this.fieldErrors "new_bill.bill_class"}}
          data-test-field="bill_class"
          as |id|
        >
          <Select
            id={{id}}
            @options={{CLASS_OPTIONS}}
            @value={{this.billClass}}
            @onChange={{this.setBillClass}}
            data-test-expense-bill-class
          />
        </Field>
      {{/if}}
      {{#if this.asksItems}}
        {{#unless this.hasLines}}
          <Field
            @label={{if @entry "What was it?" "What did you buy?"}}
            @errors={{get this.fieldErrors "note"}}
            data-test-field="note"
            as |id|
          >
            <TextInput
              id={{id}}
              placeholder="e.g. bulbs, bucket, phenyl"
              @value={{this.note}}
              @onInput={{this.setNote}}
              data-test-expense-note
            />
          </Field>
        {{/unless}}
        <ItemLines @lines={{this.lines}} @onChange={{this.setLines}} />
      {{/if}}
      {{#if this.asksIfPaid}}
        <fieldset class="flex min-w-0 flex-col">
          <legend class="pb-1.5 text-xs text-muted">Is it paid?</legend>
          <div class="flex flex-wrap gap-1.5">
            {{#each PAID as |answer|}}
              <label
                class={{choiceClasses (eq answer.paid this.saidPaid)}}
                data-test-expense-paid={{answer.value}}
              >
                <input
                  type="radio"
                  class="sr-only"
                  name="expense-paid"
                  value={{answer.value}}
                  checked={{eq answer.paid this.saidPaid}}
                  {{on "change" (fn this.sayPaid answer.paid)}}
                />
                {{answer.label}}
              </label>
            {{/each}}
          </div>
        </fieldset>
      {{/if}}
      {{#if this.asksNote}}
        <Field
          @label="What was it? (optional)"
          @errors={{get this.fieldErrors "note"}}
          data-test-field="note"
          as |id|
        >
          <TextInput
            id={{id}}
            placeholder="e.g. December salary"
            @value={{this.note}}
            @onInput={{this.setNote}}
            data-test-expense-note
          />
        </Field>
      {{/if}}
      <div
        class="grid grid-cols-[repeat(auto-fit,minmax(150px,1fr))] items-start gap-3"
      >
        <Field
          @label="Amount (৳)"
          @hint={{this.amountHint}}
          @errors={{get this.fieldErrors "amount"}}
          data-test-field="amount"
          as |id|
        >
          <TextInput
            id={{id}}
            inputmode="decimal"
            class="read-only:bg-page read-only:text-ink-soft"
            readonly={{this.hasLines}}
            @value={{this.amountShown}}
            @onInput={{this.setAmount}}
            data-test-expense-amount
          />
        </Field>
        {{#if this.isPaid}}
          <Field
            @label="Date"
            @errors={{get this.fieldErrors "occurred_on"}}
            data-test-field="occurred_on"
            as |id|
          >
            <DateInput
              id={{id}}
              @value={{this.date}}
              @onInput={{this.setDate}}
              data-test-expense-date
            />
          </Field>
        {{else}}
          <Field
            @label="Month"
            @errors={{get this.fieldErrors "month"}}
            data-test-field="month"
            as |id|
          >
            <Select
              id={{id}}
              @options={{this.months}}
              @value={{this.month}}
              @onChange={{this.setMonth}}
              data-test-expense-month
            />
          </Field>
        {{/if}}
      </div>
      {{#if this.isPaid}}
        {{#if this.choosesPayer}}
          <Field
            @label="Who paid?"
            @errors={{get this.fieldErrors "member_id"}}
            data-test-field="member_id"
            as |id|
          >
            <Select
              id={{id}}
              @options={{this.payers}}
              @value={{this.payer}}
              @onChange={{this.setPayer}}
              data-test-expense-who-paid
            />
          </Field>
        {{/if}}
        <Field @label="Paid from" @hint={{this.paidFromHint}} as |id|>
          <Select
            id={{id}}
            class="disabled:bg-page disabled:text-ink-soft"
            @options={{this.paidFrom}}
            @value={{this.source}}
            @onChange={{this.setPaidFrom}}
            disabled={{this.sourceKept}}
            data-test-expense-paid-from
          />
        </Field>
        {{#if this.fromFund}}
          <Field
            @label={{this.sharedPartLabel}}
            @hint={{this.sharedPartHint}}
            @errors={{get this.fieldErrors "shared_part"}}
            data-test-field="shared_part"
            as |id|
          >
            <TextInput
              id={{id}}
              inputmode="decimal"
              class="read-only:bg-page read-only:text-ink-soft"
              readonly={{this.sourceKept}}
              @value={{this.sharedPart}}
              @onInput={{this.setSharedPart}}
              data-test-expense-shared-part
            />
          </Field>
        {{/if}}
        {{#if this.asksPaidTo}}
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
              @onChange={{this.setPaidTo}}
              data-test-expense-paid-to
            />
          </Field>
        {{/if}}
        <FilePicker
          @purpose="receipt"
          @look="required"
          @label={{this.receiptLabel}}
          @onUploaded={{this.uploaded}}
          data-test-receipt
        />
        {{#if this.receiptError}}
          <FormError data-test-receipt-error>{{this.receiptError}}</FormError>
        {{/if}}
      {{else}}
        <Field
          @label="Due date (optional)"
          @errors={{get this.fieldErrors "due_on"}}
          data-test-field="due_on"
          as |id|
        >
          <DateInput
            id={{id}}
            @value={{this.dueOn}}
            @onInput={{this.setDueOn}}
            data-test-expense-due
          />
        </Field>
        {{#unless this.isAnother}}
          <Field
            @label="Note (optional)"
            @errors={{get this.fieldErrors "note"}}
            data-test-field="note"
            as |id|
          >
            <TextInput
              id={{id}}
              placeholder="e.g. December salary"
              @value={{this.note}}
              @onInput={{this.setNote}}
              data-test-expense-note
            />
          </Field>
        {{/unless}}
      {{/if}}
      {{#if this.refusal.message}}
        <FormError data-test-expense-error>{{this.refusal.message}}</FormError>
      {{/if}}
      {{#if this.correcting}}
        <Field
          @label={{reasonLabelText @entry}}
          @errors={{get this.fieldErrors "reason"}}
          data-test-field="reason"
          as |id|
        >
          <TextInput
            id={{id}}
            placeholder="e.g. typo"
            @value={{this.reason}}
            @onInput={{this.setReason}}
            data-test-expense-reason
          />
        </Field>
      {{/if}}
      <Button
        type="submit"
        disabled={{this.waitsForReceipt}}
        data-test-save-expense
      >{{this.saveLabel}}</Button>
      {{#unless @entry}}
        <p class="text-xs text-muted" data-test-expense-who-confirms>
          {{this.whoConfirms}}
        </p>
      {{/unless}}
    </form>
  </template>
}
