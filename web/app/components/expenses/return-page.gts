import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn, get } from '@ember/helper';
import { on } from '@ember/modifier';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Entry, ReturnReason } from '../../services/entries';
import type SessionService from '../../services/session';
import { dayMonth, todayIn } from '../../utils/dates';
import {
  RETURN_REASONS,
  itemsText,
  moneyBack,
  paidParts,
} from '../../utils/entries';
import type { UploadedFile } from '../../utils/files';
import { newId } from '../../utils/ids';
import { amountToType, formatTaka, stepTaka } from '../../utils/money';
import { fundWords } from '../../utils/funds';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { firstName } from '../../utils/names';
import { purposeText } from '../../utils/payments';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import { eq } from '../../utils/template';
import FilePicker from '../files/file-picker';
import Button from '../ui/button';
import Card from '../ui/card';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';

const TAKEN_RECEIPT_LABEL = '+ Receipt for what you took (required)';
const SLIP_LABEL = "+ Shop's return slip, or a photo with a note (required)";

function chipClasses(selected: boolean): string {
  const base =
    'flex min-h-10 cursor-pointer items-center rounded-full px-3 text-[13px] focus-within:outline-2 focus-within:outline-primary';
  return selected
    ? `${base} border-[1.5px] border-primary bg-primary-tint font-semibold text-primary`
    : `${base} border border-check bg-surface font-medium text-ink`;
}

interface ReturnPageSignature {
  Args: {
    /** The saved return, for the page to go on from. */
    onSaved: (saved: Entry) => void;
    /** The current time; tests fix it. */
    now?: Date;
  };
}

/**
 * Return or exchange (colivo-design/web/WebReturn.html) on the entry open
 * in `entries.opened` (Phase 5, B34): what went back to the shop, what was
 * taken instead, a reason and the shop's slip.
 */
export default class ReturnPage extends Component<ReturnPageSignature> {
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  /** Sent with every try of this return, so a retry saves it once (NFR-08). */
  id = newId();
  @tracked typedDate: string | null = null;
  @tracked typedReturned: string | null = null;
  @tracked took = false;
  @tracked what = '';
  @tracked taken = '';
  @tracked takenReceipt: UploadedFile | null = null;
  @tracked reason: ReturnReason | null = null;
  @tracked slip: UploadedFile | null = null;
  @tracked refusal: Refusal | null = null;

  get entry(): Entry | null {
    return this.entries.opened;
  }

  get entryId(): string {
    return this.entry?.id ?? '';
  }

