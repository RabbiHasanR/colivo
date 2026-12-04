import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type ContactsService from '../../services/contacts';
import type { Contact, ContactDocument } from '../../services/contacts';
import DocumentList from '../files/document-list';
import type { Uploaded } from '../files/file-picker';
import ConfirmDialog from '../ui/confirm-dialog';

interface ContactDocumentsSignature {
  Element: HTMLDivElement;
  Args: {
    contact: Contact;
    /** Lets documents be added and removed; otherwise they are only seen. */
    canChange: boolean;
    /** They were, and saved: for a page that keeps its own copy. */
    onChanged?: (contact: Contact) => void;
  };
}

/** A contact's documents on their page (B140), or the landlord's on theirs. */
export default class ContactDocuments extends Component<ContactDocumentsSignature> {
  @service declare contacts: ContactsService;

  /** The document being removed (the dialog is open), if any. */
  @tracked removing: ContactDocument | null = null;

  @action
  async add(files: Uploaded[]): Promise<void> {
    const ids = files.map(({ id }) => id);
    const { contact, onChanged } = this.args;
    const changed = await this.contacts.addDocuments(contact.id, ids);
    onChanged?.(changed);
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
    const { contact, onChanged } = this.args;
    const changed = await this.contacts.removeDocument(
      contact.id,
      this.removing.id,
    );
    this.removing = null;
    onChanged?.(changed);
  }

  <template>
    <DocumentList
      @documents={{@contact.documents}}
      @onAdd={{if @canChange this.add}}
      @onRemove={{if @canChange this.askToRemove}}
      ...attributes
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
