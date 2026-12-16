import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn, get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import { todayIn } from '../../utils/dates';
import type { UploadedFile } from '../../utils/files';
import { fundWords, heldBy, holderRoleText } from '../../utils/funds';
import { newId } from '../../utils/ids';
import { formatTaka, stepTaka } from '../../utils/money';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { firstName } from '../../utils/names';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import { eq } from '../../utils/template';
import FilePicker from '../files/file-picker';
import Button from '../ui/button';
import Card from '../ui/card';
import FormError from '../ui/form-error';
import PageHeader from '../ui/page-header';

/** Which fund's words, in the design's order: the home fund first. */
const FUNDS = [
  { kind: 'home', label: 'Home fund' },
  { kind: 'grocery', label: 'Grocery fund' },
];

/**
 * A choice tile of colivo-design/web/WebHandover.html: white with a border,
 * the chosen one teal. Put on a `<label>` around a visually hidden radio.
 */
function tileClasses(selected: boolean): string {
  const base =
    'flex min-h-[46px] cursor-pointer items-center rounded-field px-3 text-sm ' +
    'has-focus-visible:outline-2 has-focus-visible:outline-offset-2 ' +
    'has-focus-visible:outline-primary';
  return selected
    ? `${base} border-[1.5px] border-primary bg-primary-tint font-semibold text-primary`
    : `${base} border border-field bg-surface font-medium text-ink hover:bg-page`;
}

const LEGEND = 'pb-2 text-xs text-muted';

const PHOTO_LABEL = '+ Photo or screenshot of the handover (optional)';

interface Person {
  id: string;
  label: string;
}

interface HandoverPageSignature {
  Args: {
    /** The fund to start on: 'grocery' or 'home'; none is the first. */
    fund?: string | null;
    /** The current time; tests fix it. */
    now?: Date;
  };
}

/**
 * Hand over cash (colivo-design/web/WebHandover.html): a holder hands the
 * cash they hold of a fund to another of its holders, who confirms it
 * (B30). Each handover gets its own id, kept until it is saved.
 */
export default class HandoverPage extends Component<HandoverPageSignature> {
  @service declare entries: EntriesService;
  @service declare funds: FundsService;
  @service declare session: SessionService;

  @tracked id = newId();
  @tracked chosenKind: string | null = null;
  @tracked holderId: string | null = null;
  /** Where it goes: to the other fund, not the same one (B31). */
  @tracked moving = false;
  @tracked amount = '';
  @tracked photo: UploadedFile | null = null;
  @tracked refusal: Refusal | null = null;

  readonly photoLabel = PHOTO_LABEL;

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  /**
   * Under the title: who I am to the funds, "Maruf · fund keeper of both
   * funds", or "Rabbi Hasan · owner".
   */
  get whoText(): string {
    const { name = '', role = '' } = this.session.me?.membership ?? {};
    if (this.session.isOwnerOrManager) return `${name} · ${role}`;
    const held = this.fundChoices;
    const which =
      held.length > 1
        ? 'both funds'
        : `the ${fundWords(held[0]?.kind ?? null)}`;
    return `${name} · fund keeper of ${which}`;
  }

  /** Which fund: the funds I hold, home fund first. */
  get fundChoices(): Array<{ kind: string; label: string; fund: Fund }> {
    const choices = [];
    for (const { kind, label } of FUNDS) {
      const fund = this.funds.shown?.find((each) => each.kind === kind);
      if (fund && heldBy(fund, this.myId)) choices.push({ kind, label, fund });
    }
    return choices;
  }

  /** The fund chosen: the one asked for, else the first I hold. */
  get fund(): Fund | undefined {
    const kind = this.chosenKind ?? this.args.fund;
    const choices = this.fundChoices;
    return (choices.find((each) => each.kind === kind) ?? choices[0])?.fund;
  }

  /** What I can still hand over of the fund chosen. */
  get canSpend(): string {
    return heldBy(this.fund, this.myId)?.can_spend ?? '0';
  }

  /** "You hold ৳1,000 of this fund". */
  get heldText(): string {
    return `You hold ${formatTaka(this.canSpend)} of this fund`;
  }

  /**
   * More typed than I can hand over: comparing two amounts, which the API
   * checks again (B30).
   */
  get tooMuch(): boolean {
    return Number(this.amount) > Number(this.canSpend);
  }

  /** Why it can't be sent, while it can't. */
  get hint(): string | undefined {
    if (!this.tooMuch || !this.fund) return undefined;
    return `You hold only ${formatTaka(this.canSpend)} of the ${fundWords(this.fund.kind)}, so you can't hand over more.`;
  }

