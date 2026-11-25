import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type HomeRulesService from '../../services/home-rules';
import type { HomeRules, HomeRulesFields } from '../../services/home-rules';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import { eq } from '../../utils/template';
import Button from '../ui/button';
import FormError from '../ui/form-error';
import { choiceClasses } from '../ui/choice-classes';

type RuleKey = keyof HomeRulesFields;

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
    hint: 'Changes apply from the 1st of next month',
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
    ? {
        deposit_months: this.args.rules.deposit_months,
        notice_months: this.args.rules.notice_months,
        rent_basis: this.args.rules.rent_basis,
        rent_split: this.args.rules.rent_split,
        rent_gap_policy: this.args.rules.rent_gap_policy,
      }
    : { ...NEW_HOME };
  @tracked refusal: Refusal | null = null;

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
      saved = await this.homeRules.saveRules(this.draft);
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onSaved(saved);
  }

  <template>
    <form
      class="flex flex-col gap-4"
      data-test-home-rules-form
      {{on "submit" this.submit}}
    >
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
          </fieldset>
        {{/each}}
      </div>
      {{#if this.refusal.message}}
        <FormError data-test-rules-error>{{this.refusal.message}}</FormError>
      {{/if}}
      <div class="flex flex-wrap items-center gap-x-4 gap-y-2">
        {{#if @canChange}}
          <Button type="submit" data-test-save-rules>Save rules</Button>
        {{/if}}
        <p class="text-[13px] text-muted">Current members keep the rules from
          when they joined.</p>
      </div>
    </form>
  </template>
}
