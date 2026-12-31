import type Owner from '@ember/owner';
import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { fn, get } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type BillsService from '../../services/bills';
import type { Bill, BillsToPay, ToPayLine } from '../../services/bills';
import type EntriesService from '../../services/entries';
import type { Choices, Entry, WhoCanPay } from '../../services/entries';
import type SessionService from '../../services/session';
import {
  ANOTHER_BILL,
  billsToChoose,
  lineId,
  toPayChoiceText,
} from '../../utils/bills';
import { todayIn } from '../../utils/dates';
import {
  canSpendFrom,
  corrects,
  hasPocketPart,
  isOffered,
  KEEPS_SOURCE_HINT,
  keepsSource,
  linesSum,
  NEW_RECEIPT_LABEL,
  paidFromFields,
  paidFromOptions,
  paidFromText,
  partLabel,
  partHint,
  payerOptions,
  reasonCheck,
  reasonLabelText,
  saveChangeText,
  sendsAgain,
  sourceOf,
  spendableOf,
  startingSource,
  type Spendable,
  whoConfirmsText,
} from '../../utils/entries';
import type { UploadedFile } from '../../utils/files';
import { newId } from '../../utils/ids';
import { amountToType, formatTaka } from '../../utils/money';
import { DEFAULT_TIME_ZONE, formatMonth } from '../../utils/months';
import {
  addsUp,
  partsFields,
  startingParts,
  typedParts,
  type PartTyped,
} from '../../utils/parts';
import {
  paidToFields,
  type PaidToTyped,
  type Payee,
  UNTOUCHED,
} from '../../utils/paid-to';
import { checksRefusal, entryRefusal, type Refusal } from '../../utils/refusal';
import { eq } from '../../utils/template';
import FilePicker from '../files/file-picker';
import Button from '../ui/button';
import { choiceClasses } from '../ui/choice-classes';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Select, { type SelectOption } from '../ui/select';
import TextInput from '../ui/text-input';
import AnotherBill, {
  BLANK_BILL,
  type AnotherBillTyped,
  type NewBill,
} from './another-bill';
import ItemLines, { type ItemLine } from './item-lines';
import PaidTo from './paid-to';
import PayerParts from './payer-parts';

const RECEIPT_LABEL = '+ Receipt, screenshot or photo (required)';
const NO_RECEIPT = 'Add a receipt, screenshot or photo.';

/** Is it paid? */
const PAID = [
  { paid: true, value: 'yes', label: 'Yes, paid' },
  { paid: false, value: 'no', label: 'Not paid yet' },
];

/** A bill category to choose: one of our bills, or an entry's own. */
type Category = Pick<Choices['bills'][number], 'id' | 'name' | 'starting'> & {
  /** Whom it is usually paid to, unless they left (FR-111). */
  paid_to?: Payee | null;
};

interface BillFormSignature {
  Args: {
    /** Things bought for the home, not one of its bills. */
    household?: boolean;
    /** Something else, named in one's own words, always paid (B95). */
    other?: boolean;
    /** The bill to pay it opens on, by its `lineId` (B60). */
    bill?: string | null;
    /** The words it opens on: what money was given for (B68). */
    name?: string | null;
    /** The money it opens from, by its Paid from value: Pay ›'s "given". */
    from?: string | null;
    /** A bill paid to edit, fix and send again, or correct; none is new. */
    entry?: Entry;
    /** The home's current members, who may have paid it. */
    members?: Array<{ id: string; name: string }>;
    /** What each member can spend now; those with nothing left out. */
    spendableBy?: WhoCanPay;
    /** The home's bills (bill categories) that are not removed. */
    categories?: Category[];
    /** The home's current contacts, whom it may have been paid to. */
    contacts?: Payee[];
    /** What the home still owes now, for a new one. */
    toPay?: BillsToPay;
    /** The current time; tests fix it. */
    now?: Date;
    /**
     * Called once it is saved, with it as saved, and what the bill saved to
     * our bills with it is called, if one was.
     */
    onSaved?: (saved: Entry, newBill?: string) => void;
    /** Reads again what a new one chooses from, once it is refused. */
    onRefused?: () => Promise<void>;
    /** Called once a bill not paid yet is added; the form waits for it. */
    onAdded?: (added: Bill, newBill?: string) => unknown;
  };
}

