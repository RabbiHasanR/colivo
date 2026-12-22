import type { TOC } from '@ember/component/template-only';
import type { ToPayLine } from '../../services/bills';
import { classLabel, classTone, dueText, paidToText } from '../../utils/bills';
import { formatTaka } from '../../utils/money';
import Tag from '../ui/tag';

const CELL = 'px-3.5 py-2.5 text-left align-top';

interface ToPayRowSignature {
  Args: { line: ToPayLine };
  /** What can be done about it: Mark paid (B16). */
  Blocks: { default: [] };
}

/**
 * A bill left to pay (colivo-design/web/WebBillsToPay.html): its name and
 * whom it is paid to, its class, note and due date, and what is left (B13).
 */
const ToPayRow: TOC<ToPayRowSignature> = <template>
  <tr
    class="border-t border-divider"
    data-test-to-pay-line={{@line.bill_category.name}}
  >
    <td class={{CELL}}>
      <span class="flex flex-col gap-0.5">
        <span class="font-semibold">{{@line.bill_category.name}}</span>
        {{#if @line.paid_to}}
          <span class="text-xs text-muted" data-test-to-pay-paid-to>To
            {{paidToText @line.paid_to}}</span>
        {{/if}}
      </span>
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
    <td class="{{CELL}} text-muted">{{dueText @line}}</td>
    <td class="{{CELL}} text-right font-semibold tabular-nums">{{formatTaka
        @line.amount
      }}</td>
    <td class="{{CELL}} text-right">{{yield}}</td>
  </tr>
</template>;

export default ToPayRow;
