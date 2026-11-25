import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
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
import Button from '../ui/button';
import Card from '../ui/card';
import ScrollBox from '../ui/scroll-box';
import Tag from '../ui/tag';
import BillForm from './bill-form';
import RemoveBillDialog from './remove-bill-dialog';

const HEAD =
  'px-3.5 py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted';
const CELL = 'px-3.5 py-3 text-left whitespace-nowrap';

interface BillsPageSignature {
  Args: { bills: Bill[]; contacts: Contact[] };
}

/** Settings · Bills & categories (colivo-design/web/WebSetBills.html). */
export default class BillsPage extends Component<BillsPageSignature> {
  @service declare bills: BillsService;

  /** The list read again after a change; until then, the route's. */
  @tracked reloaded: Bill[] | null = null;
  /** The bill whose edit form is open, if any. */
  @tracked editing: Bill | null = null;
  /** The bill being removed (the dialog is open), if any. */
  @tracked removing: Bill | null = null;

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
    this.editing = bill;
  }

  @action stopEditing(): void {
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
    this.editing = null;
    this.removing = null;
    this.reloaded = await this.bills.list();
  }

  <template>
    <Card class="overflow-hidden" data-test-bills-page>
      <ScrollBox>
        <table class="w-full border-collapse text-sm">
          <thead>
            <tr>
              <th scope="col" class={{HEAD}}>Bill</th>
              <th scope="col" class={{HEAD}}>Group</th>
              <th scope="col" class={{HEAD}}>Split</th>
              <th scope="col" class="{{HEAD}} text-right">Estimate every month</th>
              <th scope="col" class={{HEAD}}>Paid to</th>
              <th scope="col" class={{HEAD}}><span
                  class="sr-only"
                >Actions</span></th>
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
                  class="{{CELL}} font-semibold"
                >{{bill.name}}</th>
                <td class={{CELL}}><Tag
                    @tone={{classTone bill.bill_class}}
                  >{{classLabel bill.bill_class}}</Tag></td>
                <td class={{CELL}}>{{splitLabel bill.split}}</td>
                <td class="{{CELL}} text-right tabular-nums">{{estimateText
                    bill.default_estimate
                  }}</td>
                <td class={{CELL}} data-test-bill-row-paid-to>{{paidToText
                    bill.paid_to
                  }}</td>
                <td class="{{CELL}} text-right">
                  <Button
                    @variant="secondary"
                    aria-label="Edit {{bill.name}}"
                    data-test-edit-bill={{bill.name}}
                    {{on "click" (fn this.edit bill)}}
                  >Edit</Button>
                </td>
              </tr>
            {{/each}}
          </tbody>
        </table>
      </ScrollBox>
    </Card>
    {{#each this.editingList key="id" as |bill|}}
      <Card class="flex flex-col gap-3 p-4" aria-labelledby="edit-bill-title">
        <div class="flex items-center justify-between gap-3">
          <h2
            id="edit-bill-title"
            class="font-sans text-[17px] font-semibold"
            data-test-bill-form-title
          >Edit {{bill.name}}</h2>
          <Button
            @variant="link"
            {{on "click" this.stopEditing}}
          >Cancel</Button>
        </div>
        <BillForm
          @bill={{bill}}
          @contacts={{@contacts}}
          @onSaved={{this.reload}}
          @onRemove={{this.onRemove}}
        />
      </Card>
    {{else}}
      <Card class="flex flex-col gap-3 p-4" aria-labelledby="add-bill-title">
        <h2
          id="add-bill-title"
          class="font-sans text-[17px] font-semibold"
          data-test-bill-form-title
        >Add a bill</h2>
        <BillForm @contacts={{@contacts}} @onSaved={{this.reload}} />
      </Card>
    {{/each}}
    {{#if this.removing}}
      <RemoveBillDialog
        @bill={{this.removing}}
        @onDone={{this.reload}}
        @onCancel={{this.closeDialog}}
      />
    {{/if}}
  </template>
}
