import type { TOC } from '@ember/component/template-only';
import { on } from '@ember/modifier';
import Button from '../ui/button';
import Dialog from '../ui/dialog';

interface ChangeDialogSignature {
  Args: { title: string; onClose: () => void };
  /** The form, which closes the popup once it is saved. */
  Blocks: { default: [] };
}

/** One thing about a member, changed in a popup over their page (B135). */
const ChangeDialog: TOC<ChangeDialogSignature> = <template>
  <Dialog @title={{@title}} @onClose={{@onClose}}>
    {{yield}}
    <Button
      @variant="secondary"
      class="mt-3 w-full"
      data-test-change-cancel
      {{on "click" @onClose}}
    >Cancel</Button>
  </Dialog>
</template>;

export default ChangeDialog;
