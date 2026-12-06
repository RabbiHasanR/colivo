import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type HomeRulesService from '../../services/home-rules';
import type { HomeRules, HomeRulesFields } from '../../services/home-rules';
import { hasChanges } from '../../utils/changes';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import { rentBasisChangeText } from '../../utils/rooms';
import { eq } from '../../utils/template';
import Button from '../ui/button';
import FormError from '../ui/form-error';
import Notice from '../ui/notice';
import { choiceClasses } from '../ui/choice-classes';

type RentStart = NonNullable<HomeRulesFields['rent_basis_from']>;
type RuleKey = Exclude<keyof HomeRulesFields, 'rent_basis_from'>;

interface Choice {
  value: string;
  label: string;
}

interface Rule {
  key: RuleKey;
  title: string;
  hint: string;
  choices: Choice[];
}

/** The rules and their words, from colivo-design/web/WebSettings.html. */
const RULES: Rule[] = [
  {
    key: 'rent_basis',
    title: 'How rent is shared',
    hint: "By each room's rent, or the same for everyone",
    choices: [
      { value: 'by_room', label: 'By room' },
      { value: 'equal', label: 'Everyone equally' },
    ],
  },
  {
    key: 'deposit_months',
    title: 'Deposit',
    hint: 'Months of rent a new member pays first',
    choices: [
      { value: '0', label: 'None' },
      { value: '1', label: '1 month' },
      { value: '2', label: '2 months' },
      { value: '3', label: '3 months' },
    ],
  },
  {
    key: 'notice_months',
    title: 'Notice to leave',
    hint: "Minimum. Earlier leave dates can't be chosen.",
    choices: [
      { value: '0', label: 'None' },
      { value: '1', label: '1 month' },
      { value: '2', label: '2 months' },
    ],
  },
  {
    key: 'rent_split',
    title: 'When the landlord changes rent',
    hint: 'Default way to share it',
    choices: [
      { value: 'equal', label: 'Same amount each' },
      { value: 'percent', label: 'Same percent' },
    ],
  },
  {
    key: 'rent_gap_policy',
    title: 'If members pay less than the landlord',
    hint: 'Who covers the gap',
    choices: [
      { value: 'split_equally', label: 'Others equally' },
      { value: 'split_by_rent_share', label: 'By rent share' },
      { value: 'home_fund', label: 'Home fund' },
      { value: 'ask_members', label: 'Ask members' },
    ],
  },
];

/** When another way of sharing rent starts (B86); this month at first. */
const RENT_STARTS: Array<{ value: RentStart; label: string }> = [
  { value: 'this_month', label: 'From this month' },
  { value: 'next_month', label: 'From next month' },
];

/** Rules that only matter when rent is shared by room (BR-19, BR-20). */
const BY_ROOM_ONLY: RuleKey[] = ['rent_split', 'rent_gap_policy'];

/** What a home with no rules yet starts the form on; saving is still a choice. */
const NEW_HOME: HomeRulesFields = {
  deposit_months: 0,
  notice_months: 0,
  rent_basis: 'by_room',
  rent_split: 'equal',
  rent_gap_policy: 'split_equally',
};

/** Saved rules as the form's choices. */
function choicesOf(rules: HomeRules): HomeRulesFields {
  return {
    deposit_months: rules.deposit_months,
    notice_months: rules.notice_months,
    rent_basis: rules.rent_basis,
    rent_split: rules.rent_split,
    rent_gap_policy: rules.rent_gap_policy,
  };
}

interface HomeRulesFormSignature {
  Args: {
    rules: HomeRules | null;
    /** The owner changes the rules; managers only see them (FR-28). */
    canChange: boolean;
    onSaved: (rules: HomeRules) => void;
  };
}

/** The Home rules card (colivo-design/web/WebSettings.html). */
export default class HomeRulesForm extends Component<HomeRulesFormSignature> {
  @service declare homeRules: HomeRulesService;

  /**
   * The rules to show. Under Everyone equally there is no rent gap and a
   * change is shared by itself, so the rent-change rules are hidden; the
   * draft keeps their values, so switching back finds them as they were.
   */
  get rules(): Rule[] {
    if (this.draft.rent_basis === 'by_room') return RULES;
    return RULES.filter((rule) => !BY_ROOM_ONLY.includes(rule.key));
  }

  @tracked draft: HomeRulesFields = this.args.rules
    ? choicesOf(this.args.rules)
    : { ...NEW_HOME };
  @tracked refusal: Refusal | null = null;
  /** The rules a save here was answered with, if any. */
  @tracked answered: HomeRules | null = null;
  /** When the way of sharing starts, once the owner chooses. */
  @tracked typedStart: RentStart | null = null;

  readonly rentStarts = RENT_STARTS;

  /** The rules as last saved: here, or the route's. */
  get saved(): HomeRules | null {
    return this.answered ?? this.args.rules;
  }

