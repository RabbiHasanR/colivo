import Component from '@glimmer/component';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type { ContactDocument } from '../../services/contacts';
import type UploadsService from '../../services/uploads';
import { fileSizeText, fileTypeText } from '../../utils/files';
import Button from '../ui/button';
import FilePicker, { type Uploaded } from './file-picker';

interface DocumentListSignature {
  Element: HTMLDivElement;
  Args: {
    documents: ContactDocument[];
    /** Shows "+ Add document"; none for someone who may only look. */
    onAdd?: (uploaded: Uploaded) => void;
    /** The add button's words; "+ Add document" unless given. */
    addLabel?: string;
    /** Shows Remove on each; none for someone who may only look. */
    onRemove?: (document: ContactDocument) => void;
  };
}

/**
 * A record's documents (colivo-design/web/WebSetHome.html): "Lease
 * agreement.pdf · PDF · 1.2 MB", each opened through its 5-minute link.
 */
export default class DocumentList extends Component<DocumentListSignature> {
  @service declare uploads: UploadsService;

  @action
  view(document: ContactDocument): Promise<void> {
    return this.uploads.open(document.id);
  }

  <template>
    <div class="flex flex-col gap-2" ...attributes>
      <span class="text-xs text-muted">Documents (optional)</span>
      {{#each @documents as |document|}}
        <div
          class="flex flex-wrap items-center justify-between gap-2 rounded-field border border-line px-3 py-2"
        >
          <span class="text-sm" data-test-document={{document.filename}}>
            {{document.filename}}
            ·
            {{fileTypeText document.content_type}}
            ·
            {{fileSizeText document.size_bytes}}
          </span>
          <span class="flex gap-3">
            <Button
              @variant="link"
              data-test-view-document={{document.filename}}
              {{on "click" (fn this.view document)}}
            >View</Button>
            {{#if @onRemove}}
              <Button
                @variant="danger-link"
                data-test-remove-document={{document.filename}}
                {{on "click" (fn @onRemove document)}}
              >Remove</Button>
            {{/if}}
          </span>
        </div>
      {{/each}}
      {{#if @onAdd}}
        <FilePicker
          @purpose="contact_document"
          @label={{if @addLabel @addLabel "+ Add document"}}
          @onUploaded={{@onAdd}}
          class="self-start"
          data-test-add-document
        />
      {{/if}}
    </div>
  </template>
}
