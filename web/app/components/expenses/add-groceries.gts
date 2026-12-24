import Component from '@glimmer/component';
import type Owner from '@ember/owner';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn, get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type {
  EntriesMonth,
  Entry,
  GroceryFields,
} from '../../services/entries';
import type SessionService from '../../services/session';
import { todayIn } from '../../utils/dates';
import {
  corrects,
  itemsText,
  KEEPS_SOURCE_HINT,
  keepsSource,
  linesSum,
  NEW_RECEIPT_LABEL,
  paidFromOptions,
  paidFromText,
  paidFromValue,
  PART_LABELS,
  pocketText,
  reasonCheck,
  reasonLabelText,
  saveChangeText,
  sendsAgain,
  twoPlacesHint,
  type Spendable,
  whoConfirmsText,
} from '../../utils/entries';
import type { UploadedFile } from '../../utils/files';
import { newId } from '../../utils/ids';
import { amountToType, formatTaka } from '../../utils/money';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { byName } from '../../utils/names';
import { checksRefusal, entryRefusal, type Refusal } from '../../utils/refusal';
import FilePicker from '../files/file-picker';
import Button from '../ui/button';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Select, { type SelectOption } from '../ui/select';
import TextInput from '../ui/text-input';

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
    spendableBy?: EntriesMonth['spendable_by'];
    /** The current time; tests fix it. */
    now?: Date;
    /** Groceries to edit (B41) or correct (Phase 5 B39), not new ones. */
    entry?: Entry;
    /** Called once the groceries are saved, with them as saved. */
    onSaved?: (saved: Entry) => void;
  };
}

