import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn, get } from '@ember/helper';
import { on } from '@ember/modifier';
import { guidFor } from '@ember/object/internals';
import { service } from '@ember/service';
import type RoomsService from '../../services/rooms';
import type {
  Room,
  RoomChanges,
  RoomFields,
  Rooms,
} from '../../services/rooms';
import { amountToType, formatTaka } from '../../utils/money';
import { changedFields } from '../../utils/changes';
import { checksRefusal, refusalFrom, type Refusal } from '../../utils/refusal';
import {
  amount,
  checkFields,
  required,
  wholeNumber,
} from '../../utils/form-checks';

import type { Picked } from '../files/files-picker';
import PhotoTiles from '../files/photo-tiles';
import type { Photo } from '../../utils/files';
import { formatShortMonth } from '../../utils/dates';
import Avatar from '../ui/avatar';
import Button from '../ui/button';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';
import RoomPersonPicker, { type PickedPerson } from './room-person-picker';

interface RoomFormSignature {
  Args: {
    room?: Room;
    /** How the home shares rent; under Everyone equally rooms have no rent. */
    rentBasis?: Rooms['rent_basis'];
    /** Adding: the most photos a room can have. */
    photosMax?: number;
    /** Adding: the months someone may move in from. */
    months?: string[];
    /** Saved: the whole rooms table, as the API answers (B63). */
    onSaved: (rooms: Rooms) => void;
    /** Editing: shows "+ Add a room" beside Save room, as in the design. */
    onAdd?: () => void;
    /** Editing: shows Remove room, which the page confirms in a dialog. */
    onRemove?: () => void;
  };
  /** Editing, above the buttons: what is saved on its own (its photos). */
  Blocks: { default: [] };
}

/** "Add a room" or "Edit Room B" (colivo-design/web/WebSetRooms.html). */
export default class RoomForm extends Component<RoomFormSignature> {
  @service declare rooms: RoomsService;

  /** Ties Save to the form: the block between them may have forms too. */
  readonly formId = `${guidFor(this)}-form`;

  // The room's own values when editing it; empty when adding one. The page
  // makes a new form for each room, so these never carry over to another.
  @tracked name = this.args.room?.name ?? '';
  @tracked rent = amountToType(this.args.room?.rent);
  @tracked beds = this.args.room ? String(this.args.room.beds) : '';
  /** Photos picked for a new room, saved with it (B116). */
  @tracked photos: Photo[] = [];
  /** People picked to live in it, each from their month (B121). */
  @tracked people: PickedPerson[] = [];
  /** Someone chosen for it whose Add wasn't pressed yet, by name. */
  @tracked choosing: string | null = null;
  /** Why the API refused the room: per field (422), or one message. */
  @tracked refusal: Refusal | null = null;

  /** A room as the API takes it; under Everyone equally it has no rent. */
  roomFields(name: string, rent: string, beds: string): RoomFields {
    return {
      name,
      ...(this.byRoom ? { rent: amountToType(rent) } : {}),
      beds: Number(beds),
    };
  }

  /** What is typed, as the API takes it. */
  get fields(): RoomFields {
    return this.roomFields(this.name, this.rent, this.beds);
  }

  /** What differs from the room being edited: only this is sent (B95). */
  changesTo(room: Room): RoomChanges {
    return changedFields(
      this.roomFields(room.name, room.rent, String(room.beds)),
      this.fields,
    );
  }

  /** A new room: its fields, and the photos and people picked for it. */
  get newRoom(): RoomFields {
    const { photos, people } = this;
    return {
      ...this.fields,
      ...(photos.length ? { photo_ids: photos.map(({ id }) => id) } : {}),
      ...(people.length
        ? {
            people: people.map(({ member, startsOn }) => ({
              membership_id: member.id,
              starts_on: startsOn,
            })),
          }
        : {}),
    };
  }

  /** Adding, or editing with a changed field: Save is on (B60). */
  get changed(): boolean {
    const { room } = this.args;
    return !room || Object.keys(this.changesTo(room)).length > 0;
  }

  get months(): string[] {
    return this.args.months ?? [];
  }

  get photosMax(): number {
    return this.args.photosMax ?? 0;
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

  /** Photos not saved yet show from the files themselves. */
  @action addPhotos(files: Picked[]): void {
    this.photos = [
      ...this.photos,
      ...files.map(({ id, file }) => ({ id, url: URL.createObjectURL(file) })),
    ];
  }

  @action removePhoto(id: string): void {
    this.photos = this.photos.filter((photo) => photo.id !== id);
  }

  get pickedIds(): string[] {
    return this.people.map(({ member }) => member.id);
  }

  @action setChoosing(name: string | null): void {
    this.choosing = name;
  }

  @action addPerson(person: PickedPerson): void {
    this.people = [...this.people, person];
  }

  @action removePerson(person: PickedPerson): void {
    this.people = this.people.filter((each) => each !== person);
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
    if (this.choosing) {
      const message = `Press Add for ${this.choosing} first, or Cancel.`;
      this.refusal = { fieldErrors: {}, message };
      return;
    }
    const { room } = this.args;
    let saved: Rooms;
    try {
      saved = room
        ? await this.rooms.update(room.id, this.changesTo(room))
        : await this.rooms.add(this.newRoom);
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onSaved(saved);
  }

  <template>
    <Stack>
      <form
        id={{this.formId}}
        class="grid grid-cols-1 gap-2.5
          {{if this.byRoom 'sm:grid-cols-3' 'sm:grid-cols-2'}}"
        data-test-room-form
        {{on "submit" this.submit}}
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
      </form>
      {{#if @room}}
        {{yield}}
        <p
          class="rounded-xl bg-page px-3.5 py-3 text-sm leading-normal"
          data-test-room-note
        >
          {{#if @room.each_pays}}Each person pays
            {{formatTaka @room.each_pays}}.
          {{/if}}{{#if this.byRoom}}A rent change here corrects this room's
            rent; dated rent changes come later.{{/if}}
        </p>
      {{else}}
        <PhotoTiles
          @whose="room"
          @photos={{this.photos}}
          @most={{this.photosMax}}
          @alt="The new room"
          @onAdd={{this.addPhotos}}
          @onRemove={{this.removePhoto}}
        />
        <div class="flex flex-col gap-2">
          <span class="text-xs text-muted">People</span>
          {{#each this.people as |picked|}}
            <div
              class="flex items-center gap-2.5 text-sm"
              data-test-picked-person={{picked.member.name}}
            >
              <Avatar
                @name={{picked.member.name}}
                @photoUrl={{picked.member.photo_url}}
              />
              <span class="min-w-0 break-words"><span
                  class="font-medium"
                >{{picked.member.name}}</span>
                <span class="text-muted">from
                  {{formatShortMonth picked.startsOn}}</span></span>
              <Button
                @variant="danger-link"
                class="ms-auto"
                aria-label="Take {{picked.member.name}} off"
                data-test-unpick-person={{picked.member.name}}
                {{on "click" (fn this.removePerson picked)}}
              >Remove</Button>
            </div>
          {{/each}}
          <RoomPersonPicker
            @without={{this.pickedIds}}
            @months={{this.months}}
            @onPicked={{this.addPerson}}
            @onChoosing={{this.setChoosing}}
          />
        </div>
      {{/if}}
      {{#if this.refusal.message}}
        <FormError data-test-room-error>{{this.refusal.message}}</FormError>
      {{/if}}
      <div class="flex flex-wrap items-center gap-2">
        <Button
          type="submit"
          form={{this.formId}}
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
  </template>
}
