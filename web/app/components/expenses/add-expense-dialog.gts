import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { fn, hash } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type BillCategoriesService from '../../services/bill-categories';
import type { BillCategory } from '../../services/bill-categories';
import type BillsService from '../../services/bills';
import type { Bill, BillsToPay } from '../../services/bills';
import type ContactsService from '../../services/contacts';
import type EntriesService from '../../services/entries';
import type { Entry, MemberSpendable } from '../../services/entries';
import type { Payee } from '../../utils/paid-to';
import { eq } from '../../utils/template';
import { choiceClasses } from '../ui/choice-classes';
import FormDialog from '../ui/form-dialog';
import LoadingCard from '../ui/loading-card';
import AddGroceries from './add-groceries';
import BillForm from './bill-form';

/** What was it for? */
const KINDS = [
  { value: 'groceries', label: 'Groceries' },
  { value: 'bill', label: 'A bill' },
  { value: 'household', label: 'Household things' },
  { value: 'other', label: 'Something else' },
];

/** What A bill chooses from. */
interface BillChoices {
  categories: BillCategory[];
  toPay: BillsToPay;
}

interface AddExpenseDialogSignature {
  Args: {
    /** What it opens on, one of `KINDS`. */
    kind: string;
    /** The bill to pay it opens on: Mark paid's (B60). */
    bill?: string | null;
    /** The words of the bill it opens on: Pay ›'s (B68). */
    name?: string | null;
    /** The money it opens from, by its Paid from value. */
    from?: string | null;
    onClose: () => void;
    /** Called once an expense is saved, and the new bill's name, if any. */
    onSaved: (saved: Entry, newBill?: string) => void;
    /** Called once a bill not paid yet is added; the form waits for it. */
    onAdded: (added: Bill, newBill?: string) => unknown;
  };
}

/**
 * Add expense (Phase 5, B54): the one form for groceries, a bill, household
 * things or something else (B95), showing only the fields of the choice made.
 * It reads who can pay and be paid as it opens, and what a choice offers once
 * it is made (B89, B90). Money someone at home still has is Move money's (B73).
 */
export default class AddExpenseDialog extends Component<AddExpenseDialogSignature> {
  @service declare billCategories: BillCategoriesService;
  @service declare bills: BillsService;
  @service declare contacts: ContactsService;
  @service declare entries: EntriesService;

  readonly kinds = KINDS;

  @tracked kind = KINDS.some(({ value }) => value === this.args.kind)
    ? this.args.kind
    : 'groceries';

  /** Who can pay, and what each of them can spend. */
  @tracked whoCanPay: MemberSpendable[] = [];
  /** Whom any of them can be paid to (B99). */
  @tracked paidTo: Payee[] = [];
  @tracked billChoices: BillChoices | null = null;

  /** Where Paid from starts, for what it opened on only. */
  get from(): string | null | undefined {
    return this.kind === this.args.kind ? this.args.from : null;
  }

  @action choose(kind: string): void {
    this.kind = kind;
  }

  readWhoCanPay = async (): Promise<void> => {
    this.whoCanPay = await this.entries.spendableBy();
  };

  readPeople = async (): Promise<void> => {
    const [contacts] = await Promise.all([
      this.contacts.list(),
      this.readWhoCanPay(),
    ]);
    this.paidTo = contacts;
  };

  readBillChoices = async (): Promise<void> => {
    const [categories, toPay] = await Promise.all([
      this.billCategories.list(),
      this.bills.toPayNow(),
    ]);
    this.billChoices = { categories, toPay };
  };

  /**
   * A save was refused: what changed meanwhile is read again and put under
   * what was typed (B94). What can't be read stays as it was.
   */
  readAgain = async (): Promise<void> => {
    await Promise.allSettled([
      this.readWhoCanPay(),
      this.kind === 'bill' ? this.readBillChoices() : null,
    ]);
  };

  /** Household things and something else are saved under one of our bills. */
  readCategories = (): Promise<BillCategory[]> => this.billCategories.list();

  <template>
    <FormDialog
      @title="Add expense"
      @onClose={{@onClose}}
      data-test-add-expense-dialog
    >
      <div class="flex flex-col gap-3">
        <p class="-mt-3 text-[13px] text-muted">Paid to a shop, the landlord or
          a company.</p>
        <fieldset class="flex min-w-0 flex-col">
          <legend class="pb-1.5 text-xs text-muted">What was it for?</legend>
          <div class="flex flex-wrap gap-1.5">
            {{#each this.kinds as |choice|}}
              <label
                class={{choiceClasses (eq choice.value this.kind)}}
                data-test-expense-for={{choice.value}}
              >
                <input
                  type="radio"
                  class="sr-only"
                  name="expense-for"
                  value={{choice.value}}
                  checked={{eq choice.value this.kind}}
                  {{on "change" (fn this.choose choice.value)}}
                />
                {{choice.label}}
              </label>
            {{/each}}
          </div>
        </fieldset>
        <LoadingCard @title="Add expense" @load={{this.readPeople}}>
          {{#if (eq this.kind "groceries")}}
            <AddGroceries
              @from={{this.from}}
              @members={{this.whoCanPay}}
              @spendableBy={{this.whoCanPay}}
              @contacts={{this.paidTo}}
              @onRefused={{this.readAgain}}
              @onSaved={{@onSaved}}
            />
          {{else if (eq this.kind "bill")}}
            <LoadingCard @title="A bill" @load={{this.readBillChoices}}>
              <BillForm
                @bill={{@bill}}
                @name={{@name}}
                @from={{this.from}}
                @members={{this.whoCanPay}}
                @spendableBy={{this.whoCanPay}}
                @categories={{this.billChoices.categories}}
                @contacts={{this.paidTo}}
                @toPay={{this.billChoices.toPay}}
                @onRefused={{this.readAgain}}
                @onSaved={{@onSaved}}
                @onAdded={{@onAdded}}
              />
            </LoadingCard>
          {{else if (eq this.kind "household")}}
            <LoadingCard
              @title="Household things"
              @load={{this.readCategories}}
              as |categories|
            >
              <BillForm
                @household={{true}}
                @members={{this.whoCanPay}}
                @spendableBy={{this.whoCanPay}}
                @categories={{categories}}
                @contacts={{this.paidTo}}
                @onRefused={{this.readAgain}}
                @onSaved={{@onSaved}}
              />
            </LoadingCard>
          {{else}}
            <LoadingCard
              @title="Something else"
              @load={{this.readCategories}}
              as |categories|
            >
              <BillForm
                @other={{true}}
                @members={{this.whoCanPay}}
                @spendableBy={{this.whoCanPay}}
                @categories={{categories}}
                @contacts={{this.paidTo}}
                @onRefused={{this.readAgain}}
                @onSaved={{@onSaved}}
              />
            </LoadingCard>
          {{/if}}
        </LoadingCard>
        <p
          class="rounded-field bg-tag-rent px-3.5 py-3 text-sm/normal text-ink-soft"
          data-test-expense-use-funds
        >Gave rent or money to someone at home?
          <LinkTo
            @route="authenticated.funds"
            @query={{hash move="put" month=null}}
            class="font-semibold whitespace-nowrap text-primary hover:text-primary-hover"
          >Use Funds ›</LinkTo></p>
      </div>
    </FormDialog>
  </template>
}