  get date(): string {
    return (
      this.typedDate ?? todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE)
    );
  }

  /** Value returned: all that is left of the entry, until typed. */
  get returned(): string {
    return this.typedReturned ?? amountToType(this.entry?.left_to_return);
  }

  /** "Up to ৳800 left on this entry". */
  get leftText(): string {
    return `Up to ${formatTaka(this.entry?.left_to_return ?? '0')} left on this entry`;
  }

  /** Money back, for showing: returned − taken (B34). */
  get back(): string {
    return moneyBack(this.returned, this.took ? this.taken : '0');
  }

  /**
   * More returned than is left: comparing two amounts, which the API checks
   * again (B35).
   */
  get tooMuch(): boolean {
    return Number(this.returned) > Number(this.entry?.left_to_return ?? 0);
  }

  /** What was taken costs more than what went back (B35). */
  get takesMore(): boolean {
    return this.back.startsWith('-');
  }

  get blocked(): boolean {
    return this.tooMuch || this.takesMore;
  }

  /** Why it can't be sent, or where the money back goes. */
  get hint(): string | undefined {
    if (this.tooMuch) {
      return `Only ${formatTaka(this.entry?.left_to_return ?? '0')} is left on this entry, so you can't return more than that.`;
    }
    if (this.takesMore) {
      return 'What you took costs more than you returned. Add the extra as a new entry.';
    }
    return this.whereBackGoes;
  }

  /**
   * Where the money back goes: the payer's pocket part first, then money
   * given goes back to its fund (B37). Comparing two amounts; the API works
   * out the parts.
   */
  get whereBackGoes(): string | undefined {
    const entry = this.entry;
    if (!entry) return undefined;
    if (Number(this.back) <= Number(entry.pocket_left ?? 0)) {
      return 'The money back comes out of your pocket part first, so you keep the cash and nothing has to be handed over.';
    }
    if (entry.shared_from !== 'given') return undefined;
    return `Your pocket part is used up, so the rest of the money back belongs to the ${fundWords(entry.fund)}. It shows as money with you until you hand it back to a holder of that fund.`;
  }

  /** The original's title: groceries' items, or its bill and its note. */
  get originalTitle(): string {
    const entry = this.entry;
    if (!entry) return '';
    return entry.kind === 'bill' && !entry.note
      ? purposeText(entry)
      : itemsText(entry);
  }

  /** A bill's category beside its title. */
  get originalTag(): string | undefined {
    return this.entry?.kind === 'bill' ? purposeText(this.entry) : undefined;
  }

  /** "12 Dec · bought by Maruf · confirmed by Rabbi". */
  get originalFacts(): string {
    const entry = this.entry;
    if (!entry) return '';
    const who = firstName(entry.member.name);
    const what = entry.kind === 'bill' ? 'paid by' : 'bought by';
    const confirmed = entry.decided_by
      ? ` · confirmed by ${firstName(entry.decided_by)}`
      : '';
    return `${dayMonth(entry.occurred_on)} · ${what} ${who}${confirmed}`;
  }

  /** "৳300 from home fund money given + ৳500 from my pocket". */
  get originalParts(): string {
    if (!this.entry) return '';
    return paidParts(this.entry, this.myId)
      .map(
        (part) =>
          `${formatTaka(part.amount)} from ${part.source.toLowerCase()}`,
      )
      .join(' + ');
  }

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  /** The owner or a manager saves it confirmed; a member sends it. */
  get saveLabel(): string {
    if (this.blocked) return "Can't send: check the amounts";
    return this.session.isOwnerOrManager
      ? 'Save return'
      : 'Send for confirmation';
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  @action setDate(value: string): void {
    this.typedDate = value;
  }

  @action typeReturned(event: Event): void {
    this.typedReturned = (event.target as HTMLInputElement).value;
  }

  @action stepReturned(by: 1 | -1): void {
    this.typedReturned = stepTaka(this.returned, by);
  }

  @action toggleTook(): void {
    this.took = !this.took;
  }

  @action typeWhat(event: Event): void {
    this.what = (event.target as HTMLInputElement).value;
  }

  @action typeTaken(event: Event): void {
    this.taken = (event.target as HTMLInputElement).value;
  }

  @action stepTaken(by: 1 | -1): void {
    this.taken = stepTaka(this.taken, by);
  }

  @action tookReceipt(file: UploadedFile): void {
    this.takenReceipt = file;
  }

  @action chooseReason(reason: ReturnReason): void {
    this.reason = reason;
  }

  @action slipped(file: UploadedFile): void {
    this.slip = file;
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const { entry, reason, slip, takenReceipt } = this;
    if (!entry || !reason) return;
    let saved: Entry;
    try {
      saved = await this.entries.recordReturn(entry.id, {
        id: this.id,
        occurred_on: this.date,
        returned: this.returned,
        taken: this.took ? this.taken : '0',
        ...(this.took
          ? {
              note: this.what,
              ...(takenReceipt ? { taken_receipt_id: takenReceipt.id } : {}),
            }
          : {}),
        reason,
        receipt_id: slip?.id ?? '',
      });
    } catch (error) {
      // Not sent: the form keeps what was typed, and the same id goes with
      // the next try (NFR-08).
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onSaved(saved);
  }

  <template>
    <header class="flex flex-col gap-2">
      <p class="text-[13px]">
        <LinkTo
          @route="authenticated.expenses.entry"
          @model={{this.entryId}}
          class="-my-3 inline-flex min-h-touch items-center text-primary hover:text-primary-hover"
          data-test-back-to-entry
        >‹ Entry</LinkTo>
      </p>
      <h1 class="text-3xl font-semibold">Return or exchange</h1>
    </header>
    <div class="flex flex-wrap items-start gap-4 tabular-nums">
      <form
        class="flex min-w-0 flex-[999_1_560px] flex-col gap-4"
        {{on "submit" this.submit}}
      >
        <Card class="flex flex-col gap-3.5 p-3.5" aria-label="What went back">
          <Field
            @label="Date"
            @errors={{get this.fieldErrors "occurred_on"}}
            as |id|
          >
            <DateInput
              id={{id}}
              @value={{this.date}}
              @onInput={{this.setDate}}
              data-test-return-date
            />
          </Field>
          <div data-test-field="returned">
            <div class="flex flex-wrap items-center justify-between gap-3">
              <div class="flex flex-col gap-0.5">
                <label for="return-returned" class="text-[13px] font-semibold">
                  Value returned to the shop
                </label>
                <span class="text-xs text-muted" data-test-return-left>
                  {{this.leftText}}
                </span>
              </div>
              <div class="flex items-center rounded-field bg-page">
                <button
                  type="button"
                  class="size-11 cursor-pointer text-xl text-ink"
                  aria-label="Less by ৳50"
                  {{on "click" (fn this.stepReturned -1)}}
                >−</button>
                <span
                  class="flex min-w-[70px] items-center justify-center text-[17px] font-semibold"
                >৳<input
                    id="return-returned"
                    class="field-sizing-content min-w-[3ch] bg-transparent outline-none focus-visible:outline-2 focus-visible:outline-primary"
                    inputmode="decimal"
                    autocomplete="off"
                    placeholder="0"
                    value={{this.returned}}
                    data-test-return-returned
                    {{on "input" this.typeReturned}}
                  /></span>
                <button
                  type="button"
                  class="size-11 cursor-pointer text-xl text-primary"
                  aria-label="More by ৳50"
                  {{on "click" (fn this.stepReturned 1)}}
                >+</button>
              </div>
            </div>
            {{#each (get this.fieldErrors "returned") as |error|}}
              <FormError class="pt-1.5">{{error}}</FormError>
            {{/each}}
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={{if this.took "true" "false"}}
            class="flex min-h-11 cursor-pointer items-center justify-between gap-3 text-left text-sm font-medium"
            data-test-return-took
            {{on "click" this.toggleTook}}
          >I took something else instead<span
              class="flex h-[26px] w-11 rounded-full p-[3px]
                {{if
                  this.took
                  'justify-end bg-primary'
                  'justify-start bg-check'
                }}"
            ><span
                class="size-5 rounded-full bg-surface"
              ></span></span></button>
          {{#if this.took}}
            <div class="flex flex-col gap-3 rounded-field bg-page p-3">
              <Field
                @label="What you took"
                @errors={{get this.fieldErrors "note"}}
                as |id|
              >
                <input
                  id={{id}}
                  class="min-h-11 rounded-field border border-line bg-surface px-3 text-sm"
                  value={{this.what}}
                  data-test-return-what
                  {{on "input" this.typeWhat}}
                />
              </Field>
              <div data-test-field="taken">
                <div class="flex flex-wrap items-center justify-between gap-3">
                  <label for="return-taken" class="text-xs text-muted">Its price</label>
                  <div class="flex items-center rounded-field bg-surface">
                    <button
                      type="button"
                      class="size-11 cursor-pointer text-xl text-ink"
                      aria-label="Less by ৳50"
                      {{on "click" (fn this.stepTaken -1)}}
                    >−</button>
                    <span
                      class="flex min-w-[70px] items-center justify-center text-[17px] font-semibold"
                    >৳<input
                        id="return-taken"
                        class="field-sizing-content min-w-[3ch] bg-transparent outline-none focus-visible:outline-2 focus-visible:outline-primary"
                        inputmode="decimal"
                        autocomplete="off"
                        placeholder="0"
                        value={{this.taken}}
                        data-test-return-taken
                        {{on "input" this.typeTaken}}
                      /></span>
                    <button
                      type="button"
                      class="size-11 cursor-pointer text-xl text-primary"
                      aria-label="More by ৳50"
                      {{on "click" (fn this.stepTaken 1)}}
                    >+</button>
                  </div>
                </div>
                {{#each (get this.fieldErrors "taken") as |error|}}
                  <FormError class="pt-1.5">{{error}}</FormError>
                {{/each}}
              </div>
              <FilePicker
                @purpose="receipt"
                @look="required"
                @label={{if
                  this.takenReceipt
                  this.takenReceipt.name
                  TAKEN_RECEIPT_LABEL
                }}
                @onUploaded={{this.tookReceipt}}
                data-test-return-taken-receipt
              />
            </div>
          {{/if}}
          {{#if this.blocked}}
            <p
              class="rounded-field bg-owes-tint px-3 py-2.5 text-[13px] leading-snug text-owes-ink"
              data-test-return-hint
            >{{this.hint}}</p>
          {{else}}
            <div
              class="flex flex-col gap-2 rounded-field bg-page px-3 py-2.5 text-[13px]"
            >
              <div class="flex items-center justify-between">
                <span class="text-ink-soft">Money back from the shop</span>
                <span class="font-semibold" data-test-return-money-back>
                  {{formatTaka this.back}}
                </span>
              </div>
              {{#if this.hint}}
                <p
                  class="leading-snug text-ink-soft"
                  data-test-return-hint
                >{{this.hint}}</p>
              {{/if}}
            </div>
          {{/if}}
        </Card>
        <Card class="flex flex-col gap-3.5 p-3.5" aria-label="Reason and proof">
          <fieldset class="min-w-0" data-test-field="reason">
            <legend class="pb-2 text-xs text-muted">Reason</legend>
            <div class="flex flex-wrap gap-1.5">
              {{#each RETURN_REASONS as |choice|}}
                <label
                  class={{chipClasses (eq choice.value this.reason)}}
                  data-test-return-reason={{choice.value}}
                >
                  <input
                    type="radio"
                    class="sr-only"
                    name="reason"
                    value={{choice.value}}
                    checked={{eq choice.value this.reason}}
                    {{on "change" (fn this.chooseReason choice.value)}}
                  />
                  {{choice.label}}
                </label>
              {{/each}}
            </div>
          </fieldset>
          <FilePicker
            @purpose="receipt"
            @look="required"
            @label={{if this.slip this.slip.name SLIP_LABEL}}
            @onUploaded={{this.slipped}}
            data-test-return-slip
          />
          {{#if this.refusal.message}}
            <FormError
              data-test-return-error
            >{{this.refusal.message}}</FormError>
          {{/if}}
          <Button
            type="submit"
            disabled={{this.blocked}}
            data-test-save-return
          >{{this.saveLabel}}</Button>
          {{#unless this.session.isOwnerOrManager}}
            <p class="text-xs text-muted" data-test-return-footnote>A manager or
              the owner confirms it. Nothing changes until then, and the
              original entry stays in its history.</p>
          {{/unless}}
        </Card>
      </form>
      <div class="flex min-w-0 flex-[1_1_300px] flex-col gap-4">
        <Card
          class="flex flex-col gap-1.5 p-3.5"
          aria-label="Original entry"
          data-test-return-original
        >
          <div class="flex items-start justify-between gap-3">
            <span class="text-sm font-semibold">{{this.originalTitle}}
              {{#if this.originalTag}}
                <span
                  class="ml-1 rounded-full bg-page px-2 py-0.5 text-[11px] font-medium text-ink-soft"
                >{{this.originalTag}}</span>
              {{/if}}
            </span>
            <span class="text-sm font-semibold">{{formatTaka
                (if this.entry this.entry.amount "0")
              }}</span>
          </div>
          <span class="text-xs text-muted">{{this.originalFacts}}</span>
          <span class="text-xs text-ink-soft">{{this.originalParts}}</span>
        </Card>
        <section
          class="rounded-[14px] border border-dashed border-check bg-surface px-3.5 py-3 text-xs leading-normal text-muted"
          data-test-return-credit
        ><strong class="text-ink">Shop kept the money as credit?</strong>
          Don't record anything yet. When you've used all of the credit, come
          back and add what you took; money back will be ৳0.</section>
      </div>
    </div>
  </template>
}
