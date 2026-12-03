import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import type { Photo } from '../../utils/files';
import ConfirmDialog from '../ui/confirm-dialog';
import FilesPicker from './files-picker';
import type { Uploaded } from './file-picker';
import PhotoDialog from './photo-dialog';

interface PhotoTilesSignature {
  Args: {
    /** Whose photos they are. */
    whose: 'home' | 'room';
    photos: Photo[];
    /** The most there can be. */
    most: number;
    /** What they show: "The home", "Room B". */
    alt: string;
    /** Renews the photos' links if they have ended, before one is shown. */
    onShow: () => Promise<void>;
    /** Adds photos, and takes one off; without them, people just look. */
    onAdd?: (files: Uploaded[]) => void | Promise<void>;
    onRemove?: (id: string) => void | Promise<void>;
  };
}

/**
 * A home's or a room's photos (colivo-design/web/WebSetHome.html), each
 * opening full size. Whoever may change them has a "+" tile, which takes one
 * or several at once up to the most, and a × on each (B107 to B111, B115).
 */
export default class PhotoTiles extends Component<PhotoTilesSignature> {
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

  get title(): string {
    return this.args.whose === 'home' ? 'Home photos' : 'Room photos';
  }

  get purpose(): 'home_photo' | 'room_photo' {
    return this.args.whose === 'home' ? 'home_photo' : 'room_photo';
  }

  /** How many more there can be. */
  get left(): number {
    return Math.max(0, this.args.most - this.args.photos.length);
  }

  get overLimit(): string {
    const { whose, most } = this.args;
    return `A ${whose} can have ${most} photos. You can add ${this.left} more.`;
  }

  @action
  async view(photo: Photo): Promise<void> {
    await this.args.onShow();
    this.viewingId = photo.id;
  }

  @action
  async askToRemove(photo: Photo): Promise<void> {
    await this.args.onShow();
    this.removingId = photo.id;
  }

  @action closeDialogs(): void {
    this.viewingId = null;
    this.removingId = null;
  }

  @action
  async add(files: Uploaded[]): Promise<void> {
    await this.args.onAdd?.(files);
  }

  @action
  async remove(): Promise<void> {
    if (this.removingId) await this.args.onRemove?.(this.removingId);
    this.closeDialogs();
  }

  <template>
    <div class="flex flex-col gap-2">
      {{#if @onAdd}}
        <span class="text-xs text-muted" data-test-photos-count>{{this.title}}
          ·
          {{@photos.length}}
          of
          {{@most}}</span>
      {{else if @photos.length}}
        <span class="text-xs text-muted">{{this.title}}</span>
      {{/if}}
      <div class="flex flex-wrap gap-2">
        {{#each @photos key="id" as |photo|}}
          <span class="relative">
            <button
              type="button"
              aria-label="See this photo full size"
              class="block cursor-pointer rounded-field focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
              data-test-view-photo={{photo.id}}
              {{on "click" (fn this.view photo)}}
            ><img
                src={{photo.url}}
                alt={{@alt}}
                class="h-[72px] w-24 rounded-field object-cover"
                data-test-photo
              /></button>
            {{#if @onRemove}}
              {{! A small ×, in a corner big enough to tap (44px). }}
              <button
                type="button"
                aria-label="Remove this photo"
                class="absolute top-0 right-0 flex size-11 cursor-pointer items-start justify-end p-1"
                data-test-remove-photo={{photo.id}}
                {{on "click" (fn this.askToRemove photo)}}
              ><span
                  class="flex size-6 items-center justify-center rounded-full bg-surface/90 text-sm text-owes-ink"
                >×</span></button>
            {{/if}}
          </span>
        {{/each}}
        {{#if @onAdd}}
          {{#if this.left}}
            <FilesPicker
              @purpose={{this.purpose}}
              @look="tile"
              @label="+"
              @srLabel="Add {{@whose}} photos"
              @left={{this.left}}
              @overLimit={{this.overLimit}}
              @onUploaded={{this.add}}
              data-test-add-photo
            />
          {{/if}}
        {{/if}}
      </div>
      {{#if this.viewing}}
        <PhotoDialog
          @title={{@alt}}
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
          data-test-remove-photo-dialog
        >
          <img
            src={{this.removing.url}}
            alt={{@alt}}
            class="max-h-60 w-full rounded-field object-contain"
          />
        </ConfirmDialog>
      {{/if}}
    </div>
  </template>
}
