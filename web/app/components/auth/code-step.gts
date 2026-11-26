import type { TOC } from '@ember/component/template-only';
import { on } from '@ember/modifier';
import Button from '../ui/button';
import Notice from '../ui/notice';
import CodeField from './code-field';

interface CodeStepSignature {
  Args: {
    /** Where the code went: "01712 345678". */
    sentTo: string;
    code: string;
    onCodeInput: (value: string) => void;
    /** The 422 messages about the code, if any. */
    errors?: string[];
    /** The code was refused: the box is marked invalid. */
    invalid?: boolean;
    /** After Resend code: where the new code went. */
    resentTo: string | null;
    /** Send a new code; any time, no wait (B55). */
    onResend: () => void;
    /** Back to the first step, to change the phone or email. */
    onChange: () => void;
  };
  /** The form's submit button: Log in, or Create home. */
  Blocks: { default: [] };
}

/**
 * The step after Send code, shared by Log in and Create your home (B54,
 * B56): where the code went with Change, the 6-digit code, the form's own
 * button, and Resend code.
 */
const CodeStep: TOC<CodeStepSignature> = <template>
  <p class="flex flex-wrap items-center gap-x-2 text-sm text-muted">
    <span data-test-code-sent-to>Sent to {{@sentTo}}</span>
    <span aria-hidden="true">·</span>
    <Button
      @variant="link"
      data-test-change-contact
      {{on "click" @onChange}}
    >Change</Button>
  </p>
  <CodeField
    @value={{@code}}
    @onInput={{@onCodeInput}}
    @errors={{@errors}}
    @invalid={{@invalid}}
  />
  {{yield}}
  <Button @variant="secondary" data-test-resend {{on "click" @onResend}}>Resend
    code</Button>
  {{#if @resentTo}}
    <Notice @tone="success" role="status" data-test-code-resent>New code sent to
      {{@resentTo}}. The old one no longer works.</Notice>
  {{/if}}
</template>;

export default CodeStep;
