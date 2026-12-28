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
import type MembersService from '../../services/members';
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

/** What the forms choose from. */
interface Choices {
  members: Array<{ id: string; name: string }>;
  categories: BillCategory[];
  contacts: Array<{ id: string; name: string }>;
  toPay: BillsToPay;
  spendableBy: MemberSpendable[];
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
    /** Called once a bill not paid yet is added. */
    onAdded: (added: Bill, newBill?: string) => void;
  };
}

/**
 * Add expense (Phase 5, B54): the one form for groceries, a bill, household
 * things or something else (B95), showing only the fields of the choice made.
 * It reads what they choose from as it opens. Money someone at home still has is Move
 * money's (B73).
 */
export default class AddExpenseDialog extends Component<AddExpenseDialogSignature> {
  @service declare billCategories: BillCategoriesService;
  @service declare bills: BillsService;
  @service declare contacts: ContactsService;
  @service declare entries: EntriesService;
  @service declare members: MembersService;

  readonly kinds = KINDS;

  @tracked kind = KINDS.some(({ value }) => value === this.args.kind)
    ? this.args.kind
    : 'groceries';

  /** Where Paid from starts, for what it opened on only. */
  get from(): string | null | undefined {
    return this.kind === this.args.kind ? this.args.from : null;
  }

  @action choose(kind: string): void {
    this.kind = kind;
  }

  readChoices = async (): Promise<Choices> => {
    const [members, categories, contacts, toPay, spendableBy] =
      await Promise.all([
        this.members.current(),
        this.billCategories.list(),
        this.contacts.list(),
        this.bills.toPayNow(),
        this.entries.spendableBy(),
      ]);
    return { members, categories, contacts, toPay, spendableBy };
  };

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
        <LoadingCard
          @title="Add expense"
          @load={{this.readChoices}}
          as |choices|
        >
          {{#if (eq this.kind "groceries")}}
            <AddGroceries
              @from={{this.from}}
              @members={{choices.members}}
              @spendableBy={{choices.spendableBy}}
              @onSaved={{@onSaved}}
            />
          {{else if (eq this.kind "bill")}}
            <BillForm
              @bill={{@bill}}
              @name={{@name}}
              @from={{this.from}}
              @members={{choices.members}}
              @spendableBy={{choices.spendableBy}}
              @categories={{choices.categories}}
              @contacts={{choices.contacts}}
              @toPay={{choices.toPay}}
              @onSaved={{@onSaved}}
              @onAdded={{@onAdded}}
            />
          {{else if (eq this.kind "household")}}
            <BillForm
              @household={{true}}
              @members={{choices.members}}
              @spendableBy={{choices.spendableBy}}
              @categories={{choices.categories}}
              @contacts={{choices.contacts}}
              @toPay={{choices.toPay}}
              @onSaved={{@onSaved}}
            />
          {{else}}
            <BillForm
              @other={{true}}
              @members={{choices.members}}
              @spendableBy={{choices.spendableBy}}
              @categories={{choices.categories}}
              @onSaved={{@onSaved}}
            />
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
