import Component from '@glimmer/component';
import { on } from '@ember/modifier';
import { guidFor } from '@ember/object/internals';
import Button from './button';
import Card from './card';

interface FormCardSignature {
  /** The title: its attributes carry the page's test selector. */
  Element: HTMLHeadingElement;
  Args: {
    /** "Add a bill", "Edit Room B". */
    title: string;
    /** Closes the form without saving. */
    onCancel: () => void;
  };
  Blocks: { default: [] };
}

/**
 * An add or edit form on its own card, titled, with Cancel at the top right
 * (colivo-design/web: "Edit Rahima Begum"). The form goes in the block:
 * `<FormCard @title="Add a room" @onCancel={{this.close}} data-test-room-form-title><RoomForm … /></FormCard>`.
 */
export default class FormCard extends Component<FormCardSignature> {
  readonly titleId = `${guidFor(this)}-title`;

  <template>
    <Card class="flex flex-col gap-3 p-4" aria-labelledby={{this.titleId}}>
      <div class="flex items-center justify-between gap-3">
        <h2
          id={{this.titleId}}
          class="font-sans text-[17px] font-semibold"
          ...attributes
        >{{@title}}</h2>
        <Button
          @variant="link"
          data-test-form-cancel
          {{on "click" @onCancel}}
        >Cancel</Button>
      </div>
      {{yield}}
    </Card>
  </template>
}
