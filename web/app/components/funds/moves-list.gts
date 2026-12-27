import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { LinkTo } from '@ember/routing';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type { EntryRow } from '../../services/entries';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import { dayMonth } from '../../utils/dates';
import { waitingForText } from '../../utils/entries';
import { fundName } from '../../utils/funds';
import { formatTaka } from '../../utils/money';
import { moveBetween, moveText } from '../../utils/moves';
import { byName, firstName } from '../../utils/names';
import { onOwnControl } from '../../utils/rows';
import { eq } from '../../utils/template';
import EntryActions from '../expenses/entry-actions';
import EntryStatus from '../expenses/entry-status';
import Card from '../ui/card';
import ScrollBox from '../ui/scroll-box';
import { SEGMENT_TRACK, segmentClasses } from '../ui/segment-classes';
import Select, { type SelectOption } from '../ui/select';
import Tag from '../ui/tag';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-2.5 text-left whitespace-nowrap';

/** The tab of every fund. */
const ALL = 'all';

const waits = (entry: EntryRow): boolean => entry.status === 'waiting';

/** Who had it before; "added by" when someone else recorded it. */
const addedByOther = (entry: EntryRow): boolean =>
  entry.created_by !== moveBetween(entry).from.name;

/** Who has it now: "Hijam", or "Hijam (keeps it)" when they had it before. */
function toText(entry: EntryRow): string {
  const { from, to } = moveBetween(entry);
  const name = firstName(to.name);
  return from.id === to.id ? `${name} (keeps it)` : name;
}

const fromName = (entry: EntryRow): string =>
  firstName(moveBetween(entry).from.name);

const fundTone = (kind: string | null): 'amber' | 'blue' =>
  kind === 'home' ? 'blue' : 'amber';

interface MovesListSignature {
  Args: {
    /** The money that moved, latest first. */
    moves: EntryRow[];
    /** The home's funds: a tab each. */
    funds: Fund[];
    /** The tab chosen: a fund's kind, or 'all'. */
    fund: string;
    onFund: (fund: string) => void;
  };
}

/**
 * Funds' list of the money that moved (Phase 5, B63): a row each, by fund
 * and by who paid or got it.
 */
export default class MovesList extends Component<MovesListSignature> {
  @service declare router: RouterService;
  @service declare session: SessionService;

  @tracked person = '';

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  get tabs(): Array<{ value: string; label: string }> {
    return [
      { value: ALL, label: 'All' },
      ...this.args.funds.map(({ kind }) => ({
        value: kind,
        label: fundName(kind),
      })),
    ];
  }

  /** Everyone, me, then each other person in the list A to Z. */
  get people(): SelectOption[] {
    const others = new Map<string, string>();
    for (const move of this.args.moves) {
      const { from, to } = moveBetween(move);
      for (const { id, name } of [from, to]) {
        if (id !== this.myId) others.set(id, name);
      }
    }
    return [
      { value: '', label: 'Everyone' },
      { value: this.myId, label: 'Me' },
      ...byName([...others].map(([id, name]) => ({ id, name }))).map(
        ({ id, name }) => ({ value: id, label: name }),
      ),
    ];
  }

  /** Those of the fund and the person chosen. */
  get rows(): EntryRow[] {
    const { person } = this;
    const { fund } = this.args;
    return this.args.moves.filter((move) => {
      const { from, to } = moveBetween(move);
      return (
        (fund === ALL || move.fund === fund || move.to_fund === fund) &&
        (!person || from.id === person || to.id === person)
      );
    });
  }

  @action choosePerson(id: string): void {
    this.person = id;
  }

  /** A click on a row opens its entry, unless on its own buttons. */
  @action openEntry(entry: EntryRow, event: Event): void {
    if (onOwnControl(event)) return;
    this.router.transitionTo('authenticated.expenses.entry', entry.id);
  }

  <template>
    <div class="flex flex-wrap items-center gap-2">
      <div
        role="group"
        aria-label="Fund"
        class="inline-flex flex-wrap {{SEGMENT_TRACK}}"
      >
        {{#each this.tabs as |tab|}}
          <button
            type="button"
            class="cursor-pointer {{segmentClasses (eq tab.value @fund)}}"
            aria-pressed={{if (eq tab.value @fund) "true" "false"}}
            data-test-fund-tab={{tab.value}}
            {{on "click" (fn @onFund tab.value)}}
          >{{tab.label}}</button>
        {{/each}}
      </div>
      <Select
        aria-label="Person"
        class="h-10! w-auto! text-sm!"
        @options={{this.people}}
        @value={{this.person}}
        @onChange={{this.choosePerson}}
        data-test-filter-person
      />
    </div>
    <Card
      class="flex min-w-0 flex-col overflow-hidden"
      aria-label="Money in and moved"
    >
      <ScrollBox>
        <table class="w-full border-collapse text-sm tabular-nums">
          <thead>
            <tr>
              <th scope="col" class={{HEAD}}>Date</th>
              <th scope="col" class={{HEAD}}>What</th>
              <th scope="col" class={{HEAD}}>Fund</th>
              <th scope="col" class={{HEAD}}>From</th>
              <th scope="col" class={{HEAD}}>To</th>
              <th scope="col" class="{{HEAD}} text-right">Amount</th>
              <th scope="col" class={{HEAD}}>Status</th>
            </tr>
          </thead>
          <tbody>
            {{#each this.rows key="id" as |entry|}}
              {{! What it was is the link, for keyboards and screen readers. }}
              {{! template-lint-disable no-invalid-interactive }}
              <tr
                class="cursor-pointer border-t border-divider hover:bg-page"
                data-test-entry={{entry.id}}
                {{on "click" (fn this.openEntry entry)}}
              >
                <td class={{CELL}}>{{dayMonth entry.occurred_on}}</td>
                <td class="{{CELL}} font-medium whitespace-normal"><LinkTo
                    @route="authenticated.expenses.entry"
                    @model={{entry.id}}
                    class="hover:underline"
                    data-test-entry-link
                  >{{moveText entry}}</LinkTo></td>
                <td class={{CELL}}><Tag @tone={{fundTone entry.fund}}>{{fundName
                      entry.fund
                    }}</Tag></td>
                <td class={{CELL}} data-test-from>
                  {{fromName entry}}
                  {{#if (addedByOther entry)}}
                    <span class="block text-xs text-muted">added by
                      {{firstName entry.created_by}}</span>
                  {{/if}}
                </td>
                <td class={{CELL}}>{{toText entry}}</td>
                <td class="{{CELL}} text-right">{{formatTaka entry.amount}}</td>
                <td class={{CELL}}>
                  <span class="flex flex-col items-start gap-1.5">
                    {{#if (waits entry)}}
                      <Tag @tone="amber" data-test-entry-status>
                        {{waitingForText entry}}
                      </Tag>
                    {{else}}
                      <EntryStatus @entry={{entry}} />
                    {{/if}}
                    {{! What waits for me has its buttons at the top. }}
                    {{#unless entry.can_confirm}}
                      <EntryActions @entry={{entry}} />
                    {{/unless}}
                  </span>
                </td>
              </tr>
            {{/each}}
          </tbody>
        </table>
      </ScrollBox>
    </Card>
  </template>
}
