import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import type { IdDocument } from '../../services/profile';
import { idTypeLabel, type IdDocType } from '../../utils/id-documents';
import Button from '../ui/button';
import Dialog from '../ui/dialog';

interface IdDocumentRowSignature {
  Args: {
    /** The ID's type; null: "ID missing". */
    type: IdDocType | null;
    /** Read the ID document, with links to its images (5 minutes). */
    onView: () => Promise<IdDocument | null>;
    /** Whose ID, for the images' words: "your" (default), or "Maruf's". */
    whose?: string;
  };
  /** Beside View: "Change ID", on a member's page. */
  Blocks: { default: [] };
}

/**
 * My profile's ID row (colivo-design/web/WebProfile.html): "ID document ·
 * NID · uploaded ✓" with View, or "ID missing". Only you see your own;
 * the owner and managers see it on the member's page (B59). The ID
 * itself is read only on View, with one request (B94).
 */
export default class IdDocumentRow extends Component<IdDocumentRowSignature> {
  /** The ID being viewed: the dialog is open. */
  @tracked shown: IdDocument | null = null;

  @action
  async view(): Promise<void> {
    this.shown = await this.args.onView();
  }

  @action close(): void {
    this.shown = null;
  }

  <template>
    <div
      class="flex flex-wrap items-center justify-between gap-2.5 rounded-xl border border-line px-3.5 py-3"
      data-test-id-document-row
    >
      {{#if @type}}
        <span class="text-sm">ID document ·
          {{idTypeLabel @type}}
          · uploaded ✓</span>
        <span class="flex items-center gap-3">
          {{yield}}
          <Button
            @variant="secondary"
            data-test-id-document-view
            {{on "click" this.view}}
          >View</Button>
        </span>
      {{else}}
        <span class="flex flex-col gap-0.5 text-sm">
          <span class="text-owes">ID missing</span>
          <span class="text-[13px] text-muted">Ask the owner or a manager to add
            it.</span>
        </span>
      {{/if}}
    </div>
    {{#if this.shown}}
      <Dialog @title="ID document" @onClose={{this.close}}>
        <div class="flex flex-col gap-3">
          <img
            src={{this.shown.front_url}}
            alt="Front of {{if @whose @whose 'your'}} ID"
            class="w-full rounded-field border border-line"
            data-test-id-image="front"
          />
          {{#if this.shown.back_url}}
            <img
              src={{this.shown.back_url}}
              alt="Back of {{if @whose @whose 'your'}} ID"
              class="w-full rounded-field border border-line"
              data-test-id-image="back"
            />
          {{/if}}
          <Button
            @variant="secondary"
            class="self-end"
            data-test-id-document-close
            {{on "click" this.close}}
          >Close</Button>
        </div>
      </Dialog>
    {{/if}}
  </template>
}
