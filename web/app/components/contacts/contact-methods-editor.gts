import Component from '@glimmer/component';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { guidFor } from '@ember/object/internals';
import {
  addRow,
  changeRow,
  choosePrimary,
  removeRow,
  rowsOf,
  type MethodDraft,
} from '../../utils/contacts';
import Button from '../ui/button';
import TextInput from '../ui/text-input';

interface ContactMethodsEditorSignature {
  Element: HTMLDivElement;
  Args: {
    methods: MethodDraft[];
    onChange: (methods: MethodDraft[]) => void;
    /** Managers looking at the landlord: shown, not changed. */
    readOnly?: boolean;
    /** The API's messages about the phones and emails (422). */
    errors?: string[];
  };
}

const SECTIONS: Array<{
  kind: MethodDraft['kind'];
  title: string;
  add: string;
}> = [
  { kind: 'phone', title: 'Phones', add: '+ Add phone' },
  { kind: 'email', title: 'Emails (optional)', add: '+ Add email' },
];

/**
 * A contact's phones and emails (FR-109): any number of each, with a label,
 * one primary of each kind. Shared by the landlord card and Contacts.
 */
export default class ContactMethodsEditor extends Component<ContactMethodsEditorSignature> {
  readonly sections = SECTIONS;
  readonly id = guidFor(this);

  rows = (kind: MethodDraft['kind']) => rowsOf(this.args.methods, kind);

  @action add(kind: MethodDraft['kind']): void {
    this.args.onChange(addRow(this.args.methods, kind));
  }

  @action remove(at: number): void {
    this.args.onChange(removeRow(this.args.methods, at));
  }

  @action primary(at: number): void {
    this.args.onChange(choosePrimary(this.args.methods, at));
  }

  @action setValue(at: number, value: string): void {
    this.args.onChange(changeRow(this.args.methods, at, { value }));
  }

  @action setLabel(at: number, label: string): void {
    this.args.onChange(changeRow(this.args.methods, at, { label }));
  }

  <template>
    <div class="flex flex-col gap-3" ...attributes>
      {{#each this.sections as |section|}}
        <fieldset
          class="flex flex-col gap-2"
          data-test-methods={{section.kind}}
        >
          <legend class="mb-1.5 text-xs text-muted">{{section.title}}</legend>
          {{#each (this.rows section.kind) as |row|}}
            <div
              class="flex flex-wrap items-center gap-2"
              data-test-method-row={{row.key}}
            >
              <TextInput
                class="min-w-0 flex-[2_1_160px]"
                aria-label={{if
                  (eqKind section.kind "phone")
                  "Phone number"
                  "Email address"
                }}
                readonly={{@readOnly}}
                @value={{row.draft.value}}
                @onInput={{fn this.setValue row.at}}
                data-test-method-value={{row.key}}
              />
              <TextInput
                class="min-w-0 flex-[1_1_100px]"
                placeholder="Label"
                aria-label="Label"
                readonly={{@readOnly}}
                @value={{row.draft.label}}
                @onInput={{fn this.setLabel row.at}}
                data-test-method-label={{row.key}}
              />
              <label class="flex min-h-touch items-center gap-1.5 text-[13px]">
                <input
                  type="radio"
                  name="{{this.id}}-{{section.kind}}"
                  checked={{row.draft.is_primary}}
                  disabled={{@readOnly}}
                  data-test-method-primary={{row.key}}
                  {{on "change" (fn this.primary row.at)}}
                />
                Primary
              </label>
              {{#unless @readOnly}}
                <Button
                  @variant="link"
                  aria-label="Remove"
                  data-test-method-remove={{row.key}}
                  {{on "click" (fn this.remove row.at)}}
                >×</Button>
              {{/unless}}
            </div>
          {{/each}}
          {{#unless @readOnly}}
            <Button
              @variant="link"
              class="self-start"
              data-test-add-phone={{if (eqKind section.kind "phone") true}}
              data-test-add-email={{if (eqKind section.kind "email") true}}
              {{on "click" (fn this.add section.kind)}}
            >{{section.add}}</Button>
          {{/unless}}
        </fieldset>
      {{/each}}
      {{#each @errors as |error|}}
        <p
          class="text-sm leading-snug text-owes-ink"
          data-test-methods-error
        >{{error}}</p>
      {{/each}}
    </div>
  </template>
}

function eqKind(a: string, b: string): boolean {
  return a === b;
}
