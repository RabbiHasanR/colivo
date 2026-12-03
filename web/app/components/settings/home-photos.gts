import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type HomeDetailsService from '../../services/home-details';
import type { HomeDetails } from '../../services/home-details';
import type UploadsService from '../../services/uploads';
import { checkFile, IMAGE_TYPES } from '../../utils/files';
import { lookClasses, whyNot } from '../files/file-picker';
import FormError from '../ui/form-error';
import RemoveHomePhotoDialog from './remove-home-photo-dialog';

type Photo = HomeDetails['photos'][number];

interface HomePhotosSignature {
  Args: {
    photos: Photo[];
    /** The most photos the home can have. */
    most: number;
    /** Photos were added or removed, and saved: the home the API answered. */
    onChanged: (home: HomeDetails) => void;
  };
}

const ACCEPTED = IMAGE_TYPES.join(',');

/**
 * The home's photos for the owner (colivo-design/web/WebSetHome.html), with a
 * "+" tile that takes one or several at once, up to the home's most, and a ×
 * on each (B107 to B110). Each file goes to the storage; one save then adds them all.
 */
export default class HomePhotos extends Component<HomePhotosSignature> {
  @service declare homeDetails: HomeDetailsService;
  @service declare uploads: UploadsService;

  @tracked uploading = false;
  /** The photo being removed (the dialog is open), if any. */
  @tracked removing: Photo | null = null;
  /** Why photos weren't added: one line per file, or one for them all. */
  @tracked problems: string[] = [];

  /** How many more the home can have. */
  get left(): number {
    return Math.max(0, this.args.most - this.args.photos.length);
  }

  @action
  async chosen(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const files = [...(input.files ?? [])];
    input.value = '';
    if (files.length === 0) return;
    this.problems = [];
    if (files.length > this.left) {
      this.problems = [
        `A home can have ${this.args.most} photos. You can add ${this.left} more.`,
      ];
      return;
    }
    this.uploading = true;
    try {
      await this.add(files);
    } finally {
      this.uploading = false;
    }
  }

  /** Upload every file, then save those that arrived, in the order picked. */
  private async add(files: File[]): Promise<void> {
    const sent = await Promise.all(files.map((file) => this.upload(file)));
    const ids = sent.filter((id) => id !== null);
    if (ids.length === 0) return;
    try {
      this.args.onChanged(await this.homeDetails.addPhotos(ids));
    } catch (error) {
      this.problems = [...this.problems, whyNot(error)];
    }
  }

  /** The upload's id, or null when the file can't be used: it says why. */
  private async upload(file: File): Promise<string | null> {
    let problem = checkFile('home_photo', file);
    if (!problem) {
      try {
        return await this.uploads.upload('home_photo', file);
      } catch (error) {
        problem = whyNot(error);
      }
    }
    this.problems = [...this.problems, `${file.name}: ${problem}`];
    return null;
  }

  @action askToRemove(photo: Photo): void {
    this.removing = photo;
  }

  @action keep(): void {
    this.removing = null;
  }

  @action removed(home: HomeDetails): void {
    this.removing = null;
    this.problems = [];
    this.args.onChanged(home);
  }

  <template>
    <div class="flex flex-col gap-2">
      <span class="text-xs text-muted" data-test-home-photos-count>Home photos ·
        {{@photos.length}}
        of
        {{@most}}</span>
      <div class="flex flex-wrap gap-2">
        {{#each @photos key="id" as |photo|}}
          <span class="relative">
            <img
              src={{photo.url}}
              alt="The home"
              class="h-[72px] w-24 rounded-field object-cover"
              data-test-home-photo
            />
            {{! A small ×, in a corner big enough to tap (44px). }}
            <button
              type="button"
              aria-label="Remove this photo"
              class="absolute top-0 right-0 flex size-11 items-start justify-end p-1"
              data-test-remove-home-photo={{photo.id}}
              {{on "click" (fn this.askToRemove photo)}}
            ><span
                class="flex size-6 items-center justify-center rounded-full bg-surface/90 text-sm text-owes-ink"
              >×</span></button>
          </span>
        {{/each}}
        {{#if this.left}}
          <label class={{lookClasses "tile"}} data-test-add-home-photo>
            {{#if this.uploading}}
              <span class="text-[11px]" role="status">Uploading…</span>
            {{else}}
              <span aria-hidden="true">+</span>
              <span class="sr-only">Add home photos</span>
            {{/if}}
            <input
              type="file"
              class="sr-only"
              multiple
              accept={{ACCEPTED}}
              disabled={{this.uploading}}
              {{on "change" this.chosen}}
            />
          </label>
        {{/if}}
      </div>
      {{#each this.problems as |problem|}}
        <FormError data-test-file-error>{{problem}}</FormError>
      {{/each}}
      {{#if this.removing}}
        <RemoveHomePhotoDialog
          @photo={{this.removing}}
          @onDone={{this.removed}}
          @onCancel={{this.keep}}
        />
      {{/if}}
    </div>
  </template>
}
