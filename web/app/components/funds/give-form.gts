import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { fn, get } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type BillsService from '../../services/bills';
import type { BillsToPay, ToPayLine } from '../../services/bills';
import type EntriesService from '../../services/entries';
import type { Entry, GiveFields } from '../../services/entries';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import {
  ANOTHER_BILL,
  billsToChoose,
  lineId,
  toPayChoiceText,
} from '../../utils/bills';
import { todayIn } from '../../utils/dates';
import { fundOf, fundsIHold, heldChoice } from '../../utils/funds';
import { newId } from '../../utils/ids';
import { amountToType, formatTaka } from '../../utils/money';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { byName } from '../../utils/names';
import { checksRefusal, refusalFrom, type Refusal } from '../../utils/refusal';
import { eq } from '../../utils/template';
import AnotherBill, {
  BLANK_BILL,
  type AnotherBillTyped,
  type NewBill,
} from '../expenses/another-bill';
import Button from '../ui/button';
import { choiceClasses } from '../ui/choice-classes';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import LoadingCard from '../ui/loading-card';
import Select, { type SelectOption } from '../ui/select';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';
import FundChoice from './fund-choice';

/** What is it for? Any fund gives for each (Phase 5, B143). */
const PURPOSES = [
  { value: 'groceries', label: 'Groceries' },
  { value: 'bill', label: 'A bill' },
  { value: 'other', label: 'Something else' },
];

const NO_ONE = 'Choose who gets the money.';
const NO_BILL = 'Choose the bill.';
const NO_WORDS = 'Say what it is for.';

interface GiveFormSignature {
  Args: {
    /** The home's funds. */
    funds: Fund[];
    /** The home's current members, who can get it. */
    members: Array<{ id: string; name: string }>;
    /** The bill to pay it opens on: To pay's Give money (B67). */
    bill?: string | null;
    /** The current time; tests fix it. */
    now?: Date;
    /** Called once given, with the name of a bill saved with it, if any. */
    onSaved?: (saved: Entry, newBill?: string) => void;
  };
}

/**
 * Move money → Give money (Phase 5, B67): a holder gives a member some of
 * the cash they hold of any fund (B142): for groceries, for a bill, one that
 * isn't in our bills too, or for something else in their own words. The bills to pay are
 * read only for money for a bill (B123). It keeps its id until it is saved,
 * so a retry gives it once.
 */
export default class GiveForm extends Component<GiveFormSignature> {
  @service declare bills: BillsService;
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  readonly id = newId();
  readonly purposes = PURPOSES;
  @tracked purpose = this.args.bill ? 'bill' : 'groceries';
  /** The fund picked in Which fund?; none starts by what it is for. */
  @tracked fundId: string | null = null;
  /** What the home still owes, once read for A bill. */
  @tracked toPay: BillsToPay | null = null;
  /** Which bill?: a bill to pay's `lineId`, or another. */
  @tracked billId = this.args.bill ?? '';
  /** A bill that isn't in our bills (B67, B69). */
  @tracked another: AnotherBillTyped = BLANK_BILL;
  /** What it is for in my own words, for something else. */
  @tracked words = '';
  @tracked memberId = '';
  @tracked typedAmount: string | null = null;
  @tracked typedDate: string | null = null;
  @tracked refusal: Refusal | null = null;

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  /** The funds I can give from: those I hold cash of (B142). */
  get funds(): Fund[] {
    return fundsIHold(this.args.funds, this.myId);
  }

  get choices(): Array<{ value: string; label: string }> {
    return this.funds.map((fund) => heldChoice(fund, this.myId));
  }

  /**
   * The fund it comes from: the one picked, else the grocery fund for
   * groceries and the home fund otherwise, else the first I hold (B142).
   */
  get fund(): Fund | undefined {
    const { funds } = this;
    const usual = this.purpose === 'groceries' ? 'grocery' : 'home';
    return (
      funds.find(({ id }) => id === this.fundId) ??
      fundOf(funds, usual) ??
      funds[0]
    );
  }

