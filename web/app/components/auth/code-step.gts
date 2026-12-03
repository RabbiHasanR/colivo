import type { TOC } from '@ember/component/template-only';
import { on } from '@ember/modifier';
import Button from '../ui/button';
import Countdown from '../ui/countdown';
import Notice from '../ui/notice';
import CodeField from './code-field';
import CodeTimeLeft from './code-time-left';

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
    /** When the code stops working; null when it can't be used (locked). */
    expiresAt: number | null;
    /** After Resend code: where the new code went. */
    resentTo: string | null;
    /** Send a new code; any time, no wait (B55). */
    onResend: () => void;
    /** Back to the first step, to change the phone or email. */
    onChange: () => void;
  };
  /** The form's submit button: Log in, or Create home; off once expired. */
  Blocks: { default: [expired: boolean] };
}

/**
 * The step after Send code, shared by Log in and Create your home (B54,
 * B56): where the code went with Change, the 6-digit code and how long it
 * works (B97), the form's own button, and Resend code.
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
  <Countdown @until={{@expiresAt}} as |left expired|>
    <CodeField
      @value={{@code}}
      @onInput={{@onCodeInput}}
      @errors={{@errors}}
      @invalid={{@invalid}}
    />
    <CodeTimeLeft @left={{left}} @over={{expired}} />
    {{yield expired}}
  </Countdown>
  <Button @variant="secondary" data-test-resend {{on "click" @onResend}}>Resend
    code</Button>
  {{#if @resentTo}}
    <Notice @tone="success" role="status" data-test-code-resent>New code sent to
      {{@resentTo}}. The old one no longer works.</Notice>
  {{/if}}
</template>;

export default CodeStep;
