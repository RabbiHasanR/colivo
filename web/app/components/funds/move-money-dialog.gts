import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { fn, hash } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type BillsService from '../../services/bills';
import type { BillsToPay } from '../../services/bills';
import type { Entry } from '../../services/entries';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type MembersService from '../../services/members';
import type SessionService from '../../services/session';
import { fundOf, handSources, heldBy, homeFirst } from '../../utils/funds';
import { eq } from '../../utils/template';
import { choiceClasses } from '../ui/choice-classes';
import FormDialog from '../ui/form-dialog';
import LoadingCard from '../ui/loading-card';
import GiveForm from './give-form';
import HandForm from './hand-form';
import PutInForm from './put-in-form';
import RefundForm from './refund-form';

/** What the forms choose from. */
interface Choices {
  /** The current members; none for someone who holds no fund. */
  members: Array<{ id: string; name: string }>;
  /** What the home owes, for whoever gives money for bills. */
  toPay?: BillsToPay;
}

interface MoveMoneyDialogSignature {
  Args: {
    /** What it opens on: "put", "give", "hand" or "refund". */
    move: string;
    /** The fund it opens on: "home", or "home-given" to hand back. */
    fund?: string | null;
    /** The bill to pay it opens on: To pay's Give money (B67). */
    bill?: string | null;
    onClose: () => void;
    /** Called once the money is saved, and the new bill's name, if any. */
    onSaved: (saved: Entry, newBill?: string) => void;
  };
}

/**
 * Move money (Phase 5, B64): the one form for money that stays with someone
 * at home, offering each person only what they can do. It reads what it
 * chooses from as it opens. Money that left the home is Add expense's (B73).
 */
export default class MoveMoneyDialog extends Component<MoveMoneyDialogSignature> {
  @service declare bills: BillsService;
  @service declare funds: FundsService;
  @service declare members: MembersService;
  @service declare session: SessionService;

  @tracked typedMove: string | null = null;

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  get shown(): Fund[] {
    return homeFirst(this.funds.shown);
  }

  /** The owner, managers and fund keepers hold one (B65). */
  get holdsFund(): boolean {
    return this.shown.some((fund) => heldBy(fund, this.myId));
  }

  /** What I can do: anyone puts money in. */
  get moves(): Array<{ value: string; label: string }> {
    const moves = [{ value: 'put', label: 'Put money in' }];
    if (this.holdsFund) moves.push({ value: 'give', label: 'Give money' });
    if (handSources(this.shown, this.myId).length) {
      moves.push({ value: 'hand', label: 'Hand over cash' });
    }
    if (this.session.isOwnerOrManager) {
      moves.push({ value: 'refund', label: 'Refund a member' });
    }
    return moves;
  }

  /** Chosen, or what it opened on; one I can't do is Put money in. */
  get move(): string {
    const asked = this.typedMove ?? this.args.move;
    return this.moves.some(({ value }) => value === asked) ? asked : 'put';
  }

  /** The fund it opened on, for the move it opened on only. */
  get fund(): string | null | undefined {
    return this.move === this.args.move ? this.args.fund : null;
  }

  @action choose(move: string): void {
    this.typedMove = move;
  }

  readChoices = async (): Promise<Choices> => {
    const givesForBills = heldBy(fundOf(this.shown, 'home'), this.myId);
    const [members, toPay] = await Promise.all([
      this.holdsFund ? this.members.current() : [],
      givesForBills ? this.bills.toPayNow() : undefined,
    ]);
    return { members, toPay };
  };

  <template>
    <FormDialog
      @title="Move money"
      @onClose={{@onClose}}
      data-test-move-money-dialog
    >
      <div class="flex flex-col gap-3">
        <p class="-mt-3 text-[13px] text-muted">Money that stays with someone at
          home.</p>
        <fieldset class="flex min-w-0 flex-col">
          <legend class="pb-1.5 text-xs text-muted">What are you doing?</legend>
          <div class="flex flex-wrap gap-1.5">
            {{#each this.moves as |choice|}}
              <label
                class={{choiceClasses (eq choice.value this.move)}}
                data-test-move={{choice.value}}
              >
                <input
                  type="radio"
                  class="sr-only"
                  name="move"
                  value={{choice.value}}
                  checked={{eq choice.value this.move}}
                  {{on "change" (fn this.choose choice.value)}}
                />
                {{choice.label}}
              </label>
            {{/each}}
          </div>
        </fieldset>
        <LoadingCard
          @title="Move money"
          @load={{this.readChoices}}
          as |choices|
        >
          {{#if (eq this.move "put")}}
            <PutInForm
              @funds={{this.shown}}
              @fund={{this.fund}}
              @members={{choices.members}}
              @onSaved={{@onSaved}}
            />
          {{else if (eq this.move "give")}}
            <GiveForm
              @funds={{this.shown}}
              @members={{choices.members}}
              @toPay={{choices.toPay}}
              @bill={{@bill}}
              @onSaved={{@onSaved}}
            />
          {{else if (eq this.move "hand")}}
            <HandForm
              @funds={{this.shown}}
              @from={{this.fund}}
              @onSaved={{@onSaved}}
            />
          {{else}}
            <RefundForm
              @funds={{this.shown}}
              @members={{choices.members}}
              @onSaved={{@onSaved}}
            />
          {{/if}}
        </LoadingCard>
        <p
          class="rounded-field bg-tag-rent px-3.5 py-3 text-sm/normal text-ink-soft"
          data-test-move-use-expenses
        >Paid a shop, the landlord or a company?
          <LinkTo
            @route="authenticated.expenses.index"
            @query={{hash add="groceries" month=null}}
            class="font-semibold whitespace-nowrap text-primary hover:text-primary-hover"
          >Use Expenses ›</LinkTo></p>
      </div>
    </FormDialog>
  </template>
}
