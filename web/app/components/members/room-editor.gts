import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type { Member } from '../../services/members';
import type RoomsService from '../../services/rooms';
import type { Rooms } from '../../services/rooms';
import { formatDate, latestDate, todayIn } from '../../utils/dates';
import { DEFAULT_TIME_ZONE } from '../../utils/months';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import { roomChoices, type RoomChoice } from '../../utils/rooms';
import Button from '../ui/button';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Select from '../ui/select';
import Stack from '../ui/stack';

interface RoomEditorSignature {
  Element: HTMLFormElement;
  Args: {
    member: Member;
    rooms: Rooms;
    /** The current time; tests fix it. */
    now?: Date;
    onMoved: (member: Member) => void;
  };
}

/**
 * The Edit tab's Room: put a member in a room, move them or take them out,
 * from a date (Phase 2). The page makes a new one for each member.
 */
export default class RoomEditor extends Component<RoomEditorSignature> {
  @service declare rooms: RoomsService;

  @tracked roomId = this.args.member.room?.id ?? '';
  @tracked typedOn: string | null = null;
  @tracked refusal: Refusal | null = null;

  get choices(): RoomChoice[] {
    return roomChoices(this.args.rooms.rooms, this.args.member.room?.id);
  }

  /** The earliest day a move may start, from the API (B88). */
  get earliest(): string {
    return this.args.member.move_from ?? '';
  }

  /** Today at first, or the first day allowed when that is still to come. */
  get on(): string {
    const today = todayIn(this.args.now ?? new Date(), DEFAULT_TIME_ZONE);
    return this.typedOn ?? latestDate(today, this.earliest);
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  @action setRoom(value: string): void {
    this.roomId = value;
  }

  @action setOn(value: string): void {
    this.typedOn = value;
  }

  @action
  async move(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    if (this.on < this.earliest) {
      const message = `Choose ${formatDate(this.earliest)} or later.`;
      this.refusal = { fieldErrors: { on: [message] }, message: null };
      return;
    }
    let moved: Member;
    try {
      moved = await this.rooms.moveMember(
        this.args.member.id,
        this.roomId || null,
        this.on,
      );
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onMoved(moved);
  }

  <template>
    <form data-test-room-editor {{on "submit" this.move}} ...attributes>
      <Stack>
        <div
          class="grid grid-cols-[repeat(auto-fit,minmax(150px,1fr))] gap-2.5"
        >
          <Field
            @label="Room"
            @errors={{get this.fieldErrors "room_id"}}
            data-test-field="room_id"
            as |id|
          >
            <Select
              id={{id}}
              @options={{this.choices}}
              @value={{this.roomId}}
              @onChange={{this.setRoom}}
              data-test-member-room
            />
          </Field>
          <Field
            @label="Moves on"
            @errors={{get this.fieldErrors "on"}}
            data-test-field="on"
            as |id|
          >
            <DateInput
              id={{id}}
              @value={{this.on}}
              @onInput={{this.setOn}}
              data-test-member-room-on
            />
          </Field>
        </div>
        {{#if this.refusal.message}}
          <FormError data-test-member-room-error>
            {{this.refusal.message}}
          </FormError>
        {{/if}}
        <Button
          type="submit"
          @variant="secondary"
          class="self-end"
          data-test-move-member
        >Move</Button>
      </Stack>
    </form>
  </template>
}
