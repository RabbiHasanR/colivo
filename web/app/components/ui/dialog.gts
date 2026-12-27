import type { TOC } from '@ember/component/template-only';
import { on } from '@ember/modifier';
import { modifier } from 'ember-modifier';

interface DialogSignature {
  Element: HTMLDialogElement;
  Args: { title: string; onClose: () => void };
  Blocks: { default: [] };
}

/**
 * Opens as a modal dialog when shown (FR-97: confirmations are a centred
 * dialog on the web). The browser's `showModal()` keeps focus inside it,
 * closes it on Escape and returns focus to where it was opened from; the ×
 * at its top right closes it too (B141).
 */
const showModal = modifier((element: HTMLDialogElement) => {
  element.showModal();
  return () => {
    if (element.open) element.close();
  };
});

function closeOnCancel(onClose: () => void) {
  return (event: Event) => {
    event.preventDefault();
    onClose();
  };
}

const Dialog: TOC<DialogSignature> = <template>
  {{! Its text wraps, even when a table cell that doesn't wrap opens it. }}
  <dialog
    class="m-auto w-full max-w-md rounded-card border border-line bg-surface p-6 whitespace-normal text-ink backdrop:bg-ink/40"
    aria-label={{@title}}
    {{showModal}}
    {{on "cancel" (closeOnCancel @onClose)}}
    ...attributes
  >
    <div class="mb-4 flex items-start justify-between gap-3">
      <h2 class="font-display text-lg font-semibold">{{@title}}</h2>
      {{! A × to close, in a corner big enough to tap (44px). }}
      <button
        type="button"
        aria-label="Close"
        class="-me-2.5 -mt-2.5 flex size-11 shrink-0 cursor-pointer items-center justify-center rounded-full text-xl text-muted hover:bg-page hover:text-ink focus-visible:outline-2 focus-visible:outline-primary"
        data-test-dialog-close
        {{on "click" @onClose}}
      >×</button>
    </div>
    {{yield}}
  </dialog>
</template>;

export default Dialog;
