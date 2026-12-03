import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type ContactsService from '../../services/contacts';
import type { Contact } from '../../services/contacts';
import type HomeDetailsService from '../../services/home-details';
import FilePicker, { type Uploaded } from '../files/file-picker';
import PhotoDialog from '../files/photo-dialog';

interface LandlordPhotoSignature {
  Args: {
    landlord: Contact;
    /** Their photo was changed, and saved: the owner only (B107). */
    onChanged?: (landlord: Contact) => void;
  };
}

/**
 * The landlord's photo on their card: it opens full size, where the owner
 * changes it (B111). With none yet, the owner gets "+ Photo".
 */
export default class LandlordPhoto extends Component<LandlordPhotoSignature> {
  @service declare contacts: ContactsService;
  @service declare homeDetails: HomeDetailsService;

  /** Whether it is open full size. */
  @tracked viewing = false;

  @action
  async view(): Promise<void> {
    await this.homeDetails.renewPhotoLinks();
    this.viewing = true;
  }

  @action close(): void {
    this.viewing = false;
  }

  @action
  async change(uploaded: Uploaded): Promise<void> {
    const { landlord, onChanged } = this.args;
    onChanged?.(await this.contacts.setPhoto(landlord.id, uploaded.id));
  }

  <template>
    {{#if @landlord.photo_url}}
      <button
        type="button"
        aria-label="See the landlord's photo full size"
        class="size-16 cursor-pointer overflow-hidden rounded-full focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
        data-test-landlord-photo
        {{on "click" this.view}}
      ><img
          src={{@landlord.photo_url}}
          alt="The landlord"
          class="size-full object-cover"
        /></button>
      {{#if this.viewing}}
        <PhotoDialog
          @title={{@landlord.name}}
          @url={{@landlord.photo_url}}
          @onClose={{this.close}}
        >
          {{#if @onChanged}}
            <FilePicker
              @purpose="contact_photo"
              @label="Change photo"
              @onUploaded={{this.change}}
              data-test-change-landlord-photo
            />
          {{/if}}
        </PhotoDialog>
      {{/if}}
    {{else if @onChanged}}
      <FilePicker
        @purpose="contact_photo"
        @look="round"
        @label="+ Photo"
        @onUploaded={{this.change}}
        data-test-landlord-photo
      />
    {{/if}}
  </template>
}
