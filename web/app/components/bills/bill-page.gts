import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { fn, get, hash } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type BillsService from '../../services/bills';
import type { BillPage as Page } from '../../services/bills';
import type EntriesService from '../../services/entries';
import type SessionService from '../../services/session';
import {
  billPaidText,
  billStatusText,
  billStatusTone,
  dueText,
  paidToText,
} from '../../utils/bills';
import { dayMonth, dayTime } from '../../utils/dates';
import { historyReason, historyText } from '../../utils/entries';
import { amountToType, formatTaka } from '../../utils/money';
import { DEFAULT_TIME_ZONE, formatMonth } from '../../utils/months';
import { firstName } from '../../utils/names';
import {
  paidToFields,
  type PaidToTyped,
  type Payee,
  UNTOUCHED,
} from '../../utils/paid-to';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import Button from '../ui/button';
import Card from '../ui/card';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormDialog from '../ui/form-dialog';
import FormError from '../ui/form-error';
import ScrollBox from '../ui/scroll-box';
import Tag from '../ui/tag';
import TextInput from '../ui/text-input';
import EntryStatus from '../expenses/entry-status';
import PaidTo from '../expenses/paid-to';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-2 text-left align-top';
const TITLE = 'px-4 pt-3.5 pb-1.5 font-sans text-base font-semibold';

type HistoryRow = Page['history'][number];

const when = (row: HistoryRow): string => dayTime(row.at, DEFAULT_TIME_ZONE);

interface BillPageSignature {
  Args: {
    /** Called once the bill is removed: back to Expenses → Bills. */
    onRemoved?: () => void;
  };
}

/**
 * A bill the home owes on its page: what is paid of it, its payments and
 * its history; the owner and managers change it, or remove it while
 * nothing is paid toward it, each with why (B18). It shows `bills.opened`.
 */
export default class BillPage extends Component<BillPageSignature> {
  @service declare bills: BillsService;
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  @tracked editing = false;
  @tracked removing = false;
  @tracked amount = '';
  @tracked dueOn = '';
  @tracked note = '';
  @tracked paidTo: PaidToTyped = UNTOUCHED;
  /** Whom it can be owed to, read as Edit opens (B102). */
  @tracked payees: Payee[] = [];
  @tracked reason = '';
  @tracked refusal: Refusal | null = null;

  get bill(): Page | null {
    return this.bills.opened;
  }

  get title(): string {
    const { bill } = this;
    return bill ? `${bill.name} · ${formatMonth(bill.month)}` : '';
  }

