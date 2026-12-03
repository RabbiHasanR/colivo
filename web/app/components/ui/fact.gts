import type { TOC } from '@ember/component/template-only';

interface FactSignature {
  Args: { label: string; value: string | null | undefined };
  /** Beside the value: a button about it ("Change rent"). */
  Blocks: { default: [] };
}

/**
 * One fact in a `<dl>`: its label, then its value or "Not added yet":
 * `<dl><Fact @label="Address" @value={{@home.address}} /></dl>`.
 */
const Fact: TOC<FactSignature> = <template>
  <div class="flex min-w-0 flex-col gap-0.5">
    <dt class="text-xs text-muted">{{@label}}</dt>
    <dd class="flex flex-wrap items-center gap-x-3 text-[15px]">
      <span
        class="min-w-0 break-words {{unless @value 'text-muted'}}"
        data-test-fact={{@label}}
      >{{if @value @value "Not added yet"}}</span>
      {{yield}}
    </dd>
  </div>
</template>;

export default Fact;
