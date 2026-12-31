import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Entry, WhoCanPay } from '../../services/entries';
import type SessionService from '../../services/session';
import {
  isOffered,
  paidFromOptions,
  payerOptions,
  pocketText,
  spendableOf,
} from '../../utils/entries';
import {
  nextPart,
  PARTS_MAX,
  sumText,
  withOwnParts,
  type PartTyped,
} from '../../utils/parts';
import { eq } from '../../utils/template';
import Button from '../ui/button';
import FormError from '../ui/form-error';
import Select, { type SelectOption } from '../ui/select';
import TextInput from '../ui/text-input';

interface PayerPartsSignature {
  Args: {
    /** The parts typed; none while the form has one payer. */
    parts: PartTyped[];
    /** What one payer's form becomes once another part is added. */
    starting: PartTyped[];
    /** The whole amount, as typed. */
    total: string;
    /** Who can pay, and what each can spend; an edit reads it when it must. */
    spendableBy?: WhoCanPay;
    /** The expense to edit or send again; none for a new one. */
    entry?: Entry;
    errors: Record<string, string[]>;
    onChange: (parts: PartTyped[]) => void;
  };
}

/**
 * Who paid an expense, when it was several people or from several places
 * (Phase 5, B157): a row of person, source and amount for each part, what is
 * still to add, and + Add another part. The form that shows it holds them.
 */
export default class PayerParts extends Component<PayerPartsSignature> {
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  @tracked private read?: WhoCanPay;

  get whoCanPay(): WhoCanPay | undefined {
    return this.args.spendableBy ?? this.read;
  }

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  get hasRoom(): boolean {
    return this.args.parts.length < PARTS_MAX;
  }

  /** Everyone at home, me first, and whoever paid some of it and left. */
  get payers(): SelectOption[] {
    const members = this.whoCanPay?.members ?? [];
    const paid = (this.args.entry?.split?.parts ?? []).map(
      ({ member }) => member,
    );
    const left = paid.filter(
      ({ id }) => !members.some((each) => each.id === id),
    );
    return payerOptions([...members, ...left], this.myId);
  }

  get sum(): string {
    return sumText(this.args.total, this.args.parts);
  }

  /** What the API said of the parts, or of one of them. */
  get errors(): string[] {
    return Object.entries(this.args.errors)
      .filter(([field]) => field === 'parts' || field.startsWith('parts.'))
      .flatMap(([, messages]) => messages);
  }

  /** What someone can spend: on a waiting expense, their own parts too. */
  private spendable(memberId: string) {
    const { entry } = this.args;
    const now = spendableOf(this.whoCanPay, memberId);
    if (entry?.status !== 'waiting') return now;
    const parts = entry.split?.parts ?? [entry];
    return withOwnParts(
      now,
      parts.filter(({ member }) => member.id === memberId),
    );
  }

  /**
   * Where a part can come from: anything of mine, and only the pocket of
   * someone else, unless I am the owner or a manager (B160).
   */
  sources = ({ memberId, source }: PartTyped): SelectOption[] => {
    const mine = memberId === this.myId;
    const offered: SelectOption[] =
      mine || this.session.isOwnerOrManager
        ? paidFromOptions(mine, this.spendable(memberId))
        : [{ value: 'pocket', label: pocketText(false) }];
    if (isOffered(offered, source)) return offered;
    // Spent or given back since: it stays chosen, to be changed.
    const gone = { value: source, label: 'No longer there', disabled: true };
    return [...offered, gone];
  };

  @action async add(): Promise<void> {
    if (!this.whoCanPay) this.read = await this.entries.spendableBy();
    const { parts, starting, total, onChange } = this.args;
    const now = parts.length > 0 ? parts : starting;
    onChange([...now, nextPart(now, this.payers, total)]);
  }

  @action remove(index: number): void {
    this.args.onChange(this.args.parts.toSpliced(index, 1));
  }

  @action changePart(index: number, change: Partial<PartTyped>): void {
    const part = { ...this.args.parts[index]!, ...change };
    this.args.onChange(this.args.parts.with(index, part));
  }

  /** Another person has other money: Paid from starts again at the pocket. */
  @action setMember(index: number, memberId: string): void {
    this.changePart(index, { memberId, source: 'pocket' });
  }

  @action setSource(index: number, source: string): void {
    this.changePart(index, { source });
  }

  @action setAmount(index: number, amount: string): void {
    this.changePart(index, { amount });
  }

  <template>
    {{#if @parts.length}}
      <fieldset class="flex min-w-0 flex-col gap-2">
        <legend class="pb-1.5 text-xs text-muted">Who paid what?</legend>
        {{! By position, as each keystroke makes a new part object. }}
        {{#each @parts key="@index" as |part index|}}
          <div
            class="flex flex-wrap items-center gap-2 rounded-xl border border-divider p-2.5"
            data-test-part={{index}}
          >
            <div class="min-w-0 flex-[1_1_130px]">
              <Select
                aria-label="Who paid"
                @options={{this.payers}}
                @value={{part.memberId}}
                @onChange={{fn this.setMember index}}
                data-test-part-member
              />
            </div>
            <div class="min-w-0 flex-[1_1_150px]">
              <Select
                aria-label="Paid from"
                @options={{this.sources part}}
                @value={{part.source}}
                @onChange={{fn this.setSource index}}
                data-test-part-source
              />
            </div>
            <div class="flex min-w-0 flex-[1_1_120px] items-center gap-1">
              <TextInput
                inputmode="decimal"
                aria-label="Amount (৳)"
                placeholder="৳"
                @value={{part.amount}}
                @onInput={{fn this.setAmount index}}
                data-test-part-amount
              />
              {{#unless (eq @parts.length 1)}}
                <button
                  type="button"
                  class="min-h-touch shrink-0 px-2 text-lg text-muted hover:text-ink"
                  aria-label="Remove this part"
                  {{on "click" (fn this.remove index)}}
                  data-test-remove-part
                >×</button>
              {{/unless}}
            </div>
          </div>
        {{/each}}
        <p
          role="status"
          class="text-[13px] text-ink-soft tabular-nums"
          data-test-parts-sum
        >{{this.sum}}</p>
        {{#each this.errors as |error|}}
          <FormError data-test-parts-error>{{error}}</FormError>
        {{/each}}
      </fieldset>
    {{/if}}
    {{#if this.hasRoom}}
      <Button
        @variant="link"
        class="self-start"
        {{on "click" this.add}}
        data-test-add-part
      >+ Add another part</Button>
    {{/if}}
  </template>
}