  /** The bills to pay of this month and earlier ones. */
  get lines(): ToPayLine[] {
    return this.toPay ? billsToChoose(this.toPay, this.args.bill) : [];
  }

  get line(): ToPayLine | undefined {
    return this.isBill
      ? this.lines.find((each) => lineId(each) === this.billId)
      : undefined;
  }

  get billOptions(): SelectOption[] {
    const month = this.toPay?.month ?? '';
    return [
      { value: '', label: 'Choose the bill' },
      ...this.lines.map((line) => ({
        value: lineId(line),
        label: toPayChoiceText(line, month),
      })),
      ANOTHER_BILL,
    ];
  }

  get isBill(): boolean {
    return this.purpose === 'bill';
  }

  /** The bill can't be chosen yet, so the money can't be given for it. */
  get waitsForBills(): boolean {
    return this.isBill && !this.toPay;
  }

  /** A bill that isn't in our bills. */
  get isAnother(): boolean {
    return this.isBill && this.billId === ANOTHER_BILL.value;
  }

  /** Another bill, to be one of our bills from now on (B69). */
  get newBill(): NewBill | undefined {
    const { name, saves, billClass } = this.another;
    return this.isAnother && saves
      ? { name, bill_class: billClass }
      : undefined;
  }

  /** Who can get it: everyone but me, A to Z. */
  get people(): SelectOption[] {
    const others = this.args.members.filter(({ id }) => id !== this.myId);
    return [
      { value: '', label: 'Choose who gets it' },
      ...byName(others).map(({ id, name }) => ({ value: id, label: name })),
    ];
  }

  /** The amount typed; a bill starts at what is left of it. */
  get amount(): string {
    return this.typedAmount ?? amountToType(this.line?.amount);
  }

  /** An Estimated bill is given for by name, so its real price counts (B96). */
  get amountHint(): string | undefined {
    return this.line?.estimated
      ? `Estimated ${formatTaka(this.line.amount)}. The real price counts when it is paid.`
      : undefined;
  }

  get date(): string {
    return (
      this.typedDate ?? todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE)
    );
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  readBills = (): Promise<BillsToPay> => this.bills.toPayNow();

  showBills = (toPay: BillsToPay): void => {
    this.toPay = toPay;
  };

  @action setPurpose(value: string): void {
    this.purpose = value;
  }

  @action setFund(id: string): void {
    this.fundId = id;
  }

  /** Another bill starts at what is left of it. */
  @action setBill(value: string): void {
    this.billId = value;
    if (this.line) this.typedAmount = null;
  }

  @action setAnother(bill: AnotherBillTyped): void {
    this.another = bill;
  }

  @action setWords(value: string): void {
    this.words = value;
  }

  @action setMember(value: string): void {
    this.memberId = value;
  }

  @action setAmount(value: string): void {
    this.typedAmount = value;
  }

  @action setDate(value: string): void {
    this.typedDate = value;
  }

  /** What isn't said yet of what it is for: the API would take it as money
   * for groceries (B143). */
  private get unsaid(): Record<string, string[]> {
    if (this.isBill && !this.billId) return { bill_id: [NO_BILL] };
    const words = this.isAnother ? this.another.name : this.words;
    const asksWords = this.isAnother || this.purpose === 'other';
    return asksWords && !words.trim() ? { note: [NO_WORDS] } : {};
  }

