import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type RoomsService from '../../services/rooms';
import type { Room } from '../../services/rooms';
import type { Photo } from '../../utils/files';
import type { Uploaded } from '../files/file-picker';
import PhotoTiles from '../files/photo-tiles';

interface RoomPhotosSignature {
  Args: {
    room: Room;
    /** The most photos a room can have. */
    most: number;
    /** The owner and managers change them; a member just looks. */
    canChange: boolean;
  };
}

/** A room's photos, on Edit and its own page; each change is saved at once. */
export default class RoomPhotos extends Component<RoomPhotosSignature> {
  @service declare rooms: RoomsService;

  /** The room a save here answered; until then, the page's. */
  @tracked saved: Room | null = null;

  get photos(): Photo[] {
    return (this.saved ?? this.args.room).photos;
  }

  @action renewLinks(): Promise<void> {
    return this.rooms.renewPhotoLinks();
  }

  @action
  async add(files: Uploaded[]): Promise<void> {
    const ids = files.map(({ id }) => id);
    this.saved = await this.rooms.addPhotos(this.args.room.id, ids);
  }

  @action
  async remove(id: string): Promise<void> {
    this.saved = await this.rooms.removePhoto(this.args.room.id, id);
  }

  <template>
    <PhotoTiles
      @whose="room"
      @photos={{this.photos}}
      @most={{@most}}
      @alt={{@room.name}}
      @onShow={{this.renewLinks}}
      @onAdd={{if @canChange this.add}}
      @onRemove={{if @canChange this.remove}}
    />
  </template>
}
