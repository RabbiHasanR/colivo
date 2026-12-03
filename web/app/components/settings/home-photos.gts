import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type HomeDetailsService from '../../services/home-details';
import type { HomeDetails } from '../../services/home-details';
import type { Uploaded } from '../files/file-picker';
import FilesPicker from '../files/files-picker';
import PhotoDialog from '../files/photo-dialog';
import ConfirmDialog from '../ui/confirm-dialog';

type Photo = HomeDetails['photos'][number];

interface HomePhotosSignature {
  Args: {
    photos: Photo[];
    /** The most photos the home can have. */
    most: number;
    /**
     * Photos were added or removed, and saved: the home the API answered.
     * Only the owner changes them; everyone else just looks.
     */
    onChanged?: (home: HomeDetails) => void;
  };
}

/**
 * The home's photos (colivo-design/web/WebSetHome.html), each opening full
 * size. For the owner, a "+" tile takes one or several at once, up to the
 * home's most, and each photo has a × (B107 to B111).
 */
export default class HomePhotos extends Component<HomePhotosSignature> {
  @service declare homeDetails: HomeDetailsService;

  /** The photo open full size, and the one being removed, by id. */
  @tracked viewingId: string | null = null;
  @tracked removingId: string | null = null;

  // By id, so a photo read again meanwhile shows from its new link.
  get viewing(): Photo | undefined {
    return this.args.photos.find(({ id }) => id === this.viewingId);
  }

  get removing(): Photo | undefined {
    return this.args.photos.find(({ id }) => id === this.removingId);
  }

  /** How many more the home can have. */
  get left(): number {
    return Math.max(0, this.args.most - this.args.photos.length);
  }

  get overLimit(): string {
    return `A home can have ${this.args.most} photos. You can add ${this.left} more.`;
  }

  @action
  async view(photo: Photo): Promise<void> {
    await this.homeDetails.renewPhotoLinks();
    this.viewingId = photo.id;
  }

  @action
  async askToRemove(photo: Photo): Promise<void> {
    await this.homeDetails.renewPhotoLinks();
    this.removingId = photo.id;
  }

  @action closeDialogs(): void {
    this.viewingId = null;
    this.removingId = null;
  }

  @action
  async add(files: Uploaded[]): Promise<void> {
    const ids = files.map(({ id }) => id);
    this.args.onChanged?.(await this.homeDetails.addPhotos(ids));
  }

  @action
  async remove(): Promise<void> {
    if (!this.removingId) return;
    const home = await this.homeDetails.removePhoto(this.removingId);
    this.closeDialogs();
    this.args.onChanged?.(home);
  }

  <template>
    <div class="flex flex-col gap-2">
      {{#if @onChanged}}
        <span class="text-xs text-muted" data-test-home-photos-count>Home photos
          ·
          {{@photos.length}}
          of
          {{@most}}</span>
      {{else if @photos.length}}
        <span class="text-xs text-muted">Home photos</span>
      {{/if}}
      <div class="flex flex-wrap gap-2">
        {{#each @photos key="id" as |photo|}}
          <span class="relative">
            <button
              type="button"
              aria-label="See this photo full size"
              class="block cursor-pointer rounded-field focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
              data-test-view-home-photo={{photo.id}}
              {{on "click" (fn this.view photo)}}
            ><img
                src={{photo.url}}
                alt="The home"
                class="h-[72px] w-24 rounded-field object-cover"
                data-test-home-photo
              /></button>
            {{#if @onChanged}}
              {{! A small ×, in a corner big enough to tap (44px). }}
              <button
                type="button"
                aria-label="Remove this photo"
                class="absolute top-0 right-0 flex size-11 cursor-pointer items-start justify-end p-1"
                data-test-remove-home-photo={{photo.id}}
                {{on "click" (fn this.askToRemove photo)}}
              ><span
                  class="flex size-6 items-center justify-center rounded-full bg-surface/90 text-sm text-owes-ink"
                >×</span></button>
            {{/if}}
          </span>
        {{/each}}
        {{#if @onChanged}}
          {{#if this.left}}
            <FilesPicker
              @purpose="home_photo"
              @look="tile"
              @label="+"
              @srLabel="Add home photos"
              @left={{this.left}}
              @overLimit={{this.overLimit}}
              @onUploaded={{this.add}}
              data-test-add-home-photo
            />
          {{/if}}
        {{/if}}
      </div>
      {{#if this.viewing}}
        <PhotoDialog
          @title="The home"
          @url={{this.viewing.url}}
          @onClose={{this.closeDialogs}}
        />
      {{/if}}
      {{#if this.removing}}
        <ConfirmDialog
          @title="Remove this photo?"
          @confirm="Remove"
          @onConfirm={{this.remove}}
          @onCancel={{this.closeDialogs}}
          data-test-remove-home-photo-dialog
        >
          <img
            src={{this.removing.url}}
            alt="The home"
            class="max-h-60 w-full rounded-field object-contain"
          />
        </ConfirmDialog>
      {{/if}}
    </div>
  </template>
}
