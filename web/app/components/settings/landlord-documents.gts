import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type ContactsService from '../../services/contacts';
import type { Contact, ContactDocument } from '../../services/contacts';
import DocumentList from '../files/document-list';
import type { Uploaded } from '../files/file-picker';
import ConfirmDialog from '../ui/confirm-dialog';

interface LandlordDocumentsSignature {
  Args: {
    landlord: Contact;
    /** Documents were added or removed, and saved: the owner only. */
    onChanged?: (landlord: Contact) => void;
  };
}

/** The landlord's documents on their card (B112, B113). */
export default class LandlordDocuments extends Component<LandlordDocumentsSignature> {
  @service declare contacts: ContactsService;

  /** The document being removed (the dialog is open), if any. */
  @tracked removing: ContactDocument | null = null;

  @action
  async add(files: Uploaded[]): Promise<void> {
    const ids = files.map(({ id }) => id);
    const { landlord, onChanged } = this.args;
    onChanged?.(await this.contacts.addDocuments(landlord.id, ids));
  }

  @action askToRemove(document: ContactDocument): void {
    this.removing = document;
  }

  @action keep(): void {
    this.removing = null;
  }

  @action
  async remove(): Promise<void> {
    if (!this.removing) return;
    const { landlord, onChanged } = this.args;
    const changed = await this.contacts.removeDocument(
      landlord.id,
      this.removing.id,
    );
    this.removing = null;
    onChanged?.(changed);
  }

  <template>
    <DocumentList
      @documents={{@landlord.documents}}
      @onAdd={{if @onChanged this.add}}
      @onRemove={{if @onChanged this.askToRemove}}
      data-test-landlord-documents
    />
    {{#if this.removing}}
      <ConfirmDialog
        @title="Remove this document?"
        @confirm="Remove"
        @onConfirm={{this.remove}}
        @onCancel={{this.keep}}
        data-test-remove-document-dialog
      >
        <p
          class="text-sm leading-normal break-words"
        >{{this.removing.filename}}</p>
      </ConfirmDialog>
    {{/if}}
  </template>
}
