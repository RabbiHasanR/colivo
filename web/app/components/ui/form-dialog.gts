import type { TOC } from '@ember/component/template-only';
import { on } from '@ember/modifier';
import Button from './button';
import Dialog from './dialog';

interface FormDialogSignature {
  Element: HTMLDialogElement;
  Args: {
    title: string;
    /** "Cancel", unless what is in it is saved as it is changed: "Close". */
    closeLabel?: string;
    onClose: () => void;
  };
  /** The form, which closes the popup once it is saved. */
  Blocks: { default: [] };
}

/** A form in a popup over the page: adding someone, or changing one thing. */
const FormDialog: TOC<FormDialogSignature> = <template>
  <Dialog @title={{@title}} @onClose={{@onClose}} ...attributes>
    {{yield}}
    <Button
      @variant="secondary"
      class="mt-3 w-full"
      data-test-form-cancel
      {{on "click" @onClose}}
    >{{if @closeLabel @closeLabel "Cancel"}}</Button>
  </Dialog>
</template>;

export default FormDialog;
