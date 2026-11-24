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
import { SEGMENT_TRACK, segmentClasses } from '../ui/segment-classes';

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

/** What a home with no rules yet starts the form on; saving is still a choice. */
const NEW_HOME: HomeRulesFields = {
  deposit_months: 0,
  notice_months: 0,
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

  readonly rules = RULES;

  @tracked draft: HomeRulesFields = this.args.rules
    ? {
        deposit_months: this.args.rules.deposit_months,
        notice_months: this.args.rules.notice_months,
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
      {{#each this.rules as |rule|}}
        <fieldset class="flex flex-col gap-1.5" data-test-rule={{rule.key}}>
          <legend class="text-sm font-semibold">{{rule.title}}</legend>
          <p class="text-[13px] text-muted">{{rule.hint}}</p>
          <div class="{{SEGMENT_TRACK}} flex flex-wrap">
            {{#each rule.choices as |choice|}}
              <label
                class="{{segmentClasses
                    (eq choice.value (this.chosen rule.key))
                  }}
                  min-h-touch flex-1 cursor-pointer has-focus-visible:outline-2 has-focus-visible:outline-primary has-disabled:cursor-default"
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
      {{#if this.refusal.message}}
        <FormError data-test-rules-error>{{this.refusal.message}}</FormError>
      {{/if}}
      {{#if @canChange}}
        <Button type="submit" @size="lg" data-test-save-rules>Save rules</Button>
      {{/if}}
      <p class="text-[13px] text-muted">Current members keep the rules from when
        they joined.</p>
    </form>
  </template>
}
