import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MembersService from '../../services/members';
import type { Member } from '../../services/members';
import { checkFields, required } from '../../utils/form-checks';
import { checksRefusal, refusalFrom, type Refusal } from '../../utils/refusal';
import { monthsFor, peopleToAdd } from '../../utils/rooms';
import Button from '../ui/button';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import MonthSelect from '../ui/month-select';
import Select, { type SelectOption } from '../ui/select';
import Stack from '../ui/stack';

/** Who was chosen to live in a room, and from which month. */
export interface PickedPerson {
  member: Member;
  startsOn: string;
}

interface RoomPersonPickerSignature {
  Args: {
    /** The months someone may move in from: those with a free bed. */
    months: string[];
    /** Ids of people not to offer: in the room already, or picked. */
    without: string[];
    /** Takes the person; a refusal it throws is said in the form. */
    onPicked: (person: PickedPerson) => void | Promise<void>;
    /** Told who is chosen but not added yet, if anyone. */
    onChoosing?: (name: string | null) => void;
    /** Shows "New person": someone who isn't in the home yet (B120). */
    onNew?: () => void;
  };
}

/**
 * "+ Add a member" for a room: someone who lives in the home, and the
 * month they move in (B119, B121, B123). The members are read when it opens.
 */
export default class RoomPersonPicker extends Component<RoomPersonPickerSignature> {
  @service declare members: MembersService;

  /** The home's members while the form is open. */
  @tracked everyone: Member[] | null = null;
  @tracked memberId = '';
  @tracked chosenMonth: string | null = null;
  @tracked refusal: Refusal | null = null;

  get people(): Member[] {
    return peopleToAdd(
      this.everyone ?? [],
      this.args.without,
      this.args.months,
    );
  }

  get choices(): SelectOption[] {
    return [
      { value: '', label: 'Choose' },
      ...this.people.map(({ id, name, room }) => ({
        value: id,
        label: `${name} · ${room?.name ?? 'no room'}`,
      })),
    ];
  }

  get chosen(): Member | undefined {
    return this.people.find(({ id }) => id === this.memberId);
  }

  /** The months for who is chosen; all of them until someone is. */
  get months(): string[] {
    const { months } = this.args;
    return this.chosen ? monthsFor(this.chosen, months) : months;
  }

  get startsOn(): string {
    const { chosenMonth, months } = this;
    return chosenMonth && months.includes(chosenMonth)
      ? chosenMonth
      : (months[0] ?? '');
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  @action
  async open(): Promise<void> {
    this.everyone = await this.members.list();
  }

  @action close(): void {
    this.args.onChoosing?.(null);
    this.everyone = null;
    this.memberId = '';
    this.chosenMonth = null;
    this.refusal = null;
  }

  @action setMember(value: string): void {
    this.memberId = value;
    this.args.onChoosing?.(this.chosen?.name ?? null);
  }

  @action setMonth(month: string): void {
    this.chosenMonth = month;
  }

  @action startNew(): void {
    this.close();
    this.args.onNew?.();
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const { chosen, startsOn } = this;
    this.refusal = checksRefusal(
      checkFields({ membership_id: required(this.memberId, 'Member') }),
    );
    if (this.refusal || !chosen) return;
    try {
      await this.args.onPicked({ member: chosen, startsOn });
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.close();
  }

  <template>
    {{#if this.everyone}}
      <form
        class="rounded-xl bg-page p-3.5"
        data-test-person-form
        {{on "submit" this.submit}}
      >
        <Stack>
          <div
            class="grid grid-cols-[repeat(auto-fit,minmax(150px,1fr))] gap-2.5"
          >
            <Field
              @label="Member"
              @errors={{get this.fieldErrors "membership_id"}}
              data-test-field="membership_id"
              as |id|
            >
              <Select
                id={{id}}
                @options={{this.choices}}
                @value={{this.memberId}}
                @onChange={{this.setMember}}
                data-test-person
              />
            </Field>
            <MonthSelect
              @months={{this.months}}
              @value={{this.startsOn}}
              @onChange={{this.setMonth}}
              @errors={{get this.fieldErrors "starts_on"}}
              data-test-person-from
            />
          </div>
          {{#if this.refusal.message}}
            <FormError
              data-test-person-error
            >{{this.refusal.message}}</FormError>
          {{/if}}
          <div class="flex flex-wrap items-center gap-2">
            <Button
              type="submit"
              @variant="outline"
              data-test-person-submit
            >Add</Button>
            <Button
              @variant="secondary"
              data-test-person-cancel
              {{on "click" this.close}}
            >Cancel</Button>
            {{#if @onNew}}
              <Button
                @variant="link"
                class="ms-auto"
                data-test-new-person
                {{on "click" this.startNew}}
              >New person</Button>
            {{/if}}
          </div>
        </Stack>
      </form>
    {{else}}
      <Button
        @variant="dashed"
        class="self-start"
        data-test-add-person
        {{on "click" this.open}}
      >+ Add a member</Button>
    {{/if}}
  </template>
}
