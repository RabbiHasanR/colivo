import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type RoomsService from '../../services/rooms';
import type { Room, Rooms } from '../../services/rooms';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import Button from '../ui/button';
import Dialog from '../ui/dialog';
import FormError from '../ui/form-error';
import Stack from '../ui/stack';

interface RemoveRoomDialogSignature {
  Args: {
    room: Room;
    /** Removed: the whole rooms table, as the API answers (B91). */
    onDone: (rooms: Rooms) => void;
    onCancel: () => void;
  };
}

/** Remove a room (FR-96): it is archived and stays on record. */
export default class RemoveRoomDialog extends Component<RemoveRoomDialogSignature> {
  @service declare rooms: RoomsService;

  @tracked refusal: Refusal | null = null;

  @action
  async confirm(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    let left: Rooms;
    try {
      left = await this.rooms.remove(this.args.room.id);
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onDone(left);
  }

  <template>
    <Dialog
      @title="Remove {{@room.name}}?"
      @onClose={{@onCancel}}
      data-test-remove-room-dialog
    >
      <form {{on "submit" this.confirm}}>
        <Stack>
          <p class="text-sm leading-normal text-muted">It leaves the list of
            rooms. Its rent and who lived in it stay on record.</p>
          {{#if this.refusal.message}}
            <FormError data-test-remove-room-error>
              {{this.refusal.message}}
            </FormError>
          {{/if}}
          <div class="flex flex-wrap justify-end gap-2">
            <Button
              @variant="secondary"
              data-test-remove-room-cancel
              {{on "click" @onCancel}}
            >Cancel</Button>
            <Button type="submit" data-test-remove-room-confirm>Remove room</Button>
          </div>
        </Stack>
      </form>
    </Dialog>
  </template>
}
