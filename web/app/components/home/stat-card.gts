import type { TOC } from '@ember/component/template-only';
import Card from '../ui/card';

interface StatCardSignature {
  Element: HTMLElement;
  /**
   * `@empty`: nothing recorded yet, so the value is grey (৳0, —); `@low`:
   * a fund running low, so the value is amber (colivo-design/web/WebGroceryFund.html).
   */
  Args: {
    label: string;
    value: string;
    note: string;
    empty?: boolean;
    low?: boolean;
  };
}

/** One number at the top of a home page (colivo-design/web/WebHomeEmpty.html). */
const StatCard: TOC<StatCardSignature> = <template>
  <Card class="flex flex-[1_1_170px] flex-col gap-1 p-4" ...attributes>
    <span class="text-xs text-muted">{{@label}}</span>
    <span
      class="font-display text-2xl font-semibold tabular-nums
        {{if @empty 'text-faint'}}
        {{if @low 'text-tag-grocery-fund-ink'}}"
      data-test-stat-value
      data-test-stat-empty={{if @empty "true"}}
    >{{@value}}</span>
    <span class="text-xs text-muted" data-test-stat-note>{{@note}}</span>
  </Card>
</template>;

export default StatCard;
