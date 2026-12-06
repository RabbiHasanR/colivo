import type { TOC } from '@ember/component/template-only';

interface CodeTimeLeftSignature {
  /** As `ui/countdown.gts` yields them. */
  Args: { left: string | null; over: boolean };
}

/** Under the code box: how long the code still works, or that it's over (B97, B98). */
const CodeTimeLeft: TOC<CodeTimeLeftSignature> = <template>
  {{#if @over}}
    <p class="text-[13px] text-owes" role="status" data-test-code-timer>This
      code expired. Send a new one.</p>
  {{else if @left}}
    <p class="text-[13px] text-muted tabular-nums" data-test-code-timer>Code
      expires in
      {{@left}}</p>
  {{/if}}
</template>;

export default CodeTimeLeft;
