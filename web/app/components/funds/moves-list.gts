import Component from '@glimmer/component';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { LinkTo } from '@ember/routing';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { EntryRow } from '../../services/entries';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import { dayMonth } from '../../utils/dates';
import { waitingForText } from '../../utils/entries';
import type { NamedFund } from '../../utils/funds';
import { formatTaka } from '../../utils/money';
import {
  EVERY_MOVE,
  keptMoves,
  moveBetween,
  moveText,
  type MoveFilters,
} from '../../utils/moves';
import { firstName, personOptions } from '../../utils/names';
import { onOwnControl } from '../../utils/rows';
import { eq } from '../../utils/template';
import EntryActions from '../expenses/entry-actions';
import EntryStatus from '../expenses/entry-status';
import Card from '../ui/card';
import FormError from '../ui/form-error';
import ScrollBox from '../ui/scroll-box';
import { SEGMENT_TRACK, segmentClasses } from '../ui/segment-classes';
import Select, { type SelectOption } from '../ui/select';
import ShowMore from '../ui/show-more';
import Tag, { type TagTone } from '../ui/tag';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-2.5 text-left whitespace-nowrap';

/** Said by the filters, or by the end of the list. */
const COULDNT_READ = "Couldn't load the money moves. Try again.";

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

/** A fund's tag; purple for one the home made. */
const TONES: Record<string, TagTone> = { home: 'blue', grocery: 'amber' };
const fundTone = (fund: NamedFund | null): TagTone =>
  TONES[fund?.kind ?? ''] ?? 'purple';

interface MovesListSignature {
  Args: {
    /** The money that moved, latest first, as far as it is loaded. */
    moves: EntryRow[];
    /** The home's funds: a tab each. */
    funds: Fund[];
    onFilter: (filter: keyof MoveFilters, value: string) => void;
    /** What was last chosen couldn't be read. */
    couldntFilter: boolean;
  };
}

/**
 * Funds' list of the money that moved (Phase 5, B63): a row each, by fund
 * and by who paid or got it, which the server looks for in the whole month
 * (B105).
 */
export default class MovesList extends Component<MovesListSignature> {
  @service declare entries: EntriesService;
  @service declare router: RouterService;
  @service declare session: SessionService;

  /** The filters chosen, kept while Funds is open. */
  get filters(): MoveFilters {
    return this.entries.movesAsked;
  }

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  get tabs(): Array<{ value: string; label: string }> {
    return [
      { value: EVERY_MOVE.fund, label: 'All' },
      ...this.args.funds.map(({ id, name }) => ({ value: id, label: name })),
    ];
  }

  /** Everyone of the month's moves, one just saved and one chosen included. */
  get people(): SelectOption[] {
    const listed = this.args.moves.flatMap((move) => {
      const { from, to } = moveBetween(move);
      return [from, to];
    });
    const inMonth = this.entries.moves?.people ?? [];
    const chosen = this.entries.chosenPerson(this.filters.person);
    return personOptions([...inMonth, ...listed, ...chosen], this.myId);
  }

  /**
   * Those of the fund and the person chosen: the server chose the month's,
   * and what waits from other months is chosen here.
   */
  get rows(): EntryRow[] {
    return keptMoves(this.args.moves, this.filters);
  }

  @action choosePerson(id: string): void {
    const chosen = this.people.find(({ value }) => value === id);
    if (chosen) this.entries.rememberChosen(chosen);
    this.args.onFilter('person', id);
  }

  showMore = (): Promise<void> => this.entries.showMoreMoves();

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
            class="cursor-pointer
              {{segmentClasses (eq tab.value this.filters.fund)}}"
            aria-pressed={{if (eq tab.value this.filters.fund) "true" "false"}}
            data-test-fund-tab={{tab.value}}
            {{on "click" (fn @onFilter "fund" tab.value)}}
          >{{tab.label}}</button>
        {{/each}}
      </div>
      <Select
        aria-label="Person"
        class="h-10! w-auto! text-sm!"
        @options={{this.people}}
        @value={{this.filters.person}}
        @onChange={{this.choosePerson}}
        data-test-filter-person
      />
    </div>
    {{#if @couldntFilter}}
      <FormError data-test-couldnt-read>{{COULDNT_READ}}</FormError>
    {{/if}}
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
                <td class={{CELL}}>
                  <Tag @tone={{fundTone entry.fund}}>{{entry.fund.name}}</Tag>
                  {{#if entry.to_fund}}
                    →
                    <Tag
                      @tone={{fundTone entry.to_fund}}
                    >{{entry.to_fund.name}}</Tag>
                  {{/if}}
                </td>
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
    {{#if this.entries.moves.next_cursor}}
      <ShowMore @onMore={{this.showMore}} @error={{COULDNT_READ}} />
    {{/if}}
  </template>
}
