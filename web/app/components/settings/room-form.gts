import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type RoomsService from '../../services/rooms';
import type {
  Room,
  RoomChanges,
  RoomFields,
  Rooms,
} from '../../services/rooms';
import { formatTaka } from '../../utils/money';
import { changedFields } from '../../utils/changes';
import { checksRefusal, refusalFrom, type Refusal } from '../../utils/refusal';
import {
  amount,
  checkFields,
  required,
  wholeNumber,
} from '../../utils/form-checks';

import FilePicker, { type Uploaded } from '../files/file-picker';
import Button from '../ui/button';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';

interface RoomFormSignature {
  Args: {
    room?: Room;
    /** How the home shares rent; under Everyone equally rooms have no rent. */
    rentBasis?: Rooms['rent_basis'];
    /** Saved: the whole rooms table, as the API answers (B63). */
    onSaved: (rooms: Rooms) => void;
    /** Editing: shows "+ Add a room" beside Save room, as in the design. */
    onAdd?: () => void;
    /** Editing: shows Remove room, which the page confirms in a dialog. */
    onRemove?: () => void;
  };
}

/** A room's rent as the form shows it: "7775", no paisa when there are none. */
function rentToType(rent: string | undefined): string {
  return rent?.endsWith('.00') ? rent.slice(0, -3) : (rent ?? '');
}

/** "Add a room" or "Edit Room B" (colivo-design/web/WebSetRooms.html). */
export default class RoomForm extends Component<RoomFormSignature> {
  @service declare rooms: RoomsService;

  // The room's own values when editing it; empty when adding one. The page
  // makes a new form for each room, so these never carry over to another.
  @tracked name = this.args.room?.name ?? '';
  @tracked rent = rentToType(this.args.room?.rent);
  /** The room's photo link, as the API last answered (editing only). */
  @tracked photoUrl: string | null = this.args.room?.photo_url ?? null;

  @action
  async setPhoto(uploaded: Uploaded): Promise<void> {
    if (!this.args.room) return;
    const changed = await this.rooms.setPhoto(this.args.room.id, uploaded.id);
    this.photoUrl = changed.photo_url;
  }

  @action
  async removePhoto(): Promise<void> {
    if (!this.args.room) return;
    const changed = await this.rooms.setPhoto(this.args.room.id, null);
    this.photoUrl = changed.photo_url;
  }
  @tracked beds = this.args.room ? String(this.args.room.beds) : '';
  /** Why the API refused the room: per field (422), or one message. */
  @tracked refusal: Refusal | null = null;

  /** A room as the API takes it; under Everyone equally it has no rent. */
  roomFields(name: string, rent: string, beds: string): RoomFields {
    return { name, ...(this.byRoom ? { rent } : {}), beds: Number(beds) };
  }

  /** What is typed, as the API takes it. */
  get fields(): RoomFields {
    return this.roomFields(this.name, this.rent, this.beds);
  }

  /** What differs from the room being edited: only this is sent (B95). */
  changesTo(room: Room): RoomChanges {
    return changedFields(
      this.roomFields(room.name, rentToType(room.rent), String(room.beds)),
      this.fields,
    );
  }

  /** Adding, or editing with a changed field: Save is on (B60). */
  get changed(): boolean {
    const { room } = this.args;
    return !room || Object.keys(this.changesTo(room)).length > 0;
  }

  /** Rent by room: the form shows and sends the room's rent (B53). */
  get byRoom(): boolean {
    return this.args.rentBasis !== 'equal';
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  @action setName(value: string): void {
    this.name = value;
  }

  @action setRent(value: string): void {
    this.rent = value;
  }

  @action setBeds(value: string): void {
    this.beds = value;
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = checksRefusal(
      checkFields({
        name: required(this.name, 'Room name'),
        beds: wholeNumber(this.beds, 'Beds', 1),
        rent: this.byRoom ? amount(this.rent, 'Rent') : null,
      }),
    );
    if (this.refusal) return;
    const { room } = this.args;
    let saved: Rooms;
    try {
      saved = room
        ? await this.rooms.update(room.id, this.changesTo(room))
        : await this.rooms.add(this.fields);
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onSaved(saved);
  }

  <template>
    <form data-test-room-form {{on "submit" this.submit}}>
      <Stack>
        <div
          class="grid grid-cols-1 gap-2.5
            {{if this.byRoom 'sm:grid-cols-3' 'sm:grid-cols-2'}}"
        >
          <Field
            @label="Room name"
            @errors={{get this.fieldErrors "name"}}
            data-test-field="name"
            as |id|
          >
            <TextInput
              id={{id}}
              @value={{this.name}}
              @onInput={{this.setName}}
              data-test-room-name
            />
          </Field>
          {{#if this.byRoom}}
            <Field
              @label="Room rent (৳)"
              @errors={{get this.fieldErrors "rent"}}
              data-test-field="rent"
              as |id|
            >
              <TextInput
                id={{id}}
                inputmode="decimal"
                @value={{this.rent}}
                @onInput={{this.setRent}}
                data-test-room-rent
              />
            </Field>
          {{/if}}
          <Field
            @label="Beds"
            @errors={{get this.fieldErrors "beds"}}
            data-test-field="beds"
            as |id|
          >
            <TextInput
              id={{id}}
              inputmode="numeric"
              @value={{this.beds}}
              @onInput={{this.setBeds}}
              data-test-room-beds
            />
          </Field>
        </div>
        {{#if @room}}
          <div class="flex flex-wrap items-center gap-3">
            <FilePicker
              @purpose="room_photo"
              @look={{if this.photoUrl "tile" "dashed"}}
              @label={{if
                this.photoUrl
                "Change photo"
                "+ Room photo (optional) · helps new members see the room"
              }}
              @imageUrl={{this.photoUrl}}
              @onUploaded={{this.setPhoto}}
              data-test-room-photo
            />
            {{#if this.photoUrl}}
              <Button
                @variant="danger-link"
                data-test-remove-room-photo
                {{on "click" this.removePhoto}}
              >Remove photo</Button>
            {{/if}}
          </div>
          <p
            class="rounded-xl bg-page px-3.5 py-3 text-sm leading-normal"
            data-test-room-note
          >
            {{#if @room.each_pays}}Each person pays
              {{formatTaka @room.each_pays}}.
            {{/if}}{{#if this.byRoom}}A rent change here corrects this room's
              rent; dated rent changes come later.{{/if}}
          </p>
        {{/if}}
        {{#if this.refusal.message}}
          <FormError data-test-room-error>{{this.refusal.message}}</FormError>
        {{/if}}
        <div class="flex flex-wrap items-center gap-2">
          <Button
            type="submit"
            disabled={{unless this.changed true}}
            data-test-room-submit
          >{{if @room "Save room" "Add room"}}</Button>
          {{#if @onAdd}}
            <Button
              @variant="secondary"
              data-test-add-room
              {{on "click" @onAdd}}
            >+ Add a room</Button>
          {{/if}}
          {{#if @onRemove}}
            <Button
              @variant="danger-link"
              class="ms-auto"
              data-test-remove-room
              {{on "click" @onRemove}}
            >Remove room</Button>
          {{/if}}
        </div>
      </Stack>
    </form>
  </template>
}
