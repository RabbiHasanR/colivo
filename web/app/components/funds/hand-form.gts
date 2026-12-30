import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { fn, get } from '@ember/helper';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { Entry } from '../../services/entries';
import type { Fund } from '../../services/funds';
import type SessionService from '../../services/session';
import { todayIn } from '../../utils/dates';
import type { UploadedFile } from '../../utils/files';
import {
  handSources,
  holderChoice,
  inWords,
  NEW_FUND,
  newFundHolders,
  NO_FUND_NAME,
  type HandSource,
} from '../../utils/funds';
import { newId } from '../../utils/ids';
import { formatTaka } from '../../utils/money';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { checksRefusal, refusalFrom, type Refusal } from '../../utils/refusal';
import { eq } from '../../utils/template';
import FilePicker from '../files/file-picker';
import Button from '../ui/button';
import { choiceClasses } from '../ui/choice-classes';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Select, { type SelectOption } from '../ui/select';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';
import NewFundField from './new-fund-field';

const PHOTO_LABEL = '+ Photo of the handover (optional)';
const NO_ONE = 'Choose who gets the money.';
const SAME_FUND = { value: 'same', label: 'Same fund' };

interface HandFormSignature {
  Args: {
    /** The home's funds. */
    funds: Fund[];
    /** What it opens on: "home", "home-given" (B70); none is the first. */
    from?: string | null;
    /** The current time; tests fix it. */
    now?: Date;
    onSaved?: (saved: Entry) => void;
  };
}

/**
 * Move money → Hand over cash (Phase 5, B70): cash I hold goes to another
 * holder of its fund, and money given to me back to one. The owner and
 * managers also move cash they hold into another fund, or into a new one
 * (B127). It keeps its id until it is saved, so a retry hands it over once.
 */
export default class HandForm extends Component<HandFormSignature> {
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  readonly id = newId();
  @tracked typedSource: string | null = null;
  @tracked typedPlace = SAME_FUND.value;
  /** What + New fund is called (B127). */
  @tracked newFundName = '';
  @tracked holderId = '';
  @tracked amount = '';
  @tracked typedDate: string | null = null;
  @tracked photo: UploadedFile | null = null;
  @tracked refusal: Refusal | null = null;

  readonly photoLabel = PHOTO_LABEL;

  get myId(): string {
    return this.session.me?.membership.id ?? '';
  }

  get sources(): Array<HandSource<Fund>> {
    return handSources(this.args.funds, this.myId);
  }

  /** What is handed over: chosen, what it opened on, or the first. */
  get source(): HandSource<Fund> | undefined {
    const { sources, typedSource } = this;
    return (
      sources.find(({ value, link }) =>
        typedSource ? value === typedSource : link === this.args.from,
      ) ?? sources[0]
    );
  }

  /** Which fund? is asked only when there is more than one. */
  get asksSource(): boolean {
    return this.sources.length > 1;
  }

  get holds(): string {
    const { source } = this;
    if (!source) return '';
    const amount = formatTaka(source.amount);
    const fund = inWords(source.fund);
    return source.given
      ? `You have ${amount} of ${fund} money given to you.`
      : `You hold ${amount} of ${fund}.`;
  }

  get fund(): Fund | undefined {
    return this.source?.fund;
  }

  /**
   * Where does it go?: the same fund, another one, or a new one. The owner
   * and managers move cash they hold (B31); money given to me goes back to
   * its fund.
   */
  get places(): SelectOption[] {
    if (!this.session.isOwnerOrManager || this.source?.given) return [];
    const others = this.args.funds.filter(({ id }) => id !== this.fund?.id);
    return [
      SAME_FUND,
      ...others.map(({ id, name }) => ({ value: id, label: name })),
      NEW_FUND,
    ];
  }

  /** The place chosen; the same fund once that isn't offered. */
  get place(): string {
    const { places, typedPlace } = this;
    return places.some(({ value }) => value === typedPlace)
      ? typedPlace
      : SAME_FUND.value;
  }

  get moving(): boolean {
    return this.place !== SAME_FUND.value;
  }

  get makesFund(): boolean {
    return this.place === NEW_FUND.value;
  }

  /** Who can get it; moving into another fund, I can keep it. */
  get receivers(): Fund['holders'] {
    const { funds } = this.args;
    if (this.makesFund) return newFundHolders(funds);
    if (this.moving) {
      return funds.find(({ id }) => id === this.place)?.holders ?? [];
    }
    return (this.fund?.holders ?? []).filter(({ id }) => id !== this.myId);
  }

  get people(): SelectOption[] {
    return [
      { value: '', label: 'Choose who gets it' },
      ...this.receivers.map((each) => holderChoice(each, this.myId)),
    ];
  }

  get whoConfirms(): string {
    return this.holderId === this.myId
      ? 'Saved right away: you keep it.'
      : 'The money stays in your cash, locked, until they confirm they got it.';
  }

  get date(): string {
    return (
      this.typedDate ?? todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE)
    );
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  get newFundErrors(): string[] | undefined {
    return this.fieldErrors['new_fund.name'];
  }

