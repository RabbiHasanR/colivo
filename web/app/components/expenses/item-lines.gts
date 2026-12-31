import Component from '@glimmer/component';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import Button from '../ui/button';
import TextInput from '../ui/text-input';

/** One priced item as typed (Phase 4, B38). */
export interface ItemLine {
  name: string;
  price: string;
}

interface ItemLinesSignature {
  Args: {
    lines: ItemLine[];
    /** Called with every line, after one is added, changed or removed. */
    onChange: (lines: ItemLine[]) => void;
  };
}

/**
 * Items bought, each with its price, for groceries (Phase 4, B38) and
 * household things (Phase 5, B55). The form that shows it holds them.
 */
export default class ItemLines extends Component<ItemLinesSignature> {
  @action add(): void {
    this.args.onChange([...this.args.lines, { name: '', price: '' }]);
  }

  @action remove(index: number): void {
    this.args.onChange(this.args.lines.toSpliced(index, 1));
  }

  @action set(index: number, field: keyof ItemLine, value: string): void {
    const line = { ...this.args.lines[index]!, [field]: value };
    this.args.onChange(this.args.lines.with(index, line));
  }

  <template>
    {{! By position: each keystroke makes a new line object, and by identity
      its row would be built again, losing the cursor (B45). }}
    {{#each @lines key="@index" as |line index|}}
      <div class="flex items-center gap-2" data-test-line={{index}}>
        <div class="min-w-0 flex-1">
          <TextInput
            aria-label="Item"
            placeholder="Item"
            @value={{line.name}}
            @onInput={{fn this.set index "name"}}
            data-test-line-name
          />
        </div>
        <div class="w-28 shrink-0">
          <TextInput
            inputmode="decimal"
            aria-label="Price (৳)"
            placeholder="Price"
            @value={{line.price}}
            @onInput={{fn this.set index "price"}}
            data-test-line-price
          />
        </div>
        <button
          type="button"
          class="px-2 text-lg text-muted hover:text-ink"
          aria-label="Remove item"
          {{on "click" (fn this.remove index)}}
          data-test-remove-line
        >×</button>
      </div>
    {{/each}}
    <Button
      @variant="link"
      class="self-start"
      {{on "click" this.add}}
      data-test-add-line
    >{{if @lines.length "+ Add item" "+ Add items with prices"}}</Button>
  </template>
}
