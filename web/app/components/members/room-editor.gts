import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type { Member } from '../../services/members';
import type RoomsService from '../../services/rooms';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import {
  monthsFor,
  openMonths,
  roomChoices,
  type RoomChoice,
  type RoomsToChoose,
} from '../../utils/rooms';
import Button from '../ui/button';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import MonthSelect from '../ui/month-select';
import Select from '../ui/select';
import Stack from '../ui/stack';

interface RoomEditorSignature {
  Element: HTMLFormElement;
  Args: {
    member: Member;
    rooms: RoomsToChoose;
    onMoved: (member: Member) => void;
  };
}

/**
 * The Edit tab's Room: put a member in a room, move them or take them out,
 * from this month or the next (B123). The page makes a new one for each
 * member.
 */
export default class RoomEditor extends Component<RoomEditorSignature> {
  @service declare rooms: RoomsService;

  /** The room they have a plan for, or are in now. */
  @tracked roomId =
    this.args.member.coming_room?.id ?? this.args.member.room?.id ?? '';
  @tracked chosenMonth: string | null = null;
  @tracked refusal: Refusal | null = null;

  /** Their own rooms, now and planned: never full for them. */
  get ownRoomIds(): Array<string | undefined> {
    const { room, coming_room } = this.args.member;
    return [room?.id, coming_room?.id];
  }

  /** The months this member may move from. */
  get memberMonths(): string[] {
    return monthsFor(this.args.member, this.args.rooms.room_months);
  }

  get choices(): RoomChoice[] {
    const { rooms } = this.args.rooms;
    return roomChoices(rooms, this.memberMonths, this.ownRoomIds);
  }

  /** Those with a free bed in the chosen room (B125). */
  get months(): string[] {
    const room = this.args.rooms.rooms.find(({ id }) => id === this.roomId);
    if (!room || this.ownRoomIds.includes(room.id)) return this.memberMonths;
    return openMonths(room, this.memberMonths);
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

  @action setRoom(value: string): void {
    this.roomId = value;
  }

  @action setMonth(month: string): void {
    this.chosenMonth = month;
  }

  @action
  async move(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    let moved: Member;
    try {
      moved = await this.rooms.moveMember(
        this.args.member.id,
        this.roomId || null,
        this.startsOn,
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
          <MonthSelect
            @months={{this.months}}
            @value={{this.startsOn}}
            @onChange={{this.setMonth}}
            @errors={{get this.fieldErrors "starts_on"}}
            data-test-member-room-from
          />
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
