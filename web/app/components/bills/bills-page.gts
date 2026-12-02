import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { concat, fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type BillsService from '../../services/bills';
import type { Bill } from '../../services/bills';
import type { Contact } from '../../services/contacts';
import {
  classLabel,
  classTone,
  estimateText,
  paidToText,
  splitLabel,
} from '../../utils/bills';
import { LinkTo } from '@ember/routing';
import Button from '../ui/button';
import Card from '../ui/card';
import FormCard from '../ui/form-card';
import ScrollBox from '../ui/scroll-box';
import Tag from '../ui/tag';
import BillForm from './bill-form';
import RemoveBillDialog from './remove-bill-dialog';
import SettingsSections from '../settings/settings-sections';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-1.5 text-left whitespace-nowrap';

interface BillsPageSignature {
  Args: {
    bills: Bill[];
    /** The home's current contacts, for the form's Paid to; none read-only. */
    contacts?: Contact[];
    /** For members: the table, with nothing to change (B79). */
    readOnly?: boolean;
  };
}

/** Settings · Bills & categories (colivo-design/web/WebSetBills.html). */
export default class BillsPage extends Component<BillsPageSignature> {
  @service declare bills: BillsService;

  /** The list read again after a change; until then, the route's. */
  @tracked reloaded: Bill[] | null = null;
  /** Whether the "Add a bill" form is open. */
  @tracked adding = false;
  /** The bill whose edit form is open, if any. */
  @tracked editing: Bill | null = null;
  /** The bill being removed (the dialog is open), if any. */
  @tracked removing: Bill | null = null;

  get contacts(): Contact[] {
    return this.args.contacts ?? [];
  }

  get shown(): Bill[] {
    return this.reloaded ?? this.args.bills;
  }

  /** The bill being edited, as a list of one: a new form for each bill. */
  get editingList(): Bill[] {
    return this.editing ? [this.editing] : [];
  }

  /** Remove bill, for a bill the home added; none for the starting two. */
  get onRemove(): (() => void) | undefined {
    return this.editing?.removable ? () => this.askToRemove() : undefined;
  }

  @action edit(bill: Bill): void {
    this.adding = false;
    this.editing = bill;
  }

  @action startAdding(): void {
    this.editing = null;
    this.adding = true;
  }

  /** Close the Add or Edit form without saving. */
  @action closeForm(): void {
    this.adding = false;
    this.editing = null;
  }

  @action askToRemove(): void {
    this.removing = this.editing;
  }

  @action closeDialog(): void {
    this.removing = null;
  }

  @action
  async reload(): Promise<void> {
    this.closeForm();
    this.removing = null;
    this.reloaded = await this.bills.list();
  }

  <template>
    <header class="flex flex-col gap-1">
      <p class="text-[13px] text-muted">Home settings · every bill is split
        equally unless it is rent</p>
      <h1 class="text-3xl font-semibold">Bills &amp; categories</h1>
    </header>
    <div class="flex flex-wrap items-start gap-4">
      <div class="flex min-w-0 flex-[999_1_560px] flex-col gap-4">
        <Card
          class="overflow-hidden"
          aria-labelledby="bills-title"
          data-test-bills-page
        >
          <div class="flex flex-col gap-1 px-4 pt-4 pb-1">
            <h2
              id="bills-title"
              class="font-sans text-[17px] font-semibold"
            >Bills</h2>
            <p class="text-[13px] leading-normal text-muted">An estimate is
              optional. Members see their share from the 1st of the month; the
              actual bill replaces it when entered. Each bill can name one
              contact it is paid to; two cooks means two Cook bills. Manage
              people in
              <LinkTo
                @route="authenticated.contacts"
                class="text-primary underline"
              >Contacts</LinkTo>.</p>
          </div>
          <ScrollBox>
            <table class="w-full border-collapse text-sm">
              <thead>
                <tr>
                  <th scope="col" class={{HEAD}}>Bill</th>
                  <th scope="col" class={{HEAD}}>Group</th>
                  <th scope="col" class={{HEAD}}>Split</th>
                  <th scope="col" class="{{HEAD}} text-right">Estimate every
                    month</th>
                  <th scope="col" class="{{HEAD}} text-right">Paid to</th>
                  {{#unless @readOnly}}
                    <th scope="col" class={{HEAD}}><span
                        class="sr-only"
                      >Actions</span></th>
                  {{/unless}}
                </tr>
              </thead>
              <tbody>
                {{#each this.shown as |bill|}}
                  <tr
                    class="border-t border-divider"
                    data-test-bill-row={{bill.name}}
                  >
                    <th
                      scope="row"
                      class="{{CELL}} font-normal"
                    >{{bill.name}}</th>
                    <td class={{CELL}}><Tag
                        @tone={{classTone bill.bill_class}}
                      >{{classLabel bill.bill_class}}</Tag></td>
                    <td class={{CELL}}>{{splitLabel bill.split}}</td>
                    <td
                      class="{{CELL}}
                        text-right tabular-nums
                        {{if
                          bill.default_estimate
                          'font-semibold text-primary'
                          'text-muted'
                        }}"
                    >{{estimateText bill.default_estimate}}</td>
                    <td
                      class="{{CELL}}
                        text-right
                        {{if
                          (isCurrent bill.paid_to)
                          'font-semibold text-primary'
                          'text-muted'
                        }}"
                      data-test-bill-row-paid-to
                    >{{paidToText bill.paid_to}}</td>
                    {{#unless @readOnly}}
                      <td class="{{CELL}} text-right">
                        <Button
                          @variant="link"
                          aria-label="Edit {{bill.name}}"
                          data-test-edit-bill={{bill.name}}
                          {{on "click" (fn this.edit bill)}}
                        >Edit</Button>
                      </td>
                    {{/unless}}
                  </tr>
                {{/each}}
              </tbody>
            </table>
          </ScrollBox>
        </Card>
        {{#unless @readOnly}}
          {{#each this.editingList key="id" as |bill|}}
            <FormCard
              @title={{concat "Edit " bill.name}}
              @onCancel={{this.closeForm}}
              data-test-bill-form-title
            >
              <BillForm
                @bill={{bill}}
                @contacts={{this.contacts}}
                @onSaved={{this.reload}}
                @onRemove={{this.onRemove}}
              />
            </FormCard>
          {{else}}
            {{#if this.adding}}
              <FormCard
                @title="Add a bill"
                @onCancel={{this.closeForm}}
                data-test-bill-form-title
              >
                <BillForm
                  @contacts={{this.contacts}}
                  @onSaved={{this.reload}}
                />
              </FormCard>
            {{else}}
              <Button
                @variant="outline"
                class="self-start"
                data-test-add-bill
                {{on "click" this.startAdding}}
              >+ Add a bill</Button>
            {{/if}}
          {{/each}}
        {{/unless}}
      </div>
      <SettingsSections class="min-w-0 flex-[1_1_280px]" />
    </div>
    {{#if this.removing}}
      <RemoveBillDialog
        @bill={{this.removing}}
        @onDone={{this.reload}}
        @onCancel={{this.closeDialog}}
      />
    {{/if}}
  </template>
}

/** A Paid to contact who still works with the home (shown teal). */
function isCurrent(paidTo: { left: boolean } | null | undefined): boolean {
  return Boolean(paidTo && !paidTo.left);
}