  /** The fund I don't hand from, for the owner or a manager to move to. */
  get otherFund(): Fund | undefined {
    if (!this.session.isOwnerOrManager) return undefined;
    return this.funds.shown?.find((each) => each.kind !== this.fund?.kind);
  }

  /** Where it goes: "To the home fund", for the owner or a manager (B31). */
  get movesTo(): string | undefined {
    const { otherFund } = this;
    return otherFund ? `To the ${fundWords(otherFund.kind)}` : undefined;
  }

  /** Where it goes: the same fund. */
  get staying(): boolean {
    return !this.moving;
  }

  /** The fund it goes to: the other one, while moving. */
  get receivingFund(): Fund | undefined {
    return this.moving ? this.otherFund : this.fund;
  }

  /**
   * Give it to: the fund's other holders, or, moving, the other fund's
   * holders with me.
   */
  get people(): Person[] {
    return (this.receivingFund?.holders ?? [])
      .filter((each) => this.moving || each.id !== this.myId)
      .map((each) => ({
        id: each.id,
        label: `${each.name} · ${holderRoleText(each.role).toLowerCase()}`,
      }));
  }

  /** Who gets it, once chosen. */
  get receiver(): { id: string; name: string } | undefined {
    return this.receivingFund?.holders.find(
      (each) => each.id === this.holderId,
    );
  }

