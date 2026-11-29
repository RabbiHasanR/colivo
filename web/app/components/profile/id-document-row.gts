import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type { IdDocument } from '../../services/profile';
import type UploadsService from '../../services/uploads';
import { idTypeLabel } from '../../utils/id-documents';
import Button from '../ui/button';
import Dialog from '../ui/dialog';

interface IdDocumentRowSignature {
  Args: {
    document: IdDocument | null;
    /** Whose ID, for the images' words: "your" (default), or "Maruf's". */
    whose?: string;
  };
}

/** The links to an ID's images, while the View dialog is open. */
interface Shown {
  front: string;
  back: string | null;
}

/**
 * My profile's ID row (colivo-design/web/WebProfile.html): "ID document ·
 * NID · uploaded ✓" with View, or "ID missing". Only you see your own;
 * the owner and managers see it on the member's Edit tab (B59).
 */
export default class IdDocumentRow extends Component<IdDocumentRowSignature> {
  @service declare uploads: UploadsService;

  @tracked shown: Shown | null = null;

  @action
  async view(): Promise<void> {
    const { document } = this.args;
    if (!document) return;
    const [front, back] = await Promise.all([
      this.uploads.link(document.front_id),
      document.back_id ? this.uploads.link(document.back_id) : null,
    ]);
    this.shown = { front: front.url, back: back?.url ?? null };
  }

  @action close(): void {
    this.shown = null;
  }

  <template>
    <div
      class="flex flex-wrap items-center justify-between gap-2.5 rounded-xl border border-line px-3.5 py-3"
      data-test-id-document-row
    >
      {{#if @document}}
        <span class="text-sm">ID document ·
          {{idTypeLabel @document.doc_type}}
          · uploaded ✓</span>
        <Button
          @variant="secondary"
          data-test-id-document-view
          {{on "click" this.view}}
        >View</Button>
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
            src={{this.shown.front}}
            alt="Front of {{if @whose @whose 'your'}} ID"
            class="w-full rounded-field border border-line"
            data-test-id-image="front"
          />
          {{#if this.shown.back}}
            <img
              src={{this.shown.back}}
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
