import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Entry } from '../../services/entries';
import type SessionService from '../../services/session';
import type UploadsService from '../../services/uploads';
import { dayTime, formatDate } from '../../utils/dates';
import {
  historyReason,
  historyText,
  itemsText,
  paidFromText,
} from '../../utils/entries';
import { formatTaka } from '../../utils/money';
import { DEFAULT_TIME_ZONE, monthName, monthOf } from '../../utils/months';
import { firstName } from '../../utils/names';
import Button from '../ui/button';
import Card from '../ui/card';
import FormDialog from '../ui/form-dialog';
import AddGroceries from './add-groceries';
import DeleteDialog from './delete-dialog';
import EntryActions from './entry-actions';
import EntryStatus from './entry-status';

const HEAD = 'px-3.5 py-2.5 text-left text-xs font-medium text-muted';
const CELL = 'px-3.5 py-2 text-left align-top';

type HistoryRow = NonNullable<Entry['history']>[number];

/** When a history row happened, in the home's time zone. */
const when = (row: HistoryRow): string => dayTime(row.at, DEFAULT_TIME_ZONE);

/**
 * An entry on its own page (colivo-design/web/WebEntryHistory.html): its
 * items, amount, receipt and status, what may be done with it, and its
 * history (B40). It shows `entries.opened`.
 */
export default class EntryPage extends Component {
  @service declare entries: EntriesService;
  @service declare session: SessionService;
  @service declare uploads: UploadsService;

  /** The edit form is open (B41). */
  @tracked editing = false;
  /** The delete dialog is open (B42). */
  @tracked deleting = false;

  get entry(): Entry | null {
    return this.entries.opened;
  }

  /** "Grocery entry · October". */
  get eyebrow(): string {
    const date = this.entry?.occurred_on ?? '';
    return date ? `Grocery entry · ${monthName(monthOf(date))}` : '';
  }

  /** "12 Oct 2026 · bought by Maruf · paid from their pocket". */
  get facts(): string {
    const entry = this.entry;
    if (!entry) return '';
    const paidFrom = paidFromText(entry, this.myId).toLowerCase();
    return `${formatDate(entry.occurred_on)} · bought by ${firstName(entry.member.name)} · paid from ${paidFrom}`;
  }

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  /** A history row's Change cell; "My pocket" when I bought them. */
  change = (row: HistoryRow): string =>
    historyText(row, this.entry?.member.id === this.myId);

  @action edit(open: boolean): void {
    this.editing = open;
  }

  @action delete(open: boolean): void {
    this.deleting = open;
  }

  /** Open the receipt in a new tab, as a row does (B7). */
  @action async openReceipt(id: string): Promise<void> {
    await this.uploads.open(id);
  }

  <template>
    {{#if this.entry}}
      <div class="flex flex-col gap-4" data-test-entry-page>
        <div class="flex flex-col gap-1">
          <p class="text-[13px] text-muted" data-test-entry-eyebrow>
            {{this.eyebrow}}
          </p>
          <h1 class="text-3xl font-semibold" data-test-entry-title>
            {{itemsText this.entry}}
          </h1>
        </div>
        <Card class="flex flex-col gap-3 p-5" aria-label="Entry">
          <h2 class="font-sans text-base font-semibold">Entry</h2>
          <div class="flex flex-wrap gap-4">
            {{#if this.entry.receipt_id}}
              <div
                class="flex h-[220px] flex-[1_1_220px] items-center justify-center rounded-xl bg-tag-rent"
              >
                <Button
                  @variant="outline"
                  data-test-open-receipt
                  {{on "click" (fn this.openReceipt this.entry.receipt_id)}}
                >Open receipt</Button>
              </div>
            {{/if}}
            <div class="flex min-w-0 flex-[1_1_260px] flex-col gap-2">
              <p
                class="font-display text-[28px] font-semibold"
                data-test-entry-amount
              >{{formatTaka this.entry.amount}}</p>
              <p class="text-sm text-ink-soft" data-test-entry-facts>
                {{this.facts}}
              </p>
              {{#if this.entry.lines.length}}
                <ul class="flex flex-col text-sm tabular-nums">
                  {{#each this.entry.lines as |line|}}
                    <li
                      class="flex justify-between gap-3 border-t border-divider py-1.5"
                      data-test-entry-line
                    >
                      <span>{{line.name}}</span>
                      <span>{{formatTaka line.price}}</span>
                    </li>
                  {{/each}}
                </ul>
              {{/if}}
              <EntryStatus @entry={{this.entry}} />
              <div class="flex flex-wrap items-center gap-2 pt-1">
                {{#if this.entry.can_edit}}
                  <Button
                    @variant="outline"
                    data-test-edit-entry
                    {{on "click" (fn this.edit true)}}
                  >Edit</Button>
                {{/if}}
                {{#if this.entry.can_delete}}
                  <Button
                    @variant="danger-outline"
                    data-test-delete-entry
                    {{on "click" (fn this.delete true)}}
                  >Delete</Button>
                {{/if}}
                <EntryActions @entry={{this.entry}} />
              </div>
            </div>
          </div>
        </Card>
        <Card
          class="flex min-w-0 flex-col overflow-hidden"
          aria-label="History"
        >
          <h2 class="px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold">
            History
          </h2>
          <table class="w-full border-collapse text-sm" data-test-history>
            <thead>
              <tr>
                <th scope="col" class={{HEAD}}>When</th>
                <th scope="col" class={{HEAD}}>Who</th>
                <th scope="col" class={{HEAD}}>Change</th>
                <th scope="col" class={{HEAD}}>Reason</th>
              </tr>
            </thead>
            <tbody>
              {{#each this.entry.history as |row|}}
                <tr class="border-t border-divider" data-test-history-row>
                  <th
                    scope="row"
                    class="{{CELL}} font-normal whitespace-nowrap"
                  >
                    {{when row}}
                  </th>
                  <td class={{CELL}}>{{firstName row.by}}</td>
                  <td class={{CELL}}>{{this.change row}}</td>
                  <td class="{{CELL}} text-ink-soft">{{historyReason row}}</td>
                </tr>
              {{/each}}
            </tbody>
          </table>
        </Card>
      </div>
      {{#if this.editing}}
        <FormDialog @title="Edit groceries" @onClose={{fn this.edit false}}>
          <AddGroceries @entry={{this.entry}} @onSaved={{fn this.edit false}} />
        </FormDialog>
      {{/if}}
      {{#if this.deleting}}
        <DeleteDialog @entry={{this.entry}} @onClose={{fn this.delete false}} />
      {{/if}}
    {{/if}}
  </template>
}
