import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MembersService from '../../services/members';
import type { PublicMember } from '../../services/members';
import FilePicker, { type Uploaded } from '../files/file-picker';
import PhotoDialog from '../files/photo-dialog';
import Avatar from '../ui/avatar';
import Button from '../ui/button';
import ConfirmDialog from '../ui/confirm-dialog';

interface MemberPhotoSignature {
  Args: {
    member: Pick<PublicMember, 'id' | 'name' | 'photo_url'>;
    /** Someone who no longer lives in the home (grey). */
    faded?: boolean;
    /** Whoever may edit them changes it too; everyone else just looks. */
    canChange?: boolean;
  };
}

/**
 * A member's photo on their page (B130, B135): it opens full size, with
 * Change photo and Remove; with none, the circle adds one.
 */
export default class MemberPhoto extends Component<MemberPhotoSignature> {
  @service declare members: MembersService;

  /** Open full size, or asking before it is removed. */
  @tracked dialog: 'view' | 'remove' | null = null;

  @action
  async view(): Promise<void> {
    await this.members.renewPhotoLinks();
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
    await this.members.setPhoto(this.args.member.id, uploaded.id);
  }

  @action
  async remove(): Promise<void> {
    await this.members.setPhoto(this.args.member.id, null);
    this.close();
  }

  get viewing(): boolean {
    return this.dialog === 'view';
  }

  <template>
    {{#if @member.photo_url}}
      <button
        type="button"
        aria-label="See {{@member.name}}'s photo full size"
        class="cursor-pointer rounded-full focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
        data-test-view-member-photo
        {{on "click" this.view}}
      ><Avatar
          @name={{@member.name}}
          @photoUrl={{@member.photo_url}}
          @size="lg"
          @faded={{@faded}}
        /></button>
      {{#if this.viewing}}
        <PhotoDialog
          @title={{@member.name}}
          @url={{@member.photo_url}}
          @onClose={{this.close}}
        >
          {{#if @canChange}}
            <Button
              @variant="danger-outline"
              class="min-h-12!"
              data-test-remove-member-photo
              {{on "click" this.askToRemove}}
            >Remove</Button>
            <FilePicker
              @purpose="profile_photo"
              @label="Change photo"
              @onUploaded={{this.change}}
              data-test-member-photo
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
            src={{@member.photo_url}}
            alt={{@member.name}}
            class="max-h-60 w-full rounded-field object-contain"
          />
        </ConfirmDialog>
      {{/if}}
    {{else if @canChange}}
      <FilePicker
        @purpose="profile_photo"
        @look="round"
        @label="+ Photo"
        @onUploaded={{this.change}}
        data-test-member-photo
      />
    {{else}}
      <Avatar @name={{@member.name}} @size="lg" @faded={{@faded}} />
    {{/if}}
  </template>
}