  get canChange(): boolean {
    return Boolean(this.bill?.can_edit && !this.bill.removed_at);
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  change = (row: HistoryRow): string => historyText(row, false);

  /** Edit starts from the bill as it is. */
  @action async edit(open: boolean): Promise<void> {
    const { bill } = this;
    this.refusal = null;
    this.reason = '';
    if (open && bill) {
      this.amount = amountToType(bill.amount);
      this.dueOn = bill.due_on ?? '';
      this.note = bill.note ?? '';
      this.paidTo = UNTOUCHED;
      this.payees = (await this.entries.choices()).payees;
    }
    this.editing = open;
  }

  @action remove(open: boolean): void {
    this.refusal = null;
    this.reason = '';
    this.removing = open;
  }

  @action setAmount(value: string): void {
    this.amount = value;
  }

  @action setDueOn(value: string): void {
    this.dueOn = value;
  }

  @action setNote(value: string): void {
    this.note = value;
  }

  @action setPaidTo(paidTo: PaidToTyped): void {
    this.paidTo = paidTo;
  }

  @action setReason(value: string): void {
    this.reason = value;
  }

  @action
  async saveEdit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    if (!this.bill) return;
    try {
      await this.bills.edit(this.bill.id, {
        amount: this.amount,
        due_on: this.dueOn || null,
        note: this.note || null,
        reason: this.reason || null,
        ...paidToFields(this.paidTo, this.bill.paid_to),
      });
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.editing = false;
  }

  @action
  async confirmRemove(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    if (!this.bill) return;
    try {
      await this.bills.remove(this.bill.id, { reason: this.reason || null });
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.removing = false;
    this.args.onRemoved?.();
  }

  <template>
    {{#if this.bill}}
      <header class="flex flex-wrap items-end justify-between gap-3">
        <div class="flex flex-col gap-1">
          <LinkTo
            @route="authenticated.expenses.index"
            @query={{hash tab="to-pay"}}
            class="text-[13px] text-muted hover:underline"
          >‹ To pay</LinkTo>
          <h1 class="text-3xl font-semibold">{{this.title}}</h1>
        </div>
        {{#if this.canChange}}
          <div class="flex gap-2">
            <Button
              @variant="secondary"
              data-test-edit-bill
              {{on "click" (fn this.edit true)}}
            >Edit</Button>
            <Button
              @variant="secondary"
              data-test-remove-bill
              {{on "click" (fn this.remove true)}}
            >Remove</Button>
          </div>
        {{/if}}
      </header>
      <div class="flex flex-wrap items-start gap-4">
        <div class="flex min-w-0 flex-[999_1_640px] flex-col gap-4">
          <Card class="flex flex-col gap-2 p-4" data-test-bill-facts>
            <p class="flex flex-wrap items-center gap-2">
              <span
                class="font-display text-2xl font-semibold tabular-nums"
              >{{formatTaka this.bill.amount}}</span>
              <Tag
                @tone={{billStatusTone this.bill.status}}
                data-test-bill-status
              >{{billStatusText this.bill.status}}</Tag>
              {{#if this.bill.removed_at}}
                <Tag @tone="brown" data-test-bill-removed>Removed</Tag>
              {{/if}}
            </p>
            <p class="text-sm">{{billPaidText this.bill}}
              · left
              {{formatTaka this.bill.left}}</p>
            <p class="text-sm text-muted">{{dueText this.bill}}</p>
            {{#if this.bill.paid_to}}
              <p class="text-sm text-muted">To
                {{paidToText this.bill.paid_to}}</p>
            {{/if}}
            <p class="text-sm text-muted">Added by
              {{firstName this.bill.created_by}}</p>
          </Card>
          <Card class="flex min-w-0 flex-col overflow-hidden">
            <h2 class={{TITLE}}>Payments</h2>
            <ScrollBox>
              <table class="w-full border-collapse text-sm tabular-nums">
                <thead>
                  <tr>
                    <th scope="col" class={{HEAD}}>Date</th>
                    <th scope="col" class={{HEAD}}>Paid by</th>
                    <th scope="col" class="{{HEAD}} text-right">Amount</th>
                    <th scope="col" class={{HEAD}}>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {{#each this.bill.payments as |payment|}}
                    <tr
                      class="border-t border-divider"
                      data-test-bill-payment={{payment.id}}
                    >
                      <td class={{CELL}}><LinkTo
                          @route="authenticated.expenses.entry"
                          @model={{payment.id}}
                          class="hover:underline"
                        >{{dayMonth payment.occurred_on}}</LinkTo></td>
                      <td class={{CELL}}>{{firstName payment.member.name}}</td>
                      <td class="{{CELL}} text-right">{{formatTaka
                          payment.amount
                        }}</td>
                      <td class={{CELL}}><EntryStatus @entry={{payment}} /></td>
                    </tr>
                  {{/each}}
                </tbody>
              </table>
            </ScrollBox>
          </Card>
          <Card class="flex min-w-0 flex-col overflow-hidden">
            <h2 class={{TITLE}}>History</h2>
            <ScrollBox>
              <table class="w-full border-collapse text-sm tabular-nums">
                <thead>
                  <tr>
                    <th scope="col" class={{HEAD}}>When</th>
                    <th scope="col" class={{HEAD}}>Who</th>
                    <th scope="col" class={{HEAD}}>Change</th>
                    <th scope="col" class={{HEAD}}>Reason</th>
                  </tr>
                </thead>
                <tbody>
                  {{#each this.bill.history as |row|}}
                    <tr class="border-t border-divider" data-test-history-row>
                      <th scope="row" class="{{CELL}} font-medium">{{when
                          row
                        }}</th>
                      <td class={{CELL}}>{{firstName row.by}}</td>
                      <td class={{CELL}}>{{this.change row}}</td>
                      <td class="{{CELL}} text-ink-soft">{{historyReason
                          row
                        }}</td>
                    </tr>
                  {{/each}}
                </tbody>
              </table>
            </ScrollBox>
          </Card>
        </div>
        <p
          class="flex-[1_1_300px] rounded-field bg-tag-rent px-3.5 py-3 text-sm/normal text-tag-rent-ink"
        >A bill can be removed only while nothing is paid toward it. Nothing is
          really erased; it stays in the history.</p>
      </div>
      {{#if this.editing}}
        <FormDialog @title="Edit bill" @onClose={{fn this.edit false}}>
          <form class="flex flex-col gap-3" {{on "submit" this.saveEdit}}>
            <Field
              @label="Amount (৳)"
              @errors={{get this.fieldErrors "amount"}}
              as |id|
            >
              <TextInput
                id={{id}}
                inputmode="decimal"
                @value={{this.amount}}
                @onInput={{this.setAmount}}
                data-test-edit-bill-amount
              />
            </Field>
            <Field
              @label="Due date (optional)"
              @errors={{get this.fieldErrors "due_on"}}
              as |id|
            >
              <DateInput
                id={{id}}
                @value={{this.dueOn}}
                @onInput={{this.setDueOn}}
                data-test-edit-bill-due
              />
            </Field>
            <PaidTo
              @contacts={{this.payees}}
              @starting={{this.bill.paid_to}}
              @paidTo={{this.paidTo}}
              @onChange={{this.setPaidTo}}
              @errors={{this.fieldErrors}}
            />
            <Field
              @label="Note (optional)"
              @errors={{get this.fieldErrors "note"}}
              as |id|
            >
              <TextInput
                id={{id}}
                @value={{this.note}}
                @onInput={{this.setNote}}
                data-test-edit-bill-note
              />
            </Field>
            <Field
              @label="Why (optional)"
              @errors={{get this.fieldErrors "reason"}}
              as |id|
            >
              <TextInput
                id={{id}}
                placeholder="e.g. new rate"
                @value={{this.reason}}
                @onInput={{this.setReason}}
                data-test-edit-bill-reason
              />
            </Field>
            {{#if this.refusal.message}}
              <FormError
                data-test-edit-bill-error
              >{{this.refusal.message}}</FormError>
            {{/if}}
            <Button type="submit" data-test-save-bill-edit>Save changes</Button>
          </form>
        </FormDialog>
      {{/if}}
      {{#if this.removing}}
        <FormDialog @title="Remove bill" @onClose={{fn this.remove false}}>
          <form class="flex flex-col gap-3" {{on "submit" this.confirmRemove}}>
            <Field
              @label="Why (optional)"
              @errors={{get this.fieldErrors "reason"}}
              as |id|
            >
              <TextInput
                id={{id}}
                placeholder="e.g. entered twice"
                @value={{this.reason}}
                @onInput={{this.setReason}}
                data-test-remove-bill-reason
              />
            </Field>
            {{#if this.refusal.message}}
              <FormError
                data-test-remove-bill-error
              >{{this.refusal.message}}</FormError>
            {{/if}}
            <Button
              type="submit"
              @variant="danger"
              data-test-confirm-remove-bill
            >Remove</Button>
          </form>
        </FormDialog>
      {{/if}}
    {{/if}}
  </template>
}