  /**
   * "Send to Rabbi to confirm" once someone is chosen, or "Move ৳300 to the
   * home fund" to myself.
   */
  get saveLabel(): string {
    if (this.tooMuch) return "Can't send: more than you hold";
    const { receiver, receivingFund } = this;
    if (!receiver || !receivingFund) return 'Send';
    if (receiver.id === this.myId) {
      return `Move ${formatTaka(this.amount)} to the ${fundWords(receivingFund.kind)}`;
    }
    return `Send to ${firstName(receiver.name)} to confirm`;
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  @action chooseFund(kind: string): void {
    this.chosenKind = kind;
    this.holderId = null;
  }

  @action chooseWhere(moving: boolean): void {
    this.moving = moving;
    this.holderId = null;
  }

  @action chooseHolder(id: string): void {
    this.holderId = id;
  }

  @action typeAmount(event: Event): void {
    this.amount = (event.target as HTMLInputElement).value;
  }

  @action step(by: 1 | -1): void {
    this.amount = stepTaka(this.amount, by);
  }

  @action uploaded(file: UploadedFile): void {
    this.photo = file;
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const { fund, photo, receivingFund } = this;
    if (!fund || !receivingFund) return;
    try {
      await this.entries.handOver({
        id: this.id,
        fund_id: fund.id,
        ...(receivingFund === fund ? {} : { to_fund_id: receivingFund.id }),
        holder_id: this.holderId ?? '',
        from: 'held',
        occurred_on: todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE),
        amount: this.amount,
        ...(photo ? { receipt_id: photo.id } : {}),
      });
    } catch (error) {
      // Not sent: the form keeps what was typed, and the same id goes with
      // the next try (NFR-08).
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    // Sent: the next handover is another one.
    this.refusal = null;
    this.id = newId();
    this.holderId = null;
    this.amount = '';
    this.photo = null;
  }

  <template>
    <div class="flex flex-col gap-1">
      <PageHeader
        @title="Hand over cash"
        @back="Funds"
        @route="authenticated.expenses.funds"
      />
      <p class="text-[13px] text-muted" data-test-handover-who>
        {{this.whoText}}
      </p>
    </div>
    <div class="flex flex-wrap items-start gap-4 tabular-nums">
      <Card
        class="flex min-w-0 flex-[999_1_560px] flex-col p-3.5"
        aria-label="Handover"
      >
        <form class="flex flex-col gap-3.5" {{on "submit" this.submit}}>
          <fieldset class="min-w-0">
            <legend class={{LEGEND}}>Which fund</legend>
            <div class="grid grid-cols-2 gap-1.5">
              {{#each this.fundChoices as |choice|}}
                <label
                  class={{tileClasses (eq choice.fund.id this.fund.id)}}
                  data-test-handover-fund={{choice.kind}}
                >
                  <input
                    type="radio"
                    class="sr-only"
                    name="fund"
                    value={{choice.kind}}
                    checked={{eq choice.fund.id this.fund.id}}
                    {{on "change" (fn this.chooseFund choice.kind)}}
                  />
                  {{choice.label}}
                </label>
              {{/each}}
            </div>
          </fieldset>
          {{#if this.movesTo}}
            <fieldset class="min-w-0">
              <legend class={{LEGEND}}>Where it goes</legend>
              <div class="grid grid-cols-2 gap-1.5">
                <label
                  class={{tileClasses this.staying}}
                  data-test-handover-where="same"
                >
                  <input
                    type="radio"
                    class="sr-only"
                    name="where"
                    checked={{this.staying}}
                    {{on "change" (fn this.chooseWhere false)}}
                  />
                  Same fund
                </label>
                <label
                  class={{tileClasses this.moving}}
                  data-test-handover-where="other"
                >
                  <input
                    type="radio"
                    class="sr-only"
                    name="where"
                    checked={{this.moving}}
                    {{on "change" (fn this.chooseWhere true)}}
                  />
                  {{this.movesTo}}
                </label>
              </div>
            </fieldset>
          {{/if}}
          <fieldset class="min-w-0" data-test-field="holder_id">
            <legend class={{LEGEND}}>Give it to</legend>
            <div class="flex flex-col gap-1.5">
              {{#each this.people as |person|}}
                <label
                  class={{tileClasses (eq person.id this.holderId)}}
                  data-test-handover-to={{person.id}}
                >
                  <input
                    type="radio"
                    class="sr-only"
                    name="holder"
                    value={{person.id}}
                    checked={{eq person.id this.holderId}}
                    {{on "change" (fn this.chooseHolder person.id)}}
                  />
                  {{person.label}}
                </label>
              {{/each}}
            </div>
            {{#each (get this.fieldErrors "holder_id") as |error|}}
              <FormError class="pt-1.5">{{error}}</FormError>
            {{/each}}
          </fieldset>
          <div data-test-field="amount">
            <div class="flex flex-wrap items-center justify-between gap-3">
              <div class="flex flex-col gap-0.5">
                <label
                  for="handover-amount"
                  class="text-[13px] font-semibold"
                >Amount</label>
                <span class="text-xs text-muted" data-test-handover-held>
                  {{this.heldText}}
                </span>
              </div>
              <div class="flex items-center rounded-field bg-page">
                <button
                  type="button"
                  class="size-11 cursor-pointer text-xl text-ink"
                  aria-label="Less by ৳50"
                  data-test-handover-less
                  {{on "click" (fn this.step -1)}}
                >−</button>
                <span
                  class="flex min-w-[70px] items-center justify-center text-[17px] font-semibold"
                >৳<input
                    id="handover-amount"
                    class="field-sizing-content min-w-[3ch] bg-transparent outline-none focus-visible:outline-2 focus-visible:outline-primary"
                    inputmode="decimal"
                    autocomplete="off"
                    placeholder="0"
                    value={{this.amount}}
                    data-test-handover-amount
                    {{on "input" this.typeAmount}}
                  /></span>
                <button
                  type="button"
                  class="size-11 cursor-pointer text-xl text-primary"
                  aria-label="More by ৳50"
                  data-test-handover-more
                  {{on "click" (fn this.step 1)}}
                >+</button>
              </div>
            </div>
            {{#each (get this.fieldErrors "amount") as |error|}}
              <FormError class="pt-1.5">{{error}}</FormError>
            {{/each}}
          </div>
          {{#if this.hint}}
            <p
              class="rounded-field bg-owes-tint px-3 py-2.5 text-[13px] leading-snug text-owes-ink"
              data-test-handover-hint
            >{{this.hint}}</p>
          {{/if}}
          <FilePicker
            @purpose="receipt"
            @label={{if this.photo this.photo.name this.photoLabel}}
            @onUploaded={{this.uploaded}}
            data-test-handover-photo
          />
          {{#if this.refusal.message}}
            <FormError
              data-test-handover-error
            >{{this.refusal.message}}</FormError>
          {{/if}}
          <Button
            type="submit"
            disabled={{this.tooMuch}}
            data-test-save-handover
          >{{this.saveLabel}}</Button>
        </form>
      </Card>
      <aside
        class="flex-[1_1_300px] rounded-[14px] border border-dashed border-check bg-surface px-3.5 py-3 text-xs leading-normal text-muted"
      >The fund's total doesn't change, only who holds it. Until the receiver
        confirms, the amount stays with you and you can't spend it. If they
        answer "Not received", it is released back to you. Moving cash between
        the grocery fund and the home fund can only be started by the owner or a
        manager.</aside>
    </div>
  </template>
}
