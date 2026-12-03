import Component from '@glimmer/component';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type { ContactDocument } from '../../services/contacts';
import type UploadsService from '../../services/uploads';
import { fileSizeText, fileTypeText } from '../../utils/files';
import Button from '../ui/button';
import type { Uploaded } from './file-picker';
import FilesPicker from './files-picker';

interface DocumentListSignature {
  Element: HTMLDivElement;
  /** Documents picked but not saved yet, under the saved ones. */
  Blocks: { default: [] };
  Args: {
    documents: ContactDocument[];
    /** Shows "+ Add document", for one or several; none to only look. */
    onAdd?: (files: Uploaded[]) => void | Promise<void>;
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
    <div class="flex flex-col gap-1.5" ...attributes>
      <span class="text-xs text-muted">{{if
          @onAdd
          "Documents (optional)"
          "Documents"
        }}</span>
      {{#each @documents as |document|}}
        <div
          class="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 rounded-lg bg-page px-3 py-1.5 text-[13px] sm:max-w-[584px]"
        >
          <span
            class="min-w-0 break-words"
            data-test-document={{document.filename}}
          >
            {{document.filename}}
            <span class="sr-only">·</span>
            <span class="ms-2 text-xs text-muted">{{fileTypeText
                document.content_type
              }}
              ·
              {{fileSizeText document.size_bytes}}</span>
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
      {{yield}}
      {{#unless @documents.length}}
        {{#unless @onAdd}}
          <p class="text-[15px] text-muted">Not added yet</p>
        {{/unless}}
      {{/unless}}
      {{#if @onAdd}}
        <FilesPicker
          @purpose="contact_document"
          @look="add"
          @label={{if @addLabel @addLabel "+ Add document"}}
          @onUploaded={{@onAdd}}
          class="self-start"
          data-test-add-document
        />
      {{/if}}
    </div>
  </template>
}
