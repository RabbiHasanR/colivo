import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import Avatar from '../ui/avatar';
import Button from '../ui/button';
import ConfirmDialog from '../ui/confirm-dialog';
import FilePicker, { type Uploaded } from './file-picker';
import PhotoDialog from './photo-dialog';

interface PersonPhotoSignature {
  Args: {
    name: string;
    photoUrl: string | null;
    purpose: 'profile_photo' | 'contact_photo';
    /** Someone who no longer lives or works here (grey). */
    faded?: boolean;
    /** Renews the photo's link if it has ended, before it is shown. */
    onShow: () => Promise<void>;
    /** Sets the photo, or removes it with null; without it, people look. */
    onChange?: (attachmentId: string | null) => Promise<unknown>;
  };
}

/**
 * A member's or a contact's photo on their page (B135, B140): it opens full
 * size, with Change photo and Remove; with none, the circle adds one.
 */
export default class PersonPhoto extends Component<PersonPhotoSignature> {
  /** Open full size, or asking before it is removed. */
  @tracked dialog: 'view' | 'remove' | null = null;

  get viewing(): boolean {
    return this.dialog === 'view';
  }

  @action
  async view(): Promise<void> {
    await this.args.onShow();
    this.dialog = 'view';
  }

  @action askToRemove(): void {
    this.dialog = 'remove';
  }

  @action close(): void {
    this.dialog = null;
  }

  @action
  async change(uploaded: Uploaded): Promise<void> {
    await this.args.onChange?.(uploaded.id);
  }

  @action
  async remove(): Promise<void> {
    await this.args.onChange?.(null);
    this.close();
  }

  <template>
    {{#if @photoUrl}}
      <button
        type="button"
        aria-label="See {{@name}}'s photo full size"
        class="cursor-pointer rounded-full focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
        data-test-view-person-photo
        {{on "click" this.view}}
      ><Avatar
          @name={{@name}}
          @photoUrl={{@photoUrl}}
          @size="lg"
          @faded={{@faded}}
        /></button>
      {{#if this.viewing}}
        <PhotoDialog
          @title={{@name}}
          @url={{@photoUrl}}
          @onClose={{this.close}}
        >
          {{#if @onChange}}
            <Button
              @variant="danger-outline"
              class="min-h-12!"
              data-test-remove-person-photo
              {{on "click" this.askToRemove}}
            >Remove</Button>
            <FilePicker
              @purpose={{@purpose}}
              @label="Change photo"
              @onUploaded={{this.change}}
              data-test-person-photo
            />
          {{/if}}
        </PhotoDialog>
      {{else if this.dialog}}
        <ConfirmDialog
          @title="Remove this photo?"
          @confirm="Remove"
          @onConfirm={{this.remove}}
          @onCancel={{this.close}}
        >
          <img
            src={{@photoUrl}}
            alt={{@name}}
            class="max-h-60 w-full rounded-field object-contain"
          />
        </ConfirmDialog>
      {{/if}}
    {{else if @onChange}}
      <FilePicker
        @purpose={{@purpose}}
        @look="round"
        @label="+ Photo"
        @onUploaded={{this.change}}
        data-test-person-photo
      />
    {{else}}
      <Avatar @name={{@name}} @size="lg" @faded={{@faded}} />
    {{/if}}
  </template>
}