  /** What it is for: a bill to pay, a new bill, or words, an Estimated bill's
   * name among them; nothing for groceries. */
  private get paysFor(): Pick<GiveFields, 'bill_id' | 'new_bill' | 'note'> {
    if (this.line?.estimated) return { note: this.line.name };
    if (this.line) return { bill_id: this.line.bill_id };
    if (this.newBill) return { new_bill: this.newBill };
    const words = this.isAnother ? this.another.name : this.words;
    return words && this.purpose !== 'groceries' ? { note: words } : {};
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = checksRefusal({
      ...this.unsaid,
      ...(this.memberId ? {} : { member_id: [NO_ONE] }),
    });
    const { fund } = this;
    if (this.refusal || !fund) return;
    try {
      const saved = await this.entries.give({
        id: this.id,
        fund_id: fund.id,
        member_id: this.memberId,
        occurred_on: this.date,
        amount: this.amount,
        ...this.paysFor,
      });
      this.args.onSaved?.(saved, this.newBill?.name);
    } catch (error) {
      // Not given: the form keeps what was typed, and the same id goes
      // with the next try (NFR-08).
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
    }
  }

  <template>
    {{#if this.fund}}<form {{on "submit" this.submit}} data-test-give-form>
        <Stack>
          <fieldset class="flex min-w-0 flex-col">
            <legend class="pb-1.5 text-xs text-muted">What is it for?</legend>
            <div class="flex flex-wrap gap-1.5">
              {{#each this.purposes as |choice|}}
                <label
                  class={{choiceClasses (eq choice.value this.purpose)}}
                  data-test-give-for={{choice.value}}
                >
                  <input
                    type="radio"
                    class="sr-only"
                    name="give-for"
                    value={{choice.value}}
                    checked={{eq choice.value this.purpose}}
                    {{on "change" (fn this.setPurpose choice.value)}}
                  />
                  {{choice.label}}
                </label>
              {{/each}}
            </div>
          </fieldset>
          {{#if this.isBill}}
            <LoadingCard
              @title="Which bill?"
              @load={{this.readBills}}
              @show={{this.showBills}}
            >
              <Field
                @label="Which bill?"
                @errors={{get this.fieldErrors "bill_id"}}
                data-test-field="bill_id"
                as |id|
              >
                <Select
                  id={{id}}
                  @options={{this.billOptions}}
                  @value={{this.billId}}
                  @onChange={{this.setBill}}
                  data-test-give-bill
                />
              </Field>
            </LoadingCard>
          {{/if}}
          {{#if this.isAnother}}
            <AnotherBill
              @bill={{this.another}}
              @onChange={{this.setAnother}}
              @errors={{this.fieldErrors}}
            />
          {{/if}}
          {{#if (eq this.purpose "other")}}
            <Field
              @label="Say what it is for"
              @errors={{get this.fieldErrors "note"}}
              data-test-field="note"
              as |id|
            >
              <TextInput
                id={{id}}
                placeholder="e.g. new curtains"
                maxlength="200"
                @value={{this.words}}
                @onInput={{this.setWords}}
                data-test-give-words
              />
            </Field>
          {{/if}}
          <FundChoice
            @choices={{this.choices}}
            @chosen={{this.fund.id}}
            @onChange={{this.setFund}}
          />
          <Field
            @label="Who gets the money?"
            @errors={{get this.fieldErrors "member_id"}}
            data-test-field="member_id"
            as |id|
          >
            <Select
              id={{id}}
              @options={{this.people}}
              @value={{this.memberId}}
              @onChange={{this.setMember}}
              data-test-give-to
            />
          </Field>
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
                @value={{this.amount}}
                @onInput={{this.setAmount}}
                data-test-give-amount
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
                data-test-give-date
              />
            </Field>
          </div>
          {{#if this.refusal.message}}
            <FormError data-test-give-error>{{this.refusal.message}}</FormError>
          {{/if}}
          <Button
            type="submit"
            disabled={{this.waitsForBills}}
            data-test-save-give
          >Give money</Button>
          <p class="text-xs text-muted" data-test-give-who-confirms>The money
            stays in your cash, locked, until they confirm they got it.</p>
        </Stack>
      </form>{{else}}
      <p class="text-sm text-muted" data-test-no-cash-to-give>You hold no cash
        to give.</p>
    {{/if}}
  </template>
}
