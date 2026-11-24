import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type RoomsService from '../../services/rooms';
import type { Room } from '../../services/rooms';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import Button from '../ui/button';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';

interface RoomFormSignature {
  Args: { room?: Room; onSaved: (room: Room) => void; onCancel?: () => void };
}

/** "Add a room" or "Edit Room B" (colivo-design/web/WebSetRooms.html). */
export default class RoomForm extends Component<RoomFormSignature> {
  @service declare rooms: RoomsService;

  @tracked name = '';
  @tracked rent = '';
  @tracked beds = '';
  /** Why the API refused the room: per field (422), or one message. */
  @tracked refusal: Refusal | null = null;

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
    this.refusal = null;
    let saved: Room;
    try {
      saved = await this.rooms.add({
        name: this.name,
        rent: this.rent,
        beds: Number(this.beds),
      });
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
        <div class="grid grid-cols-2 gap-2.5">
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
        {{#if this.refusal.message}}
          <FormError data-test-room-error>{{this.refusal.message}}</FormError>
        {{/if}}
        <Button type="submit" @size="lg" data-test-room-submit>Add room</Button>
      </Stack>
    </form>
  </template>
}
