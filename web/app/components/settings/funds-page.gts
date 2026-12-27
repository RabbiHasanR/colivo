import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type { Member } from '../../services/members';
import { heldBy, isNone, keeperChoices, sameIds } from '../../utils/funds';
import { formatTaka } from '../../utils/money';
import { refusalFrom } from '../../utils/refusal';
import Button from '../ui/button';
import Card from '../ui/card';
import FormError from '../ui/form-error';

const CHIP =
  'inline-flex min-h-touch items-center rounded-full px-3.5 text-[13px] ' +
  'focus-visible:outline-2 focus-visible:outline-offset-2 ' +
  'focus-visible:outline-primary disabled:cursor-not-allowed';
const ON = `${CHIP} border-[1.5px] border-primary bg-primary-tint font-semibold text-primary`;
const OFF = `${CHIP} border border-field bg-surface font-medium text-ink hover:bg-page`;

/** Each fund's label, and the hint the owner sees after it. */
const LABELS: Record<string, { label: string; hint: string }> = {
  grocery: {
    label: 'Fund keepers of the grocery fund',
    hint: '(choose any number)',
  },
  home: { label: 'Fund keepers of the home fund', hint: '(optional)' },
};

interface Chip {
  id: string;
  text: string;
  pressed: boolean;
  /** They still hold money of a fund, so they stay (B32). */
  locked: boolean;
  classes: string;
}

interface Section {
  fund: Fund;
  label: string;
  hint: string;
  chips: Chip[];
}

interface FundsPageSignature {
  Args: { funds: Fund[]; members: Member[]; canChange: boolean };
}

/**
 * Home settings → Fund keepers (colivo-design/web/WebSetGroceryFund.html):
 * the owner and managers choose each fund's keepers (B52); members read them.
 */
export default class FundsPage extends Component<FundsPageSignature> {
  @service declare funds: FundsService;

  /** Each fund's chosen keepers, by fund id, until saved. */
  @tracked chosen: Record<string, string[]> = Object.fromEntries(
    this.args.funds.map((fund) => [fund.id, fund.keepers.map(({ id }) => id)]),
  );
  /** Why the API refused the last save, if it did (B15). */
  @tracked refused: string | null = null;

  get sections(): Section[] {
    return this.args.funds.map((fund) => {
      const { label, hint } = LABELS[fund.kind] ?? { label: '', hint: '' };
      const chosen = this.chosen[fund.id] ?? [];
      const people = this.args.canChange
        ? keeperChoices(fund.keepers, this.args.members)
        : fund.keepers;
      const chips = people.map(({ id, name }) => {
        const pressed = chosen.includes(id);
        const cash = heldBy(fund, id)?.cash ?? '0';
        const holds = isNone(cash) ? '' : ` · holds ${formatTaka(cash)}`;
        const member = this.args.members.find((each) => each.id === id);
        return {
          id,
          text: `${pressed ? '✓' : '+'} ${name}${holds}`,
          pressed,
          locked: !isNone(member?.still_holds ?? '0'),
          classes: pressed ? ON : OFF,
        };
      });
      return { fund, label, hint, chips };
    });
  }

  @action toggle(fundId: string, memberId: string): void {
    const chosen = this.chosen[fundId] ?? [];
    this.chosen = {
      ...this.chosen,
      [fundId]: chosen.includes(memberId)
        ? chosen.filter((id) => id !== memberId)
        : [...chosen, memberId],
    };
  }

  /** Save each fund whose keepers changed; nothing when none did (B13). */
  @action async save(): Promise<void> {
    this.refused = null;
    for (const fund of this.args.funds) {
      const chosen = this.chosen[fund.id] ?? [];
      const keepers = fund.keepers.map(({ id }) => id);
      if (sameIds(chosen, keepers)) continue;
      try {
        await this.funds.setKeepers(fund.id, chosen);
      } catch (error) {
        const refusal = refusalFrom(error);
        if (!refusal) throw error;
        this.refused = refusal.message;
        return;
      }
    }
  }

  <template>
    <header class="flex flex-col gap-1">
      <p class="text-[13px] text-muted">Home settings · shared cash kept aside
        for shopping</p>
      <h1 class="text-3xl font-semibold">Fund keepers</h1>
    </header>
    <Card class="flex min-w-0 flex-col gap-3 p-4" aria-labelledby="funds-title">
      <h2
        id="funds-title"
        class="font-sans text-base font-semibold"
        data-test-funds-card-title
      >Fund keepers</h2>
      {{#each this.sections as |section|}}
        <div class="flex flex-col gap-2" data-test-fund={{section.fund.kind}}>
          <span class="text-xs text-muted">{{section.label}}{{#if @canChange}}
              {{section.hint}}{{/if}}</span>
          <div class="flex flex-wrap gap-2">
            {{#each section.chips as |chip|}}
              {{#if @canChange}}
                <button
                  type="button"
                  class={{chip.classes}}
                  aria-pressed={{if chip.pressed "true" "false"}}
                  disabled={{chip.locked}}
                  data-test-keeper={{chip.id}}
                  {{on "click" (fn this.toggle section.fund.id chip.id)}}
                >{{chip.text}}</button>
              {{else}}
                <span
                  class={{chip.classes}}
                  data-test-keeper={{chip.id}}
                >{{chip.text}}</span>
              {{/if}}
            {{else}}
              <span class="text-sm text-muted" data-test-no-keepers>No fund
                keepers yet.</span>
            {{/each}}
          </div>
        </div>
      {{/each}}
      <p
        class="rounded-[10px] bg-page px-3.5 py-3 text-sm/normal text-ink-soft"
        data-test-funds-note
      >The owner and every manager can always hold both funds. Fund keepers
        receive and confirm money paid to them, spend or give out only the cash
        they hold, and hand it to other holders. Someone who still holds cash
        can't be removed until they hand it over.</p>
      {{#if this.refused}}
        <FormError data-test-funds-error>{{this.refused}}</FormError>
      {{/if}}
      {{#if @canChange}}
        <div>
          <Button data-test-save-keepers {{on "click" this.save}}>Save</Button>
        </div>
      {{/if}}
    </Card>
  </template>
}