/** One priced item as typed (B38). */
interface Line {
  name: string;
  price: string;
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
  @tracked items = '';
  /** Priced items instead of the amount and items written out (B38). */
  @tracked lines: Line[] = [];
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
    if (!entry) return;
    this.typedDate = entry.occurred_on;
    this.typedPaidFrom = paidFromValue(entry);
    this.sharedPart = this.withPocket ? amountToType(entry.shared_part) : '';
    this.lines = entry.lines.map(({ name, price }) => ({
      name,
      price: amountToType(price),
    }));
    if (!this.hasLines) {
      this.amount = amountToType(entry.amount);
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

  /** Bought by: me first, then the others A to Z. */
  get buyers(): SelectOption[] {
    const members = this.args.members ?? [];
    const me = members.filter((each) => each.id === this.myId);
    const others = members.filter((each) => each.id !== this.myId);
    return [...me, ...byName(others)].map((each) => ({
      value: each.id,
      label: each.name,
    }));
  }

  /**
   * What the buyer can spend of the grocery fund cash they hold (B19), the
   * grocery money given to them (B27) and the home fund cash they hold
   * (B33).
   */
  get spendable(): Spendable {
    // An edit's answer says what its buyer can spend, its own part included.
    const own = this.args.entry?.spendable;
    if (own) return own;
    const { grocery_fund, given, home_fund } =
      this.args.spendableBy?.find((each) => each.member_id === this.boughtBy) ??
      {};
    return { grocery_fund, given, home_fund };
  }

  get paidFrom(): SelectOption[] {
    const { entry } = this.args;
    if (entry && this.sourceKept) {
      const label = paidFromText(entry, this.myId);
      return [{ value: this.paidFromValue, label }];
    }
    const mine = this.boughtBy === this.myId;
    // A member's groceries for someone else are from their pocket (B32).
    if (!mine && !this.session.isOwnerOrManager) {
      return [{ value: 'pocket', label: pocketText(false) }];
    }
    return paidFromOptions(mine, this.spendable);
  }

  /** How to pay from two places, once a "+ pocket" option is offered (B21). */
  get paidFromHint(): string | undefined {
    if (this.sourceKept) return KEEPS_SOURCE_HINT;
    return this.paidFrom.some(({ value }) => value.endsWith('+pocket'))
      ? twoPlacesHint(this.boughtBy === this.myId)
      : undefined;
  }

  get paidFromValue(): string {
    return this.typedPaidFrom ?? 'pocket';
  }

  /** The source the API is sent: pocket, grocery_fund or given. */
  get source(): GroceryFields['paid_from'] {
    // Every Paid from value is a source, or one with "+pocket".
    return this.paidFromValue.replace(
      '+pocket',
      '',
    ) as GroceryFields['paid_from'];
  }

  /** Paid from shared money and the buyer's pocket together (B21, B27). */
  get withPocket(): boolean {
    // Kept, the shared part stays: a new amount is the pocket's (B41).
    if (this.sourceKept) return this.source !== 'pocket';
    return this.paidFromValue.endsWith('+pocket');
  }

  get sharedPartLabel(): string {
    return PART_LABELS[this.source] ?? '';
  }

  /** The shared part can be all the buyer has of it, and no more (B21). */
  get upTo(): string {
    const cash = this.spendable[this.source];
    return `Up to ${formatTaka(cash ?? '0')}`;
  }

  get whoConfirms(): string {
    return whoConfirmsText(this.session.me?.membership.role);
  }

  /** Another buyer has other sources: Paid from starts again at pocket. */
  @action setBuyer(value: string): void {
    this.typedBuyer = value;
    this.typedPaidFrom = null;
  }

  @action setPaidFrom(value: string): void {
    this.typedPaidFrom = value;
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

  @action addLine(): void {
    this.lines = [...this.lines, { name: '', price: '' }];
  }

  @action removeLine(index: number): void {
    this.lines = this.lines.toSpliced(index, 1);
  }

  @action setLineName(index: number, name: string): void {
    this.lines = this.lines.with(index, { ...this.lines[index]!, name });
  }

  @action setLinePrice(index: number, price: string): void {
    this.lines = this.lines.with(index, { ...this.lines[index]!, price });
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

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    // Every entry needs its receipt (FR-74, B7).
    this.refusal = checksRefusal({
      ...(this.receipt ? {} : { receipt_id: [NO_RECEIPT] }),
      ...reasonCheck(this.args.entry, this.reason),
    });
    if (this.refusal || !this.receipt) return;
    const fields = {
      occurred_on: this.date,
      ...(this.hasLines
        ? { lines: this.lines }
        : { amount: this.amount, items: this.items }),
      receipt_id: this.receipt.id,
      paid_from: this.source,
      with_pocket: this.withPocket,
      // Left empty, the API takes all the buyer holds, up to the amount.
      ...(this.withPocket && this.sharedPart
        ? { shared_part: this.sharedPart }
        : {}),
    };
    const { entry } = this.args;
    let saved: Entry;
    try {
      if (entry && corrects(entry)) {
        saved = await this.entries.correct(entry.id, {
          kind: 'grocery',
          id: this.id,
          ...fields,
          reason: this.reason,
        });
      } else if (entry) {
        saved = await this.entries.edit(entry.id, {
          kind: 'grocery',
          ...fields,
          reason: this.reason || null,
        });
      } else {
        saved = await this.entries.saveGroceries({
          id: this.id,
          // None means mine (B2).
          ...(this.boughtBy !== this.myId ? { member_id: this.boughtBy } : {}),
          ...fields,
        });
      }
    } catch (error) {
      // Not saved: the same id goes with the next try, so a save whose
      // answer was lost is saved once (B9).
      this.refusal = entryRefusal(error, 'grocery');
      if (!this.refusal) throw error;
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
    this.items = '';
    this.lines = [];
    this.receipt = null;
  }

  <template>
    <form
      class="flex flex-col gap-3"
      data-test-add-groceries
      {{on "submit" this.submit}}
    >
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
      {{#unless this.hasLines}}
        <Field
          @label="Items"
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
      {{! By position: each keystroke makes a new line object, and by identity
        its row would be built again, losing the cursor (B45). }}
      {{#each this.lines key="@index" as |line index|}}
        <div class="flex items-center gap-2" data-test-line={{index}}>
          <div class="min-w-0 flex-1">
            <TextInput
              aria-label="Item"
              placeholder="Item"
              @value={{line.name}}
              @onInput={{fn this.setLineName index}}
              data-test-line-name
            />
          </div>
          <div class="w-28 shrink-0">
            <TextInput
              inputmode="decimal"
              aria-label="Price (৳)"
              placeholder="Price"
              @value={{line.price}}
              @onInput={{fn this.setLinePrice index}}
              data-test-line-price
            />
          </div>
          <button
            type="button"
            class="px-2 text-lg text-muted hover:text-ink"
            aria-label="Remove item"
            {{on "click" (fn this.removeLine index)}}
            data-test-remove-line
          >×</button>
        </div>
      {{/each}}
      <Button
        @variant="link"
        class="self-start"
        {{on "click" this.addLine}}
        data-test-add-line
      >+ Add item</Button>
      {{#if this.choosesBuyer}}
        <Field
          @label="Bought by"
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
          @value={{this.paidFromValue}}
          @onChange={{this.setPaidFrom}}
          class="disabled:bg-page disabled:text-ink-soft"
          disabled={{this.sourceKept}}
          data-test-groceries-paid-from
        />
      </Field>
      {{#if this.withPocket}}
        <Field
          @label={{this.sharedPartLabel}}
          @errors={{get this.fieldErrors "shared_part"}}
          data-test-field="shared_part"
          as |id|
        >
          <TextInput
            id={{id}}
            inputmode="decimal"
            class="read-only:bg-page read-only:text-ink-soft"
            readonly={{this.sourceKept}}
            placeholder={{this.upTo}}
            @value={{this.sharedPart}}
            @onInput={{this.setSharedPart}}
            data-test-groceries-shared-part
          />
        </Field>
      {{/if}}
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
          disabled={{this.waitsForReceipt}}
          data-test-save-groceries
        >{{this.editLabel}}</Button>
      {{else}}
        <Button type="submit" data-test-save-groceries>Save groceries</Button>
        <p
          class="text-xs text-muted"
          data-test-groceries-who-confirms
        >{{this.whoConfirms}}</p>
      {{/if}}
    </form>
  </template>
}