  get waiting(): HomeRules['rent_basis_change'] {
    return this.saved?.rent_basis_change ?? null;
  }

  /** Another way than the one saved (or By room, before any rules). */
  get changesRentBasis(): boolean {
    const saved = this.saved?.rent_basis ?? NEW_HOME.rent_basis;
    return this.draft.rent_basis !== saved;
  }

  /** The owner says when: for another way, or one still waiting. */
  get choosesRentStart(): boolean {
    return (
      this.args.canChange && (this.changesRentBasis || this.waiting !== null)
    );
  }

  /** This month for another way; a change left waiting is next month's. */
  get rentStart(): RentStart {
    return (
      this.typedStart ?? (this.changesRentBasis ? 'this_month' : 'next_month')
    );
  }

  /** Nothing to say when the sharing is left as it is (B87). */
  get rentStartToSend(): { rent_basis_from?: RentStart } {
    const touched = this.changesRentBasis || this.typedStart !== null;
    return this.choosesRentStart && touched
      ? { rent_basis_from: this.rentStart }
      : {};
  }

  /**
   * Save is on once a choice changed, or a waiting change is brought forward;
   * a home with no rules yet can save them as shown (B95).
   */
  get changed(): boolean {
    const { saved } = this;
    if (!saved) return true;
    return (
      hasChanges(choicesOf(saved), this.draft) ||
      (this.waiting !== null && this.rentStart === 'this_month')
    );
  }

  @action
  chooseRentStart(start: RentStart): void {
    this.typedStart = start;
  }

  /** The draft's value for a rule, as its choices write it. */
  chosen = (key: RuleKey): string => String(this.draft[key]);

  @action
  choose(key: RuleKey, value: string): void {
    const months = key === 'deposit_months' || key === 'notice_months';
    this.draft = { ...this.draft, [key]: months ? Number(value) : value };
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    let saved: HomeRules;
    try {
      saved = await this.homeRules.saveRules({
        ...this.draft,
        ...this.rentStartToSend,
      });
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.answered = saved;
    this.typedStart = null;
    this.args.onSaved(saved);
  }

  <template>
    <form
      class="flex flex-col gap-4"
      data-test-home-rules-form
      {{on "submit" this.submit}}
    >
      {{#if this.waiting}}
        <Notice
          @tone="success"
          role="status"
          data-test-rent-basis-change
        >{{rentBasisChangeText this.waiting}}</Notice>
      {{/if}}
      <div class="grid grid-cols-1 gap-3 md:grid-cols-2">
        {{#each this.rules as |rule|}}
          <fieldset
            class="flex min-w-0 flex-col gap-3 rounded-xl border border-line px-4 pt-1 pb-4"
            data-test-rule={{rule.key}}
          >
            <legend
              class="px-1 text-[15px] font-semibold"
            >{{rule.title}}</legend>
            <p class="text-[13px] text-muted">{{rule.hint}}</p>
            <div class="flex flex-wrap gap-2">
              {{#each rule.choices as |choice|}}
                <label
                  class={{choiceClasses
                    (eq choice.value (this.chosen rule.key))
                  }}
                >
                  <input
                    type="radio"
                    class="sr-only"
                    name={{rule.key}}
                    value={{choice.value}}
                    checked={{eq choice.value (this.chosen rule.key)}}
                    disabled={{if @canChange false true}}
                    data-test-choice={{choice.value}}
                    {{on "change" (fn this.choose rule.key choice.value)}}
                  />
                  {{choice.label}}
                </label>
              {{/each}}
            </div>
            {{#if (eq rule.key "rent_basis")}}
              {{#if this.choosesRentStart}}
                <div
                  class="flex flex-wrap gap-2 border-t border-divider pt-3"
                  role="radiogroup"
                  aria-label="When it starts"
                >
                  {{#each this.rentStarts as |start|}}
                    <label
                      class={{choiceClasses (eq start.value this.rentStart)}}
                    >
                      <input
                        type="radio"
                        class="sr-only"
                        name="rent_basis_from"
                        value={{start.value}}
                        checked={{eq start.value this.rentStart}}
                        data-test-rent-starts={{start.value}}
                        {{on "change" (fn this.chooseRentStart start.value)}}
                      />
                      {{start.label}}
                    </label>
                  {{/each}}
                </div>
              {{/if}}
            {{/if}}
          </fieldset>
        {{/each}}
      </div>
      {{#if this.refusal.message}}
        <FormError data-test-rules-error>{{this.refusal.message}}</FormError>
      {{/if}}
      <div class="flex flex-wrap items-center gap-x-4 gap-y-2">
        {{#if @canChange}}
          <Button
            type="submit"
            disabled={{unless this.changed true}}
            data-test-save-rules
          >Save rules</Button>
        {{/if}}
        <p class="text-[13px] text-muted">Current members keep the rules from
          when they joined.</p>
      </div>
    </form>
  </template>
}
