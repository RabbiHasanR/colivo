import Component from '@glimmer/component';
import type Owner from '@ember/owner';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Entry, WhoCanPay } from '../../services/entries';
import type SessionService from '../../services/session';
import { todayIn } from '../../utils/dates';
import {
  canSpendFrom,
  corrects,
  hasPocketPart,
  isOffered,
  itemsText,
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
  pocketText,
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
import { amountToType } from '../../utils/money';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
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
import FilePicker from '../files/file-picker';
import Button from '../ui/button';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Select, { type SelectOption } from '../ui/select';
import TextInput from '../ui/text-input';
import ItemLines, { type ItemLine } from './item-lines';
import PaidTo from './paid-to';
import PayerParts from './payer-parts';

const RECEIPT_LABEL = '+ Receipt, screenshot or photo (required)';
const NO_RECEIPT = 'Add a receipt, screenshot or photo.';

/** A member who can be the buyer. */
interface Buyer {
  id: string;
  name: string;
}

interface AddGroceriesSignature {
  Args: {
    /** The home's current members, for the owner's and managers' Bought by (B2). */
    members?: Buyer[];
    /** What each member can spend now; those with nothing left out (B60). */
    spendableBy?: WhoCanPay;
    /** The home's current contacts, whom they may have been paid to. */
    contacts?: Payee[];
    /** The money it opens from, as a link names it: "grocery". */
    from?: string | null;
    /** The current time; tests fix it. */
    now?: Date;
    /** Groceries to edit (B41) or correct (Phase 5 B39), not new ones. */
    entry?: Entry;
    /** Reads again what new ones can be paid from, once they are refused. */
    onRefused?: () => Promise<void>;
    /** Called once the groceries are saved, with them as saved. */
    onSaved?: (saved: Entry) => void;
  };
}

/**
 * The Add groceries form (colivo-design/web/WebExpenses.html): bought from
 * the buyer's own pocket, with a receipt (B1). Each new entry gets its own
 * id, kept until it is saved. Its caller puts it on a card or in a popup.
 */
export default class AddGroceries extends Component<AddGroceriesSignature> {
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  @tracked id = newId();
  @tracked typedDate: string | null = null;
  @tracked typedBuyer: string | null = null;
  @tracked typedPaidFrom: string | null = null;
  @tracked amount = '';
  @tracked sharedPart = '';
  /** Several people or sources, instead of one payer (Phase 5, B157). */
  @tracked parts: PartTyped[] = [];
  @tracked items = '';
  /** Priced items instead of the amount and items written out (B38). */
  @tracked lines: ItemLine[] = [];
  @tracked paidTo: PaidToTyped = UNTOUCHED;
  @tracked receipt: UploadedFile | null = null;
  @tracked refusal: Refusal | null = null;
  /** Why an edit was made, for its history row (B41). */
  @tracked reason = '';

  /** A rejected entry fixed and sent again, with a new receipt (B28). */
  get again(): boolean {
    return sendsAgain(this.args.entry);
  }

  get receiptLabel(): string {
    return this.again ? NEW_RECEIPT_LABEL : RECEIPT_LABEL;
  }

  get editLabel(): string {
    return saveChangeText(this.args.entry, this.session.isOwnerOrManager);
  }

  /** A member's correction keeps where it was paid from (Phase 5 B41). */
  get sourceKept(): boolean {
    return keepsSource(this.args.entry, this.session.isOwnerOrManager);
  }

  /** Sent again, it waits for its new receipt (B29). */
  get waitsForReceipt(): boolean {
    return this.again && !this.receipt;
  }

  /** An edit starts from the entry as it is (B41). */
  constructor(owner: Owner, args: AddGroceriesSignature['Args']) {
    super(owner, args);
    const { entry } = args;
    if (!entry) {
      this.typedPaidFrom = startingSource(args.from, this.paidFrom);
      return;
    }
    this.typedDate = entry.occurred_on;
    if (entry.split) this.parts = typedParts(entry.split.parts);
    const source = sourceOf(entry);
    this.typedPaidFrom = source;
    // Its fund's money may be gone since it was rejected.
    if (!isOffered(this.paidFrom, source)) this.typedPaidFrom = null;
    if (this.fromFund && (this.sourceKept || hasPocketPart(entry))) {
      this.sharedPart = amountToType(entry.shared_part);
    }
    this.lines = entry.lines.map(({ name, price }) => ({
      name,
      price: amountToType(price),
    }));
    if (!this.hasLines) {
      this.amount = amountToType(entry.split?.amount ?? entry.amount);
      this.items = itemsText(entry);
    }
    this.receipt =
      entry.receipt_id && !sendsAgain(entry)
        ? { id: entry.receipt_id, name: 'Current receipt' }
        : null;
  }

  get date(): string {
    return (
      this.typedDate ?? todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE)
    );
  }

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  /**
   * Anyone records groceries another member bought (B2; Phase 5 B31); an
   * edit keeps its buyer (B41).
   */
  get choosesBuyer(): boolean {
    return !this.args.entry;
  }

  get boughtBy(): string {
    return this.typedBuyer ?? this.args.entry?.member.id ?? this.myId;
  }

  get buyers(): SelectOption[] {
    return payerOptions(this.args.members ?? [], this.myId);
  }

  /** What the buyer can spend: cash they hold, and money given (B147). */
  get spendable(): Spendable {
    // An edit's answer says what its buyer can spend, its own part included.
    const own = this.args.entry?.spendable;
    return own ?? spendableOf(this.args.spendableBy, this.boughtBy);
  }

  get paidFrom(): SelectOption[] {
    const { entry } = this.args;
    if (entry && this.sourceKept) {
      const label = paidFromText(entry, this.myId);
      return [{ value: this.source, label }];
    }
    const mine = this.boughtBy === this.myId;
    // A member's groceries for someone else are from their pocket (B32).
    if (!mine && !this.session.isOwnerOrManager) {
      return [{ value: 'pocket', label: pocketText(false) }];
    }
    return paidFromOptions(mine, this.spendable);
  }

  get paidFromHint(): string | undefined {
    return this.sourceKept ? KEEPS_SOURCE_HINT : undefined;
  }

  /** Paid from's value. */
  get source(): string {
    return this.typedPaidFrom ?? 'pocket';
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
    const mine = this.boughtBy === this.myId;
    return partHint(mine, canSpendFrom(this.source, this.spendable));
  }

  get inParts(): boolean {
    return this.parts.length > 0;
  }

  /** A correction is of one payer's expense, or of one part of it (B169). */
  get canBeInParts(): boolean {
    return !corrects(this.args.entry);
  }

  /** What was typed for one payer, once another part is added. */
  get startingParts(): PartTyped[] {
    const { boughtBy, source, amountShown } = this;
    return startingParts(
      { memberId: boughtBy, source, amount: amountShown },
      this.sharedPart || (canSpendFrom(source, this.spendable) ?? ''),
    );
  }

  /** It can't be saved: no new receipt, or the parts don't add up (B158). */
  get waits(): boolean {
    const { amountShown, inParts, parts, waitsForReceipt } = this;
    return waitsForReceipt || (inParts && !addsUp(amountShown, parts));
  }

  get whoConfirms(): string {
    return whoConfirmsText(this.session.me?.membership.role);
  }

  /** Another buyer has other sources: Paid from starts again at pocket. */
  @action setBuyer(value: string): void {
    this.typedBuyer = value;
    this.typedPaidFrom = null;
    this.sharedPart = '';
  }

  @action setPaidFrom(value: string): void {
    this.typedPaidFrom = value;
    this.sharedPart = '';
  }

  /**
   * With one part left a new one has one payer again, as typed; an edit says
   * who that is (B157, B165).
   */
  @action setParts(parts: PartTyped[]): void {
    const [only, ...others] = parts;
    if (this.args.entry || others.length > 0 || !only) {
      this.parts = parts;
      return;
    }
    this.parts = [];
    this.setBuyer(only.memberId);
    this.setPaidFrom(only.source);
    if (this.fromFund) this.sharedPart = only.amount;
  }

  @action setDate(value: string): void {
    this.typedDate = value;
  }

  @action setAmount(value: string): void {
    this.amount = value;
  }

  @action setSharedPart(value: string): void {
    this.sharedPart = value;
  }

  @action setPaidTo(paidTo: PaidToTyped): void {
    this.paidTo = paidTo;
  }

  @action setReason(value: string): void {
    this.reason = value;
  }

  @action setItems(value: string): void {
    this.items = value;
  }

  get hasLines(): boolean {
    return this.lines.length > 0;
  }

  /** The amount typed, or the running sum of the items' prices (B39). */
  get amountShown(): string {
    return this.hasLines
      ? linesSum(this.lines.map((line) => line.price))
      : this.amount;
  }

  @action setLines(lines: ItemLine[]): void {
    this.lines = lines;
  }

  @action uploaded(file: UploadedFile): void {
    this.receipt = file;
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  /** Why the receipt can't be used, from the form's check or the API. */
  get receiptError(): string | undefined {
    return this.refusal?.fieldErrors['receipt_id']?.[0];
  }

  /** Who paid it and from where: one payer, or the parts. */
  private get paid() {
    if (this.inParts) return { parts: partsFields(this.parts) };
    const { boughtBy, myId } = this;
    return {
      // None means mine (B2); an edit keeps its buyer (B41).
      ...(this.choosesBuyer && boughtBy !== myId
        ? { member_id: boughtBy }
        : {}),
      ...this.paidByOne,
    };
  }

  private get paidByOne() {
    return {
      ...paidFromFields(this.source),
      with_pocket: this.fromFund,
      // Left empty, the API takes all the buyer holds, up to the amount.
      ...(this.fromFund && this.sharedPart
        ? { shared_part: this.sharedPart }
        : {}),
    };
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    // Every entry needs its receipt (FR-74, B7).
    this.refusal = checksRefusal({
      ...(this.receipt ? {} : { receipt_id: [NO_RECEIPT] }),
      ...reasonCheck(this.args.entry, this.reason),
    });
    if (this.refusal || !this.receipt) return;
    const { entry } = this.args;
    const fields = {
      occurred_on: this.date,
      ...(this.hasLines
        ? { lines: this.lines }
        : { amount: this.amount, items: this.items }),
      receipt_id: this.receipt.id,
      ...paidToFields(this.paidTo, entry?.paid_to),
    };
    let saved: Entry;
    try {
      if (entry && corrects(entry)) {
        saved = await this.entries.correct(entry.id, {
          kind: 'grocery',
          id: this.id,
          ...fields,
          ...this.paidByOne,
          reason: this.reason,
        });
      } else if (entry) {
        saved = await this.entries.edit(entry.id, {
          kind: 'grocery',
          ...fields,
          ...this.paid,
          reason: this.reason || null,
        });
      } else {
        saved = await this.entries.saveGroceries({
          id: this.id,
          ...fields,
          ...this.paid,
        });
      }
    } catch (error) {
      // Not saved: the same id goes with the next try, so a save whose
      // answer was lost is saved once (B9).
      this.refusal = entryRefusal(error, 'grocery');
      if (!this.refusal) throw error;
      // Someone else may have spent the money meanwhile (Phase 5, B94).
      await this.args.onRefused?.();
      if (!isOffered(this.paidFrom, this.source)) this.setPaidFrom('pocket');
      return;
    }
    this.startAfresh();
    this.args.onSaved?.(saved);
  }

  /** Saved: the next groceries are a new entry, with an id of their own. */
  private startAfresh(): void {
    this.id = newId();
    this.amount = '';
    this.sharedPart = '';
    this.parts = [];
    this.items = '';
    this.lines = [];
    this.paidTo = UNTOUCHED;
    this.receipt = null;
  }

  <template>
    <form
      class="flex flex-col gap-3"
      data-test-add-groceries
      {{on "submit" this.submit}}
    >
      {{#unless this.hasLines}}
        <Field
          @label="What did you buy?"
          @errors={{get this.fieldErrors "items"}}
          data-test-field="items"
          as |id|
        >
          <TextInput
            id={{id}}
            placeholder="e.g. rice, oil, eggs"
            @value={{this.items}}
            @onInput={{this.setItems}}
            data-test-groceries-items
          />
        </Field>
      {{/unless}}
      <ItemLines @lines={{this.lines}} @onChange={{this.setLines}} />
      <div
        class="grid grid-cols-[repeat(auto-fit,minmax(150px,1fr))] items-start gap-3"
      >
        <Field
          @label="Amount (৳)"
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
            data-test-groceries-amount
          />
        </Field>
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
            data-test-groceries-date
          />
        </Field>
      </div>
      {{#unless this.inParts}}
        {{#if this.choosesBuyer}}
          <Field
            @label="Who paid?"
            @errors={{get this.fieldErrors "member_id"}}
            data-test-field="member_id"
            as |id|
          >
            <Select
              id={{id}}
              @options={{this.buyers}}
              @value={{this.boughtBy}}
              @onChange={{this.setBuyer}}
              data-test-groceries-bought-by
            />
          </Field>
        {{/if}}
        <Field @label="Paid from" @hint={{this.paidFromHint}} as |id|>
          <Select
            id={{id}}
            @options={{this.paidFrom}}
            @value={{this.source}}
            @onChange={{this.setPaidFrom}}
            class="disabled:bg-page disabled:text-ink-soft"
            disabled={{this.sourceKept}}
            data-test-groceries-paid-from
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
              data-test-groceries-shared-part
            />
          </Field>
        {{/if}}
      {{/unless}}
      {{#if this.canBeInParts}}
        <PayerParts
          @parts={{this.parts}}
          @starting={{this.startingParts}}
          @total={{this.amountShown}}
          @spendableBy={{@spendableBy}}
          @entry={{@entry}}
          @errors={{this.fieldErrors}}
          @onChange={{this.setParts}}
        />
      {{/if}}
      <PaidTo
        @contacts={{@contacts}}
        @starting={{@entry.paid_to}}
        @paidTo={{this.paidTo}}
        @onChange={{this.setPaidTo}}
        @errors={{this.fieldErrors}}
      />
      <FilePicker
        @purpose="receipt"
        @look="required"
        @label={{if this.receipt this.receipt.name this.receiptLabel}}
        @onUploaded={{this.uploaded}}
        data-test-receipt
      />
      {{#if this.receiptError}}
        <FormError data-test-receipt-error>{{this.receiptError}}</FormError>
      {{/if}}
      {{#if this.refusal.message}}
        <FormError
          data-test-groceries-error
        >{{this.refusal.message}}</FormError>
      {{/if}}
      {{#if @entry}}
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
            data-test-groceries-reason
          />
        </Field>
        <Button
          type="submit"
          disabled={{this.waits}}
          data-test-save-groceries
        >{{this.editLabel}}</Button>
      {{else}}
        <Button
          type="submit"
          disabled={{this.waits}}
          data-test-save-groceries
        >Save expense</Button>
        <p
          class="text-xs text-muted"
          data-test-groceries-who-confirms
        >{{this.whoConfirms}}</p>
      {{/if}}
    </form>
  </template>
}
