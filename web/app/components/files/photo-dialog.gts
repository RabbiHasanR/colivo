import type { TOC } from '@ember/component/template-only';
import { on } from '@ember/modifier';
import Button from '../ui/button';
import Dialog from '../ui/dialog';

interface PhotoDialogSignature {
  Args: { title: string; url: string; onClose: () => void };
  /** Beside Close: "Change photo". */
  Blocks: { default: [] };
}

/** A photo, full size, over the page (B111). */
const PhotoDialog: TOC<PhotoDialogSignature> = <template>
  <Dialog
    class="max-w-3xl!"
    @title={{@title}}
    @onClose={{@onClose}}
    data-test-photo-dialog
  >
    <img
      src={{@url}}
      alt={{@title}}
      class="max-h-[70vh] w-full rounded-field object-contain"
    />
    <div class="mt-4 flex flex-wrap items-start justify-end gap-2">
      {{yield}}
      <Button
        @variant="secondary"
        class="min-h-12!"
        data-test-photo-close
        {{on "click" @onClose}}
      >Close</Button>
    </div>
  </Dialog>
</template>;

export default PhotoDialog;
