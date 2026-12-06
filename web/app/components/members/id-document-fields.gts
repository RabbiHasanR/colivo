import Component from '@glimmer/component';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import {
  hasBack,
  ID_TYPE_CHOICES,
  type IdDocType,
  type IdDraft,
} from '../../utils/id-documents';
import type { UploadedFile } from '../../utils/files';
import FilePicker from '../files/file-picker';
import Field from '../ui/field';
import Select from '../ui/select';
import TextInput from '../ui/text-input';

interface IdDocumentFieldsSignature {
  Args: {
    draft: IdDraft;
    onChange: (draft: IdDraft) => void;
    /** The picker's words before the front is uploaded. */
    label: string;
    /** The API's 422 messages for the ID, keyed by its fields. */
    errors?: Record<string, string[]>;
  };
}

/**
 * ID type, number, then its front and back images (FR-60), as on
 * colivo-design/web/WebMembers.html: "+ ID front and back", then the back.
 */
export default class IdDocumentFields extends Component<IdDocumentFieldsSignature> {
  get needsBack(): boolean {
    return hasBack(this.args.draft.docType);
  }

  @action setType(value: string): void {
    this.args.onChange({ ...this.args.draft, docType: value as IdDocType });
  }

  @action setNumber(value: string): void {
    this.args.onChange({ ...this.args.draft, number: value });
  }

  @action setFront(front: UploadedFile): void {
    this.args.onChange({ ...this.args.draft, front });
  }

  @action setBack(back: UploadedFile): void {
    this.args.onChange({ ...this.args.draft, back });
  }

  <template>
    <div class="grid grid-cols-[repeat(auto-fit,minmax(130px,1fr))] gap-2.5">
      <Field @label="ID type" data-test-field="id_type" as |id|>
        <Select
          id={{id}}
          @options={{ID_TYPE_CHOICES}}
          @value={{@draft.docType}}
          @onChange={{this.setType}}
          data-test-id-type
        />
      </Field>
      <Field
        @label="ID number"
        @errors={{get @errors "number"}}
        data-test-field="id_number"
        as |id|
      >
        <TextInput
          id={{id}}
          placeholder="Number"
          @value={{@draft.number}}
          @onInput={{this.setNumber}}
          data-test-id-number
        />
      </Field>
    </div>
    {{#if @draft.front}}
      <p class="text-[13px] text-muted" data-test-id-images>
        Front ✓
        {{@draft.front.name}}
        {{#if @draft.back}}
          · Back ✓
          {{@draft.back.name}}
        {{/if}}
      </p>
      {{#if this.needsBack}}
        {{#unless @draft.back}}
          <FilePicker
            @purpose="id_document"
            @label="+ ID back"
            @onUploaded={{this.setBack}}
            data-test-id-back
          />
        {{/unless}}
      {{/if}}
    {{else}}
      <FilePicker
        @purpose="id_document"
        @label={{@label}}
        @onUploaded={{this.setFront}}
        data-test-id-front
      />
    {{/if}}
  </template>
}
