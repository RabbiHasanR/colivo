import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type SessionService from '../../services/session';
import { ApiError } from '../../utils/api-error';
import {
  codeErrorFrom,
  codeIsDead,
  type CodeError,
} from '../../utils/code-error';
import { endsAt } from '../../utils/countdown';
import Button from '../ui/button';
import Field from '../ui/field';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';
import CodeErrors from './code-errors';
import CodeStep from './code-step';
import NotAdded from './not-added';

interface LogInFormSignature {
  Args: {
    onLoggedIn: () => void;
    /** "Create my own home" after "Not added yet", with the phone or email. */
    onCreateHome?: (contact: string) => void;
  };
}

/**
 * "Log in" from colivo-design/web/WebAuth.html: the phone or email the home
 * added you with, then the 6-digit code sent to it (FR-84). No home code.
 */
export default class LogInForm extends Component<LogInFormSignature> {
  @service declare session: SessionService;

  @tracked contact = '';
  @tracked code = '';
  @tracked sentTo: string | null = null;
  /** When the code sent stops working (B97). */
  @tracked expiresAt: number | null = null;
  @tracked codeError: CodeError | null = null;
  /** The phone or email no home uses, after a 404 (FR-87). */
  @tracked notAdded: string | null = null;
  /** Shown after "Resend": where the new code went. */
  @tracked resentTo: string | null = null;

  /** The typed code was refused: wrong or expired (not a send refused). */
  get codeRefused(): boolean {
    const reason = this.codeError?.reason;
    return reason === 'wrong' || reason === 'expired';
  }

  @action setContact(value: string): void {
    this.contact = value;
  }

  @action setCode(value: string): void {
    this.code = value;
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    await this.refusable(() =>
      this.sentTo === null ? this.sendCode() : this.logIn(),
    );
  }

  @action
  async sendNewCode(): Promise<void> {
    await this.refusable(() => this.sendCode());
  }

  @action
  useDifferentContact(): void {
    this.notAdded = null;
    this.sentTo = null;
    this.contact = '';
    this.code = '';
    this.codeError = null;
  }

  /** Change: back to the first step with the phone or email kept. */
  @action
  changeContact(): void {
    this.sentTo = null;
    this.code = '';
    this.codeError = null;
    this.resentTo = null;
  }

  @action
  async resend(): Promise<void> {
    await this.refusable(async () => {
      await this.sendCode();
      this.resentTo = this.contact;
    });
  }

  @action
  createHome(contact: string): void {
    this.useDifferentContact();
    this.args.onCreateHome?.(contact);
  }

  async sendCode(): Promise<void> {
    const sent = await this.session.requestCode(this.contact);
    this.expiresAt = endsAt(sent.expires_in_seconds);
    this.sentTo = this.contact;
    this.code = '';
    this.resentTo = null;
  }

  async logIn(): Promise<void> {
    await this.session.logIn(this.contact, this.code);
    this.args.onLoggedIn();
  }

  /** Run a step; a refused code shows why instead of failing the page. */
  async refusable(step: () => Promise<void>): Promise<void> {
    this.codeError = null;
    try {
      await step();
    } catch (error) {
      if (codeIsDead(error)) this.expiresAt = null;
      if (error instanceof ApiError && error.kind === 'not-found') {
        this.notAdded = this.contact;
        return;
      }
      this.codeError = codeErrorFrom(error);
      if (!this.codeError) throw error;
    }
  }

  <template>
    {{#if this.notAdded}}
      <NotAdded
        @contact={{this.notAdded}}
        @onCreateHome={{this.createHome}}
        @onTryAnother={{this.useDifferentContact}}
      />
    {{else}}
      <form
        class="rounded-card border border-line bg-surface p-5"
        data-test-log-in-form
        {{on "submit" this.submit}}
      >
        <Stack>
          <Field @label="Phone or email" data-test-field="contact" as |id|>
            <TextInput
              id={{id}}
              autocomplete="username"
              readonly={{if this.sentTo true}}
              @value={{this.contact}}
              @onInput={{this.setContact}}
              data-test-log-in-contact
            />
          </Field>
          {{#if this.codeError}}
            <CodeErrors
              @error={{this.codeError}}
              @onSendNewCode={{this.sendNewCode}}
              @onUseDifferentContact={{this.useDifferentContact}}
            />
          {{/if}}
          {{#if this.sentTo}}
            <CodeStep
              @sentTo={{this.sentTo}}
              @code={{this.code}}
              @onCodeInput={{this.setCode}}
              @invalid={{this.codeRefused}}
              @expiresAt={{this.expiresAt}}
              @resentTo={{this.resentTo}}
              @onResend={{this.resend}}
              @onChange={{this.changeContact}}
              as |expired|
            >
              <Button
                type="submit"
                @size="lg"
                disabled={{expired}}
                data-test-log-in-submit
              >Log in</Button>
            </CodeStep>
          {{else}}
            <Button type="submit" @size="lg" data-test-log-in-send-code>Send
              code</Button>
          {{/if}}
        </Stack>
      </form>
    {{/if}}
  </template>
}
