import type { TOC } from '@ember/component/template-only';
import { hash } from '@ember/helper';
import { LinkTo } from '@ember/routing';
import type { ToPayLine } from '../../services/bills';
import {
  classLabel,
  classTone,
  dueText,
  lineId,
  paidToText,
} from '../../utils/bills';
import { formatTaka } from '../../utils/money';
import { buttonClasses } from '../ui/button';
import Tag from '../ui/tag';

const CELL = 'px-3.5 py-3 text-left align-middle whitespace-nowrap';

interface ToPayRowSignature {
  Args: {
    line: ToPayLine;
    /** I can record it paid (B60). */
    marksPaid: boolean;
    /** I can give a member money for it, from the home fund I hold (B23, B96). */
    givesMoney: boolean;
  };
}

/**
 * A bill left to pay (colivo-design/web/WebBillsToPay.html): its name and
 * whom it is paid to, its class, note and due date, what is left (B13), and
 * what I can do about it. An Estimated one has no bill, so no page, yet.
 */
const ToPayRow: TOC<ToPayRowSignature> = <template>
  <tr class="border-t border-divider" data-test-to-pay-line={{@line.name}}>
    <td class={{CELL}}>
      {{#if @line.bill_id}}
        <LinkTo
          @route="authenticated.expenses.bill"
          @model={{@line.bill_id}}
          class="hover:underline"
          data-test-bill-link
        >{{@line.name}}</LinkTo>
      {{else}}
        {{@line.name}}
      {{/if}}
    </td>
    <td class={{CELL}}>
      <span class="flex flex-wrap gap-1">
        <Tag @tone={{classTone @line.bill_category.bill_class}}>{{classLabel
            @line.bill_category.bill_class
          }}</Tag>
        {{#if @line.estimated}}
          <Tag @tone="amber" data-test-estimated>Estimated</Tag>
        {{/if}}
      </span>
    </td>
    <td class={{CELL}}>
      <span class="flex flex-col gap-0.5">
        <span>{{dueText @line}}</span>
        {{#if @line.paid_to}}
          <span class="text-xs text-muted" data-test-to-pay-paid-to>To
            {{paidToText @line.paid_to}}</span>
        {{/if}}
      </span>
    </td>
    <td class="{{CELL}} text-right tabular-nums">{{formatTaka
        @line.amount
      }}</td>
    <td class={{CELL}}>
      <span class="flex items-center gap-3.5">
        {{#if @marksPaid}}
          <LinkTo
            @route="authenticated.expenses.index"
            @query={{hash add="bill" bill=(lineId @line)}}
            class={{buttonClasses "secondary"}}
            data-test-mark-paid={{@line.name}}
          >Mark paid</LinkTo>
        {{/if}}
        {{#if @givesMoney}}
          <LinkTo
            @route="authenticated.funds"
            @query={{hash bill=(lineId @line) move="give" month=null}}
            class="text-sm font-semibold text-primary hover:text-primary-hover"
            data-test-give-to-member={{@line.name}}
          >Give money to a member</LinkTo>
        {{/if}}
      </span>
    </td>
  </tr>
</template>;

export default ToPayRow;