  /** Other money goes to other people. */
  @action setSource(value: string): void {
    this.typedSource = value;
    this.holderId = '';
  }

  @action setPlace(place: string): void {
    this.typedPlace = place;
    this.holderId = '';
  }

  @action setNewFundName(name: string): void {
    this.newFundName = name;
  }

  @action setHolder(value: string): void {
    this.holderId = value;
  }

  @action setAmount(value: string): void {
    this.amount = value;
  }

  @action setDate(value: string): void {
    this.typedDate = value;
  }

  @action uploaded(file: UploadedFile): void {
    this.photo = file;
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const newFundName = this.newFundName.trim();
    this.refusal = checksRefusal({
      ...(this.makesFund && !newFundName
        ? { 'new_fund.name': [NO_FUND_NAME] }
        : {}),
      ...(this.holderId ? {} : { holder_id: [NO_ONE] }),
    });
    const { source, photo } = this;
    if (this.refusal || !source) return;
    const goesTo = this.makesFund
      ? { new_fund: { name: newFundName } }
      : { to_fund_id: this.place };
    try {
      const saved = await this.entries.handOver({
        id: this.id,
        fund_id: source.fund.id,
        ...(this.moving ? goesTo : {}),
        holder_id: this.holderId,
        from: source.given ? 'given' : 'held',
        occurred_on: this.date,
        amount: this.amount,
        ...(photo ? { receipt_id: photo.id } : {}),
      });
      this.args.onSaved?.(saved);
    } catch (error) {
      // Not sent: the form keeps what was typed, and the same id goes with
      // the next try (NFR-08).
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
    }
  }

  <template>
    <form {{on "submit" this.submit}} data-test-hand-form>
      <Stack>
        {{#if this.asksSource}}
          <fieldset class="flex min-w-0 flex-col">
            <legend class="pb-1.5 text-xs text-muted">Which fund?</legend>
            <div class="flex flex-wrap gap-1.5">
              {{#each this.sources as |choice|}}
                <label
                  class={{choiceClasses (eq choice.value this.source.value)}}
                  data-test-hand-from={{choice.value}}
                >
                  <input
                    type="radio"
                    class="sr-only"
                    name="hand-from"
                    value={{choice.value}}
                    checked={{eq choice.value this.source.value}}
                    {{on "change" (fn this.setSource choice.value)}}
                  />
                  {{choice.label}}
                </label>
              {{/each}}
            </div>
          </fieldset>
        {{/if}}
        {{#if this.places.length}}
          <fieldset class="flex min-w-0 flex-col">
            <legend class="pb-1.5 text-xs text-muted">Where does it go?</legend>
            <div class="flex flex-wrap gap-1.5">
              {{#each this.places key="value" as |place|}}
                <label
                  class={{choiceClasses (eq place.value this.place)}}
                  data-test-hand-where={{place.value}}
                >
                  <input
                    type="radio"
                    class="sr-only"
                    name="hand-where"
                    value={{place.value}}
                    checked={{eq place.value this.place}}
                    {{on "change" (fn this.setPlace place.value)}}
                  />
                  {{place.label}}
                </label>
              {{/each}}
            </div>
          </fieldset>
        {{/if}}
        {{#if this.makesFund}}
          <NewFundField
            @name={{this.newFundName}}
            @errors={{this.newFundErrors}}
            @onInput={{this.setNewFundName}}
          />
        {{/if}}
        <p class="text-[13px] text-muted" data-test-you-hold>{{this.holds}}</p>
        <Field
          @label="Who gets the money?"
          @errors={{get this.fieldErrors "holder_id"}}
          data-test-field="holder_id"
          as |id|
        >
          <Select
            id={{id}}
            @options={{this.people}}
            @value={{this.holderId}}
            @onChange={{this.setHolder}}
            data-test-hand-to
          />
        </Field>
        <div
          class="grid grid-cols-[repeat(auto-fit,minmax(150px,1fr))] items-start gap-3"
        >
          <Field
            @label="Amount (৳)"
            @errors={{get this.fieldErrors "amount"}}
            data-test-field="amount"
            as |id|
          >
            <TextInput
              id={{id}}
              inputmode="decimal"
              @value={{this.amount}}
              @onInput={{this.setAmount}}
              data-test-hand-amount
            />
          </Field>
          <Field
            @label="Date"
            @errors={{get this.fieldErrors "occurred_on"}}
            data-test-field="occurred_on"
            as |id|
          >
            <DateInput
              id={{id}}
              @value={{this.date}}
              @onInput={{this.setDate}}
              data-test-hand-date
            />
          </Field>
        </div>
        <FilePicker
          @purpose="receipt"
          @label={{if this.photo this.photo.name this.photoLabel}}
          @onUploaded={{this.uploaded}}
          data-test-hand-photo
        />
        {{#if this.refusal.message}}
          <FormError data-test-hand-error>{{this.refusal.message}}</FormError>
        {{/if}}
        <Button type="submit" data-test-save-hand>
          {{if this.source.given "Hand back" "Hand over"}}
        </Button>
        <p class="text-xs text-muted" data-test-hand-who-confirms>
          {{this.whoConfirms}}
        </p>
      </Stack>
    </form>
  </template>
}