/**
 * Add expense's form for a bill, household things or something else (Phase 5,
 * B54, B95): one of the bills to pay, or one of our bills paid on the spot,
 * with a receipt; or, for the owner and managers, a bill not paid yet. Each
 * keeps its id until it is saved, so a retry saves it once. With an entry, it
 * changes it instead (B28, B39).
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
  /** A bill that isn't in our bills (B57, B58). */
  @tracked another: AnotherBillTyped = BLANK_BILL;
  @tracked saidPaid = true;
  @tracked note = '';
  @tracked typedAmount: string | null = null;
  /** Household things as priced items, instead of an amount (B55). */
  @tracked lines: ItemLine[] = [];
  @tracked typedMonth: string | null = null;
  @tracked dueOn = '';
  @tracked typedDate: string | null = null;
  @tracked typedPayer: string | null = null;
  @tracked source = 'pocket';
  @tracked sharedPart = '';
  /** Several people or sources, instead of one payer (B157). */
  @tracked parts: PartTyped[] = [];
  @tracked paidTo: PaidToTyped = UNTOUCHED;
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
      if (args.name) this.openOn(args.name);
      if (args.other) {
        this.choice = ANOTHER_BILL.value;
        this.another = { ...BLANK_BILL, billClass: 'other' };
      }
      return;
    }
    this.choice = entry.bill?.id ?? entry.bill_category?.id ?? '';
    this.typedDate = entry.occurred_on;
    this.note = entry.note ?? '';
    this.lines = entry.lines.map(({ name, price }) => ({
      name,
      price: amountToType(price),
    }));
    if (!this.hasLines)
      this.typedAmount = amountToType(entry.split?.amount ?? entry.amount);
    if (entry.split) this.parts = typedParts(entry.split.parts);
    const source = sourceOf(entry);
    this.setPaidFrom(source);
    // Its fund's money may be gone since it was rejected.
    if (!isOffered(this.paidFrom, source)) this.setPaidFrom('pocket');
    if (this.fromFund && (this.sourceKept || hasPocketPart(entry))) {
      this.sharedPart = amountToType(entry.shared_part);
    }
    if (entry.receipt_id && !sendsAgain(entry)) {
      this.receipt = { id: entry.receipt_id, name: 'Current receipt' };
    }
  }

  /**
   * Money given in someone's words pays our bill of that name, one to pay
   * first, or another bill called that (B68).
   */
  private openOn(name: string): void {
    const owed = this.owed.find((line) => line.name === name);
    const ours = this.others.find((bill) => bill.name === name);
    this.choice = owed ? lineId(owed) : (ours?.id ?? ANOTHER_BILL.value);
    if (this.isAnother) this.another = { ...BLANK_BILL, name };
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

  /** The bills to pay of this month and earlier ones. */
  get owed(): ToPayLine[] {
    const { toPay, bill } = this.args;
    return toPay ? billsToChoose(toPay, bill) : [];
  }

  /**
   * Our bills that can be paid on the spot. Household has a choice of its
   * own, and one already to pay this month is offered as that.
   */
  get others(): Category[] {
    const month = this.args.toPay?.month;
    const owedNow = this.owed
      .filter((line) => line.month === month)
      .map((line) => line.bill_category.id);
    return (this.args.categories ?? []).filter(
      ({ id, starting }) => starting !== 'household' && !owedNow.includes(id),
    );
  }

  /**
   * Which bill?: not asked of something else, nor of household things until
   * they are corrected to one of our bills (B42).
   */
  get asksBill(): boolean {
    const { entry, household, other } = this.args;
    return entry ? this.correcting || !this.isHousehold : !household && !other;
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
      ANOTHER_BILL,
    ];
  }

  /** The bill to pay chosen. */
  get line(): ToPayLine | undefined {
    return this.owed.find((each) => lineId(each) === this.choice);
  }

  /** A bill that isn't in our bills. */
  get isAnother(): boolean {
    return this.choice === ANOTHER_BILL.value;
  }

  /** Another bill, to be one of our bills from now on. */
  get newBill(): NewBill | undefined {
    const { name, saves, billClass } = this.another;
    return this.isAnother && saves
      ? { name, bill_class: billClass }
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
   * already to pay is being paid, as are household things and something else.
   */
  get asksIfPaid(): boolean {
    return (
      this.session.isOwnerOrManager &&
      !this.args.entry &&
      !this.args.other &&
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

  /** Asked once the bill is chosen; an owed bill's payment, changed, keeps
   * whom it says. */
  get asksPaidTo(): boolean {
    const { entry } = this.args;
    return entry ? !entry.bill : !this.asksBill || this.choice !== '';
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

  /** What the payer can spend: cash they hold, and money given (B147). */
  get spendable(): Spendable {
    // An entry says what its payer can spend, its own part included.
    const own = this.args.entry?.spendable;
    return own ?? spendableOf(this.args.spendableBy, this.payer);
  }

  get paidFrom(): SelectOption[] {
    const { entry } = this.args;
    if (entry && this.sourceKept) {
      return [{ value: this.source, label: paidFromText(entry, this.myId) }];
    }
    const mine = this.payer === this.myId;
    return paidFromOptions(mine, this.spendable);
  }

  get paidFromHint(): string | undefined {
    return this.sourceKept ? KEEPS_SOURCE_HINT : undefined;
  }

  /** From shared money: what it doesn't cover is the pocket's (B61). */
  get fromFund(): boolean {
    return this.source !== 'pocket';
  }

  get sharedPartLabel(): string {
    return partLabel(this.source, this.spendable.funds);
  }

  get sharedPartHint(): string | undefined {
    if (this.sourceKept) return undefined;
    const mine = this.payer === this.myId;
    return partHint(mine, canSpendFrom(this.source, this.spendable));
  }

  get inParts(): boolean {
    return this.parts.length > 0;
  }

  /** What was typed for one payer, once another part is added. */
  get startingParts(): PartTyped[] {
    const { amountShown, payer, source } = this;
    return startingParts(
      { memberId: payer, source, amount: amountShown },
      this.sharedPart || (canSpendFrom(source, this.spendable) ?? ''),
    );
  }

  /** It can't be saved: no new receipt, or the parts don't add up (B158). */
  get waits(): boolean {
    const { amountShown, inParts, isPaid, parts, waitsForReceipt } = this;
    const partsWait = isPaid && inParts && !addsUp(amountShown, parts);
    return waitsForReceipt || partsWait;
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

  /**
   * Whom Paid to starts with: whom an entry was paid to, or a bill to pay is
   * owed to (B102), or the bill's usual contact (FR-111), unless they left.
   */
  get startingPaidTo(): Payee | null {
    const { entry } = this.args;
    const kept = entry?.bill?.id ?? entry?.bill_category?.id;
    if (entry && kept === this.choice) return entry.paid_to;
    const { line } = this;
    if (line) return line.paid_to?.left ? null : line.paid_to;
    return this.category?.paid_to ?? null;
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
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
    this.paidTo = UNTOUCHED;
    if (this.line) this.typedAmount = null;
  }

  @action setAnother(bill: AnotherBillTyped): void {
    this.another = bill;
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
    this.source = value;
    this.sharedPart = '';
  }

  /**
   * With one part left a new one has one payer again, as typed; an edit says
   * who that is (B157, B165). A member's bill with one payer is theirs.
   */
  @action setParts(parts: PartTyped[]): void {
    const [only, ...others] = parts;
    if (this.args.entry || others.length > 0 || !only) {
      this.parts = parts;
      return;
    }
    this.parts = [];
    if (!this.choosesPayer && only.memberId !== this.myId) {
      this.setPaidFrom('pocket');
      return;
    }
    this.setPayer(only.memberId);
    this.setPaidFrom(only.source);
    if (this.fromFund) this.sharedPart = only.amount;
  }

  @action setSharedPart(value: string): void {
    this.sharedPart = value;
  }

  @action setPaidTo(paidTo: PaidToTyped): void {
    this.paidTo = paidTo;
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
        await this.args.onAdded?.(added, this.newBill?.name);
      }
    } catch (error) {
      // Not saved: the form keeps what was typed, and the same id goes
      // with the next try (NFR-08).
      this.refusal = entryRefusal(error, 'bill');
      if (!this.refusal) throw error;
      await this.chooseAgain();
    }
  }

  /**
   * Refused, as someone else may have paid the bill or spent the money: the
   * choices are read again, and one no longer offered is let go (B94).
   */
  private async chooseAgain(): Promise<void> {
    // It may be what was left of a bill that is paid now: it stays.
    this.typedAmount = this.amount;
    await this.args.onRefused?.();
    if (!isOffered(this.billOptions, this.choice)) {
      // An Estimated line is the bill it became.
      const added = this.addedBillId ?? '';
      this.choice = isOffered(this.billOptions, added) ? added : '';
    }
    if (!isOffered(this.paidFrom, this.source)) this.setPaidFrom('pocket');
  }

  /** The new bill it is for, or the bill category it goes under and what
   * it was. */
  private get bill() {
    if (this.newBill) return { new_bill: this.newBill };
    const said = this.isAnother ? this.another.name : this.note;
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
      ...paidToFields(this.paidTo, this.startingPaidTo),
    });
  }

  /** What was paid, when, and its receipt. */
  private get spent() {
    return {
      ...(this.hasLines ? { lines: this.lines } : { amount: this.amount }),
      occurred_on: this.date,
      receipt_id: this.receipt!.id,
    };
  }

  /** Who paid it and from where: one payer, or the parts (B157). */
  private get paid() {
    if (this.inParts) return { parts: partsFields(this.parts) };
    const { args, myId, payer } = this;
    return {
      // None means mine; a change keeps its payer.
      ...(!args.entry && payer !== myId ? { member_id: payer } : {}),
      ...this.paidByOne,
    };
  }

  private get paidByOne() {
    return {
      ...paidFromFields(this.source),
      with_pocket: this.fromFund,
      // Left empty, the API takes all the payer has, up to the amount.
      ...(this.fromFund && this.sharedPart
        ? { shared_part: this.sharedPart }
        : {}),
    };
  }

  /** Change a bill paid, or correct it once it is confirmed (B28, B39). */
  private change(entry: Entry): Promise<Entry> {
    const fields = {
      kind: 'bill' as const,
      ...this.spent,
      ...(this.hasLines ? {} : { note: this.note || null }),
      // Left out, it would keep whom it was paid to before.
      paid_to_contact_id: null,
      ...paidToFields(this.paidTo, this.startingPaidTo),
    };
    if (!this.correcting) {
      return this.entries.edit(entry.id, { ...fields, ...this.paid });
    }
    return this.entries.correct(entry.id, {
      ...fields,
      ...this.paidByOne,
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
      ...paysFor,
      ...this.spent,
      ...this.paid,
      ...paidToFields(this.paidTo, this.startingPaidTo),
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
        <AnotherBill
          @bill={{this.another}}
          @onChange={{this.setAnother}}
          @other={{@other}}
          @errors={{this.fieldErrors}}
        />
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
        {{#unless this.inParts}}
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
        {{/unless}}
        {{#unless this.correcting}}
          <PayerParts
            @parts={{this.parts}}
            @starting={{this.startingParts}}
            @total={{this.amountShown}}
            @spendableBy={{@spendableBy}}
            @entry={{@entry}}
            @errors={{this.fieldErrors}}
            @onChange={{this.setParts}}
          />
        {{/unless}}
        {{#if this.asksPaidTo}}
          <PaidTo
            @contacts={{@contacts}}
            @starting={{this.startingPaidTo}}
            @paidTo={{this.paidTo}}
            @onChange={{this.setPaidTo}}
            @errors={{this.fieldErrors}}
          />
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
        <PaidTo
          @contacts={{@contacts}}
          @starting={{this.startingPaidTo}}
          @paidTo={{this.paidTo}}
          @onChange={{this.setPaidTo}}
          @errors={{this.fieldErrors}}
        />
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
        disabled={{this.waits}}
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
